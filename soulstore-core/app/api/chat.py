"""Chat REST API — 前端聊天界面专用。

POST /chat/send     发送消息（通过 bridge 连接池转发到 OpenClaw）
GET  /chat/stream   SSE 实时消息推送
GET  /chat/messages  获取消息历史
GET  /chat/sessions  获取会话列表
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user, get_current_user_stream
from app.db.database import async_session, get_db
from app.models.user import User
from app.schemas.chat import (
    ChatAttachment,
    ChatMessageResponse,
    ChatSendRequest,
    ChatSendResponse,
    ChatSessionResponse,
    ChatSessionUpdateRequest,
)
from app.services import chat_service
from app.services import model_service as model_svc
from app.services import openclaw_service as oc_svc
from app.services import session_registry
from app.services import sse_manager
from app.services import token_governance_service as quota_svc
from app.services.bridge_connection_pool import bridge_pool
from app.utils.model_names import derive_instance_runtime_model_refs, resolve_instance_runtime_model_name

router = APIRouter(prefix="/chat", tags=["chat"])


def _build_client_capability_prompt(client_capabilities) -> str | None:
    if not client_capabilities:
        return None

    client_name = str(getattr(client_capabilities, "client", "") or "").strip().lower()
    browser_open = getattr(getattr(client_capabilities, "browser", None), "open", None)
    if client_name != "soul-desktop" or not getattr(browser_open, "enabled", False):
        return None

    virtual_skills = [str(item).strip() for item in getattr(client_capabilities, "virtual_skills", []) if str(item).strip()]
    if "desktop_browser_open" not in virtual_skills:
        virtual_skills.append("desktop_browser_open")

    return "\n".join(
        [
            "[Client capability: Soul Desktop]",
            "You are running inside Soul Desktop for this turn.",
            f"Desktop-only virtual skills available now: {', '.join(virtual_skills)}.",
            "The browser open capability is confirmation-based. Do not claim a page is already open or that you have opened it automatically.",
            'When you want the user to open a page in the embedded browser, output a JSON object like {"type":"browser.open","url":"https://example.com","title":"Optional title","reason":"Why to open it"}.',
            "Only use browser.open for http or https pages. If browser.open is not needed, answer normally.",
        ]
    )


def _extract_model_switch_target(message: str | None) -> str | None:
    normalized_message = str(message or "").strip()
    if not normalized_message.startswith("/model"):
        return None

    suffix = normalized_message[len("/model") :]
    if suffix and not suffix[:1].isspace():
        return None

    target = suffix.strip()
    return target or None


async def _resolve_instance_bound_model_name(
    db: AsyncSession,
    instance,
    requested_model: str | None,
    *,
    required: bool,
) -> str | None:
    normalized_requested = str(requested_model or "").strip()
    if not normalized_requested:
        return None

    instance_models = await model_svc.get_instance_models(db, instance.id)
    resolved_model = resolve_instance_runtime_model_name(
        normalized_requested,
        instance_models,
        llm_access_mode=getattr(instance, "llm_access_mode", None),
    )
    allowed_models = {
        ref.full_name
        for ref in derive_instance_runtime_model_refs(
            instance_models,
            llm_access_mode=getattr(instance, "llm_access_mode", None),
        )
    }
    if required and allowed_models and not resolved_model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected model is not enabled for this instance",
        )
    return resolved_model


def _raise_for_bridge_response(
    response_frame: dict | None,
    *,
    timeout_detail: str,
    rejected_detail: str,
) -> None:
    if not response_frame:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=timeout_detail,
        )

    if response_frame.get("ok", False):
        return

    error = response_frame.get("error") or {}
    error_message = error.get("message") or rejected_detail
    error_code = str(error.get("code") or "").upper()
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST
        if error_code == "INVALID_REQUEST"
        else status.HTTP_502_BAD_GATEWAY,
        detail=error_message,
    )


def _quota_limit_http_exception(exc: quota_svc.QuotaLimitExceededError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={
            "message": "Token quota exceeded",
            "used": exc.summary.used_tokens,
            "budget": exc.summary.monthly_budget_tokens,
            "reset_at": exc.summary.period_end.isoformat(),
        },
    )


@router.post("/send", response_model=ChatSendResponse)
async def send_message(
    body: ChatSendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """发送用户消息到 OpenClaw 实例。"""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        body.instance_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance_id_str = str(instance.id)
    if not bridge_pool.is_connected(instance_id_str):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )
    readiness = await oc_svc.get_chat_readiness(db, instance, bridge_connected=True)
    if not readiness.ready:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Instance is not ready for chat",
                "blockers": readiness.blockers,
            },
        )

    session_key = body.session_key or f"session-{uuid.uuid4().hex[:12]}"
    explicit_model_target = _extract_model_switch_target(body.message) or body.model
    persisted_session = await chat_service.get_session(
        db,
        instance_id=instance.id,
        session_key=session_key,
    )
    persisted_session_model = getattr(persisted_session, "model", None)
    resolved_model = None

    if explicit_model_target:
        resolved_model = await _resolve_instance_bound_model_name(
            db,
            instance,
            explicit_model_target,
            required=True,
        )
    elif persisted_session_model:
        resolved_model = await _resolve_instance_bound_model_name(
            db,
            instance,
            persisted_session_model,
            required=False,
        )

    request_id = f"chat-{uuid.uuid4().hex[:8]}"

    try:
        await quota_svc.reserve_user_quota(
            db,
            user_id=current_user.id,
            org_id=current_user.org_id,
            source_type="bridge_llm_hook",
            source_request_id=request_id,
            instance_id=instance.id,
            session_key=session_key,
            model=resolved_model,
        )
    except quota_svc.QuotaLimitExceededError as exc:
        raise _quota_limit_http_exception(exc) from exc

    session = await chat_service.ensure_session(
        db,
        instance_id=instance.id,
        session_key=session_key,
        owner_id=None,
        model=resolved_model,
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    # 注册 session → user_id 映射，供 bridge 事件处理器写入 Token 用量时使用
    session_registry.register(instance_id_str, session_key, current_user.id)

    # 构造附件 metadata
    attachments_data = [a.model_dump() for a in body.attachments]
    metadata = {}
    if attachments_data:
        metadata["attachments"] = attachments_data
    if explicit_model_target and resolved_model:
        metadata["requested_model"] = resolved_model
    if body.thinking:
        metadata["requested_thinking"] = body.thinking
    if body.reasoning_level:
        metadata["requested_reasoning_level"] = body.reasoning_level
    if body.verbose_level:
        metadata["requested_verbose_level"] = body.verbose_level
    if body.client_capabilities:
        metadata["client_capabilities"] = body.client_capabilities.model_dump(exclude_none=True)
    metadata = metadata or None

    # Persist user message（附件存入 metadata_json）
    user_msg = await chat_service.create_message(
        db,
        instance_id=instance.id,
        session_key=session_key,
        role="user",
        content=body.message,
        metadata_json=metadata,
    )
    await db.commit()

    # 构建发送给 AI 的消息内容（附件信息注入到消息文本）
    ai_message_parts = []
    client_capability_prompt = _build_client_capability_prompt(body.client_capabilities)
    if client_capability_prompt:
        ai_message_parts.append(client_capability_prompt)
    ai_message_parts.append(body.message)
    if body.attachments:
        attachment_notes = []
        for att in body.attachments:
            if att.type == "image":
                attachment_notes.append(f"[图片: {att.name} 已上传到 {att.path}]")
            else:
                attachment_notes.append(f"[文件: {att.name} 已上传到 {att.path}，大小: {att.size} 字节]")
        ai_message_parts.append("\n".join(attachment_notes))
    ai_message = "\n\n".join(part for part in ai_message_parts if str(part or "").strip())

    try:
        if resolved_model:
            patch_request_id = f"session-{uuid.uuid4().hex[:8]}"
            patch_frame = {
                "type": "req",
                "id": patch_request_id,
                "method": "sessions.patch",
                "params": {
                    "key": session_key,
                    "model": resolved_model,
                },
            }
            patch_response = await bridge_pool.send_and_wait(
                instance_id_str,
                patch_frame,
                timeout=8.0,
            )
            _raise_for_bridge_response(
                patch_response,
                timeout_detail="Failed to switch model on instance",
                rejected_detail="Instance rejected model switch request",
            )

        if body.reasoning_level or body.verbose_level:
            runtime_patch_request_id = f"session-{uuid.uuid4().hex[:8]}"
            runtime_patch_params: dict[str, str] = {"key": session_key}
            if body.reasoning_level:
                runtime_patch_params["reasoningLevel"] = body.reasoning_level
            if body.verbose_level:
                runtime_patch_params["verboseLevel"] = body.verbose_level
            runtime_patch_frame = {
                "type": "req",
                "id": runtime_patch_request_id,
                "method": "sessions.patch",
                "params": runtime_patch_params,
            }
            runtime_patch_response = await bridge_pool.send_and_wait(
                instance_id_str,
                runtime_patch_frame,
                timeout=8.0,
            )
            _raise_for_bridge_response(
                runtime_patch_response,
                timeout_detail="Failed to update session runtime settings",
                rejected_detail="Instance rejected runtime settings update",
            )

        # Build OpenClaw req frame and send via bridge
        params = {
            "message": ai_message,
            "sessionKey": session_key,
            "idempotencyKey": request_id,
            "attachments": attachments_data,
        }
        if body.thinking:
            params["thinking"] = body.thinking

        req_frame = {
            "type": "req",
            "id": request_id,
            "method": "chat.send",
            "params": params,
        }

        response_frame = await bridge_pool.send_and_wait(instance_id_str, req_frame, timeout=8.0)
        _raise_for_bridge_response(
            response_frame,
            timeout_detail="Failed to send message to instance",
            rejected_detail="Instance rejected chat request",
        )
    except HTTPException:
        await quota_svc.release_reservation_by_request_id(
            db,
            source_request_id=request_id,
            reason="bridge_send_failed",
        )
        await db.commit()
        raise
    except Exception:
        await quota_svc.release_reservation_by_request_id(
            db,
            source_request_id=request_id,
            reason="bridge_send_failed",
        )
        await db.commit()
        raise

    return ChatSendResponse(message_id=user_msg.id, session_key=session_key)


@router.get("/stream")
async def chat_stream(
    instance_id: uuid.UUID = Query(...),
    session_key: str = Query(...),
    request: Request = None,
    current_user: User = Depends(get_current_user_stream),
):
    """SSE 实时推送端点：建立后浏览器可实时收到 AI 回复 token。

    事件类型：
    - chat.token   — 流式 token（delta）
    - chat.message — 完整消息（assistant 一次性回复）
    - chat.error   — 错误通知
    """
    async with async_session() as db:
        instance = await oc_svc.get_openclaw_instance(
            db,
            instance_id,
            org_id=org_scope(current_user),
            owner_id=owner_scope(current_user),
        )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    async def event_generator():
        subscription = sse_manager.register(str(instance_id), session_key)
        # 先注册订阅，再发送连接确认，避免首个 token 落在未订阅窗口内。
        yield "event: connected\ndata: {}\n\n"
        async for chunk in sse_manager.stream_queue(str(instance_id), session_key, subscription):
            if request is not None and await request.is_disconnected():
                break
            yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/messages", response_model=list[ChatMessageResponse])
async def list_messages(
    instance_id: uuid.UUID = Query(...),
    session_key: str = Query(...),
    limit: int = Query(50, le=200),
    after_id: uuid.UUID | None = Query(None),
    before_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取聊天消息历史。"""
    if after_id and before_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="after_id and before_id are mutually exclusive",
        )
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    session = await chat_service.get_session(
        db,
        instance_id=instance_id,
        session_key=session_key,
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    messages = await chat_service.list_messages(
        db,
        instance_id=instance_id,
        session_key=session_key,
        limit=limit,
        after_id=after_id,
        before_id=before_id,
    )
    return [ChatMessageResponse.from_orm_with_attachments(m) for m in messages]


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    instance_id: uuid.UUID = Query(...),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取会话列表。"""
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    sessions = await chat_service.list_sessions(
        db,
        instance_id=instance_id,
        limit=limit,
        offset=offset,
    )
    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.delete("/sessions/{session_key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_key: str,
    instance_id: uuid.UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除（软删除）会话。"""
    inst = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    deleted = await chat_service.delete_session(
        db,
        instance_id=instance_id,
        session_key=session_key,
    )
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await db.commit()


@router.patch("/sessions/{session_key}")
async def update_session_title(
    session_key: str,
    body: ChatSessionUpdateRequest,
    instance_id: uuid.UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新会话标题。"""
    inst = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    resolved_model = None
    if body.model:
        resolved_model = await _resolve_instance_bound_model_name(
            db,
            inst,
            body.model,
            required=True,
        )
        if bridge_pool.is_connected(str(inst.id)):
            patch_request_id = f"session-{uuid.uuid4().hex[:8]}"
            patch_frame = {
                "type": "req",
                "id": patch_request_id,
                "method": "sessions.patch",
                "params": {
                    "key": session_key,
                    "model": resolved_model,
                },
            }
            patch_response = await bridge_pool.send_and_wait(
                str(inst.id),
                patch_frame,
                timeout=8.0,
            )
            _raise_for_bridge_response(
                patch_response,
                timeout_detail="Failed to switch model on instance",
                rejected_detail="Instance rejected model switch request",
            )
    result = await chat_service.update_session_title(
        db,
        instance_id=instance_id,
        session_key=session_key,
        title=body.title,
        model=resolved_model,
    )
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await db.commit()
    return result

import html
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.config import settings
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import (
    DingtalkBindRequest,
    DingtalkConfigResponse,
    DingtalkLoginRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserInfo,
)
from app.schemas.dingtalk import (
    DingtalkDocsAuthorizationStartRequest,
    DingtalkDocsEditExecutionEventRequest,
    DingtalkDocsEditExecutionFinishRequest,
    DingtalkDocsEditExecutionHandoffRequest,
    DingtalkDocsEditExecutionStartRequest,
    DingtalkDocsEditSessionCreateRequest,
    DingtalkDocsEditSessionResultRequest,
    DingtalkDocsFolderCreateRequest,
    DingtalkDesktopLoginCompleteRequest,
    DingtalkDesktopLoginCompleteResponse,
    DingtalkDesktopLoginExchangeRequest,
    DingtalkDesktopLoginStartRequest,
    DingtalkDesktopLoginStartResponse,
    DingtalkDesktopLoginStatusResponse,
    DingtalkMobileLoginExchangeRequest,
    DingtalkMobileLoginStartRequest,
    DingtalkMobileLoginStartResponse,
    DingtalkLoginOptionsResponse,
)
from app.services import org_dingtalk_service
from app.services.auth_service import login as do_login
from app.services.auth_service import login_with_dingtalk, refresh_tokens, user_to_info
from app.services.dingtalk_desktop_login_service import (
    complete_dingtalk_desktop_login,
    exchange_dingtalk_desktop_login,
    get_dingtalk_desktop_login_status,
    start_dingtalk_desktop_login,
)
from app.services.dingtalk_docs_gateway_service import (
    append_current_user_dingtalk_docs_edit_execution_event,
    create_current_user_dingtalk_docs_folder,
    create_current_user_dingtalk_docs_edit_session,
    finish_current_user_dingtalk_docs_edit_execution,
    get_current_user_dingtalk_docs_authorization_request,
    get_current_user_dingtalk_docs_authorization_status,
    get_current_user_dingtalk_docs_edit_session,
    get_current_user_dingtalk_docs_edit_timeline,
    get_current_user_dingtalk_docs_resource,
    issue_current_user_dingtalk_docs_edit_execution_handoff,
    start_current_user_dingtalk_docs_edit_execution,
    start_current_user_dingtalk_docs_authorization,
    submit_current_user_dingtalk_docs_edit_session_result,
)
from app.services.dingtalk_mobile_login_service import (
    exchange_dingtalk_mobile_login,
    start_dingtalk_mobile_login,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _render_dingtalk_bridge_page(*, ok: bool, title: str, detail: str) -> HTMLResponse:
    safe_title = html.escape(title)
    safe_detail = html.escape(detail)
    accent = "#16a34a" if ok else "#dc2626"
    label = "Success" if ok else "Failed"
    badge_background = "rgba(22, 163, 74, 0.08)" if ok else "rgba(220, 38, 38, 0.08)"
    body = f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{safe_title}</title>
    <style>
      :root {{
        color-scheme: light;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      }}
      body {{
        margin: 0;
        min-height: 100vh;
        display: grid;
        place-items: center;
        background: #f5f7fb;
        color: #0f172a;
      }}
      main {{
        width: min(480px, calc(100vw - 32px));
        padding: 28px 24px;
        border-radius: 20px;
        background: #ffffff;
        box-shadow: 0 18px 60px rgba(15, 23, 42, 0.12);
      }}
      .badge {{
        display: inline-flex;
        align-items: center;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: {accent};
        background: {badge_background};
      }}
      h1 {{
        margin: 16px 0 10px;
        font-size: 26px;
        line-height: 1.2;
      }}
      p {{
        margin: 0;
        color: #475569;
        line-height: 1.65;
      }}
    </style>
  </head>
  <body>
    <main>
      <div class="badge">{label}</div>
      <h1>{safe_title}</h1>
      <p>{safe_detail}</p>
    </main>
  </body>
</html>"""
    return HTMLResponse(content=body, status_code=200 if ok else 400)


def _parse_docs_capability_set(raw: str) -> list[str]:
    capability_set = sorted({item.strip() for item in raw.split(",") if item.strip()})
    if not capability_set:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="capability_set is required",
        )
    return capability_set


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await do_login(db, body.username, body.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    return await refresh_tokens(db, body.refresh_token)


@router.get("/dingtalk/login-options", response_model=DingtalkLoginOptionsResponse)
async def dingtalk_login_options(
    db: AsyncSession = Depends(get_db),
):
    items = await org_dingtalk_service.list_public_login_options(db)
    return DingtalkLoginOptionsResponse(organizations=items)


@router.get("/dingtalk/config", response_model=DingtalkConfigResponse)
async def dingtalk_config(
    org_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    if org_id:
        return await org_dingtalk_service.get_public_login_config(db, org_id)

    enabled = bool(
        settings.dingtalk_app_key
        and settings.dingtalk_app_secret
        and settings.dingtalk_redirect_uri
    )
    return DingtalkConfigResponse(
        enabled=enabled,
        app_key=settings.dingtalk_app_key if enabled else "",
        redirect_uri=settings.dingtalk_redirect_uri if enabled else "",
    )


@router.post("/dingtalk", response_model=TokenResponse)
async def auth_dingtalk(
    body: DingtalkLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await login_with_dingtalk(db, body.auth_code, org_id=body.org_id)


@router.post("/dingtalk/desktop/start", response_model=DingtalkDesktopLoginStartResponse)
async def start_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginStartRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await start_dingtalk_desktop_login(
        db,
        org_id=body.org_id,
        redirect=body.redirect,
    )
    await db.commit()
    return result


@router.get("/dingtalk/desktop/status", response_model=DingtalkDesktopLoginStatusResponse)
async def get_dingtalk_desktop_auth_status(
    login_id: uuid.UUID,
    poll_token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await get_dingtalk_desktop_login_status(
        db,
        login_id=login_id,
        poll_token=poll_token,
    )
    await db.commit()
    return result


@router.post("/dingtalk/desktop/complete", response_model=DingtalkDesktopLoginCompleteResponse)
async def complete_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginCompleteRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await complete_dingtalk_desktop_login(
        db,
        auth_code=body.auth_code,
        state_token=body.state,
    )
    await db.commit()
    return result


@router.get("/dingtalk/desktop/callback", response_class=HTMLResponse)
async def dingtalk_desktop_callback(
    code: str | None = Query(default=None),
    authCode: str | None = Query(default=None),
    state: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    auth_code = (authCode or code or "").strip()
    state_token = (state or "").strip()
    if not auth_code or not state_token:
        return _render_dingtalk_bridge_page(
            ok=False,
            title="桌面端授权回调无效",
            detail="缺少 code 或 state，请返回 SoulStore Desktop 重新发起钉钉登录。",
        )

    try:
        await complete_dingtalk_desktop_login(
            db,
            auth_code=auth_code,
            state_token=state_token,
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        detail = getattr(exc, "detail", None) or "授权结果写回失败，请返回 SoulStore Desktop 重试。"
        return _render_dingtalk_bridge_page(
            ok=False,
            title="桌面端授权失败",
            detail=str(detail),
        )

    return _render_dingtalk_bridge_page(
        ok=True,
        title="桌面端授权已确认",
        detail="授权结果已经回写到 SoulStore Core。现在可以返回 SoulStore Desktop，应用会继续完成登录。",
    )


@router.post("/dingtalk/desktop/exchange", response_model=TokenResponse)
async def exchange_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginExchangeRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await exchange_dingtalk_desktop_login(
        db,
        login_id=body.login_id,
        poll_token=body.poll_token,
    )
    await db.commit()
    return result


@router.post("/dingtalk/docs/authorizations/start")
async def start_dingtalk_docs_authorization(
    body: DingtalkDocsAuthorizationStartRequest,
    current_user: User = Depends(get_current_user),
):
    return await start_current_user_dingtalk_docs_authorization(
        current_user=current_user,
        capability_set=body.capability_set,
    )


@router.get("/dingtalk/docs/authorizations/status")
async def get_dingtalk_docs_authorization_status(
    capability_set: str,
    current_user: User = Depends(get_current_user),
):
    return await get_current_user_dingtalk_docs_authorization_status(
        current_user=current_user,
        capability_set=_parse_docs_capability_set(capability_set),
    )


@router.get("/dingtalk/docs/authorizations/{auth_request_id}")
async def get_dingtalk_docs_authorization_request(
    auth_request_id: str,
    current_user: User = Depends(get_current_user),
):
    return await get_current_user_dingtalk_docs_authorization_request(
        current_user=current_user,
        auth_request_id=auth_request_id,
    )


@router.get("/dingtalk/docs/resources/{resource_id}")
async def get_dingtalk_docs_resource(
    resource_id: str,
    current_user: User = Depends(get_current_user),
):
    return await get_current_user_dingtalk_docs_resource(
        current_user=current_user,
        resource_id=resource_id,
    )


@router.post("/dingtalk/docs/folders")
async def create_dingtalk_docs_folder(
    body: DingtalkDocsFolderCreateRequest,
    current_user: User = Depends(get_current_user),
):
    return await create_current_user_dingtalk_docs_folder(
        current_user=current_user,
        workspace_id=body.workspace_id,
        name=body.name,
        parent_resource_id=body.parent_resource_id,
    )


@router.post("/dingtalk/docs/edit-sessions")
async def create_dingtalk_docs_edit_session(
    body: DingtalkDocsEditSessionCreateRequest,
    current_user: User = Depends(get_current_user),
):
    return await create_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        resource_id=body.resource_id,
        workspace_id=body.workspace_id,
        resource_name=body.resource_name,
        content_format=body.content_format,
        source_version=body.source_version,
        source_content_hash=body.source_content_hash,
        source_content=body.source_content,
        change_request=body.change_request,
        proposed_operations=[item.model_dump(exclude_none=True) for item in body.proposed_operations],
        trace_id=body.trace_id,
    )


@router.get("/dingtalk/docs/edit-sessions/{edit_session_id}")
async def get_dingtalk_docs_edit_session(
    edit_session_id: str,
    current_user: User = Depends(get_current_user),
):
    return await get_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )


@router.post("/dingtalk/docs/edit-sessions/{edit_session_id}/result")
async def submit_dingtalk_docs_edit_session_result(
    edit_session_id: str,
    body: DingtalkDocsEditSessionResultRequest,
    current_user: User = Depends(get_current_user),
):
    return await submit_current_user_dingtalk_docs_edit_session_result(
        current_user=current_user,
        edit_session_id=edit_session_id,
        status=body.status,
        executor=body.executor,
        result_version=body.result_version,
        result_content_hash=body.result_content_hash,
        result_content=body.result_content,
        result_summary=body.result_summary,
        conflict_reason=body.conflict_reason,
        error_message=body.error_message,
        applied_operations=[item.model_dump(exclude_none=True) for item in body.applied_operations],
    )


@router.post("/dingtalk/docs/edit-sessions/{edit_session_id}/executions")
async def start_dingtalk_docs_edit_execution(
    edit_session_id: str,
    body: DingtalkDocsEditExecutionStartRequest,
    current_user: User = Depends(get_current_user),
):
    return await start_current_user_dingtalk_docs_edit_execution(
        current_user=current_user,
        edit_session_id=edit_session_id,
        executor=body.executor,
        execution_mode=body.execution_mode,
        executor_ref=body.executor_ref,
        requested_operations=[item.model_dump(exclude_none=True) for item in body.requested_operations],
        trace_id=body.trace_id,
    )


@router.post("/dingtalk/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff")
async def issue_dingtalk_docs_edit_execution_handoff(
    edit_session_id: str,
    execution_id: str,
    body: DingtalkDocsEditExecutionHandoffRequest,
    current_user: User = Depends(get_current_user),
):
    return await issue_current_user_dingtalk_docs_edit_execution_handoff(
        current_user=current_user,
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        handoff_mode=body.handoff_mode,
        ttl_seconds=body.ttl_seconds,
    )


@router.post("/dingtalk/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events")
async def append_dingtalk_docs_edit_execution_event(
    edit_session_id: str,
    execution_id: str,
    body: DingtalkDocsEditExecutionEventRequest,
    current_user: User = Depends(get_current_user),
):
    return await append_current_user_dingtalk_docs_edit_execution_event(
        current_user=current_user,
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        event_type=body.event_type,
        level=body.level,
        message=body.message,
        details=body.details,
        operations=[item.model_dump(exclude_none=True) for item in body.operations],
    )


@router.post("/dingtalk/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish")
async def finish_dingtalk_docs_edit_execution(
    edit_session_id: str,
    execution_id: str,
    body: DingtalkDocsEditExecutionFinishRequest,
    current_user: User = Depends(get_current_user),
):
    return await finish_current_user_dingtalk_docs_edit_execution(
        current_user=current_user,
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        status=body.status,
        result_version=body.result_version,
        result_content_hash=body.result_content_hash,
        result_content=body.result_content,
        result_summary=body.result_summary,
        conflict_reason=body.conflict_reason,
        error_message=body.error_message,
        applied_operations=[item.model_dump(exclude_none=True) for item in body.applied_operations],
        result_resource=body.result_resource.model_dump(exclude_none=True) if body.result_resource else None,
    )


@router.get("/dingtalk/docs/edit-sessions/{edit_session_id}/timeline")
async def get_dingtalk_docs_edit_timeline(
    edit_session_id: str,
    current_user: User = Depends(get_current_user),
):
    return await get_current_user_dingtalk_docs_edit_timeline(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )


@router.post("/dingtalk/mobile/start", response_model=DingtalkMobileLoginStartResponse)
async def start_dingtalk_mobile_auth(
    body: DingtalkMobileLoginStartRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await start_dingtalk_mobile_login(
        db,
        org_id=body.org_id,
    )
    await db.commit()
    return result


@router.post("/dingtalk/mobile/exchange", response_model=TokenResponse)
async def exchange_dingtalk_mobile_auth(
    body: DingtalkMobileLoginExchangeRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await exchange_dingtalk_mobile_login(
        db,
        auth_code=body.auth_code,
        state_token=body.state,
    )
    await db.commit()
    return result


@router.post("/dingtalk/bind", response_model=UserInfo)
async def bind_dingtalk(
    body: DingtalkBindRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.org_dingtalk_service import resolve_runtime_login_config
    from app.services.user_service import bind_dingtalk as do_bind

    target_org_id = current_user.org_id or body.org_id
    config = await resolve_runtime_login_config(db, target_org_id)
    token_data = await exchange_auth_code(
        body.auth_code,
        app_key=config.app_key,
        app_secret=config.app_secret,
    )
    dt_access_token = token_data.get("accessToken") or token_data.get("access_token")
    if not dt_access_token:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="钉钉授权失败，未返回 access token",
        )
    dt_user = await get_user_info(dt_access_token)
    user = await do_bind(db, current_user, dt_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


@router.delete("/dingtalk/bind", response_model=UserInfo)
async def unbind_dingtalk(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.services.user_service import unbind_dingtalk as do_unbind

    user = await do_unbind(db, current_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


@router.post("/logout")
async def logout():
    return {"message": "ok"}


@router.get("/me", response_model=UserInfo)
async def me(current_user: User = Depends(get_current_user)):
    return user_to_info(current_user)

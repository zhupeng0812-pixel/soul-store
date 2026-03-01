"""Chat REST API — 前端聊天界面专用。

POST /chat/send     发送消息（通过 bridge 连接池转发到 OpenClaw）
GET  /chat/messages  获取消息历史
GET  /chat/sessions  获取会话列表
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatMessageResponse,
    ChatSendRequest,
    ChatSendResponse,
    ChatSessionResponse,
)
from app.services import chat_service
from app.services import openclaw_service as oc_svc
from app.services.bridge_connection_pool import bridge_pool

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/send", response_model=ChatSendResponse)
async def send_message(
    body: ChatSendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """发送用户消息到 OpenClaw 实例。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, body.instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance_id_str = str(instance.id)
    if not bridge_pool.is_connected(instance_id_str):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )

    session_key = body.session_key or f"session-{uuid.uuid4().hex[:12]}"

    # Persist user message
    user_msg = await chat_service.create_message(
        db,
        instance_id=instance.id,
        session_key=session_key,
        role="user",
        content=body.message,
    )

    # Build OpenClaw req frame and send via bridge
    request_id = f"chat-{uuid.uuid4().hex[:8]}"
    req_frame = {
        "type": "req",
        "id": request_id,
        "method": "chat.send",
        "params": {
            "message": body.message,
            "sessionKey": session_key,
            "idempotencyKey": request_id,
        },
    }

    sent = await bridge_pool.send_to_instance(instance_id_str, req_frame)
    if not sent:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to send message to instance",
        )

    return ChatSendResponse(message_id=user_msg.id, session_key=session_key)


@router.get("/messages", response_model=list[ChatMessageResponse])
async def list_messages(
    instance_id: uuid.UUID = Query(...),
    session_key: str = Query(...),
    limit: int = Query(50, le=200),
    after_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取聊天消息历史。"""
    messages = await chat_service.list_messages(
        db,
        instance_id=instance_id,
        session_key=session_key,
        limit=limit,
        after_id=after_id,
    )
    return messages


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    instance_id: uuid.UUID = Query(...),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取会话列表。"""
    sessions = await chat_service.list_sessions(
        db,
        instance_id=instance_id,
        limit=limit,
        offset=offset,
    )
    return sessions

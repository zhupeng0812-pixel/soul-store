"""聊天消息持久化服务。"""
import uuid

from sqlalchemy import desc, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import AgentRun, ChatMessage


async def create_message(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    role: str,
    content: str | None,
    run_id: str | None = None,
    metadata_json: dict | None = None,
    parent_message_id: uuid.UUID | None = None,
) -> ChatMessage:
    msg = ChatMessage(
        instance_id=instance_id,
        session_key=session_key,
        role=role,
        content=content,
        run_id=run_id,
        metadata_json=metadata_json,
        parent_message_id=parent_message_id,
    )
    db.add(msg)
    await db.flush()
    return msg


async def list_messages(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    limit: int = 50,
    after_id: uuid.UUID | None = None,
) -> list[ChatMessage]:
    q = (
        select(ChatMessage)
        .where(
            ChatMessage.instance_id == instance_id,
            ChatMessage.session_key == session_key,
        )
        .order_by(ChatMessage.created_at.asc())
    )
    if after_id:
        sub = select(ChatMessage.created_at).where(ChatMessage.id == after_id).scalar_subquery()
        q = q.where(ChatMessage.created_at > sub)
    q = q.limit(limit)
    result = await db.execute(q)
    return list(result.scalars().all())


async def list_sessions(
    db: AsyncSession,
    instance_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    q = (
        select(
            ChatMessage.session_key,
            ChatMessage.instance_id,
            func.count(ChatMessage.id).label("message_count"),
            func.max(ChatMessage.created_at).label("last_message_at"),
        )
        .where(ChatMessage.instance_id == instance_id)
        .group_by(ChatMessage.session_key, ChatMessage.instance_id)
        .order_by(desc("last_message_at"))
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(q)
    rows = result.all()
    return [
        {
            "session_key": r.session_key,
            "instance_id": r.instance_id,
            "message_count": r.message_count,
            "last_message_at": r.last_message_at,
        }
        for r in rows
    ]


async def save_agent_run(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    run_id: str | None = None,
    model: str | None = None,
    provider: str | None = None,
    assistant_text: str | None = None,
    success: bool | None = None,
    stop_reason: str | None = None,
    duration_ms: int | None = None,
    usage_json: dict | None = None,
) -> AgentRun:
    run = AgentRun(
        instance_id=instance_id,
        session_key=session_key,
        run_id=run_id,
        model=model,
        provider=provider,
        assistant_text=assistant_text,
        success=success,
        stop_reason=stop_reason,
        duration_ms=duration_ms,
        usage_json=usage_json,
    )
    db.add(run)
    await db.flush()
    return run

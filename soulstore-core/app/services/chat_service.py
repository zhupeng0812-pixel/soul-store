"""聊天消息持久化服务。"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import AgentRun, ChatMessage, ChatSession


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


async def get_session(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    owner_id: uuid.UUID | None = None,
    include_deleted: bool = False,
) -> ChatSession | None:
    q = select(ChatSession).where(
        ChatSession.instance_id == instance_id,
        ChatSession.session_key == session_key,
    )
    if not include_deleted:
        q = q.where(ChatSession.deleted_at.is_(None))
    if owner_id is not None:
        q = q.where(ChatSession.owner_id == owner_id)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def ensure_session(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    owner_id: uuid.UUID | None,
    title: str | None = None,
) -> ChatSession | None:
    existing = await db.execute(
        select(ChatSession).where(
            ChatSession.instance_id == instance_id,
            ChatSession.session_key == session_key,
        )
    )
    session = existing.scalar_one_or_none()
    if session:
        if owner_id is not None and session.owner_id not in (None, owner_id):
            return None
        if owner_id is not None and session.owner_id is None:
            session.owner_id = owner_id
        if title is not None:
            session.title = title
        if session.deleted_at is not None:
            session.deleted_at = None
        session.updated_at = datetime.now(timezone.utc)
        await db.flush()
        return session

    session = ChatSession(
        instance_id=instance_id,
        owner_id=owner_id,
        session_key=session_key,
        title=title,
    )
    db.add(session)
    await db.flush()
    return session


async def list_messages(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    limit: int = 50,
    after_id: uuid.UUID | None = None,
    before_id: uuid.UUID | None = None,
) -> list[ChatMessage]:
    base_query = select(ChatMessage).where(
        ChatMessage.instance_id == instance_id,
        ChatMessage.session_key == session_key,
    )

    if after_id and before_id:
        raise ValueError("after_id and before_id cannot be used together")

    if after_id:
        anchor_created_at = (
            select(ChatMessage.created_at)
            .where(ChatMessage.id == after_id)
            .scalar_subquery()
        )
        query = (
            base_query
            .where(ChatMessage.created_at > anchor_created_at)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    if before_id:
        anchor_created_at = (
            select(ChatMessage.created_at)
            .where(ChatMessage.id == before_id)
            .scalar_subquery()
        )
        query = (
            base_query
            .where(ChatMessage.created_at < anchor_created_at)
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
        result = await db.execute(query)
        return list(reversed(result.scalars().all()))

    query = base_query.order_by(ChatMessage.created_at.desc()).limit(limit)
    result = await db.execute(query)
    return list(reversed(result.scalars().all()))


async def list_sessions(
    db: AsyncSession,
    instance_id: uuid.UUID,
    owner_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    q = select(ChatSession).where(
        ChatSession.instance_id == instance_id,
        ChatSession.deleted_at.is_(None),
    )
    if owner_id is not None:
        q = q.where(ChatSession.owner_id == owner_id)
    q = q.order_by(ChatSession.updated_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    sessions = list(result.scalars().all())

    rows: list[dict] = []
    for session in sessions:
        summary_result = await db.execute(
            select(
                func.count(ChatMessage.id).label("message_count"),
                func.max(ChatMessage.created_at).label("last_message_at"),
                func.sum(func.coalesce(func.char_length(ChatMessage.content), 0)).label("total_chars"),
            ).where(
                ChatMessage.instance_id == instance_id,
                ChatMessage.session_key == session.session_key,
            )
        )
        summary = summary_result.one()
        first_result = await db.execute(
            select(ChatMessage.content)
            .where(
                ChatMessage.instance_id == instance_id,
                ChatMessage.session_key == session.session_key,
                ChatMessage.role == "user",
            )
            .order_by(ChatMessage.created_at.asc())
            .limit(1)
        )
        first_message = first_result.scalar_one_or_none()
        rows.append(
            {
                "session_key": session.session_key,
                "instance_id": session.instance_id,
                "owner_id": session.owner_id,
                "message_count": summary.message_count or 0,
                "last_message_at": summary.last_message_at,
                "first_message": (first_message or "")[:60] or None,
                "title": session.title,
                "total_tokens": int((summary.total_chars or 0) // 4),
            }
        )
    rows.sort(key=lambda item: item["last_message_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return rows


async def delete_session(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    owner_id: uuid.UUID | None = None,
) -> bool:
    """软删除会话（在 chat_sessions 表标记 deleted_at）。"""
    session = await get_session(
        db,
        instance_id=instance_id,
        session_key=session_key,
        owner_id=owner_id,
    )
    if not session:
        return False
    session.deleted_at = datetime.now(timezone.utc)
    await db.flush()
    return True


async def update_session_title(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    title: str,
    owner_id: uuid.UUID | None = None,
) -> dict:
    """更新会话标题（upsert chat_sessions 记录）。"""
    session = await ensure_session(
        db,
        instance_id=instance_id,
        session_key=session_key,
        owner_id=owner_id,
        title=title,
    )
    if not session:
        return {}
    await db.flush()
    return {"session_key": session_key, "title": title}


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

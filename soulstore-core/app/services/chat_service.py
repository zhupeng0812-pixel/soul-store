"""聊天消息持久化服务。"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, delete, desc, distinct, func, select, update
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
    # 获取已软删除的 session_keys
    deleted_q = (
        select(ChatSession.session_key)
        .where(
            ChatSession.instance_id == instance_id,
            ChatSession.deleted_at.is_not(None),
        )
    )
    deleted_result = await db.execute(deleted_q)
    deleted_keys = {r[0] for r in deleted_result.all()}

    q = (
        select(
            ChatMessage.session_key,
            ChatMessage.instance_id,
            func.count(ChatMessage.id).label("message_count"),
            func.max(ChatMessage.created_at).label("last_message_at"),
        )
        .where(ChatMessage.instance_id == instance_id)
    )
    if deleted_keys:
        q = q.where(ChatMessage.session_key.not_in(deleted_keys))
    q = (
        q.group_by(ChatMessage.session_key, ChatMessage.instance_id)
        .order_by(desc("last_message_at"))
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(q)
    rows = result.all()

    session_keys = [r.session_key for r in rows]
    first_messages: dict[str, str | None] = {}
    titles: dict[str, str | None] = {}

    if session_keys:
        # 批量获取首条 user 消息（按 created_at 最早，UUID 不支持 min()）
        first_ts_sub = (
            select(
                ChatMessage.session_key,
                func.min(ChatMessage.created_at).label("first_ts"),
            )
            .where(
                and_(
                    ChatMessage.instance_id == instance_id,
                    ChatMessage.session_key.in_(session_keys),
                    ChatMessage.role == "user",
                )
            )
            .group_by(ChatMessage.session_key)
            .subquery()
        )
        first_q = (
            select(ChatMessage.session_key, ChatMessage.content)
            .join(
                first_ts_sub,
                and_(
                    ChatMessage.session_key == first_ts_sub.c.session_key,
                    ChatMessage.created_at == first_ts_sub.c.first_ts,
                ),
            )
            .where(ChatMessage.role == "user")
        )
        first_result = await db.execute(first_q)
        for fr in first_result.all():
            if fr.session_key not in first_messages:
                content = fr.content or ""
                first_messages[fr.session_key] = content[:60] if content else None

        # 批量获取自定义标题
        title_q = (
            select(ChatSession.session_key, ChatSession.title)
            .where(
                ChatSession.instance_id == instance_id,
                ChatSession.session_key.in_(session_keys),
                ChatSession.deleted_at.is_(None),
            )
        )
        title_result = await db.execute(title_q)
        for tr in title_result.all():
            if tr.title:
                titles[tr.session_key] = tr.title

    # 基于消息内容字符数估算 context token 用量（chars / 4 ≈ tokens）
    # OpenClaw 不在 bridge 事件中上报 token 用量，故只能从消息文本估算
    est_tokens: dict[str, int] = {}
    if session_keys:
        chars_q = (
            select(
                ChatMessage.session_key,
                func.sum(func.coalesce(func.char_length(ChatMessage.content), 0)).label("total_chars"),
            )
            .where(
                ChatMessage.instance_id == instance_id,
                ChatMessage.session_key.in_(session_keys),
            )
            .group_by(ChatMessage.session_key)
        )
        chars_result = await db.execute(chars_q)
        for cr in chars_result.all():
            est_tokens[cr.session_key] = int((cr.total_chars or 0) // 4)

    return [
        {
            "session_key": r.session_key,
            "instance_id": r.instance_id,
            "message_count": r.message_count,
            "last_message_at": r.last_message_at,
            "first_message": first_messages.get(r.session_key),
            "title": titles.get(r.session_key),
            "total_tokens": est_tokens.get(r.session_key, 0),
        }
        for r in rows
    ]


async def delete_session(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
) -> bool:
    """软删除会话（在 chat_sessions 表标记 deleted_at）。"""
    # upsert session record
    existing = await db.execute(
        select(ChatSession).where(
            ChatSession.instance_id == instance_id,
            ChatSession.session_key == session_key,
        )
    )
    session = existing.scalar_one_or_none()
    if session:
        session.deleted_at = datetime.now(timezone.utc)
    else:
        session = ChatSession(
            instance_id=instance_id,
            session_key=session_key,
            deleted_at=datetime.now(timezone.utc),
        )
        db.add(session)
    await db.flush()
    return True


async def update_session_title(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    title: str,
) -> dict:
    """更新会话标题（upsert chat_sessions 记录）。"""
    existing = await db.execute(
        select(ChatSession).where(
            ChatSession.instance_id == instance_id,
            ChatSession.session_key == session_key,
        )
    )
    session = existing.scalar_one_or_none()
    if session:
        session.title = title
    else:
        session = ChatSession(
            instance_id=instance_id,
            session_key=session_key,
            title=title,
        )
        db.add(session)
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

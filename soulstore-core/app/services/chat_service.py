"""聊天消息持久化服务。"""
import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import AgentRun, ChatMessage, ChatSession

_WHITESPACE_RE = re.compile(r"\s+")
_INTERNAL_HEARTBEAT_PROCESS_MARKERS = (
    "我需要先处理heartbeat检查",
    "根据之前的记录",
    "根据指令",
    "read工具被全局断路器阻止了",
    "全局断路器",
    "i need to handle heartbeat",
    "i'll read the heartbeat.md file",
    "i will read the heartbeat.md file",
    "see if there are any tasks that need attention",
    "based on the previous record",
    "according to the instruction",
    "global circuit breaker",
    "read tool",
)
_INTERNAL_HEARTBEAT_CONTEXT_MARKERS = (
    "heartbeat.md",
    "heartbeat检查",
    "心跳检查",
    "heartbeat poll",
    "心跳轮询",
    "heartbeat check",
)
_INTERNAL_HEARTBEAT_RESPONSE_MARKERS = (
    "heartbeat_ok",
    "回复heartbeat_ok",
    "reply heartbeat_ok",
    "只包含注释",
    "only contains comments",
    "essentially empty",
    "template with instructions to keep it empty",
    "skip heartbeat api calls",
    "没有需要处理的任务",
    "nothing needs attention",
    "no actual tasks listed that need attention",
)


def _normalize_internal_message_text(content: str | None) -> str:
    return _WHITESPACE_RE.sub(" ", str(content or "")).strip().lower().replace("`", "")


def is_internal_heartbeat_chatter(content: str | None) -> bool:
    normalized = _normalize_internal_message_text(content)
    if not normalized:
        return False
    if normalized == "heartbeat_ok":
        return True

    has_context = any(marker in normalized for marker in _INTERNAL_HEARTBEAT_CONTEXT_MARKERS)
    has_response = any(marker in normalized for marker in _INTERNAL_HEARTBEAT_RESPONSE_MARKERS)
    if not (has_context and has_response):
        return False
    return any(marker in normalized for marker in _INTERNAL_HEARTBEAT_PROCESS_MARKERS)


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
    timestamp = datetime.now(timezone.utc)
    msg = ChatMessage(
        instance_id=instance_id,
        session_key=session_key,
        role=role,
        content=content,
        run_id=run_id,
        metadata_json=metadata_json,
        parent_message_id=parent_message_id,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(msg)
    await db.flush()
    return msg


async def get_message_by_run(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    role: str,
    run_id: str,
) -> ChatMessage | None:
    result = await db.execute(
        select(ChatMessage)
        .where(
            ChatMessage.instance_id == instance_id,
            ChatMessage.session_key == session_key,
            ChatMessage.role == role,
            ChatMessage.run_id == run_id,
        )
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def create_or_update_message(
    db: AsyncSession,
    instance_id: uuid.UUID,
    session_key: str,
    role: str,
    content: str | None,
    run_id: str | None = None,
    metadata_json: dict | None = None,
    parent_message_id: uuid.UUID | None = None,
) -> ChatMessage:
    if run_id:
        existing = await get_message_by_run(
            db,
            instance_id=instance_id,
            session_key=session_key,
            role=role,
            run_id=run_id,
        )
        if existing:
            existing.content = content
            if metadata_json is not None:
                existing.metadata_json = metadata_json
            if parent_message_id is not None:
                existing.parent_message_id = parent_message_id
            await db.flush()
            return existing

    return await create_message(
        db,
        instance_id=instance_id,
        session_key=session_key,
        role=role,
        content=content,
        run_id=run_id,
        metadata_json=metadata_json,
        parent_message_id=parent_message_id,
    )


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
    model: str | None = None,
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
        if model is not None:
            session.model = model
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
        model=model,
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
    messages = list(reversed(result.scalars().all()))
    return [
        message
        for message in messages
        if not (
            message.role == "assistant"
            and is_internal_heartbeat_chatter(message.content)
        )
    ]


async def list_sessions(
    db: AsyncSession,
    instance_id: uuid.UUID,
    owner_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    summary_subquery = (
        select(
            ChatMessage.session_key.label("session_key"),
            func.count(ChatMessage.id).label("message_count"),
            func.max(ChatMessage.created_at).label("last_message_at"),
            func.sum(func.coalesce(func.char_length(ChatMessage.content), 0)).label("total_chars"),
        )
        .where(ChatMessage.instance_id == instance_id)
        .group_by(ChatMessage.session_key)
        .subquery()
    )

    first_user_message_subquery = (
        select(
            ChatMessage.session_key.label("session_key"),
            ChatMessage.content.label("first_message"),
            func.row_number()
            .over(
                partition_by=ChatMessage.session_key,
                order_by=(ChatMessage.created_at.asc(), ChatMessage.id.asc()),
            )
            .label("row_num"),
        )
        .where(
            ChatMessage.instance_id == instance_id,
            ChatMessage.role == "user",
        )
        .subquery()
    )

    q = (
        select(
            ChatSession.session_key,
            ChatSession.instance_id,
            ChatSession.owner_id,
            ChatSession.title,
            ChatSession.model,
            summary_subquery.c.message_count,
            summary_subquery.c.last_message_at,
            summary_subquery.c.total_chars,
            first_user_message_subquery.c.first_message,
        )
        .outerjoin(
            summary_subquery,
            summary_subquery.c.session_key == ChatSession.session_key,
        )
        .outerjoin(
            first_user_message_subquery,
            and_(
                first_user_message_subquery.c.session_key == ChatSession.session_key,
                first_user_message_subquery.c.row_num == 1,
            ),
        )
        .where(
            ChatSession.instance_id == instance_id,
            ChatSession.deleted_at.is_(None),
        )
        .order_by(
            func.coalesce(
                summary_subquery.c.last_message_at,
                ChatSession.updated_at,
                ChatSession.created_at,
            ).desc(),
            ChatSession.updated_at.desc(),
            ChatSession.created_at.desc(),
            ChatSession.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )
    if owner_id is not None:
        q = q.where(ChatSession.owner_id == owner_id)

    result = await db.execute(q)
    rows: list[dict] = []
    for record in result.all():
        rows.append(
            {
                "session_key": record.session_key,
                "instance_id": record.instance_id,
                "owner_id": record.owner_id,
                "message_count": int(record.message_count or 0),
                "last_message_at": record.last_message_at,
                "first_message": (record.first_message or "")[:60] or None,
                "title": record.title,
                "model": record.model,
                "total_tokens": int((record.total_chars or 0) // 4),
            }
        )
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
    title: str | None = None,
    model: str | None = None,
    owner_id: uuid.UUID | None = None,
) -> dict:
    """更新会话标题或模型（upsert chat_sessions 记录）。"""
    session = await ensure_session(
        db,
        instance_id=instance_id,
        session_key=session_key,
        owner_id=owner_id,
        title=title,
        model=model,
    )
    if not session:
        return {}
    await db.flush()
    return {"session_key": session_key, "title": session.title, "model": session.model}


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

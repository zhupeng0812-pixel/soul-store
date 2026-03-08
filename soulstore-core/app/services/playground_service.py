"""Playground (ModelTest) 会话管理服务。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.model_provider import Model
from app.models.model_test import ModelTestMessage, ModelTestSession
from app.schemas.model import PlaygroundSessionCreate


async def create_session(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: PlaygroundSessionCreate,
) -> ModelTestSession:
    session = ModelTestSession(
        user_id=user_id,
        model_record_id=data.model_id,
        title=data.title or "New Session",
        params=data.params or {},
        message_count=0,
    )
    db.add(session)
    await db.flush()
    return session


async def list_sessions(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[ModelTestSession]:
    result = await db.execute(
        select(ModelTestSession)
        .where(
            ModelTestSession.user_id == user_id,
            ModelTestSession.deleted_at.is_(None),
        )
        .options(
            selectinload(ModelTestSession.model_record).selectinload(Model.provider)
        )
        .order_by(ModelTestSession.updated_at.desc())
    )
    return list(result.scalars().all())


async def get_session(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> ModelTestSession | None:
    result = await db.execute(
        select(ModelTestSession)
        .where(ModelTestSession.id == session_id)
        .options(
            selectinload(ModelTestSession.model_record).selectinload(Model.provider)
        )
    )
    return result.scalar_one_or_none()


async def delete_session(
    db: AsyncSession,
    session: ModelTestSession,
) -> None:
    """Soft delete — set deleted_at timestamp."""
    session.deleted_at = datetime.now(timezone.utc)
    await db.flush()


async def get_messages(
    db: AsyncSession,
    session_id: uuid.UUID,
    limit: int = 100,
    offset: int = 0,
) -> list[ModelTestMessage]:
    result = await db.execute(
        select(ModelTestMessage)
        .where(ModelTestMessage.session_id == session_id)
        .order_by(ModelTestMessage.created_at.asc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def create_message(
    db: AsyncSession,
    session_id: uuid.UUID,
    role: str,
    content: str | None = None,
    token_input: int | None = None,
    token_output: int | None = None,
    latency_ms: int | None = None,
    first_token_ms: int | None = None,
    error: str | None = None,
    cost_usd: float | None = None,
) -> ModelTestMessage:
    msg = ModelTestMessage(
        session_id=session_id,
        role=role,
        content=content,
        token_input=token_input,
        token_output=token_output,
        latency_ms=latency_ms,
        first_token_ms=first_token_ms,
        error=error,
        cost_usd=cost_usd,
    )
    db.add(msg)

    # Increment message_count on the session
    await db.execute(
        update(ModelTestSession)
        .where(ModelTestSession.id == session_id)
        .values(
            message_count=ModelTestSession.message_count + 1,
            updated_at=func.now(),
        )
    )

    await db.flush()
    return msg


async def build_messages_for_llm(
    db: AsyncSession,
    session_id: uuid.UUID,
    system_prompt: str | None = None,
) -> list[dict]:
    """Load all messages for a session and build a list suitable for LLM API calls."""
    msgs = await get_messages(db, session_id, limit=500)
    result: list[dict] = []
    if system_prompt:
        result.append({"role": "system", "content": system_prompt})
    for m in msgs:
        if m.content:  # skip None and empty string — both rejected by LLM APIs
            result.append({"role": m.role, "content": m.content})
    return result

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.db.database import async_session
from app.models.chat import ChatMessage, ChatSession
from app.models.shell import Shell
from app.models.user import User
from app.services import chat_service


@pytest.mark.anyio
async def test_list_sessions_paginates_by_last_message_at():
    base_time = datetime(2026, 3, 15, 10, 0, tzinfo=timezone.utc)
    first_page: list[dict]
    second_page: list[dict]

    async with async_session() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one()
        shell = Shell(
            name=f"chat-session-pagination-{uuid.uuid4().hex[:8]}",
            owner_id=admin.id,
            org_id=admin.org_id,
        )
        db.add(shell)
        await db.flush()

        sessions = [
            ChatSession(
                instance_id=shell.id,
                owner_id=admin.id,
                session_key="session-hot-assistant",
                model="openai/gpt-4.1",
            ),
            ChatSession(
                instance_id=shell.id,
                owner_id=admin.id,
                session_key="session-mid-user",
                model="anthropic/claude-sonnet-4",
            ),
            ChatSession(
                instance_id=shell.id,
                owner_id=admin.id,
                session_key="session-old-user",
            ),
        ]
        for session in sessions:
            db.add(session)
        await db.flush()

        sessions[0].created_at = base_time
        sessions[0].updated_at = base_time
        sessions[1].created_at = base_time + timedelta(hours=1)
        sessions[1].updated_at = base_time + timedelta(hours=1)
        sessions[2].created_at = base_time - timedelta(hours=1)
        sessions[2].updated_at = base_time - timedelta(hours=1)

        messages = [
            ChatMessage(
                instance_id=shell.id,
                session_key="session-hot-assistant",
                role="user",
                content="session-a user",
            ),
            ChatMessage(
                instance_id=shell.id,
                session_key="session-hot-assistant",
                role="assistant",
                content="session-a assistant",
            ),
            ChatMessage(
                instance_id=shell.id,
                session_key="session-mid-user",
                role="user",
                content="session-b user",
            ),
            ChatMessage(
                instance_id=shell.id,
                session_key="session-old-user",
                role="user",
                content="session-c user",
            ),
        ]
        for message in messages:
            db.add(message)
        await db.flush()

        messages[0].created_at = base_time
        messages[1].created_at = base_time + timedelta(hours=2)
        messages[2].created_at = base_time + timedelta(hours=1)
        messages[3].created_at = base_time - timedelta(hours=1)
        await db.flush()

        first_page = await chat_service.list_sessions(
            db,
            instance_id=shell.id,
            owner_id=admin.id,
            limit=1,
            offset=0,
        )
        second_page = await chat_service.list_sessions(
            db,
            instance_id=shell.id,
            owner_id=admin.id,
            limit=1,
            offset=1,
        )

        await db.delete(shell)
        await db.commit()

    assert [session["session_key"] for session in first_page] == ["session-hot-assistant"]
    assert [session["session_key"] for session in second_page] == ["session-mid-user"]
    assert first_page[0]["model"] == "openai/gpt-4.1"
    assert second_page[0]["model"] == "anthropic/claude-sonnet-4"

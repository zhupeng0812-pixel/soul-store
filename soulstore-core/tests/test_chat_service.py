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


@pytest.mark.anyio
async def test_create_or_update_message_updates_existing_run_message():
    async with async_session() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one()
        shell = Shell(
            name=f"chat-message-upsert-{uuid.uuid4().hex[:8]}",
            owner_id=admin.id,
            org_id=admin.org_id,
        )
        db.add(shell)
        await db.flush()

        await chat_service.ensure_session(
            db,
            instance_id=shell.id,
            session_key="session-upsert-run",
            owner_id=admin.id,
        )

        first = await chat_service.create_or_update_message(
            db,
            instance_id=shell.id,
            session_key="session-upsert-run",
            role="assistant",
            content="buffered fallback",
            run_id="run-upsert-1",
        )
        second = await chat_service.create_or_update_message(
            db,
            instance_id=shell.id,
            session_key="session-upsert-run",
            role="assistant",
            content="final complete answer",
            run_id="run-upsert-1",
        )
        await db.flush()

        rows = list((
            await db.execute(
                select(ChatMessage).where(
                    ChatMessage.instance_id == shell.id,
                    ChatMessage.session_key == "session-upsert-run",
                    ChatMessage.role == "assistant",
                    ChatMessage.run_id == "run-upsert-1",
                )
            )
        ).scalars().all())

        await db.delete(shell)
        await db.commit()

    assert len(rows) == 1
    assert first.id == second.id == rows[0].id
    assert rows[0].content == "final complete answer"


@pytest.mark.anyio
async def test_list_messages_filters_internal_heartbeat_chatter():
    heartbeat_content = (
        '我需要先处理heartbeat检查。read工具被全局断路器阻止了，因为之前有30次相同的无进展结果。'
        '根据之前的记录，我知道HEARTBEAT.md文件只包含注释，没有需要处理的任务。'
        '根据指令，当文件只包含注释时，我应该回复HEARTBEAT_OK。'
    )

    async with async_session() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one()
        shell = Shell(
            name=f"chat-heartbeat-filter-{uuid.uuid4().hex[:8]}",
            owner_id=admin.id,
            org_id=admin.org_id,
        )
        db.add(shell)
        await db.flush()

        await chat_service.ensure_session(
            db,
            instance_id=shell.id,
            session_key="session-heartbeat-filter",
            owner_id=admin.id,
        )

        await chat_service.create_message(
            db,
            instance_id=shell.id,
            session_key="session-heartbeat-filter",
            role="user",
            content="请检查一下远程状态",
        )
        await chat_service.create_message(
            db,
            instance_id=shell.id,
            session_key="session-heartbeat-filter",
            role="assistant",
            content=heartbeat_content,
            run_id="run-heartbeat-filter",
        )
        await chat_service.create_message(
            db,
            instance_id=shell.id,
            session_key="session-heartbeat-filter",
            role="assistant",
            content="远程状态正常",
            run_id="run-heartbeat-visible",
        )
        await db.commit()

        rows = await chat_service.list_messages(
            db,
            instance_id=shell.id,
            session_key="session-heartbeat-filter",
            limit=10,
        )

        await db.delete(shell)
        await db.commit()

    assert [row.role for row in rows] == ["user", "assistant"]
    assert [row.content for row in rows] == ["请检查一下远程状态", "远程状态正常"]


def test_is_internal_heartbeat_chatter_matches_english_heartbeat_template():
    heartbeat_content = (
        "I'll read the HEARTBEAT.md file to see if there are any tasks that need attention. "
        "The HEARTBEAT.md file is essentially empty - it only contains the template with instructions "
        "to keep it empty to skip heartbeat API calls. There are no actual tasks listed that need attention. "
        "HEARTBEAT_OK"
    )

    assert chat_service.is_internal_heartbeat_chatter(heartbeat_content) is True

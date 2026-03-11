import uuid

import pytest

from app.services import bridge_event_handler as beh


class _FakeDB:
    def __init__(self) -> None:
        self.committed = False

    async def commit(self) -> None:
        self.committed = True


class _FakeSessionFactory:
    def __init__(self, db: _FakeDB) -> None:
        self._db = db

    async def __aenter__(self) -> _FakeDB:
        return self._db

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None


@pytest.mark.asyncio
async def test_handle_bridge_frame_publishes_chat_error(monkeypatch: pytest.MonkeyPatch):
    calls: list[tuple[str, str, str, dict]] = []

    async def fake_publish(instance_id: str, session_key: str, event: str, data: dict) -> None:
        calls.append((instance_id, session_key, event, data))

    monkeypatch.setattr(beh.sse_manager, "publish", fake_publish)

    await beh.handle_bridge_frame(
        "instance-1",
        {
            "type": "event",
            "event": "chat",
            "payload": {
                "state": "error",
                "sessionKey": "agent:main:session-123",
                "runId": "run-123",
                "errorMessage": "Message ordering conflict",
            },
        },
    )

    assert calls == [
        (
            "instance-1",
            "session-123",
            "chat.error",
            {
                "message": "Message ordering conflict",
                "sessionKey": "session-123",
                "runId": "run-123",
            },
        )
    ]


@pytest.mark.asyncio
async def test_handle_bridge_frame_releases_reservation_on_agent_error(monkeypatch: pytest.MonkeyPatch):
    instance_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    fake_db = _FakeDB()
    save_calls: list[dict] = []
    release_calls: list[dict] = []

    async def fake_save_agent_run(db, **kwargs):
        save_calls.append(kwargs)

    async def fake_resolve_chat_owner(db, **kwargs):
        return owner_id, None

    async def fake_release_oldest_matching_reservation(db, **kwargs):
        release_calls.append(kwargs)

    monkeypatch.setattr(beh, "async_session", lambda: _FakeSessionFactory(fake_db))
    monkeypatch.setattr(beh.chat_service, "save_agent_run", fake_save_agent_run)
    monkeypatch.setattr(beh.quota_svc, "resolve_chat_owner", fake_resolve_chat_owner)
    monkeypatch.setattr(
        beh.quota_svc,
        "release_oldest_matching_reservation",
        fake_release_oldest_matching_reservation,
    )

    await beh.handle_bridge_frame(
        str(instance_id),
        {
            "type": "event",
            "event": "agent",
            "payload": {
                "runId": "run-err",
                "stream": "lifecycle",
                "sessionKey": "agent:main:session-456",
                "data": {
                    "phase": "error",
                    "error": "400 invalid msg role: developer",
                },
            },
        },
    )

    assert save_calls == [
        {
            "instance_id": instance_id,
            "session_key": "session-456",
            "run_id": "run-err",
            "model": None,
            "provider": None,
            "assistant_text": None,
            "success": False,
            "stop_reason": "error",
            "duration_ms": None,
            "usage_json": None,
        }
    ]
    assert release_calls == [
        {
            "user_id": owner_id,
            "source_type": "legacy_bridge",
            "instance_id": instance_id,
            "session_key": "session-456",
            "run_id": "run-err",
            "reason": "bridge_error_without_usage",
        }
    ]
    assert fake_db.committed is True

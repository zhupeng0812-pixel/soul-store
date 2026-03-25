import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.schemas.chat import ChatSendRequest


def _make_user():
    return SimpleNamespace(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        type="normal",
    )


@pytest.mark.asyncio
async def test_chat_send_request_accepts_runtime_observability_fields():
    body = ChatSendRequest(
        instance_id=uuid.uuid4(),
        message="hello",
        thinking="high",
        reasoning_level="stream",
        verbose_level="full",
    )

    assert body.thinking == "high"
    assert body.reasoning_level == "stream"
    assert body.verbose_level == "full"


@pytest.mark.asyncio
async def test_chat_send_request_accepts_client_capabilities():
    body = ChatSendRequest(
        instance_id=uuid.uuid4(),
        message="打开官网",
        client_capabilities={
            "client": "soul-desktop",
            "virtual_skills": ["desktop_browser_open"],
            "browser": {
                "open": {
                    "enabled": True,
                    "mode": "confirm",
                }
            },
        },
    )

    assert body.client_capabilities is not None
    assert body.client_capabilities.client == "soul-desktop"
    assert body.client_capabilities.virtual_skills == ["desktop_browser_open"]
    assert body.client_capabilities.browser is not None
    assert body.client_capabilities.browser.open is not None
    assert body.client_capabilities.browser.open.enabled is True
    assert body.client_capabilities.browser.open.mode == "confirm"


@pytest.mark.asyncio
async def test_send_message_passes_runtime_observability_controls(monkeypatch):
    from app.api import chat as chat_api

    instance_id = uuid.uuid4()
    message_id = uuid.uuid4()
    fake_instance = SimpleNamespace(id=instance_id)
    fake_user = _make_user()
    captured: dict[str, object] = {"calls": []}

    monkeypatch.setattr(chat_api, "org_scope", lambda user: user.org_id)
    monkeypatch.setattr(chat_api, "owner_scope", lambda user: user.id)
    monkeypatch.setattr(
        chat_api.oc_svc,
        "get_openclaw_instance",
        AsyncMock(return_value=fake_instance),
    )
    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(
        chat_api.chat_service,
        "ensure_session",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        chat_api.chat_service,
        "get_session",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        chat_api.chat_service,
        "create_message",
        AsyncMock(return_value=SimpleNamespace(id=message_id)),
    )
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(None, None)),
    )

    async def fake_send_and_wait(instance_key, frame, timeout=8.0):
        captured["instance_key"] = instance_key
        captured["timeout"] = timeout
        captured["calls"].append(frame)
        return {"type": "res", "id": frame["id"], "ok": True}

    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)

    db = AsyncMock()
    result = await chat_api.send_message(
        ChatSendRequest(
            instance_id=instance_id,
            message="hello",
            session_key="session-runtime",
            thinking="high",
            reasoning_level="stream",
            verbose_level="full",
        ),
        db=db,
        current_user=fake_user,
    )

    assert result.message_id == message_id
    assert result.session_key == "session-runtime"
    assert captured["instance_key"] == str(instance_id)
    assert [frame["method"] for frame in captured["calls"]] == [
        "sessions.patch",
        "chat.send",
    ]
    assert captured["calls"][0]["params"] == {
        "key": "session-runtime",
        "reasoningLevel": "stream",
        "verboseLevel": "full",
    }
    assert captured["calls"][1]["params"]["thinking"] == "high"


@pytest.mark.asyncio
async def test_send_message_persists_and_injects_desktop_browser_capability(monkeypatch):
    from app.api import chat as chat_api

    instance_id = uuid.uuid4()
    message_id = uuid.uuid4()
    fake_instance = SimpleNamespace(id=instance_id)
    fake_user = _make_user()
    captured: dict[str, object] = {"calls": []}

    monkeypatch.setattr(chat_api, "org_scope", lambda user: user.org_id)
    monkeypatch.setattr(chat_api, "owner_scope", lambda user: user.id)
    monkeypatch.setattr(
        chat_api.oc_svc,
        "get_openclaw_instance",
        AsyncMock(return_value=fake_instance),
    )
    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(
        chat_api.chat_service,
        "ensure_session",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        chat_api.chat_service,
        "get_session",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)

    async def fake_create_message(*args, **kwargs):
        captured["metadata_json"] = kwargs.get("metadata_json")
        return SimpleNamespace(id=message_id)

    async def fake_send_and_wait(_instance_key, frame, timeout=8.0):
        captured["calls"].append(frame)
        return {"type": "res", "id": frame["id"], "ok": True}

    monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(None, None)),
    )

    db = AsyncMock()
    await chat_api.send_message(
        ChatSendRequest(
            instance_id=instance_id,
            message="请帮我打开 https://example.com",
            session_key="session-browser-open",
            client_capabilities={
                "client": "soul-desktop",
                "virtual_skills": ["desktop_browser_open"],
                "browser": {
                    "open": {
                        "enabled": True,
                        "mode": "confirm",
                    }
                },
            },
        ),
        db=db,
        current_user=fake_user,
    )

    metadata = captured["metadata_json"]
    assert metadata["client_capabilities"]["client"] == "soul-desktop"
    assert metadata["client_capabilities"]["virtual_skills"] == ["desktop_browser_open"]

    chat_send_frame = captured["calls"][0]
    assert chat_send_frame["method"] == "chat.send"
    ai_message = chat_send_frame["params"]["message"]
    assert "desktop_browser_open" in ai_message
    assert "browser.open" in ai_message
    assert "Soul Desktop" in ai_message
    assert "请帮我打开 https://example.com" in ai_message


@pytest.mark.asyncio
async def test_send_message_releases_reservation_when_runtime_patch_fails(monkeypatch):
    from app.api import chat as chat_api

    instance_id = uuid.uuid4()
    fake_instance = SimpleNamespace(id=instance_id)
    fake_user = _make_user()
    release_mock = AsyncMock(return_value=1)

    monkeypatch.setattr(chat_api, "org_scope", lambda user: user.org_id)
    monkeypatch.setattr(chat_api, "owner_scope", lambda user: user.id)
    monkeypatch.setattr(
        chat_api.oc_svc,
        "get_openclaw_instance",
        AsyncMock(return_value=fake_instance),
    )
    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(
        chat_api.chat_service,
        "ensure_session",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        chat_api.chat_service,
        "get_session",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        chat_api.chat_service,
        "create_message",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(MagicMock(), None)),
    )
    monkeypatch.setattr(chat_api.quota_svc, "release_reservation_by_request_id", release_mock)

    async def fake_send_and_wait(_instance_key, frame, timeout=8.0):
        if frame["method"] == "sessions.patch":
            return {
                "type": "res",
                "id": frame["id"],
                "ok": False,
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "invalid reasoningLevel",
                },
            }
        return {"type": "res", "id": frame["id"], "ok": True}

    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)

    db = AsyncMock()
    with pytest.raises(HTTPException) as exc_info:
        await chat_api.send_message(
            ChatSendRequest(
                instance_id=instance_id,
                message="hello",
                session_key="session-runtime",
                reasoning_level="stream",
            ),
            db=db,
            current_user=fake_user,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "invalid reasoningLevel"
    release_mock.assert_awaited_once()
    assert release_mock.await_args.kwargs["reason"] == "bridge_send_failed"
    assert db.commit.await_count == 2

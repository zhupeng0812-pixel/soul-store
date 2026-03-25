import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.chat import ChatSendRequest


def _make_user():
    return SimpleNamespace(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        type="normal",
    )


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

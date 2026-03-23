import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.chat import ChatSendRequest, ChatSessionUpdateRequest


def _make_user():
    return SimpleNamespace(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        type="normal",
    )


def _make_instance_model_binding(provider_name: str, model_id: str, **config):
    provider = SimpleNamespace(name=provider_name, display_name=provider_name.title())
    model = SimpleNamespace(
        id=uuid.uuid4(),
        provider=provider,
        model_id=model_id,
    )
    return SimpleNamespace(model=model, config=config or {})


@pytest.mark.asyncio
async def test_send_message_uses_persisted_session_model_when_request_has_no_model(monkeypatch):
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
        "get_session",
        AsyncMock(return_value=SimpleNamespace(model="anthropic/claude-sonnet-4-20250514")),
    )

    async def fake_ensure_session(*args, **kwargs):
        captured["ensure_session_kwargs"] = kwargs
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_create_message(*args, **kwargs):
        captured["metadata_json"] = kwargs.get("metadata_json")
        return SimpleNamespace(id=message_id)

    async def fake_send_and_wait(_instance_key, frame, timeout=8.0):
        captured["calls"].append(frame)
        captured["timeout"] = timeout
        return {"type": "res", "id": frame["id"], "ok": True}

    monkeypatch.setattr(
        chat_api.model_svc,
        "get_instance_models",
        AsyncMock(
            return_value=[
                _make_instance_model_binding("anthropic", "claude-sonnet-4-20250514"),
            ]
        ),
    )
    monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
    monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
    monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(None, None)),
    )

    db = AsyncMock()
    result = await chat_api.send_message(
        ChatSendRequest(
            instance_id=instance_id,
            message="hello",
            session_key="session-persisted-model",
        ),
        db=db,
        current_user=fake_user,
    )

    assert result.message_id == message_id
    assert captured["ensure_session_kwargs"]["model"] == "anthropic/claude-sonnet-4-20250514"
    assert captured["metadata_json"] is None
    assert [frame["method"] for frame in captured["calls"]] == [
        "sessions.patch",
        "chat.send",
    ]
    assert captured["calls"][0]["params"] == {
        "key": "session-persisted-model",
        "model": "anthropic/claude-sonnet-4-20250514",
    }


@pytest.mark.asyncio
async def test_send_message_model_slash_command_persists_session_model(monkeypatch):
    from app.api import chat as chat_api

    instance_id = uuid.uuid4()
    message_id = uuid.uuid4()
    fake_instance = SimpleNamespace(id=instance_id, llm_access_mode="gateway")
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
        "get_session",
        AsyncMock(return_value=SimpleNamespace(model="platform/openrouter/google/gemini-2.5-flash")),
    )

    async def fake_ensure_session(*args, **kwargs):
        captured["ensure_session_kwargs"] = kwargs
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_create_message(*args, **kwargs):
        captured["metadata_json"] = kwargs.get("metadata_json")
        return SimpleNamespace(id=message_id)

    async def fake_send_and_wait(_instance_key, frame, timeout=8.0):
        captured["calls"].append(frame)
        return {"type": "res", "id": frame["id"], "ok": True}

    monkeypatch.setattr(
        chat_api.model_svc,
        "get_instance_models",
        AsyncMock(
            return_value=[
                _make_instance_model_binding(
                    "zai",
                    "glm-5-turbo",
                    gateway_published_name="zai/glm-5-turbo",
                ),
            ]
        ),
    )
    monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
    monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
    monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(None, None)),
    )

    db = AsyncMock()
    result = await chat_api.send_message(
        ChatSendRequest(
            instance_id=instance_id,
            message="/model zai/glm-5-turbo",
            model="platform/openrouter/google/gemini-2.5-flash",
            session_key="session-slash-model",
        ),
        db=db,
        current_user=fake_user,
    )

    assert result.message_id == message_id
    assert captured["ensure_session_kwargs"]["model"] == "platform/zai/glm-5-turbo"
    assert captured["metadata_json"]["requested_model"] == "platform/zai/glm-5-turbo"
    assert captured["calls"][0]["params"] == {
        "key": "session-slash-model",
        "model": "platform/zai/glm-5-turbo",
    }


@pytest.mark.asyncio
async def test_update_session_title_patches_runtime_model_when_connected(monkeypatch):
    from app.api import chat as chat_api

    instance_id = uuid.uuid4()
    fake_instance = SimpleNamespace(id=instance_id, llm_access_mode="gateway")
    fake_user = _make_user()
    captured: dict[str, object] = {}

    monkeypatch.setattr(chat_api, "org_scope", lambda user: user.org_id)
    monkeypatch.setattr(chat_api, "owner_scope", lambda user: user.id)
    monkeypatch.setattr(
        chat_api.oc_svc,
        "get_openclaw_instance",
        AsyncMock(return_value=fake_instance),
    )
    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(
        chat_api.model_svc,
        "get_instance_models",
        AsyncMock(
            return_value=[
                _make_instance_model_binding(
                    "zai",
                    "glm-5-turbo",
                    gateway_published_name="zai/glm-5-turbo",
                ),
            ]
        ),
    )

    async def fake_send_and_wait(_instance_key, frame, timeout=8.0):
        captured["frame"] = frame
        return {"type": "res", "id": frame["id"], "ok": True}

    async def fake_update_session_title(*args, **kwargs):
        captured["update_kwargs"] = kwargs
        return {
            "session_key": kwargs["session_key"],
            "title": kwargs.get("title"),
            "model": kwargs.get("model"),
        }

    monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
    monkeypatch.setattr(chat_api.chat_service, "update_session_title", fake_update_session_title)

    db = AsyncMock()
    result = await chat_api.update_session_title(
        "session-model-patch",
        ChatSessionUpdateRequest(model="zai/glm-5-turbo"),
        instance_id=instance_id,
        db=db,
        current_user=fake_user,
    )

    assert captured["frame"]["method"] == "sessions.patch"
    assert captured["frame"]["params"] == {
        "key": "session-model-patch",
        "model": "platform/zai/glm-5-turbo",
    }
    assert captured["update_kwargs"]["model"] == "platform/zai/glm-5-turbo"
    assert result["model"] == "platform/zai/glm-5-turbo"

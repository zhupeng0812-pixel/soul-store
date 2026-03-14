"""Tests for SEC-008 followup: idempotency, dead code cleanup, quota pre-check."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import bridge_event_handler as handler


# ---------------------------------------------------------------------------
# Modification 1: source_event_id includes seq for idempotency
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_token_usage_event_id_includes_seq(monkeypatch):
    """Different seq values must produce different source_event_id."""
    recorded_calls: list[dict] = []

    fake_db = AsyncMock()
    fake_session_ctx = AsyncMock()
    fake_session_ctx.__aenter__ = AsyncMock(return_value=fake_db)
    fake_session_ctx.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(handler, "async_session", lambda: fake_session_ctx)

    fake_user_id = uuid.uuid4()
    fake_org_id = uuid.uuid4()

    async def fake_resolve(*a, **kw):
        return fake_user_id, fake_org_id

    monkeypatch.setattr(handler.quota_svc, "resolve_chat_owner", fake_resolve)

    async def fake_record(db, **kwargs):
        recorded_calls.append(kwargs)

    monkeypatch.setattr(handler, "record_token_usage", fake_record)

    instance_id = str(uuid.uuid4())
    run_id = "run-abc"

    # Simulate two LLM calls in the same run with different seq
    for seq in (1, 2):
        await handler._handle_token_usage(instance_id, {
            "runId": run_id,
            "seq": seq,
            "sessionKey": "test-session",
            "provider": "step",
            "model": "step-3.5-flash",
            "usage": {"inputTokens": 100, "outputTokens": 50},
        })

    assert len(recorded_calls) == 2
    event_ids = [c["source_event_id"] for c in recorded_calls]
    assert event_ids[0] != event_ids[1], "same run_id with different seq must produce different event_id"
    assert ":1" in event_ids[0]
    assert ":2" in event_ids[1]


@pytest.mark.asyncio
async def test_token_usage_zero_tokens_skipped():
    """Events with zero input and output tokens should be silently skipped."""
    # Should not raise or call any DB functions
    await handler._handle_token_usage("fake-id", {
        "usage": {"inputTokens": 0, "outputTokens": 0},
    })
    # If it tried to call async_session() with a bad instance_id, it would raise


@pytest.mark.asyncio
async def test_token_usage_parses_prompt_completion_aliases(monkeypatch):
    """promptTokens/completionTokens aliases should also be accepted."""
    recorded_calls: list[dict] = []

    fake_db = AsyncMock()
    fake_session_ctx = AsyncMock()
    fake_session_ctx.__aenter__ = AsyncMock(return_value=fake_db)
    fake_session_ctx.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(handler, "async_session", lambda: fake_session_ctx)

    async def fake_resolve(*a, **kw):
        return uuid.uuid4(), uuid.uuid4()

    monkeypatch.setattr(handler.quota_svc, "resolve_chat_owner", fake_resolve)

    async def fake_record(db, **kwargs):
        recorded_calls.append(kwargs)

    monkeypatch.setattr(handler, "record_token_usage", fake_record)

    await handler._handle_token_usage(str(uuid.uuid4()), {
        "runId": "run-alias",
        "sessionKey": "test-session",
        "provider": "dashscope",
        "model": "glm-5",
        "usage": {"promptTokens": 321, "completionTokens": 123},
    })

    assert len(recorded_calls) == 1
    assert recorded_calls[0]["prompt_tokens"] == 321
    assert recorded_calls[0]["completion_tokens"] == 123


# ---------------------------------------------------------------------------
# Modification 2: _finalize_agent_run uses bridge_llm_hook source_type
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_finalize_agent_run_releases_with_bridge_llm_hook_source(monkeypatch):
    """_finalize_agent_run must release reservation with source_type='bridge_llm_hook'."""
    released: dict = {}

    fake_db = AsyncMock()
    fake_session_ctx = AsyncMock()
    fake_session_ctx.__aenter__ = AsyncMock(return_value=fake_db)
    fake_session_ctx.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(handler, "async_session", lambda: fake_session_ctx)

    fake_user_id = uuid.uuid4()

    async def fake_resolve(*a, **kw):
        return fake_user_id, None

    monkeypatch.setattr(handler.quota_svc, "resolve_chat_owner", fake_resolve)
    monkeypatch.setattr(handler.chat_service, "save_agent_run", AsyncMock())

    async def fake_release(db, **kwargs):
        released.update(kwargs)

    monkeypatch.setattr(handler.quota_svc, "release_oldest_matching_reservation", fake_release)

    instance_id = str(uuid.uuid4())
    await handler._finalize_agent_run(
        instance_id,
        {
            "sessionKey": "test-session",
            "runId": "run-xyz",
            "data": {"phase": "end"},
        },
        success=True,
        reason="bridge_end",
    )

    assert released["source_type"] == "bridge_llm_hook"
    assert released["user_id"] == fake_user_id
    assert released["reason"] == "bridge_end"


@pytest.mark.asyncio
async def test_finalize_agent_run_no_record_token_usage_call(monkeypatch):
    """_finalize_agent_run must NOT call record_token_usage (dead code removed)."""
    fake_db = AsyncMock()
    fake_session_ctx = AsyncMock()
    fake_session_ctx.__aenter__ = AsyncMock(return_value=fake_db)
    fake_session_ctx.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(handler, "async_session", lambda: fake_session_ctx)
    monkeypatch.setattr(handler.quota_svc, "resolve_chat_owner", AsyncMock(return_value=(uuid.uuid4(), None)))
    monkeypatch.setattr(handler.chat_service, "save_agent_run", AsyncMock())
    monkeypatch.setattr(handler.quota_svc, "release_oldest_matching_reservation", AsyncMock())

    record_mock = AsyncMock()
    monkeypatch.setattr(handler, "record_token_usage", record_mock)

    instance_id = str(uuid.uuid4())
    # Even with usage data in payload, record_token_usage should NOT be called
    await handler._finalize_agent_run(
        instance_id,
        {
            "sessionKey": "s",
            "runId": "r",
            "data": {
                "phase": "end",
                "usage": {"inputTokens": 999, "outputTokens": 111},
            },
        },
        success=True,
        reason="test",
    )

    record_mock.assert_not_called()


# ---------------------------------------------------------------------------
# Modification 3: chat.send quota pre-check
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_send_message_calls_reserve_user_quota(monkeypatch):
    """send_message must call reserve_user_quota before sending to bridge."""
    from app.api import chat as chat_module

    fake_instance = MagicMock()
    fake_instance.id = uuid.uuid4()
    fake_user = MagicMock()
    fake_user.id = uuid.uuid4()
    fake_user.org_id = uuid.uuid4()
    fake_user.type = "user"

    monkeypatch.setattr(chat_module, "org_scope", lambda u: u.org_id)
    monkeypatch.setattr(chat_module, "owner_scope", lambda u: u.id)
    monkeypatch.setattr(chat_module.oc_svc, "get_openclaw_instance", AsyncMock(return_value=fake_instance))
    monkeypatch.setattr(chat_module.bridge_pool, "is_connected", lambda _: True)

    session_mock = MagicMock()
    monkeypatch.setattr(chat_module.chat_service, "ensure_session", AsyncMock(return_value=session_mock))
    monkeypatch.setattr(chat_module.session_registry, "register", MagicMock())

    msg_mock = MagicMock()
    msg_mock.id = uuid.uuid4()
    monkeypatch.setattr(chat_module.chat_service, "create_message", AsyncMock(return_value=msg_mock))

    reserve_mock = AsyncMock(return_value=(None, MagicMock()))
    monkeypatch.setattr(chat_module.quota_svc, "reserve_user_quota", reserve_mock)

    bridge_response = {"ok": True}
    monkeypatch.setattr(chat_module.bridge_pool, "send_and_wait", AsyncMock(return_value=bridge_response))

    body = MagicMock()
    body.instance_id = fake_instance.id
    body.message = "hi"
    body.session_key = "test"
    body.model = None
    body.attachments = []

    db = AsyncMock()
    result = await chat_module.send_message(body, db=db, current_user=fake_user)

    reserve_mock.assert_called_once()
    call_kwargs = reserve_mock.call_args.kwargs
    assert call_kwargs["user_id"] == fake_user.id
    assert call_kwargs["source_type"] == "bridge_llm_hook"
    assert result.session_key == "test"


@pytest.mark.asyncio
async def test_send_message_returns_429_on_quota_exceeded(monkeypatch):
    """send_message must return 429 when quota is exceeded."""
    from fastapi import HTTPException

    from app.api import chat as chat_module

    fake_instance = MagicMock()
    fake_instance.id = uuid.uuid4()
    fake_user = MagicMock()
    fake_user.id = uuid.uuid4()
    fake_user.org_id = uuid.uuid4()
    fake_user.type = "user"

    monkeypatch.setattr(chat_module, "org_scope", lambda u: u.org_id)
    monkeypatch.setattr(chat_module, "owner_scope", lambda u: u.id)
    monkeypatch.setattr(chat_module.oc_svc, "get_openclaw_instance", AsyncMock(return_value=fake_instance))
    monkeypatch.setattr(chat_module.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(chat_module.chat_service, "ensure_session", AsyncMock(return_value=MagicMock()))
    monkeypatch.setattr(chat_module.session_registry, "register", MagicMock())

    summary = MagicMock()
    summary.used_tokens = 100000
    summary.monthly_budget_tokens = 50000
    summary.period_end.isoformat.return_value = "2026-04-01T00:00:00+00:00"

    async def raise_quota_exceeded(db, **kwargs):
        raise chat_module.quota_svc.QuotaLimitExceededError(summary, 10000)

    monkeypatch.setattr(chat_module.quota_svc, "reserve_user_quota", raise_quota_exceeded)

    body = MagicMock()
    body.instance_id = fake_instance.id
    body.message = "hi"
    body.session_key = "test"
    body.model = None
    body.attachments = []

    db = AsyncMock()
    with pytest.raises(HTTPException) as exc_info:
        await chat_module.send_message(body, db=db, current_user=fake_user)

    assert exc_info.value.status_code == 429
    assert "Token quota exceeded" in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_send_message_releases_reservation_on_bridge_failure(monkeypatch):
    """When bridge send fails, reservation must be released."""
    from fastapi import HTTPException

    from app.api import chat as chat_module

    fake_instance = MagicMock()
    fake_instance.id = uuid.uuid4()
    fake_user = MagicMock()
    fake_user.id = uuid.uuid4()
    fake_user.org_id = uuid.uuid4()
    fake_user.type = "user"

    monkeypatch.setattr(chat_module, "org_scope", lambda u: u.org_id)
    monkeypatch.setattr(chat_module, "owner_scope", lambda u: u.id)
    monkeypatch.setattr(chat_module.oc_svc, "get_openclaw_instance", AsyncMock(return_value=fake_instance))
    monkeypatch.setattr(chat_module.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(chat_module.chat_service, "ensure_session", AsyncMock(return_value=MagicMock()))
    monkeypatch.setattr(chat_module.session_registry, "register", MagicMock())

    msg_mock = MagicMock()
    msg_mock.id = uuid.uuid4()
    monkeypatch.setattr(chat_module.chat_service, "create_message", AsyncMock(return_value=msg_mock))

    reservation_mock = MagicMock()
    monkeypatch.setattr(
        chat_module.quota_svc, "reserve_user_quota",
        AsyncMock(return_value=(reservation_mock, MagicMock())),
    )

    release_mock = AsyncMock(return_value=0)
    monkeypatch.setattr(chat_module.quota_svc, "release_reservation_by_request_id", release_mock)

    # Bridge returns error
    monkeypatch.setattr(
        chat_module.bridge_pool, "send_and_wait",
        AsyncMock(return_value={"ok": False, "error": {"message": "gateway down"}}),
    )

    body = MagicMock()
    body.instance_id = fake_instance.id
    body.message = "hi"
    body.session_key = "test"
    body.model = None
    body.attachments = []

    db = AsyncMock()
    with pytest.raises(HTTPException) as exc_info:
        await chat_module.send_message(body, db=db, current_user=fake_user)

    assert exc_info.value.status_code == 502
    release_mock.assert_called_once()
    assert release_mock.call_args.kwargs["reason"] == "bridge_send_failed"

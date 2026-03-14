import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select

from app.api.playground import _run_llm_stream
from app.api.token_usage import record_token_usage
from app.config import settings
from app.db.database import async_session
from app.models.chat import ChatSession
from app.models.openclaw_instance import OpenClawInstance
from app.models.token_usage import TokenUsage, UserTokenQuota, UserTokenReservation
from app.models.user import User
from app.services import playground_sse
from app.services.bridge_connection_pool import bridge_pool
from app.services.deploy_service import generate_openclaw_config
from app.services.llm_adapter import llm_adapter
from app.utils.crypto import encrypt_credential


def test_generate_openclaw_config_includes_diagnostics(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "openclaw_diagnostics_enabled", True)
    monkeypatch.setattr(settings, "openclaw_diagnostics_otlp_endpoint", "http://otel-collector:4318")
    monkeypatch.setattr(settings, "openclaw_diagnostics_otlp_protocol", "http/protobuf")
    monkeypatch.setattr(settings, "openclaw_diagnostics_service_name_prefix", "openclaw-gateway")
    monkeypatch.setattr(settings, "openclaw_diagnostics_export_traces", True)
    monkeypatch.setattr(settings, "openclaw_diagnostics_export_metrics", True)
    monkeypatch.setattr(settings, "openclaw_diagnostics_export_logs", True)
    monkeypatch.setattr(settings, "openclaw_diagnostics_sample_rate", 1.0)

    instance = OpenClawInstance(
        id=uuid.uuid4(),
        name="token-governance-test",
        shell_type="openclaw",
        gateway_token=encrypt_credential("gateway-token"),
        bridge_token="bridge-token",
        model_provider="openai",
        model_name="openai/gpt-4o-mini",
    )

    config = generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
    )

    assert config["diagnostics"]["enabled"] is True
    assert config["diagnostics"]["otel"]["endpoint"] == "http://otel-collector:4318"
    assert config["diagnostics"]["otel"]["serviceName"] == f"openclaw-gateway:{instance.id}"
    assert "diagnostics-otel" in config["plugins"]["allow"]
    assert config["plugins"]["entries"]["diagnostics-otel"]["enabled"] is True


@pytest.mark.asyncio
async def test_record_token_usage_persists_governance_fields():
    async with async_session() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one()
        run_id = f"run-{uuid.uuid4().hex[:8]}"
        record = await record_token_usage(
            db,
            user_id=admin.id,
            provider="openai",
            model="gpt-4o-mini",
            run_id=run_id,
            source_type="playground",
            record_status="recorded",
            prompt_tokens=11,
            completion_tokens=22,
        )
        await db.commit()

    assert record.org_id == admin.org_id
    assert record.provider == "openai"
    assert record.run_id == run_id
    assert record.source_type == "playground"
    assert record.record_status == "recorded"
    assert record.total_tokens == 33


@pytest.mark.asyncio
async def test_summary_and_by_provider_include_provider_breakdown(client_with_auth: AsyncClient):
    async with async_session() as db:
        admin = (
            await db.execute(select(User).where(User.username == "admin"))
        ).scalar_one()
        await record_token_usage(
            db,
            user_id=admin.id,
            provider="anthropic",
            model="claude-sonnet",
            run_id=f"run-{uuid.uuid4().hex[:8]}",
            source_type="playground",
            record_status="recorded",
            prompt_tokens=7,
            completion_tokens=9,
        )
        await db.commit()

    summary_resp = await client_with_auth.get("/api/v1/token-usage/summary", params={"days": 30})
    assert summary_resp.status_code == 200, summary_resp.text
    summary = summary_resp.json()
    assert "provider_breakdown" in summary
    assert summary["provider_breakdown"].get("anthropic", 0) >= 16

    provider_resp = await client_with_auth.get("/api/v1/token-usage/by-provider", params={"days": 30})
    assert provider_resp.status_code == 200, provider_resp.text
    providers = provider_resp.json()
    assert any(item["provider"] == "anthropic" for item in providers)


@pytest.mark.asyncio
async def test_playground_run_writes_unified_token_usage(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("SOULSTORE_TEST", raising=False)

    models_resp = await client_with_auth.get("/api/v1/models")
    assert models_resp.status_code == 200, models_resp.text
    models = models_resp.json()
    if not models:
        pytest.skip("no models available")
    model = models[0]

    session_resp = await client_with_auth.post(
        "/api/v1/playground/sessions",
        json={"model_id": model["id"], "params": {"system_prompt": "reply briefly"}},
    )
    assert session_resp.status_code == 201, session_resp.text
    session_id = session_resp.json()["id"]

    send_resp = await client_with_auth.post(
        f"/api/v1/playground/sessions/{session_id}/send",
        json={"message": "hello"},
    )
    assert send_resp.status_code == 200, send_resp.text

    async def fake_stream(**kwargs):
        yield "hi", None
        yield "", {"input_tokens": 12, "output_tokens": 34}

    async def noop_publish(*args, **kwargs):
        return None

    async def noop_close(*args, **kwargs):
        return None

    monkeypatch.setattr(llm_adapter, "chat_completion_stream", fake_stream)
    monkeypatch.setattr(playground_sse, "publish", noop_publish)
    monkeypatch.setattr(playground_sse, "close", noop_close)

    await _run_llm_stream(
        session_id=uuid.UUID(session_id),
        api_type="openai-completions",
        base_url="https://api.openai.com/v1",
        api_key="test-key",
        provider_name=model["provider"]["name"],
        model_id=model["model_id"],
        source_request_id="playground-test-run",
        system_prompt="reply briefly",
        temperature=0.1,
        max_tokens=128,
        top_p=1.0,
        cost_input_per_m=None,
        cost_output_per_m=None,
    )

    async with async_session() as db:
        result = await db.execute(
            select(TokenUsage)
            .where(TokenUsage.session_key == session_id, TokenUsage.source_type == "playground")
            .order_by(TokenUsage.created_at.desc())
        )
        record = result.scalars().first()

    assert record is not None
    assert record.provider == model["provider"]["name"]
    assert record.model == model["model_id"]
    assert record.prompt_tokens == 12
    assert record.completion_tokens == 34
    assert record.total_tokens == 46


async def _clear_quota_state(user_id: uuid.UUID) -> None:
    async with async_session() as db:
        await db.execute(delete(UserTokenReservation).where(UserTokenReservation.user_id == user_id))
        await db.execute(delete(UserTokenQuota).where(UserTokenQuota.user_id == user_id))
        await db.commit()


@pytest.mark.asyncio
async def test_quota_crud_and_my_summary(client_with_auth: AsyncClient):
    async with async_session() as db:
        admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()

    try:
        resp = await client_with_auth.put(
            f"/api/v1/token-usage/quotas/{admin.id}",
            json={
                "monthly_budget_tokens": 88888,
                "warning_threshold_ratio": 0.75,
                "hard_limit_enabled": True,
                "default_chat_reservation_tokens": 2048,
                "default_playground_reservation_tokens": 1024,
                "active": True,
                "notes": "test quota",
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["monthly_budget_tokens"] == 88888
        assert data["warning_threshold_ratio"] == 0.75

        me_resp = await client_with_auth.get("/api/v1/token-usage/me/quota-summary")
        assert me_resp.status_code == 200, me_resp.text
        me_data = me_resp.json()
        assert me_data["monthly_budget_tokens"] == 88888
        assert me_data["hard_limit_enabled"] is True
        assert me_data["is_unlimited"] is False
    finally:
        await _clear_quota_state(admin.id)


@pytest.mark.asyncio
async def test_playground_send_blocked_when_quota_exceeded(client_with_auth: AsyncClient):
    async with async_session() as db:
        admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()

    try:
        quota_resp = await client_with_auth.put(
            f"/api/v1/token-usage/quotas/{admin.id}",
            json={
                "monthly_budget_tokens": 100,
                "warning_threshold_ratio": 0.8,
                "hard_limit_enabled": True,
                "default_chat_reservation_tokens": 4096,
                "default_playground_reservation_tokens": 4096,
                "active": True,
            },
        )
        assert quota_resp.status_code == 200, quota_resp.text

        models_resp = await client_with_auth.get("/api/v1/models")
        assert models_resp.status_code == 200, models_resp.text
        model = models_resp.json()[0]

        session_resp = await client_with_auth.post(
            "/api/v1/playground/sessions",
            json={"model_id": model["id"], "params": {"max_tokens": 4096}},
        )
        assert session_resp.status_code == 201, session_resp.text
        session_id = session_resp.json()["id"]

        send_resp = await client_with_auth.post(
            f"/api/v1/playground/sessions/{session_id}/send",
            json={"message": "hello"},
        )
        assert send_resp.status_code == 429, send_resp.text
    finally:
        await _clear_quota_state(admin.id)


@pytest.mark.asyncio
async def test_chat_send_blocked_when_quota_exceeded(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    async with async_session() as db:
        admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()

    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    ecs_resp = await client_with_auth.post(
        "/api/v1/ecs",
        json={
            "name": f"quota-ecs-{uuid.uuid4().hex[:6]}",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.3",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    assert ecs_resp.status_code == 200, ecs_resp.text
    ecs_id = ecs_resp.json()["id"]

    inst_resp = await client_with_auth.post(
        "/api/v1/shells/openclaw",
        json={"name": f"quota-openclaw-{uuid.uuid4().hex[:6]}", "ecs_id": ecs_id},
    )
    assert inst_resp.status_code == 201, inst_resp.text
    instance_id = inst_resp.json()["id"]

    try:
        quota_resp = await client_with_auth.put(
            f"/api/v1/token-usage/quotas/{admin.id}",
            json={
                "monthly_budget_tokens": 100,
                "warning_threshold_ratio": 0.8,
                "hard_limit_enabled": True,
                "default_chat_reservation_tokens": 4096,
                "default_playground_reservation_tokens": 4096,
                "active": True,
            },
        )
        assert quota_resp.status_code == 200, quota_resp.text

        send_resp = await client_with_auth.post(
            "/api/v1/chat/send",
            json={"instance_id": instance_id, "message": "hello"},
        )
        assert send_resp.status_code == 429, send_resp.text
    finally:
        await _clear_quota_state(admin.id)
        await client_with_auth.delete(f"/api/v1/shells/{instance_id}")
        await client_with_auth.delete(f"/api/v1/ecs/{ecs_id}")


@pytest.mark.asyncio
async def test_diagnostics_ingest_replaces_legacy_bridge_and_reconciles(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "token_governance_ingest_token", "ingest-secret")

    async with async_session() as db:
        admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
        instance = OpenClawInstance(
            id=uuid.uuid4(),
            name=f"diag-{uuid.uuid4().hex[:6]}",
            shell_type="openclaw",
            model_provider="openai",
            model_name="gpt-4o-mini",
        )
        db.add(instance)
        await db.flush()

        session_key = f"session-{uuid.uuid4().hex[:8]}"
        run_id = f"run-{uuid.uuid4().hex[:8]}"
        db.add(ChatSession(instance_id=instance.id, owner_id=admin.id, session_key=session_key))
        await db.flush()

        await record_token_usage(
            db,
            org_id=admin.org_id,
            instance_id=instance.id,
            user_id=admin.id,
            session_key=session_key,
            run_id=run_id,
            provider="openai",
            model="gpt-4o-mini",
            source_type="legacy_bridge",
            record_status="recorded",
            prompt_tokens=10,
            completion_tokens=20,
        )
        await db.commit()

    ingest_resp = await client_with_auth.post(
        "/api/v1/token-usage/ingest/openclaw/usage",
        headers={"X-Ingest-Token": "ingest-secret"},
        json={
            "events": [
                {
                    "event_id": f"evt-{uuid.uuid4().hex[:8]}",
                    "instance_id": str(instance.id),
                    "session_key": session_key,
                    "run_id": run_id,
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "prompt_tokens": 10,
                    "completion_tokens": 20,
                    "total_tokens": 30,
                }
            ]
        },
    )
    assert ingest_resp.status_code == 200, ingest_resp.text
    assert ingest_resp.json()["ingested"] == 1

    snapshot_resp = await client_with_auth.post(
        "/api/v1/token-usage/ingest/openclaw/session-snapshots",
        headers={"X-Ingest-Token": "ingest-secret"},
        json={
            "snapshots": [
                {
                    "snapshot_id": f"snap-{uuid.uuid4().hex[:8]}",
                    "instance_id": str(instance.id),
                    "session_key": session_key,
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "input_tokens": 10,
                    "output_tokens": 30,
                    "total_tokens": 40,
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                }
            ]
        },
    )
    assert snapshot_resp.status_code == 200, snapshot_resp.text

    reconcile_resp = await client_with_auth.post(
        "/api/v1/token-usage/reconcile",
        params={"only_mismatched": True},
    )
    assert reconcile_resp.status_code == 200, reconcile_resp.text
    mismatches = reconcile_resp.json()
    assert any(item["instance_id"] == str(instance.id) and item["diff_tokens"] == 10 for item in mismatches)

    async with async_session() as db:
        rows = (
            await db.execute(
                select(TokenUsage)
                .where(TokenUsage.instance_id == instance.id, TokenUsage.session_key == session_key)
                .order_by(TokenUsage.created_at.asc())
            )
        ).scalars().all()
        assert len(rows) == 2
        assert rows[0].source_type == "legacy_bridge"
        assert rows[0].record_status == "replaced"
        assert rows[1].source_type == "openclaw_diagnostics"
        assert rows[1].record_status == "recorded"

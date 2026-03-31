import uuid

import pytest
from httpx import AsyncClient


BASE = "/api/v1"


async def _create_soul(client_with_auth: AsyncClient, suffix: str) -> dict:
    response = await client_with_auth.post(
        f"{BASE}/souls",
        json={
            "name": f"Local Manual Soul {suffix}",
            "soul": "# Soul\n\nLocal manual test soul.",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.asyncio
async def test_create_local_manual_openclaw_instance_without_ecs(
    client_with_auth: AsyncClient,
):
    suffix = uuid.uuid4().hex[:8]
    soul = await _create_soul(client_with_auth, suffix)

    response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": f"local-manual-{suffix}",
            "source": "local_manual",
            "soul_id": soul["id"],
            "model_provider": "anthropic",
            "model_name": "anthropic/claude-sonnet-4-20250514",
        },
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["source"] == "local_manual"
    assert payload["ecs_id"] is None
    assert payload["soul_id"] == soul["id"]
    assert payload["chat_ready"] is False
    assert "bridge_offline" in payload["chat_ready_blockers"]


@pytest.mark.asyncio
async def test_create_local_manual_openclaw_instance_requires_bound_soul(
    client_with_auth: AsyncClient,
):
    response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": "missing-soul-local-manual",
            "source": "local_manual",
        },
    )

    assert response.status_code == 400, response.text
    assert "soul_id" in response.text


@pytest.mark.asyncio
async def test_delete_bound_soul_returns_409_with_instance_names(
    client_with_auth: AsyncClient,
):
    suffix = uuid.uuid4().hex[:8]
    soul = await _create_soul(client_with_auth, suffix)

    create_response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": f"bound-instance-{suffix}",
            "source": "local_manual",
            "soul_id": soul["id"],
        },
    )
    assert create_response.status_code == 201, create_response.text

    delete_response = await client_with_auth.delete(f"{BASE}/souls/{soul['id']}")

    assert delete_response.status_code == 409, delete_response.text
    detail = delete_response.json()["detail"]
    assert "bound-instance" in detail
    assert "解绑" in detail


@pytest.mark.asyncio
async def test_platform_openclaw_instance_still_requires_ecs(
    client_with_auth: AsyncClient,
):
    response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": "remote-platform-without-ecs",
            "model_provider": "anthropic",
            "model_name": "anthropic/claude-sonnet-4-20250514",
        },
    )

    assert response.status_code == 400, response.text
    assert "ecs_id" in response.text


@pytest.mark.asyncio
async def test_register_local_openclaw_instance_and_mark_ready_after_sync(
    client_with_auth: AsyncClient,
):
    from app.db.database import async_session
    from app.models.openclaw_instance import OpenClawInstance

    suffix = uuid.uuid4().hex[:8]
    soul = await _create_soul(client_with_auth, suffix)
    create_response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": f"local-manual-{suffix}",
            "source": "local_manual",
            "soul_id": soul["id"],
        },
    )
    assert create_response.status_code == 201, create_response.text
    instance = create_response.json()

    register_response = await client_with_auth.post(
        f"{BASE}/shells/openclaw/{instance['id']}/register-local",
        json={
            "name": f"registered-{suffix}",
            "platform_os": "darwin",
            "endpoints": {"gateway": "ws://127.0.0.1:18789"},
            "capabilities": {
                "chat": True,
                "file_service": {"enabled": False},
                "soul_sync": {"enabled": True, "mode": "sync-only"},
            },
            "hardware": {"arch": "arm64"},
            "health": {"status": "connecting"},
        },
    )

    assert register_response.status_code == 200, register_response.text
    registered = register_response.json()
    assert registered["name"] == f"registered-{suffix}"
    assert registered["platform_os"] == "darwin"
    assert registered["deploy_status"] == "connecting"
    assert registered["capabilities"]["file_service"]["enabled"] is False

    async with async_session() as db:
        loaded = await db.get(OpenClawInstance, uuid.UUID(instance["id"]))
        assert loaded is not None
        loaded.bridge_connected = True
        await db.commit()

    heartbeat_response = await client_with_auth.post(
        f"{BASE}/sync/heartbeat",
        json={
            "instance_id": instance["id"],
            "soul_id": soul["id"],
            "local_version": 1,
            "status": "online",
        },
    )
    assert heartbeat_response.status_code == 200, heartbeat_response.text

    detail_response = await client_with_auth.get(f"{BASE}/shells/openclaw/{instance['id']}")
    assert detail_response.status_code == 200, detail_response.text
    detail = detail_response.json()
    assert detail["chat_ready"] is True
    assert detail["chat_ready_blockers"] == []


@pytest.mark.asyncio
async def test_chat_send_rejects_local_manual_instance_before_first_sync(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.api import chat as chat_api

    suffix = uuid.uuid4().hex[:8]
    soul = await _create_soul(client_with_auth, suffix)
    create_response = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": f"local-manual-{suffix}",
            "source": "local_manual",
            "soul_id": soul["id"],
        },
    )
    assert create_response.status_code == 201, create_response.text
    instance = create_response.json()

    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)

    response = await client_with_auth.post(
        f"{BASE}/chat/send",
        json={"instance_id": instance["id"], "message": "hello"},
    )

    assert response.status_code == 409, response.text
    detail = response.json()["detail"]
    assert detail["message"] == "Instance is not ready for chat"
    assert "soul_not_synced" in detail["blockers"]

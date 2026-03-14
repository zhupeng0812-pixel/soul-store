import asyncio
import uuid

import pytest
from httpx import AsyncClient

from app.api import openclaw_instance_requests as request_api
from tests.utils import response_items

BASE = "/api/v1"


async def _login_headers(client: AsyncClient, username: str, password: str) -> dict[str, str]:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _create_org_and_user(client: AsyncClient, auth_headers: dict, suffix: str) -> tuple[dict, dict]:
    org_response = await client.post(
        f"{BASE}/orgs",
        headers=auth_headers,
        json={"name": f"Request Org {suffix}", "plan": "free"},
    )
    assert org_response.status_code == 200, org_response.text
    org = org_response.json()

    user_response = await client.post(
        f"{BASE}/users",
        headers=auth_headers,
        json={
            "username": f"request_user_{suffix}",
            "display_name": "Request User",
            "password": "request-pass-123",
            "type": "normal",
            "org_id": org["id"],
        },
    )
    assert user_response.status_code == 200, user_response.text
    return org, user_response.json()


async def _create_ecs(client: AsyncClient, auth_headers: dict, suffix: str) -> dict:
    response = await client.post(
        f"{BASE}/ecs",
        headers=auth_headers,
        json={
            "name": f"Request ECS {suffix}",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "127.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "dummy",
            },
            "tags": ["phase1-request"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _create_soul(client: AsyncClient, auth_headers: dict, suffix: str) -> dict:
    response = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={
            "name": f"Request Soul {suffix}",
            "soul": "# Soul\n\nRemote request test soul.",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _list_model_ids(client: AsyncClient, auth_headers: dict, limit: int = 2) -> list[str]:
    response = await client.get(f"{BASE}/models", headers=auth_headers)
    assert response.status_code == 200, response.text
    models = response.json()
    assert len(models) >= limit
    return [item["id"] for item in models[:limit]]


async def _poll_request(
    client: AsyncClient,
    headers: dict[str, str],
    request_id: str,
    timeout_s: float = 5.0,
) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout_s
    while True:
        response = await client.get(
            f"{BASE}/openclaw-instance-requests/{request_id}",
            headers=headers,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["status"] in {"fulfilled", "failed"}:
            return payload
        if asyncio.get_running_loop().time() >= deadline:
            return payload
        await asyncio.sleep(0.05)


@pytest.mark.asyncio
async def test_openclaw_instance_request_auto_provisions_instance(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    suffix = uuid.uuid4().hex[:8]
    _, user = await _create_org_and_user(client, auth_headers, suffix)
    user_headers = await _login_headers(client, user["username"], "request-pass-123")
    await _create_ecs(client, auth_headers, suffix)
    model_ids = await _list_model_ids(client, user_headers, limit=2)
    soul = await _create_soul(client, user_headers, suffix)

    async def fake_deploy_instance(db, instance, core_ws_url):
        instance.deploy_status = "deployed"
        instance.health = {"status": "starting"}
        await db.flush()
        return True

    monkeypatch.setattr(request_api.deploy_service, "deploy_instance", fake_deploy_instance)

    create_response = await client.post(
        f"{BASE}/openclaw-instance-requests",
        headers=user_headers,
        json={
            "name": f"Remote Claw {suffix}",
            "reason": "Need a remote coding workspace for Electron phase 1",
            "soul_id": soul["id"],
            "models": [
                {"model_id": model_ids[0]},
                {"model_id": model_ids[1]},
            ],
            "default_model_id": model_ids[1],
        },
    )
    assert create_response.status_code == 201, create_response.text
    created = create_response.json()
    assert created["status"] == "provisioning"
    assert created["approval_mode"] == "auto_default"
    assert created["instance_id"] is not None

    final_request = await _poll_request(client, user_headers, created["id"])
    assert final_request["status"] == "fulfilled"
    assert final_request["fulfilled_at"] is not None
    assert final_request["failure_reason"] is None

    list_response = await client.get(
        f"{BASE}/openclaw-instance-requests",
        headers=user_headers,
    )
    assert list_response.status_code == 200, list_response.text
    request_ids = {item["id"] for item in list_response.json()}
    assert created["id"] in request_ids

    workspaces_response = await client.get(
        f"{BASE}/shells/openclaw/list",
        headers=user_headers,
    )
    assert workspaces_response.status_code == 200, workspaces_response.text
    instance_ids = {item["id"] for item in response_items(workspaces_response.json())}
    assert created["instance_id"] in instance_ids

    instance_models_response = await client.get(
        f"{BASE}/models/instances/{created['instance_id']}/models",
        headers=user_headers,
    )
    assert instance_models_response.status_code == 200, instance_models_response.text
    instance_models = instance_models_response.json()
    assert len(instance_models) == 2
    assert {item["model"]["id"] for item in instance_models} == set(model_ids)
    default_models = [item for item in instance_models if item["is_default"]]
    assert len(default_models) == 1
    assert default_models[0]["model"]["id"] == model_ids[1]

    instance_detail_response = await client.get(
        f"{BASE}/shells/openclaw/{created['instance_id']}",
        headers=user_headers,
    )
    assert instance_detail_response.status_code == 200, instance_detail_response.text
    assert instance_detail_response.json()["soul_id"] == soul["id"]


@pytest.mark.asyncio
async def test_openclaw_instance_request_reports_missing_ecs(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_select_auto_target_ecs(db, current_user):
        return None

    monkeypatch.setattr(request_api.req_svc, "select_auto_target_ecs", fake_select_auto_target_ecs)

    response = await client.post(
        f"{BASE}/openclaw-instance-requests",
        headers=auth_headers,
        json={"name": "No ECS Request"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["status"] == "failed"
    assert payload["instance_id"] is None
    assert payload["failure_reason"] == "No ECS available for auto allocation"


@pytest.mark.asyncio
async def test_openclaw_instance_request_marks_failed_on_deploy_error(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    suffix = uuid.uuid4().hex[:8]
    _, user = await _create_org_and_user(client, auth_headers, suffix)
    user_headers = await _login_headers(client, user["username"], "request-pass-123")
    await _create_ecs(client, auth_headers, suffix)

    async def fake_deploy_instance(db, instance, core_ws_url):
        instance.health = {"error": "mock deploy failure"}
        await db.flush()
        return False

    monkeypatch.setattr(request_api.deploy_service, "deploy_instance", fake_deploy_instance)

    create_response = await client.post(
        f"{BASE}/openclaw-instance-requests",
        headers=user_headers,
        json={"name": f"Broken Request {suffix}"},
    )
    assert create_response.status_code == 201, create_response.text
    created = create_response.json()
    assert created["status"] == "provisioning"

    final_request = await _poll_request(client, user_headers, created["id"])
    assert final_request["status"] == "failed"
    assert "mock deploy failure" in (final_request["failure_reason"] or "")


@pytest.mark.asyncio
async def test_retry_failed_openclaw_instance_request_creates_new_attempt(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    suffix = uuid.uuid4().hex[:8]
    _, user = await _create_org_and_user(client, auth_headers, suffix)
    user_headers = await _login_headers(client, user["username"], "request-pass-123")
    await _create_ecs(client, auth_headers, suffix)
    model_ids = await _list_model_ids(client, user_headers, limit=2)

    attempts: list[str] = []

    async def fake_deploy_instance(db, instance, core_ws_url):
        attempts.append(str(instance.id))
        if len(attempts) == 1:
            instance.health = {"error": "mock first deploy failure"}
            await db.flush()
            return False
        instance.deploy_status = "deployed"
        instance.health = {"status": "starting"}
        await db.flush()
        return True

    async def fake_teardown_instance(db, instance):
        return None

    monkeypatch.setattr(request_api.deploy_service, "deploy_instance", fake_deploy_instance)
    monkeypatch.setattr(request_api.deploy_service, "teardown_instance", fake_teardown_instance)

    create_response = await client.post(
        f"{BASE}/openclaw-instance-requests",
        headers=user_headers,
        json={
            "name": f"Retry Request {suffix}",
            "reason": "first try",
            "models": [
                {"model_id": model_ids[0]},
                {"model_id": model_ids[1]},
            ],
            "default_model_id": model_ids[0],
        },
    )
    assert create_response.status_code == 201, create_response.text
    created = create_response.json()

    failed_request = await _poll_request(client, user_headers, created["id"])
    assert failed_request["status"] == "failed"
    assert failed_request["instance_id"] is not None

    retry_response = await client.post(
        f"{BASE}/openclaw-instance-requests/{created['id']}/retry",
        headers=user_headers,
    )
    assert retry_response.status_code == 201, retry_response.text
    retried = retry_response.json()
    assert retried["id"] != created["id"]
    assert retried["name"] == created["name"]
    assert retried["status"] == "provisioning"

    final_request = await _poll_request(client, user_headers, retried["id"])
    assert final_request["status"] == "fulfilled"
    assert final_request["instance_id"] is not None

    instance_models_response = await client.get(
        f"{BASE}/models/instances/{final_request['instance_id']}/models",
        headers=user_headers,
    )
    assert instance_models_response.status_code == 200, instance_models_response.text
    instance_models = instance_models_response.json()
    assert {item["model"]["id"] for item in instance_models} == set(model_ids)
    assert next(item for item in instance_models if item["is_default"])["model"]["id"] == model_ids[0]


@pytest.mark.asyncio
async def test_delete_failed_openclaw_instance_request_removes_request_and_instance(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    suffix = uuid.uuid4().hex[:8]
    _, user = await _create_org_and_user(client, auth_headers, suffix)
    user_headers = await _login_headers(client, user["username"], "request-pass-123")
    await _create_ecs(client, auth_headers, suffix)

    async def fake_deploy_instance(db, instance, core_ws_url):
        instance.health = {"error": "mock deploy failure"}
        await db.flush()
        return False

    async def fake_teardown_instance(db, instance):
        return None

    monkeypatch.setattr(request_api.deploy_service, "deploy_instance", fake_deploy_instance)
    monkeypatch.setattr(request_api.deploy_service, "teardown_instance", fake_teardown_instance)

    create_response = await client.post(
        f"{BASE}/openclaw-instance-requests",
        headers=user_headers,
        json={"name": f"Delete Request {suffix}"},
    )
    assert create_response.status_code == 201, create_response.text
    created = create_response.json()

    failed_request = await _poll_request(client, user_headers, created["id"])
    assert failed_request["status"] == "failed"
    failed_instance_id = failed_request["instance_id"]
    assert failed_instance_id is not None

    delete_response = await client.delete(
        f"{BASE}/openclaw-instance-requests/{created['id']}",
        headers=user_headers,
    )
    assert delete_response.status_code == 204, delete_response.text

    get_response = await client.get(
        f"{BASE}/openclaw-instance-requests/{created['id']}",
        headers=user_headers,
    )
    assert get_response.status_code == 404, get_response.text

    workspaces_response = await client.get(
        f"{BASE}/shells/openclaw/list",
        headers=user_headers,
    )
    assert workspaces_response.status_code == 200, workspaces_response.text
    instance_ids = {item["id"] for item in response_items(workspaces_response.json())}
    assert failed_instance_id not in instance_ids

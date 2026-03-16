import uuid
from typing import Any
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.db.database import async_session
from app.models.chat import ChatMessage, ChatSession
from tests.utils import response_items


BASE = "/api/v1"
TEST_PASSWORD = "Passw0rd!123"


async def _login_headers(client: AsyncClient, username: str, password: str) -> dict[str, str]:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _bootstrap_org_users(
    client: AsyncClient,
    superadmin_headers: dict[str, str],
) -> dict[str, Any]:
    suffix = uuid.uuid4().hex[:8]

    org_response = await client.post(
        f"{BASE}/orgs",
        headers=superadmin_headers,
        json={"name": f"Auth Org {suffix}", "plan": "pro"},
    )
    assert org_response.status_code == 200, org_response.text
    org = org_response.json()

    admin_username = f"org_admin_{suffix}"
    normal_username = f"org_user_{suffix}"

    admin_response = await client.post(
        f"{BASE}/users",
        headers=superadmin_headers,
        json={
            "username": admin_username,
            "display_name": "Org Admin",
            "password": TEST_PASSWORD,
            "type": "admin",
            "org_id": org["id"],
        },
    )
    assert admin_response.status_code == 200, admin_response.text
    admin_user = admin_response.json()

    normal_response = await client.post(
        f"{BASE}/users",
        headers=superadmin_headers,
        json={
            "username": normal_username,
            "display_name": "Normal User",
            "password": TEST_PASSWORD,
            "type": "normal",
            "org_id": org["id"],
        },
    )
    assert normal_response.status_code == 200, normal_response.text
    normal_user = normal_response.json()

    admin_headers = await _login_headers(client, admin_username, TEST_PASSWORD)
    normal_headers = await _login_headers(client, normal_username, TEST_PASSWORD)

    return {
        "org": org,
        "admin_user": admin_user,
        "normal_user": normal_user,
        "admin_headers": admin_headers,
        "normal_headers": normal_headers,
    }


@pytest.mark.asyncio
async def test_normal_user_cannot_access_admin_management_endpoints(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    normal_headers = context["normal_headers"]

    users_response = await client.get(f"{BASE}/users", headers=normal_headers)
    assert users_response.status_code == 403

    roles_response = await client.get(f"{BASE}/roles", headers=normal_headers)
    assert roles_response.status_code == 403

    create_org_response = await client.post(
        f"{BASE}/orgs",
        headers=normal_headers,
        json={"name": f"Blocked Org {uuid.uuid4().hex[:6]}", "plan": "free"},
    )
    assert create_org_response.status_code == 403


@pytest.mark.asyncio
async def test_default_roles_and_user_type_validation_are_enforced(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    admin_user = context["admin_user"]
    normal_user = context["normal_user"]

    roles_response = await client.get(f"{BASE}/roles", headers=auth_headers)
    assert roles_response.status_code == 200, roles_response.text
    role_name_by_id = {item["id"]: item["name"] for item in roles_response.json()}

    assert any(role_name_by_id.get(role_id) == "org_admin" for role_id in admin_user["role_ids"])
    assert any(role_name_by_id.get(role_id) == "member" for role_id in normal_user["role_ids"])

    invalid_type_response = await client.post(
        f"{BASE}/users",
        headers=auth_headers,
        json={
            "username": f"invalid_type_{uuid.uuid4().hex[:6]}",
            "display_name": "Invalid Type",
            "password": TEST_PASSWORD,
            "type": "guest",
            "org_id": context["org"]["id"],
        },
    )
    assert invalid_type_response.status_code == 422


@pytest.mark.asyncio
async def test_resource_ownership_and_scope_are_enforced(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    admin_user = context["admin_user"]
    normal_user = context["normal_user"]
    admin_headers = context["admin_headers"]
    normal_headers = context["normal_headers"]
    org = context["org"]

    soul_response = await client.post(
        f"{BASE}/souls",
        headers=admin_headers,
        json={"name": f"Admin Soul {uuid.uuid4().hex[:6]}", "soul": "admin soul"},
    )
    assert soul_response.status_code == 200, soul_response.text
    soul = soul_response.json()
    assert soul["owner_id"] == admin_user["id"]
    assert soul["org_id"] == org["id"]

    ecs_response = await client.post(
        f"{BASE}/ecs",
        headers=admin_headers,
        json={
            "name": f"Admin ECS {uuid.uuid4().hex[:6]}",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "127.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "secret",
            },
        },
    )
    assert ecs_response.status_code == 200, ecs_response.text
    ecs = ecs_response.json()
    assert ecs["owner_id"] == admin_user["id"]
    assert ecs["org_id"] == org["id"]

    instance_response = await client.post(
        f"{BASE}/shells/openclaw",
        headers=admin_headers,
        json={
            "name": f"Admin Instance {uuid.uuid4().hex[:6]}",
            "ecs_id": ecs["id"],
            "soul_id": soul["id"],
        },
    )
    assert instance_response.status_code == 201, instance_response.text
    instance = instance_response.json()
    assert instance["owner_id"] == admin_user["id"]
    assert instance["org_id"] == org["id"]

    list_souls_response = await client.get(f"{BASE}/souls", headers=normal_headers)
    assert list_souls_response.status_code == 200, list_souls_response.text
    soul_ids = {item["id"] for item in response_items(list_souls_response.json())}
    assert soul["id"] not in soul_ids

    get_soul_response = await client.get(f"{BASE}/souls/{soul['id']}", headers=normal_headers)
    assert get_soul_response.status_code == 404

    list_ecs_response = await client.get(f"{BASE}/ecs", headers=normal_headers)
    assert list_ecs_response.status_code == 403

    list_instances_response = await client.get(
        f"{BASE}/shells/openclaw/list",
        headers=normal_headers,
    )
    assert list_instances_response.status_code == 200, list_instances_response.text
    instance_ids = {item["id"] for item in response_items(list_instances_response.json())}
    assert instance["id"] not in instance_ids

    get_instance_response = await client.get(
        f"{BASE}/shells/openclaw/{instance['id']}",
        headers=normal_headers,
    )
    assert get_instance_response.status_code == 404

    own_soul_response = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={"name": f"User Soul {uuid.uuid4().hex[:6]}", "soul": "normal soul"},
    )
    assert own_soul_response.status_code == 200, own_soul_response.text
    own_soul = own_soul_response.json()
    assert own_soul["owner_id"] == normal_user["id"]

    my_resources_response = await client.get(
        f"{BASE}/users/me/resource-overview",
        headers=normal_headers,
    )
    assert my_resources_response.status_code == 200, my_resources_response.text
    my_resources = my_resources_response.json()
    assert my_resources["user"]["id"] == normal_user["id"]
    soul_group = next(group for group in my_resources["groups"] if group["group_type"] == "souls")
    assert {item["id"] for item in soul_group["items"]} == {own_soul["id"]}

    chat_sessions_response = await client.get(
        f"{BASE}/chat/sessions",
        headers=normal_headers,
        params={"instance_id": instance["id"]},
    )
    assert chat_sessions_response.status_code == 404

    create_foreign_instance_response = await client.post(
        f"{BASE}/shells/openclaw",
        headers=normal_headers,
        json={
            "name": f"Blocked Instance {uuid.uuid4().hex[:6]}",
            "ecs_id": ecs["id"],
        },
    )
    assert create_foreign_instance_response.status_code in (403, 404)


@pytest.mark.asyncio
async def test_admin_provisioned_instance_is_visible_to_soul_owner(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    normal_user = context["normal_user"]
    admin_headers = context["admin_headers"]
    normal_headers = context["normal_headers"]
    org = context["org"]

    own_soul_response = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={"name": f"User Soul {uuid.uuid4().hex[:6]}", "soul": "normal soul"},
    )
    assert own_soul_response.status_code == 200, own_soul_response.text
    own_soul = own_soul_response.json()
    assert own_soul["owner_id"] == normal_user["id"]
    assert own_soul["org_id"] == org["id"]

    ecs_response = await client.post(
        f"{BASE}/ecs",
        headers=admin_headers,
        json={
            "name": f"Provisioning ECS {uuid.uuid4().hex[:6]}",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "127.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "secret",
            },
        },
    )
    assert ecs_response.status_code == 200, ecs_response.text
    ecs = ecs_response.json()

    instance_response = await client.post(
        f"{BASE}/shells/openclaw",
        headers=admin_headers,
        json={
            "name": f"Provisioned Instance {uuid.uuid4().hex[:6]}",
            "ecs_id": ecs["id"],
            "soul_id": own_soul["id"],
        },
    )
    assert instance_response.status_code == 201, instance_response.text
    instance = instance_response.json()
    assert instance["owner_id"] == normal_user["id"]
    assert instance["org_id"] == org["id"]
    assert instance["soul_id"] == own_soul["id"]

    list_instances_response = await client.get(
        f"{BASE}/shells/openclaw/list",
        headers=normal_headers,
    )
    assert list_instances_response.status_code == 200, list_instances_response.text
    instance_ids = {item["id"] for item in response_items(list_instances_response.json())}
    assert instance["id"] in instance_ids

    get_instance_response = await client.get(
        f"{BASE}/shells/openclaw/{instance['id']}",
        headers=normal_headers,
    )
    assert get_instance_response.status_code == 200, get_instance_response.text
    assert get_instance_response.json()["owner_id"] == normal_user["id"]

    my_resources_response = await client.get(
        f"{BASE}/users/me/resource-overview",
        headers=normal_headers,
    )
    assert my_resources_response.status_code == 200, my_resources_response.text
    openclaw_group = next(
        group for group in my_resources_response.json()["groups"] if group["group_type"] == "openclaw_instances"
    )
    assert {item["id"] for item in openclaw_group["items"]} == {instance["id"]}

    chat_sessions_response = await client.get(
        f"{BASE}/chat/sessions",
        headers=normal_headers,
        params={"instance_id": instance["id"]},
    )
    assert chat_sessions_response.status_code == 200
    assert chat_sessions_response.json() == []


@pytest.mark.asyncio
async def test_soul_owner_can_access_legacy_admin_created_chat_sessions(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    from app.api import chat as chat_api

    context = await _bootstrap_org_users(client, auth_headers)
    admin_user = context["admin_user"]
    normal_headers = context["normal_headers"]
    admin_headers = context["admin_headers"]

    own_soul_response = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={"name": f"Legacy Chat Soul {uuid.uuid4().hex[:6]}", "soul": "normal soul"},
    )
    assert own_soul_response.status_code == 200, own_soul_response.text
    own_soul = own_soul_response.json()

    ecs_response = await client.post(
        f"{BASE}/ecs",
        headers=admin_headers,
        json={
            "name": f"Legacy Chat ECS {uuid.uuid4().hex[:6]}",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "127.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "secret",
            },
        },
    )
    assert ecs_response.status_code == 200, ecs_response.text
    ecs = ecs_response.json()

    instance_response = await client.post(
        f"{BASE}/shells/openclaw",
        headers=admin_headers,
        json={
            "name": f"Legacy Chat Instance {uuid.uuid4().hex[:6]}",
            "ecs_id": ecs["id"],
            "soul_id": own_soul["id"],
        },
    )
    assert instance_response.status_code == 201, instance_response.text
    instance = instance_response.json()

    legacy_session_key = f"legacy-admin-session-{uuid.uuid4().hex[:8]}"
    async with async_session() as db:
        db.add(
            ChatSession(
                instance_id=uuid.UUID(instance["id"]),
                owner_id=uuid.UUID(admin_user["id"]),
                session_key=legacy_session_key,
            )
        )
        db.add(
            ChatMessage(
                instance_id=uuid.UUID(instance["id"]),
                session_key=legacy_session_key,
                role="user",
                content="admin created this session",
            )
        )
        await db.commit()

    monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda _: True)
    monkeypatch.setattr(
        chat_api.bridge_pool,
        "send_and_wait",
        AsyncMock(return_value={"type": "res", "id": "req-test", "ok": True}),
    )
    monkeypatch.setattr(
        chat_api.quota_svc,
        "reserve_user_quota",
        AsyncMock(return_value=(None, None)),
    )

    sessions_response = await client.get(
        f"{BASE}/chat/sessions",
        headers=normal_headers,
        params={"instance_id": instance["id"]},
    )
    assert sessions_response.status_code == 200, sessions_response.text
    assert {item["session_key"] for item in sessions_response.json()} == {legacy_session_key}

    messages_response = await client.get(
        f"{BASE}/chat/messages",
        headers=normal_headers,
        params={"instance_id": instance["id"], "session_key": legacy_session_key},
    )
    assert messages_response.status_code == 200, messages_response.text
    assert [item["content"] for item in messages_response.json()] == ["admin created this session"]

    send_response = await client.post(
        f"{BASE}/chat/send",
        headers=normal_headers,
        json={
            "instance_id": instance["id"],
            "session_key": legacy_session_key,
            "message": "owner continues the shared session",
        },
    )
    assert send_response.status_code == 200, send_response.text

    messages_response = await client.get(
        f"{BASE}/chat/messages",
        headers=normal_headers,
        params={"instance_id": instance["id"], "session_key": legacy_session_key},
    )
    assert messages_response.status_code == 200, messages_response.text
    assert [item["content"] for item in messages_response.json()] == [
        "admin created this session",
        "owner continues the shared session",
    ]


@pytest.mark.asyncio
async def test_admin_can_create_soul_for_normal_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    normal_user = context["normal_user"]
    admin_headers = context["admin_headers"]
    normal_headers = context["normal_headers"]
    org = context["org"]

    soul_response = await client.post(
        f"{BASE}/souls",
        headers=admin_headers,
        json={
            "name": f"Admin Assigned Soul {uuid.uuid4().hex[:6]}",
            "owner_id": normal_user["id"],
            "soul": "assigned by admin",
        },
    )
    assert soul_response.status_code == 200, soul_response.text
    soul = soul_response.json()
    assert soul["owner_id"] == normal_user["id"]
    assert soul["org_id"] == org["id"]

    list_souls_response = await client.get(f"{BASE}/souls", headers=normal_headers)
    assert list_souls_response.status_code == 200, list_souls_response.text
    soul_ids = {item["id"] for item in response_items(list_souls_response.json())}
    assert soul["id"] in soul_ids

    get_soul_response = await client.get(f"{BASE}/souls/{soul['id']}", headers=normal_headers)
    assert get_soul_response.status_code == 200, get_soul_response.text
    assert get_soul_response.json()["owner_id"] == normal_user["id"]


@pytest.mark.asyncio
async def test_admin_rebinding_soul_transfers_instance_visibility(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    admin_user = context["admin_user"]
    normal_user = context["normal_user"]
    admin_headers = context["admin_headers"]
    normal_headers = context["normal_headers"]

    own_soul_response = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={"name": f"Rebind Soul {uuid.uuid4().hex[:6]}", "soul": "normal soul"},
    )
    assert own_soul_response.status_code == 200, own_soul_response.text
    own_soul = own_soul_response.json()

    ecs_response = await client.post(
        f"{BASE}/ecs",
        headers=admin_headers,
        json={
            "name": f"Rebind ECS {uuid.uuid4().hex[:6]}",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "127.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "secret",
            },
        },
    )
    assert ecs_response.status_code == 200, ecs_response.text
    ecs = ecs_response.json()

    instance_response = await client.post(
        f"{BASE}/shells/openclaw",
        headers=admin_headers,
        json={
            "name": f"Unbound Instance {uuid.uuid4().hex[:6]}",
            "ecs_id": ecs["id"],
        },
    )
    assert instance_response.status_code == 201, instance_response.text
    instance = instance_response.json()
    assert instance["owner_id"] == admin_user["id"]

    patch_response = await client.patch(
        f"{BASE}/shells/openclaw/{instance['id']}",
        headers=admin_headers,
        json={"soul_id": own_soul["id"]},
    )
    assert patch_response.status_code == 200, patch_response.text
    updated = patch_response.json()
    assert updated["owner_id"] == normal_user["id"]
    assert updated["soul_id"] == own_soul["id"]

    list_instances_response = await client.get(
        f"{BASE}/shells/openclaw/list",
        headers=normal_headers,
    )
    assert list_instances_response.status_code == 200, list_instances_response.text
    instance_ids = {item["id"] for item in response_items(list_instances_response.json())}
    assert updated["id"] in instance_ids

    get_instance_response = await client.get(
        f"{BASE}/shells/openclaw/{updated['id']}",
        headers=normal_headers,
    )
    assert get_instance_response.status_code == 200, get_instance_response.text
    assert get_instance_response.json()["owner_id"] == normal_user["id"]


@pytest.mark.asyncio
async def test_admin_api_key_permissions_are_enforced(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    admin_headers = context["admin_headers"]

    create_key_response = await client.post(
        f"{BASE}/apikeys",
        headers=admin_headers,
        json={
            "name": f"limited-{uuid.uuid4().hex[:6]}",
            "permissions": ["shell:read"],
        },
    )
    assert create_key_response.status_code == 200, create_key_response.text
    api_key = create_key_response.json()["key"]
    key_headers = {"X-API-Key": api_key}

    list_users_response = await client.get(f"{BASE}/users", headers=key_headers)
    assert list_users_response.status_code == 403

    list_ecs_response = await client.get(f"{BASE}/ecs", headers=key_headers)
    assert list_ecs_response.status_code == 403


@pytest.mark.asyncio
async def test_backoffice_permissions_and_public_model_catalog_are_scoped(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_users(client, auth_headers)
    admin_headers = context["admin_headers"]
    normal_headers = context["normal_headers"]

    enabled_provider_response = await client.post(
        f"{BASE}/model-providers",
        headers=admin_headers,
        json={
            "name": f"enabled-provider-{uuid.uuid4().hex[:6]}",
            "display_name": "Enabled Provider",
            "api_type": "openai-completions",
            "base_url": "https://example.com/enabled",
            "enabled": True,
        },
    )
    assert enabled_provider_response.status_code == 201, enabled_provider_response.text
    enabled_provider = enabled_provider_response.json()

    disabled_provider_response = await client.post(
        f"{BASE}/model-providers",
        headers=admin_headers,
        json={
            "name": f"disabled-provider-{uuid.uuid4().hex[:6]}",
            "display_name": "Disabled Provider",
            "api_type": "openai-completions",
            "base_url": "https://example.com/disabled",
            "enabled": False,
        },
    )
    assert disabled_provider_response.status_code == 201, disabled_provider_response.text
    disabled_provider = disabled_provider_response.json()

    enabled_model_response = await client.post(
        f"{BASE}/model-providers/{enabled_provider['id']}/models",
        headers=admin_headers,
        json={
            "model_id": f"enabled-model-{uuid.uuid4().hex[:6]}",
            "display_name": "Enabled Model",
            "enabled": True,
        },
    )
    assert enabled_model_response.status_code == 201, enabled_model_response.text
    enabled_model = enabled_model_response.json()

    disabled_model_response = await client.post(
        f"{BASE}/model-providers/{disabled_provider['id']}/models",
        headers=admin_headers,
        json={
            "model_id": f"disabled-model-{uuid.uuid4().hex[:6]}",
            "display_name": "Disabled Model",
            "enabled": False,
        },
    )
    assert disabled_model_response.status_code == 201, disabled_model_response.text
    disabled_model = disabled_model_response.json()

    list_providers_response = await client.get(
        f"{BASE}/model-providers",
        headers=normal_headers,
    )
    assert list_providers_response.status_code == 200, list_providers_response.text
    provider_ids = {item["id"] for item in list_providers_response.json()}
    assert enabled_provider["id"] in provider_ids
    assert disabled_provider["id"] not in provider_ids

    get_enabled_provider_response = await client.get(
        f"{BASE}/model-providers/{enabled_provider['id']}",
        headers=normal_headers,
    )
    assert get_enabled_provider_response.status_code == 200

    get_disabled_provider_response = await client.get(
        f"{BASE}/model-providers/{disabled_provider['id']}",
        headers=normal_headers,
    )
    assert get_disabled_provider_response.status_code == 404

    list_models_response = await client.get(
        f"{BASE}/models",
        headers=normal_headers,
    )
    assert list_models_response.status_code == 200, list_models_response.text
    model_ids = {item["id"] for item in list_models_response.json()}
    assert enabled_model["id"] in model_ids
    assert disabled_model["id"] not in model_ids

    get_enabled_model_response = await client.get(
        f"{BASE}/models/{enabled_model['id']}",
        headers=normal_headers,
    )
    assert get_enabled_model_response.status_code == 200

    get_disabled_model_response = await client.get(
        f"{BASE}/models/{disabled_model['id']}",
        headers=normal_headers,
    )
    assert get_disabled_model_response.status_code == 404

    create_prompt_response = await client.post(
        f"{BASE}/system-prompt-templates",
        headers=normal_headers,
        json={"name": "blocked", "content": "blocked"},
    )
    assert create_prompt_response.status_code == 403

    graph_topology_response = await client.get(f"{BASE}/graph/topology", headers=normal_headers)
    assert graph_topology_response.status_code == 403

    graph_org_tree_response = await client.get(f"{BASE}/graph/org-tree", headers=normal_headers)
    assert graph_org_tree_response.status_code == 403

    token_usage_response = await client.get(f"{BASE}/token-usage/my", headers=normal_headers)
    assert token_usage_response.status_code == 200
    assert token_usage_response.json() == []

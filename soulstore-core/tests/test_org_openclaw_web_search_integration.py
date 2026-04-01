import uuid

import pytest
from httpx import AsyncClient

BASE = "/api/v1"
TEST_PASSWORD = "Passw0rd!123"


async def _bootstrap_org_admin(
    client: AsyncClient,
    superadmin_headers: dict[str, str],
) -> dict:
    suffix = uuid.uuid4().hex[:8]
    org_response = await client.post(
        f"{BASE}/orgs",
        headers=superadmin_headers,
        json={"name": f"Web Search Org {suffix}", "plan": "pro"},
    )
    assert org_response.status_code == 200, org_response.text
    org = org_response.json()

    admin_username = f"web_search_admin_{suffix}"
    create_admin = await client.post(
        f"{BASE}/users",
        headers=superadmin_headers,
        json={
            "username": admin_username,
            "display_name": "Web Search Admin",
            "password": TEST_PASSWORD,
            "type": "admin",
            "org_id": org["id"],
        },
    )
    assert create_admin.status_code == 200, create_admin.text

    login_admin = await client.post(
        f"{BASE}/auth/login",
        json={"username": admin_username, "password": TEST_PASSWORD},
    )
    assert login_admin.status_code == 200, login_admin.text
    admin_headers = {"Authorization": f"Bearer {login_admin.json()['access_token']}"}

    return {
        "org": org,
        "admin_headers": admin_headers,
    }


@pytest.mark.anyio
async def test_org_admin_can_save_and_get_openclaw_web_search_override(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    missing = await client.get(
        f"{BASE}/orgs/{org_id}/openclaw/web-search/config",
        headers=admin_headers,
    )
    assert missing.status_code == 404, missing.text

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/openclaw/web-search/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "provider": "metaso",
            "api_key": "metaso-org-secret",
        },
    )
    assert save_response.status_code == 200, save_response.text
    saved = save_response.json()
    assert saved["enabled"] is True
    assert saved["provider"] == "metaso"
    assert saved["has_api_key"] is True

    get_response = await client.get(
        f"{BASE}/orgs/{org_id}/openclaw/web-search/config",
        headers=admin_headers,
    )
    assert get_response.status_code == 200, get_response.text
    loaded = get_response.json()
    assert loaded["enabled"] is True
    assert loaded["provider"] == "metaso"
    assert loaded["has_api_key"] is True
    assert loaded["api_key_masked"] == "********"

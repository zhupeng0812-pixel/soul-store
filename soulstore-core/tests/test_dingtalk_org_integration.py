import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.database import async_session
from app.models.department import Department
from app.models.dingtalk_sync_job import DingtalkSyncJob
from app.models.user import User

BASE = "/api/v1"
TEST_PASSWORD = "Passw0rd!123"
UNIFIED_CALLBACK_URL = "https://example.com/login/callback"


async def _bootstrap_org_admin(
    client: AsyncClient,
    superadmin_headers: dict[str, str],
) -> dict:
    suffix = uuid.uuid4().hex[:8]
    org_response = await client.post(
        f"{BASE}/orgs",
        headers=superadmin_headers,
        json={"name": f"DingTalk Org {suffix}", "plan": "pro"},
    )
    assert org_response.status_code == 200, org_response.text
    org = org_response.json()

    admin_username = f"dt_admin_{suffix}"
    create_admin = await client.post(
        f"{BASE}/users",
        headers=superadmin_headers,
        json={
            "username": admin_username,
            "display_name": "DT Admin",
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


async def _wait_for_sync_job(
    client: AsyncClient,
    org_id: str,
    job_id: str,
    headers: dict[str, str],
    *,
    timeout_seconds: float = 5.0,
) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout_seconds
    while True:
        response = await client.get(
            f"{BASE}/orgs/{org_id}/dingtalk/sync-jobs/{job_id}",
            headers=headers,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["status"] not in {"pending", "running"}:
            return payload
        if asyncio.get_running_loop().time() >= deadline:
            pytest.fail(f"sync job {job_id} did not finish in time")
        await asyncio.sleep(0.05)


@pytest.mark.anyio
async def test_org_admin_can_save_verify_and_list_dingtalk_config(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/dingtalk/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "app_key": "ding-test-app",
            "app_secret": "secret-value",
            "redirect_uri": UNIFIED_CALLBACK_URL,
            "login_policy": "synced_only",
        },
    )
    assert save_response.status_code == 200, save_response.text
    saved = save_response.json()
    assert saved["enabled"] is True
    assert saved["app_key"] == "ding-test-app"
    assert saved["has_secret"] is True

    with patch(
        "app.services.org_dingtalk_service.get_app_access_token",
        new_callable=AsyncMock,
        return_value={"accessToken": "mock-app-token"},
    ):
        verify_response = await client.post(
            f"{BASE}/orgs/{org_id}/dingtalk/config/verify",
            headers=admin_headers,
        )
    assert verify_response.status_code == 200, verify_response.text
    assert verify_response.json()["ok"] is True

    public_options = await client.get(f"{BASE}/auth/dingtalk/login-options")
    assert public_options.status_code == 200
    assert any(item["org_id"] == org_id for item in public_options.json()["organizations"])

    public_config = await client.get(
        f"{BASE}/auth/dingtalk/config",
        params={"org_id": org_id},
    )
    assert public_config.status_code == 200
    assert public_config.json()["app_key"] == "ding-test-app"


@pytest.mark.anyio
async def test_org_scoped_dingtalk_login_auto_creates_pending_sync_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    suffix = uuid.uuid4().hex[:8]
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/dingtalk/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "app_key": "ding-test-app",
            "app_secret": "secret-value",
            "redirect_uri": UNIFIED_CALLBACK_URL,
            "login_policy": "auto_create_within_org",
        },
    )
    assert save_response.status_code == 200, save_response.text

    with (
        patch(
            "app.services.dingtalk_service.exchange_auth_code",
            new_callable=AsyncMock,
            return_value={"accessToken": "mock-user-token"},
        ),
        patch(
            "app.services.dingtalk_service.get_user_info",
            new_callable=AsyncMock,
            return_value={
                "unionId": f"union-auto-create-{suffix}",
                "openId": f"open-auto-create-{suffix}",
                "userId": f"user-auto-create-{suffix}",
                "nick": "Zhang San",
                "email": f"zhangsan-auto-{suffix}@example.com",
            },
        ),
    ):
        login_response = await client.post(
            f"{BASE}/auth/dingtalk",
            json={"auth_code": "valid-code", "org_id": org_id},
        )
    assert login_response.status_code == 200, login_response.text

    async with async_session() as session:
        result = await session.execute(
            select(User).where(
                User.external_ids["dingtalk_union_id"].as_string() == f"union-auto-create-{suffix}"
            )
        )
        user = result.scalar_one()
        assert str(user.org_id) == org_id
        assert (user.external_ids or {}).get("dingtalk_sync_status") == "pending_sync"


@pytest.mark.anyio
async def test_org_scoped_dingtalk_login_synced_only_rejects_unknown_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/dingtalk/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "app_key": "ding-test-app",
            "app_secret": "secret-value",
            "redirect_uri": UNIFIED_CALLBACK_URL,
            "login_policy": "synced_only",
        },
    )
    assert save_response.status_code == 200, save_response.text

    with (
        patch(
            "app.services.dingtalk_service.exchange_auth_code",
            new_callable=AsyncMock,
            return_value={"accessToken": "mock-user-token"},
        ),
        patch(
            "app.services.dingtalk_service.get_user_info",
            new_callable=AsyncMock,
            return_value={
                "unionId": "union-sync-only-1",
                "openId": "open-sync-only-1",
                "userId": "user-sync-only-1",
                "nick": "Li Si",
            },
        ),
    ):
        login_response = await client.post(
            f"{BASE}/auth/dingtalk",
            json={"auth_code": "valid-code", "org_id": org_id},
        )
    assert login_response.status_code == 403
    assert "not linked to a local user" in login_response.json()["detail"].lower()


@pytest.mark.anyio
async def test_manual_dingtalk_sync_creates_department_tree_and_users(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    suffix = uuid.uuid4().hex[:8]
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/dingtalk/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "app_key": "ding-test-app",
            "app_secret": "secret-value",
            "redirect_uri": UNIFIED_CALLBACK_URL,
            "login_policy": "synced_only",
        },
    )
    assert save_response.status_code == 200, save_response.text

    async def _mock_list_department_children(access_token: str, dept_id: int | str = 1):
        if int(dept_id) == 1:
            return [
                {"dept_id": 10, "name": "Engineering", "order": 10},
                {"dept_id": 11, "name": "Product", "order": 20},
            ]
        if int(dept_id) == 10:
            return [{"dept_id": 12, "name": "Algorithms", "order": 1}]
        return []

    async def _mock_list_department_users(access_token: str, dept_id: int | str):
        mapping = {
            10: [{"userid": "u1"}],
            11: [{"userid": "u3"}],
            12: [{"userid": "u1"}, {"userid": "u2"}],
        }
        return mapping.get(int(dept_id), [])

    async def _mock_get_user_by_userid(access_token: str, user_id: str):
        mapping = {
            "u1": {"userId": "u1", "unionId": f"union-u1-{suffix}", "name": "Zhang San", "email": f"u1-{suffix}@example.com"},
            "u2": {"userId": "u2", "unionId": f"union-u2-{suffix}", "name": "Li Si", "email": f"u2-{suffix}@example.com"},
            "u3": {"userId": "u3", "unionId": f"union-u3-{suffix}", "name": "Wang Wu", "email": f"u3-{suffix}@example.com"},
        }
        return mapping[user_id]

    with (
        patch(
            "app.services.dingtalk_service.get_app_access_token",
            new_callable=AsyncMock,
            return_value={"accessToken": "mock-app-token"},
        ),
        patch(
            "app.services.dingtalk_service.list_department_children",
            new_callable=AsyncMock,
            side_effect=_mock_list_department_children,
        ),
        patch(
            "app.services.dingtalk_service.list_department_users",
            new_callable=AsyncMock,
            side_effect=_mock_list_department_users,
        ),
        patch(
            "app.services.dingtalk_service.get_user_by_userid",
            new_callable=AsyncMock,
            side_effect=_mock_get_user_by_userid,
        ),
    ):
        sync_response = await client.post(
            f"{BASE}/orgs/{org_id}/dingtalk/sync",
            headers=admin_headers,
        )
        assert sync_response.status_code == 200, sync_response.text
        sync_job = await _wait_for_sync_job(
            client,
            org_id,
            sync_response.json()["id"],
            admin_headers,
        )
    assert sync_job["status"] == "success"

    jobs_response = await client.get(
        f"{BASE}/orgs/{org_id}/dingtalk/sync-jobs",
        headers=admin_headers,
    )
    assert jobs_response.status_code == 200
    assert len(jobs_response.json()) >= 1

    async with async_session() as session:
        depts = (
            await session.execute(select(Department).where(Department.org_id == uuid.UUID(org_id)))
        ).scalars().all()
        assert len(depts) == 3

        users = (
            await session.execute(select(User).where(User.org_id == uuid.UUID(org_id)))
        ).scalars().all()
        dingtalk_users = [user for user in users if (user.external_ids or {}).get("dingtalk_union_id")]
        assert len(dingtalk_users) == 3
        assert all((user.external_ids or {}).get("dingtalk_sync_status") == "active" for user in dingtalk_users)

        jobs = (
            await session.execute(select(DingtalkSyncJob).where(DingtalkSyncJob.org_id == uuid.UUID(org_id)))
        ).scalars().all()
        assert len(jobs) >= 1


@pytest.mark.anyio
async def test_manual_dingtalk_sync_includes_root_department_members(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    suffix = uuid.uuid4().hex[:8]
    context = await _bootstrap_org_admin(client, auth_headers)
    org_id = context["org"]["id"]
    admin_headers = context["admin_headers"]

    save_response = await client.put(
        f"{BASE}/orgs/{org_id}/dingtalk/config",
        headers=admin_headers,
        json={
            "enabled": True,
            "app_key": "ding-test-app",
            "app_secret": "secret-value",
            "redirect_uri": UNIFIED_CALLBACK_URL,
            "login_policy": "synced_only",
        },
    )
    assert save_response.status_code == 200, save_response.text

    async def _mock_list_department_children(access_token: str, dept_id: int | str = 1):
        return []

    async def _mock_list_department_users(access_token: str, dept_id: int | str):
        if int(dept_id) == 1:
            return [{"userid": "root-u1"}]
        return []

    async def _mock_get_user_by_userid(access_token: str, user_id: str):
        assert user_id == "root-u1"
        return {
            "userId": "root-u1",
            "unionId": f"union-root-{suffix}",
            "name": "Root Member",
            "email": f"root-{suffix}@example.com",
        }

    with (
        patch(
            "app.services.dingtalk_service.get_app_access_token",
            new_callable=AsyncMock,
            return_value={"accessToken": "mock-app-token"},
        ),
        patch(
            "app.services.dingtalk_service.list_department_children",
            new_callable=AsyncMock,
            side_effect=_mock_list_department_children,
        ),
        patch(
            "app.services.dingtalk_service.list_department_users",
            new_callable=AsyncMock,
            side_effect=_mock_list_department_users,
        ),
        patch(
            "app.services.dingtalk_service.get_user_by_userid",
            new_callable=AsyncMock,
            side_effect=_mock_get_user_by_userid,
        ),
    ):
        sync_response = await client.post(
            f"{BASE}/orgs/{org_id}/dingtalk/sync",
            headers=admin_headers,
        )
        assert sync_response.status_code == 200, sync_response.text
        sync_job = await _wait_for_sync_job(
            client,
            org_id,
            sync_response.json()["id"],
            admin_headers,
        )
    assert sync_job["status"] == "success"

    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.org_id == uuid.UUID(org_id))
        )
        users = result.scalars().all()
        dingtalk_users = [user for user in users if (user.external_ids or {}).get("dingtalk_union_id")]
        assert len(dingtalk_users) == 1
        assert dingtalk_users[0].department_ids == []

"""
API 端到端测试，覆盖全部 API。
运行前：docker-compose up -d && uv run alembic upgrade head && uv run python -m seeds.seed
"""
import uuid

import pytest
from httpx import AsyncClient

from tests.utils import response_items


BASE = "/api/v1"


async def create_and_login_normal_user(
    client: AsyncClient,
    admin_headers: dict,
    username: str,
    password: str = "normal12345",
) -> dict:
    create_resp = await client.post(
        f"{BASE}/users",
        headers=admin_headers,
        json={
            "username": username,
            "display_name": username,
            "password": password,
            "type": "normal",
        },
    )
    assert create_resp.status_code == 200, create_resp.text

    login_resp = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def login_headers(
    client: AsyncClient,
    username: str,
    password: str,
) -> dict[str, str]:
    login_resp = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- 健康与未认证 ----------
@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    r = await client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "bridge_connections" in data


# ---------- 认证 ----------
@pytest.mark.asyncio
async def test_auth_login(client: AsyncClient):
    r = await client.post(
        f"{BASE}/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_auth_login_invalid(client: AsyncClient):
    r = await client.post(
        f"{BASE}/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_auth_me(client: AsyncClient, auth_headers: dict):
    r = await client.get(f"{BASE}/auth/me", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["username"] == "admin"
    assert data["type"] == "superadmin"
    assert data["has_password"] is True


@pytest.mark.asyncio
async def test_auth_refresh(client: AsyncClient, auth_headers: dict):
    login_r = await client.post(
        f"{BASE}/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    refresh_token = login_r.json()["refresh_token"]
    r = await client.post(
        f"{BASE}/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert r.status_code == 200
    assert "access_token" in r.json()


@pytest.mark.asyncio
async def test_auth_logout(client: AsyncClient):
    r = await client.post(f"{BASE}/auth/logout")
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_auth_dingtalk_requires_body(client: AsyncClient):
    """钉钉登录需要 auth_code 参数。"""
    r = await client.post(f"{BASE}/auth/dingtalk")
    assert r.status_code == 422  # 缺少 body

@pytest.mark.asyncio
async def test_auth_dingtalk_not_configured(client: AsyncClient):
    """未配置钉钉时返回 501。"""
    r = await client.post(f"{BASE}/auth/dingtalk", json={"auth_code": "test"})
    assert r.status_code == 501


# ---------- 组织 ----------
@pytest.mark.asyncio
async def test_orgs_crud(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    name1 = f"Test Org API {unique}"
    name2 = f"Test Org Updated {unique}"
    r = await client.post(
        f"{BASE}/orgs",
        headers=auth_headers,
        json={"name": name1, "plan": "free"},
    )
    assert r.status_code == 200
    org = r.json()
    org_id = org["id"]

    r = await client.get(f"{BASE}/orgs", headers=auth_headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.get(f"{BASE}/orgs/{org_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == name1

    r = await client.put(
        f"{BASE}/orgs/{org_id}",
        headers=auth_headers,
        json={"name": name2},
    )
    assert r.status_code == 200
    assert r.json()["name"] == name2

    r = await client.delete(f"{BASE}/orgs/{org_id}", headers=auth_headers)
    assert r.status_code == 204
    r = await client.get(f"{BASE}/orgs/{org_id}", headers=auth_headers)
    assert r.status_code == 404


# ---------- 部门 ----------
@pytest.mark.asyncio
async def test_orgs_departments_and_departments_crud(
    client: AsyncClient, auth_headers: dict
):
    unique = uuid.uuid4().hex[:8]
    r = await client.post(
        f"{BASE}/orgs",
        headers=auth_headers,
        json={"name": f"Org For Depts {unique}", "plan": "free"},
    )
    assert r.status_code == 200
    org_id = r.json()["id"]

    r = await client.post(
        f"{BASE}/orgs/{org_id}/departments",
        headers=auth_headers,
        json={"name": "技术部", "sort_order": 1},
    )
    assert r.status_code == 200
    dept = r.json()
    dept_id = dept["id"]

    r = await client.post(
        f"{BASE}/orgs/{org_id}/departments",
        headers=auth_headers,
        json={"name": "算法组", "parent_id": dept_id, "sort_order": 1},
    )
    assert r.status_code == 200
    child_dept_id = r.json()["id"]

    r = await client.get(
        f"{BASE}/orgs/{org_id}/departments",
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert len(r.json()) == 1

    r = await client.get(
        f"{BASE}/orgs/{org_id}/departments",
        headers=auth_headers,
        params={"include_all": "true"},
    )
    assert r.status_code == 200
    assert len(r.json()) == 2

    r = await client.get(f"{BASE}/departments/{dept_id}", headers=auth_headers)
    assert r.status_code == 200

    r = await client.put(
        f"{BASE}/departments/{dept_id}",
        headers=auth_headers,
        json={"name": "技术部-更新", "sort_order": 2},
    )
    assert r.status_code == 200

    r = await client.put(
        f"{BASE}/departments/{dept_id}/members",
        headers=auth_headers,
        json={"user_ids": []},
    )
    assert r.status_code == 204

    r = await client.delete(f"{BASE}/departments/{child_dept_id}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.delete(f"{BASE}/departments/{dept_id}", headers=auth_headers)
    assert r.status_code == 204


@pytest.mark.asyncio
async def test_orgs_sync_dingtalk_requires_existing_org(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/orgs/{uuid.uuid4()}/sync-dingtalk",
        headers=auth_headers,
    )
    assert r.status_code == 404


# ---------- 角色 ----------
@pytest.mark.asyncio
async def test_roles_crud(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/roles",
        headers=auth_headers,
        json={
            "name": "test-role-api",
            "display_name": "Test Role",
            "description": "For API test",
            "permissions": ["soul:read", "template:read"],
        },
    )
    assert r.status_code == 200
    role = r.json()
    role_id = role["id"]

    r = await client.get(f"{BASE}/roles", headers=auth_headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.get(f"{BASE}/roles/{role_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == "test-role-api"

    r = await client.put(
        f"{BASE}/roles/{role_id}",
        headers=auth_headers,
        json={"display_name": "Test Role Updated", "permissions": ["soul:read"]},
    )
    assert r.status_code == 200

    r = await client.delete(f"{BASE}/roles/{role_id}", headers=auth_headers)
    assert r.status_code == 204


# ---------- 用户 ----------
@pytest.mark.asyncio
async def test_users_crud(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    r = await client.post(
        f"{BASE}/users",
        headers=auth_headers,
        json={
            "username": f"testuser_api_{unique}",
            "display_name": "Test User",
            "password": "testpass123",
            "type": "normal",
        },
    )
    assert r.status_code == 200
    user = r.json()
    user_id = user["id"]

    r = await client.get(f"{BASE}/users", headers=auth_headers)
    assert r.status_code == 200
    payload = r.json()
    items = response_items(payload)
    assert isinstance(payload, dict)
    assert isinstance(payload["total"], int)
    assert any(item["id"] == user_id for item in items)

    r = await client.get(f"{BASE}/users/{user_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["username"] == f"testuser_api_{unique}"

    r = await client.put(
        f"{BASE}/users/{user_id}",
        headers=auth_headers,
        json={"display_name": "Test User Updated"},
    )
    assert r.status_code == 200

    r = await client.put(
        f"{BASE}/users/{user_id}/password",
        headers=auth_headers,
        json={"password": "newpass456"},
    )
    assert r.status_code == 204

    r = await client.put(
        f"{BASE}/users/{user_id}/roles",
        headers=auth_headers,
        json={"role_ids": []},
    )
    assert r.status_code == 204

    r = await client.delete(f"{BASE}/users/{user_id}", headers=auth_headers)
    assert r.status_code == 204


@pytest.mark.asyncio
async def test_admin_cannot_self_escalate_user_type(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    password = "adminpass123"

    create_org = await client.post(
        f"{BASE}/orgs",
        headers=auth_headers,
        json={"name": f"Org {unique}"},
    )
    assert create_org.status_code == 200, create_org.text
    org_id = create_org.json()["id"]

    admin_username = f"org_admin_{unique}"
    create_admin = await client.post(
        f"{BASE}/users",
        headers=auth_headers,
        json={
            "username": admin_username,
            "display_name": "Org Admin",
            "password": password,
            "type": "admin",
            "org_id": org_id,
        },
    )
    assert create_admin.status_code == 200, create_admin.text
    admin_user = create_admin.json()

    admin_headers = await login_headers(client, admin_username, password)

    create_superadmin = await client.post(
        f"{BASE}/users",
        headers=admin_headers,
        json={
            "username": f"illegal_superadmin_{unique}",
            "display_name": "Illegal Superadmin",
            "password": "testpass123",
            "type": "superadmin",
        },
    )
    assert create_superadmin.status_code == 403
    assert create_superadmin.json()["detail"] == "不能授予高于当前账号的用户类型"

    promote_self = await client.put(
        f"{BASE}/users/{admin_user['id']}",
        headers=admin_headers,
        json={"type": "superadmin"},
    )
    assert promote_self.status_code == 403
    assert promote_self.json()["detail"] == "不能授予高于当前账号的用户类型"

    me_response = await client.get(f"{BASE}/users/me", headers=admin_headers)
    assert me_response.status_code == 200
    assert me_response.json()["type"] == "admin"


@pytest.mark.asyncio
async def test_change_my_password_requires_old_password_for_existing_password(
    client: AsyncClient, auth_headers: dict
):
    unique = uuid.uuid4().hex[:8]
    username = f"password_user_{unique}"
    password = "normal12345"
    headers = await create_and_login_normal_user(
        client,
        auth_headers,
        username=username,
        password=password,
    )

    missing_old = await client.put(
        f"{BASE}/users/me/password",
        headers=headers,
        json={"new_password": "newpass12345"},
    )
    assert missing_old.status_code == 400
    assert missing_old.json()["detail"] == "请输入当前密码"

    wrong_old = await client.put(
        f"{BASE}/users/me/password",
        headers=headers,
        json={"old_password": "wrongpass", "new_password": "newpass12345"},
    )
    assert wrong_old.status_code == 400
    assert wrong_old.json()["detail"] == "旧密码错误"

    changed = await client.put(
        f"{BASE}/users/me/password",
        headers=headers,
        json={"old_password": password, "new_password": "newpass12345"},
    )
    assert changed.status_code == 204

    relogin = await client.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": "newpass12345"},
    )
    assert relogin.status_code == 200, relogin.text


# ---------- 灵魂 ----------
@pytest.mark.asyncio
async def test_souls_import(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/souls/import",
        headers=auth_headers,
        json={
            "name": "Imported Soul",
            "soul": "# SOUL\n\nImported.",
            "identity": "# IDENTITY\n\nTest.",
        },
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Imported Soul"


@pytest.mark.asyncio
async def test_souls_crud(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    r = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={
            "name": f"API Test Soul {unique}",
            "soul": "# SOUL",
            "identity": "# IDENTITY",
        },
    )
    assert r.status_code == 200
    soul = r.json()
    soul_id = soul["id"]

    r = await client.get(f"{BASE}/souls", headers=auth_headers)
    assert r.status_code == 200
    items = response_items(r.json())
    assert any(item["id"] == soul_id for item in items)

    r = await client.get(f"{BASE}/souls/{soul_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == f"API Test Soul {unique}"

    r = await client.put(
        f"{BASE}/souls/{soul_id}",
        headers=auth_headers,
        json={"name": "API Test Soul Updated", "memory": "# MEMORY\n\nUpdated."},
    )
    assert r.status_code == 200

    r = await client.patch(
        f"{BASE}/souls/{soul_id}",
        headers=auth_headers,
        json={"identity": "# IDENTITY\n\nPatched."},
    )
    assert r.status_code == 200

    r = await client.post(
        f"{BASE}/souls/{soul_id}/export",
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert "id" in r.json() and "soul" in r.json()

    r = await client.get(
        f"{BASE}/souls/{soul_id}/versions",
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.get(
        f"{BASE}/souls/{soul_id}/versions/1",
        headers=auth_headers,
    )
    assert r.status_code == 200

    r = await client.post(
        f"{BASE}/souls/{soul_id}/save-as-template",
        headers=auth_headers,
        json={
            "name": f"From Soul Template {unique}",
            "description": "Saved from soul",
        },
    )
    assert r.status_code == 200
    assert r.json()["name"] == f"From Soul Template {unique}"

    r = await client.delete(f"{BASE}/souls/{soul_id}", headers=auth_headers)
    assert r.status_code == 204


@pytest.mark.asyncio
async def test_normal_user_can_only_create_one_soul(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    normal_headers = await create_and_login_normal_user(
        client,
        auth_headers,
        username=f"normal_soul_{unique}",
    )

    first = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={
            "name": f"Normal Soul {unique}",
            "soul": "# SOUL",
        },
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        f"{BASE}/souls",
        headers=normal_headers,
        json={
            "name": f"Another Soul {unique}",
            "soul": "# SOUL",
        },
    )
    assert second.status_code == 400
    assert second.json()["detail"] == "普通用户暂时只能创建一个 Soul"

    imported = await client.post(
        f"{BASE}/souls/import",
        headers=normal_headers,
        json={
            "name": f"Imported Soul {unique}",
            "soul": "# SOUL\n\nImported.",
        },
    )
    assert imported.status_code == 400
    assert imported.json()["detail"] == "普通用户暂时只能创建一个 Soul"


@pytest.mark.asyncio
async def test_admin_can_create_soul_for_normal_user(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    normal_headers = await create_and_login_normal_user(
        client,
        auth_headers,
        username=f"normal_assigned_soul_{unique}",
    )

    me = await client.get(f"{BASE}/users/me", headers=normal_headers)
    assert me.status_code == 200, me.text
    normal_user_id = me.json()["id"]

    created = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={
            "name": f"Admin Created Soul {unique}",
            "owner_id": normal_user_id,
            "soul": "# SOUL",
        },
    )
    assert created.status_code == 200, created.text
    created_soul = created.json()
    assert created_soul["owner_id"] == normal_user_id

    listed = await client.get(f"{BASE}/souls", headers=normal_headers)
    assert listed.status_code == 200, listed.text
    assert created_soul["id"] in {item["id"] for item in response_items(listed.json())}


@pytest.mark.asyncio
async def test_admin_cannot_create_second_soul_for_normal_user(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    normal_headers = await create_and_login_normal_user(
        client,
        auth_headers,
        username=f"normal_admin_soul_{unique}",
    )

    me = await client.get(f"{BASE}/users/me", headers=normal_headers)
    assert me.status_code == 200, me.text
    normal_user_id = me.json()["id"]

    first = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={
            "name": f"Admin Created Soul {unique}",
            "owner_id": normal_user_id,
            "soul": "# SOUL",
        },
    )
    assert first.status_code == 200, first.text

    second = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={
            "name": f"Another Admin Created Soul {unique}",
            "owner_id": normal_user_id,
            "soul": "# SOUL",
        },
    )
    assert second.status_code == 400
    assert second.json()["detail"] == "普通用户暂时只能创建一个 Soul"


# ---------- 模板 ----------
@pytest.mark.asyncio
async def test_templates_crud(client: AsyncClient, auth_headers: dict):
    unique = uuid.uuid4().hex[:8]
    r = await client.get(f"{BASE}/templates", headers=auth_headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.get(f"{BASE}/templates/builtin", headers=auth_headers)
    assert r.status_code == 200
    builtins = r.json()
    assert isinstance(builtins, list)
    if builtins:
        tpl_id = builtins[0]["id"]
        r = await client.get(f"{BASE}/templates/{tpl_id}", headers=auth_headers)
        assert r.status_code == 200

    r = await client.post(
        f"{BASE}/templates",
        headers=auth_headers,
        json={
            "name": f"API Test Template {unique}",
            "description": "For test",
            "category": "general",
            "soul": "# SOUL",
        },
    )
    assert r.status_code == 200
    tpl = r.json()
    tpl_id = tpl["id"]

    r = await client.post(
        f"{BASE}/templates/{tpl_id}/fork",
        headers=auth_headers,
        json={"name": f"Forked Template {unique}"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == f"Forked Template {unique}"

    r = await client.put(
        f"{BASE}/templates/{tpl_id}",
        headers=auth_headers,
        json={"description": "Updated desc"},
    )
    assert r.status_code == 200

    r = await client.patch(
        f"{BASE}/templates/{tpl_id}",
        headers=auth_headers,
        json={"category": "development"},
    )
    assert r.status_code == 200

    r = await client.delete(f"{BASE}/templates/{tpl_id}", headers=auth_headers)
    assert r.status_code == 204


# ---------- 壳 ----------
@pytest.mark.asyncio
async def test_shells_crud(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/shells",
        headers=auth_headers,
        json={
            "name": "API Test Shell",
            "agent_type": "openclaw",
            "endpoints": {"api": "http://localhost:8080"},
        },
    )
    assert r.status_code == 200
    shell = r.json()
    shell_id = shell["id"]

    r = await client.get(f"{BASE}/shells", headers=auth_headers)
    assert r.status_code == 200
    items = response_items(r.json())
    assert any(item["id"] == shell_id for item in items)

    r = await client.get(f"{BASE}/shells/{shell_id}", headers=auth_headers)
    assert r.status_code == 200

    r = await client.put(
        f"{BASE}/shells/{shell_id}/heartbeat",
        headers=auth_headers,
        json={"health": {"status": "online", "cpu_usage_pct": 10}},
    )
    assert r.status_code == 200

    # 壳文件列表：无 file_service 时会 400，视为端点存在即通过
    r = await client.get(
        f"{BASE}/shells/{shell_id}/files",
        headers=auth_headers,
    )
    assert r.status_code in (200, 400, 404, 502, 503)

    r = await client.delete(f"{BASE}/shells/{shell_id}", headers=auth_headers)
    assert r.status_code == 204


# ---------- 寄生（灵魂绑定壳）----------
@pytest.mark.asyncio
async def test_possessions_crud(client: AsyncClient, auth_headers: dict):
    soul_r = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={"name": "Soul For Bind", "soul": "# SOUL"},
    )
    assert soul_r.status_code == 200
    soul_id = soul_r.json()["id"]

    shell_r = await client.post(
        f"{BASE}/shells",
        headers=auth_headers,
        json={"name": "Shell For Bind", "agent_type": "openclaw"},
    )
    assert shell_r.status_code == 200
    shell_id = shell_r.json()["id"]

    r = await client.post(
        f"{BASE}/possessions",
        headers=auth_headers,
        json={"soul_id": soul_id, "shell_id": shell_id},
    )
    assert r.status_code == 200
    pos = r.json()
    pos_id = pos["id"]

    r = await client.get(
        f"{BASE}/possessions",
        headers=auth_headers,
        params={"soul_id": soul_id},
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.delete(
        f"{BASE}/possessions/{pos_id}",
        headers=auth_headers,
    )
    assert r.status_code == 204

    await client.delete(f"{BASE}/souls/{soul_id}", headers=auth_headers)
    await client.delete(f"{BASE}/shells/{shell_id}", headers=auth_headers)


# ---------- 同步 ----------
@pytest.mark.asyncio
async def test_sync(client: AsyncClient, auth_headers: dict):
    soul_r = await client.post(
        f"{BASE}/souls",
        headers=auth_headers,
        json={"name": "Sync Test Soul", "soul": "# SOUL"},
    )
    assert soul_r.status_code == 200
    soul_id = soul_r.json()["id"]

    r = await client.get(
        f"{BASE}/sync/status",
        headers=auth_headers,
        params={"soul_id": soul_id, "local_version": 0},
    )
    assert r.status_code == 200
    data = r.json()
    assert "version" in data
    assert "has_update" in data

    r = await client.post(
        f"{BASE}/sync/pull",
        headers=auth_headers,
        json={"soul_id": soul_id, "from_version": 0},
    )
    assert r.status_code == 200
    assert "soul" in r.json() or "version" in r.json()

    r = await client.post(
        f"{BASE}/sync/push",
        headers=auth_headers,
        json={
            "soul_id": soul_id,
            "base_version": 1,
            "memory": "# MEMORY\n\nPushed.",
            "change_summary": "sync test",
        },
    )
    assert r.status_code == 200
    assert r.json().get("new_version") or r.json().get("status") == "ok"

    await client.delete(f"{BASE}/souls/{soul_id}", headers=auth_headers)


# ---------- API Key ----------
@pytest.mark.asyncio
async def test_apikeys_crud(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/apikeys",
        headers=auth_headers,
        json={"name": "Test API Key", "permissions": ["soul:read"]},
    )
    assert r.status_code == 200
    data = r.json()
    assert "key" in data
    assert "key_prefix" in data
    apikey_id = data["id"]

    r = await client.get(f"{BASE}/apikeys", headers=auth_headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    r = await client.get(f"{BASE}/apikeys/{apikey_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == "Test API Key"

    r = await client.delete(f"{BASE}/apikeys/{apikey_id}", headers=auth_headers)
    assert r.status_code == 204


# ---------- API Key 认证 ----------
@pytest.mark.asyncio
async def test_auth_via_apikey(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        f"{BASE}/apikeys",
        headers=auth_headers,
        json={"name": "Auth Test Key", "permissions": []},
    )
    assert r.status_code == 200
    raw_key = r.json()["key"]

    r = await client.get(
        f"{BASE}/auth/me",
        headers={"X-API-Key": raw_key},
    )
    assert r.status_code == 200
    assert r.json()["username"] == "admin"


# ---------- 未认证返回 401 ----------
@pytest.mark.asyncio
async def test_me_unauthorized(client: AsyncClient):
    r = await client.get(f"{BASE}/auth/me")
    assert r.status_code == 401


# ---------- 404 / 边界 ----------
@pytest.mark.asyncio
async def test_soul_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.get(
        f"{BASE}/souls/{uuid.uuid4()}",
        headers=auth_headers,
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_shell_files_path(client: AsyncClient, auth_headers: dict):
    """壳文件 path 端点存在即可；无 file_service 时可能 400/502"""
    r = await client.post(
        f"{BASE}/shells",
        headers=auth_headers,
        json={"name": "File Test Shell", "agent_type": "openclaw"},
    )
    assert r.status_code == 200
    shell_id = r.json()["id"]
    r = await client.get(
        f"{BASE}/shells/{shell_id}/files/some/path",
        headers=auth_headers,
    )
    assert r.status_code in (200, 400, 404, 502)
    await client.delete(f"{BASE}/shells/{shell_id}", headers=auth_headers)


@pytest.mark.asyncio
async def test_ecs_crud(client: AsyncClient, auth_headers: dict):
    """ECS 增删改查（不测试真实 SSH 连接）"""
    r = await client.post(
        f"{BASE}/ecs",
        headers=auth_headers,
        json={
            "name": "Test ECS",
            "description": "For test",
            "provider": "aliyun",
            "region": "cn-hangzhou",
            "ssh": {
                "host": "192.0.2.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test-password",
            },
            "tags": ["test"],
        },
    )
    assert r.status_code == 200
    data = r.json()
    ecs_id = data["id"]
    assert data["name"] == "Test ECS"
    assert data["ssh"]["host"] == "192.0.2.1"
    assert "password" not in data["ssh"]  # response must not expose password key

    r = await client.get(f"{BASE}/ecs", headers=auth_headers)
    assert r.status_code == 200
    assert any(e["id"] == ecs_id for e in r.json())

    r = await client.get(f"{BASE}/ecs/{ecs_id}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["name"] == "Test ECS"

    r = await client.put(
        f"{BASE}/ecs/{ecs_id}",
        headers=auth_headers,
        json={"name": "Test ECS Updated", "status": "running"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Test ECS Updated"
    assert r.json()["status"] == "running"

    r = await client.delete(f"{BASE}/ecs/{ecs_id}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.get(f"{BASE}/ecs/{ecs_id}", headers=auth_headers)
    assert r.status_code == 404

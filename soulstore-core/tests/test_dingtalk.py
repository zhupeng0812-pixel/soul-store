"""
钉钉 SSO 登录测试

运行：
  cd soulstore-core
  uv run pytest tests/test_dingtalk.py -v
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

BASE = "/api/v1"

# 模拟钉钉 API 响应
MOCK_DT_TOKEN_RESP = {
    "accessToken": "mock-dt-access-token",
    "refreshToken": "mock-dt-refresh-token",
    "expireIn": 7200,
}

MOCK_DT_USER = {
    "nick": "张三",
    "avatarUrl": "https://static.dingtalk.com/avatar.png",
    "mobile": "13800138000",
    "openId": "dt-open-id-001",
    "unionId": "dt-union-id-001",
    "email": "zhangsan@example.com",
    "stateCode": "86",
}

MOCK_DT_USER_2 = {
    "nick": "李四",
    "openId": "dt-open-id-002",
    "unionId": "dt-union-id-002",
}


def _mock_exchange(return_value=None):
    """返回 mock exchange_auth_code 的 patch 对象。"""
    return patch(
        "app.services.dingtalk_service.exchange_auth_code",
        new_callable=AsyncMock,
        return_value=return_value or MOCK_DT_TOKEN_RESP,
    )


def _mock_user_info(return_value=None):
    """返回 mock get_user_info 的 patch 对象。"""
    return patch(
        "app.services.dingtalk_service.get_user_info",
        new_callable=AsyncMock,
        return_value=return_value or MOCK_DT_USER,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 一、配置接口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDingtalkConfig:
    @pytest.mark.anyio
    async def test_config_default_disabled(self, client: AsyncClient):
        """默认配置下钉钉登录未启用。"""
        r = await client.get(f"{BASE}/auth/dingtalk/config")
        assert r.status_code == 200
        data = r.json()
        assert data["enabled"] is False
        assert data["app_key"] == ""

    @pytest.mark.anyio
    async def test_config_enabled(self, client: AsyncClient):
        """配置了 app_key 和 secret 后返回 enabled=True。"""
        with patch("app.api.auth.settings") as mock_settings:
            mock_settings.dingtalk_app_key = "test-app-key"
            mock_settings.dingtalk_app_secret = "test-secret"
            mock_settings.dingtalk_redirect_uri = "https://example.com/callback"
            r = await client.get(f"{BASE}/auth/dingtalk/config")
            assert r.status_code == 200
            data = r.json()
            assert data["enabled"] is True
            assert data["app_key"] == "test-app-key"
            assert data["redirect_uri"] == "https://example.com/callback"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 二、钉钉登录（自动注册 + 已有用户）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDingtalkLogin:
    @pytest.mark.anyio
    async def test_login_not_configured(self, client: AsyncClient):
        """未配置钉钉时返回 501。"""
        r = await client.post(f"{BASE}/auth/dingtalk", json={"auth_code": "test"})
        assert r.status_code == 501

    @pytest.mark.anyio
    async def test_login_auto_register(self, client: AsyncClient):
        """首次钉钉登录自动注册新用户并返回 JWT。"""
        with (
            patch("app.services.auth_service.settings") as mock_s,
            _mock_exchange() as _,
            _mock_user_info() as _,
        ):
            mock_s.dingtalk_app_key = "key"
            mock_s.dingtalk_app_secret = "secret"
            mock_s.dingtalk_auto_register = True
            mock_s.jwt_secret = "dev-secret-change-in-production"
            mock_s.jwt_algorithm = "HS256"
            mock_s.jwt_access_token_expire_minutes = 30
            mock_s.jwt_refresh_token_expire_days = 7

            r = await client.post(
                f"{BASE}/auth/dingtalk",
                json={"auth_code": "valid-code"},
            )
            assert r.status_code == 200, r.text
            data = r.json()
            assert "access_token" in data
            assert "refresh_token" in data

    @pytest.mark.anyio
    async def test_login_existing_user(self, client: AsyncClient):
        """已绑定的钉钉用户直接登录，不重复创建。"""
        with (
            patch("app.services.auth_service.settings") as mock_s,
            _mock_exchange() as _,
            _mock_user_info() as _,
        ):
            mock_s.dingtalk_app_key = "key"
            mock_s.dingtalk_app_secret = "secret"
            mock_s.dingtalk_auto_register = True
            mock_s.jwt_secret = "dev-secret-change-in-production"
            mock_s.jwt_algorithm = "HS256"
            mock_s.jwt_access_token_expire_minutes = 30
            mock_s.jwt_refresh_token_expire_days = 7

            # 第一次：自动注册
            r1 = await client.post(
                f"{BASE}/auth/dingtalk",
                json={"auth_code": "code-1"},
            )
            assert r1.status_code == 200

            # 第二次：同一 unionId，直接登录
            r2 = await client.post(
                f"{BASE}/auth/dingtalk",
                json={"auth_code": "code-2"},
            )
            assert r2.status_code == 200

    @pytest.mark.anyio
    async def test_login_auto_register_disabled(self, client: AsyncClient):
        """auto_register=false 时未绑定用户返回 403。"""
        with (
            patch("app.services.auth_service.settings") as mock_s,
            _mock_exchange() as _,
            _mock_user_info(return_value=MOCK_DT_USER_2) as _,
        ):
            mock_s.dingtalk_app_key = "key"
            mock_s.dingtalk_app_secret = "secret"
            mock_s.dingtalk_auto_register = False

            r = await client.post(
                f"{BASE}/auth/dingtalk",
                json={"auth_code": "code-no-reg"},
            )
            assert r.status_code == 403
            assert "not linked to a local user" in r.json()["detail"].lower()

    @pytest.mark.anyio
    async def test_auto_registered_user_can_set_initial_password_without_old_password(
        self,
        client: AsyncClient,
    ):
        unique = uuid.uuid4().hex[:8]
        dt_user = {
            "nick": f"钉钉用户{unique}",
            "openId": f"dt-open-{unique}",
            "unionId": f"dt-union-{unique}",
            "email": f"dt-{unique}@example.com",
        }

        with (
            patch("app.services.auth_service.settings") as mock_s,
            _mock_exchange() as _,
            _mock_user_info(return_value=dt_user) as _,
        ):
            mock_s.dingtalk_app_key = "key"
            mock_s.dingtalk_app_secret = "secret"
            mock_s.dingtalk_auto_register = True
            mock_s.jwt_secret = "dev-secret-change-in-production"
            mock_s.jwt_algorithm = "HS256"
            mock_s.jwt_access_token_expire_minutes = 30
            mock_s.jwt_refresh_token_expire_days = 7

            login_response = await client.post(
                f"{BASE}/auth/dingtalk",
                json={"auth_code": f"code-{unique}"},
            )
            assert login_response.status_code == 200, login_response.text
            access_token = login_response.json()["access_token"]
            headers = {"Authorization": f"Bearer {access_token}"}

            me_response = await client.get(f"{BASE}/auth/me", headers=headers)
            assert me_response.status_code == 200, me_response.text
            me = me_response.json()
            assert me["has_password"] is False

            set_password_response = await client.put(
                f"{BASE}/users/me/password",
                headers=headers,
                json={"new_password": "dtInitPass123"},
            )
            assert set_password_response.status_code == 204, set_password_response.text

            me_after_response = await client.get(f"{BASE}/auth/me", headers=headers)
            assert me_after_response.status_code == 200, me_after_response.text
            assert me_after_response.json()["has_password"] is True

            password_login_response = await client.post(
                f"{BASE}/auth/login",
                json={"username": me["username"], "password": "dtInitPass123"},
            )
            assert password_login_response.status_code == 200, password_login_response.text


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 三、绑定 / 解绑
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDingtalkBind:
    @pytest.mark.anyio
    async def test_bind_requires_auth(self, client: AsyncClient):
        """绑定接口需要登录。"""
        r = await client.post(
            f"{BASE}/auth/dingtalk/bind",
            json={"auth_code": "test"},
        )
        assert r.status_code == 401

    @pytest.mark.anyio
    async def test_unbind_requires_auth(self, client: AsyncClient):
        """解绑接口需要登录。"""
        r = await client.delete(f"{BASE}/auth/dingtalk/bind")
        assert r.status_code == 401

    @pytest.mark.anyio
    async def test_unbind_requires_password(
        self,
        client: AsyncClient,
        auth_headers: dict,
    ):
        """有密码的用户解绑不报错（即使未绑定也只是清空字段）。"""
        r = await client.delete(
            f"{BASE}/auth/dingtalk/bind",
            headers=auth_headers,
        )
        # superadmin 有密码，所以不会报 "请先设置密码"
        assert r.status_code == 200


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 四、服务层单元测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDingtalkService:
    def test_dingtalk_service_module_importable(self):
        """dingtalk_service 模块可导入。"""
        from app.services.dingtalk_service import exchange_auth_code, get_user_info
        assert callable(exchange_auth_code)
        assert callable(get_user_info)

    def test_ensure_configured_raises_when_empty(self):
        """未配置时 _ensure_configured 抛出 501。"""
        from fastapi import HTTPException
        from app.services.dingtalk_service import _ensure_configured

        with patch("app.services.dingtalk_service.settings") as mock_s:
            mock_s.dingtalk_app_key = ""
            mock_s.dingtalk_app_secret = ""
            with pytest.raises(HTTPException) as exc_info:
                _ensure_configured()
            assert exc_info.value.status_code == 501


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 五、用户服务辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestUserServiceDingtalk:
    def test_user_service_dingtalk_imports(self):
        """user_service 新增的钉钉辅助函数可导入。"""
        from app.services.user_service import (
            find_user_by_dingtalk_union_id,
            create_user_from_dingtalk,
            bind_dingtalk,
            unbind_dingtalk,
        )
        assert callable(find_user_by_dingtalk_union_id)
        assert callable(create_user_from_dingtalk)
        assert callable(bind_dingtalk)
        assert callable(unbind_dingtalk)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 六、Schema 验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDingtalkSchemas:
    def test_dingtalk_login_request(self):
        from app.schemas.auth import DingtalkLoginRequest
        req = DingtalkLoginRequest(auth_code="abc123")
        assert req.auth_code == "abc123"

    def test_dingtalk_bind_request(self):
        from app.schemas.auth import DingtalkBindRequest
        req = DingtalkBindRequest(auth_code="xyz")
        assert req.auth_code == "xyz"

    def test_dingtalk_config_response(self):
        from app.schemas.auth import DingtalkConfigResponse
        cfg = DingtalkConfigResponse(enabled=True, app_key="k", redirect_uri="https://x.com/cb")
        assert cfg.enabled is True

    def test_dingtalk_config_response_defaults(self):
        from app.schemas.auth import DingtalkConfigResponse
        cfg = DingtalkConfigResponse(enabled=False)
        assert cfg.app_key == ""
        assert cfg.redirect_uri == ""

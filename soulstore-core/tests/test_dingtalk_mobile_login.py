from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.database import async_session
from app.models.user import User
from app.services.org_dingtalk_service import ResolvedDingtalkLoginConfig

BASE = "/api/v1"
UNIFIED_CALLBACK_URL = "https://soul.example.com/login/callback"


def make_runtime_config() -> ResolvedDingtalkLoginConfig:
    return ResolvedDingtalkLoginConfig(
        org_id=None,
        app_key="mobile-app-key",
        app_secret="mobile-app-secret",
        redirect_uri=UNIFIED_CALLBACK_URL,
        login_policy="auto_create_within_org",
        source="env",
    )


async def get_admin_user_id():
    async with async_session() as session:
        result = await session.execute(select(User.id).where(User.username == "admin"))
        return result.scalar_one()


@pytest.mark.anyio
async def test_mobile_dingtalk_start_returns_auth_url(client: AsyncClient):
    with patch(
        "app.services.dingtalk_mobile_login_service.resolve_runtime_login_config",
        new=AsyncMock(return_value=make_runtime_config()),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/mobile/start",
            json={},
        )

    assert start_response.status_code == 200, start_response.text
    start_data = start_response.json()
    assert start_data["app_key"] == "mobile-app-key"
    assert start_data["redirect_uri"] == UNIFIED_CALLBACK_URL
    assert start_data["state"].startswith("soulstore-mobile:")
    assert start_data["redirect"] == "soulmobile://auth/dingtalk"
    assert start_data["auth_url"].startswith("https://login.dingtalk.com/oauth2/auth?")

    parsed_url = urlparse(start_data["auth_url"])
    params = parse_qs(parsed_url.query)
    assert params["client_id"] == ["mobile-app-key"]
    assert params["redirect_uri"] == [UNIFIED_CALLBACK_URL]
    assert params["scope"] == ["openid"]
    assert params["response_type"] == ["code"]
    assert params["state"] == [start_data["state"]]
    assert params["prompt"] == ["consent"]


@pytest.mark.anyio
async def test_mobile_dingtalk_exchange_completes_login(client: AsyncClient):
    admin_user_id = await get_admin_user_id()

    with (
        patch(
            "app.services.dingtalk_mobile_login_service.resolve_runtime_login_config",
            new=AsyncMock(return_value=make_runtime_config()),
        ),
        patch(
            "app.services.dingtalk_mobile_login_service.authenticate_dingtalk_user",
            new=AsyncMock(return_value=SimpleNamespace(id=admin_user_id)),
        ),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/mobile/start",
            json={},
        )
        assert start_response.status_code == 200, start_response.text
        start_data = start_response.json()

        exchange_response = await client.post(
            f"{BASE}/auth/dingtalk/mobile/exchange",
            json={
                "auth_code": "mobile-auth-code",
                "state": start_data["state"],
            },
        )

    assert exchange_response.status_code == 200, exchange_response.text
    exchange_data = exchange_response.json()
    assert exchange_data["access_token"]
    assert exchange_data["refresh_token"]

    duplicate_response = await client.post(
        f"{BASE}/auth/dingtalk/mobile/exchange",
        json={
            "auth_code": "mobile-auth-code",
            "state": start_data["state"],
        },
    )
    assert duplicate_response.status_code == 409, duplicate_response.text
    assert "already consumed" in duplicate_response.json()["detail"].lower()

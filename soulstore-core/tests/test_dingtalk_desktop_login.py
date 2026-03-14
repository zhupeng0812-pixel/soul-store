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
        app_key="desktop-app-key",
        app_secret="desktop-app-secret",
        redirect_uri=UNIFIED_CALLBACK_URL,
        login_policy="auto_create_within_org",
        source="env",
    )


async def get_admin_user_id():
    async with async_session() as session:
        result = await session.execute(select(User.id).where(User.username == "admin"))
        return result.scalar_one()


@pytest.mark.anyio
async def test_desktop_dingtalk_start_and_status(client: AsyncClient):
    with patch(
        "app.services.dingtalk_desktop_login_service.resolve_runtime_login_config",
        new=AsyncMock(return_value=make_runtime_config()),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/desktop/start",
            json={"redirect": "/desktop/workspaces"},
        )

    assert start_response.status_code == 200, start_response.text
    start_data = start_response.json()
    assert start_data["app_key"] == "desktop-app-key"
    assert start_data["redirect_uri"] == UNIFIED_CALLBACK_URL
    assert start_data["state"].startswith("soulstore-desktop:")
    assert start_data["poll_token"]
    parsed_auth_url = urlparse(start_data["auth_url"])
    params = parse_qs(parsed_auth_url.query)
    assert params["redirect_uri"] == [UNIFIED_CALLBACK_URL]
    assert params["state"] == [start_data["state"]]

    status_response = await client.get(
        f"{BASE}/auth/dingtalk/desktop/status",
        params={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert status_response.status_code == 200, status_response.text
    assert status_response.json()["status"] == "pending"


@pytest.mark.anyio
async def test_desktop_dingtalk_complete_and_exchange(client: AsyncClient):
    admin_user_id = await get_admin_user_id()

    with (
        patch(
            "app.services.dingtalk_desktop_login_service.resolve_runtime_login_config",
            new=AsyncMock(return_value=make_runtime_config()),
        ),
        patch(
            "app.services.dingtalk_desktop_login_service.authenticate_dingtalk_user",
            new=AsyncMock(return_value=SimpleNamespace(id=admin_user_id)),
        ),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/desktop/start",
            json={"redirect": "/desktop/workspaces"},
        )
        assert start_response.status_code == 200, start_response.text
        start_data = start_response.json()

        complete_response = await client.post(
            f"{BASE}/auth/dingtalk/desktop/complete",
            json={
                "auth_code": "desktop-auth-code",
                "state": start_data["state"],
            },
        )
        assert complete_response.status_code == 200, complete_response.text
        assert complete_response.json()["status"] == "authorized"

    status_response = await client.get(
        f"{BASE}/auth/dingtalk/desktop/status",
        params={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert status_response.status_code == 200, status_response.text
    assert status_response.json()["status"] == "authorized"

    exchange_response = await client.post(
        f"{BASE}/auth/dingtalk/desktop/exchange",
        json={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert exchange_response.status_code == 200, exchange_response.text
    exchange_data = exchange_response.json()
    assert exchange_data["access_token"]
    assert exchange_data["refresh_token"]

    final_status_response = await client.get(
        f"{BASE}/auth/dingtalk/desktop/status",
        params={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert final_status_response.status_code == 200, final_status_response.text
    assert final_status_response.json()["status"] == "exchanged"


@pytest.mark.anyio
async def test_desktop_dingtalk_callback_marks_transaction_authorized(client: AsyncClient):
    admin_user_id = await get_admin_user_id()

    with (
        patch(
            "app.services.dingtalk_desktop_login_service.resolve_runtime_login_config",
            new=AsyncMock(return_value=make_runtime_config()),
        ),
        patch(
            "app.services.dingtalk_desktop_login_service.authenticate_dingtalk_user",
            new=AsyncMock(return_value=SimpleNamespace(id=admin_user_id)),
        ),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/desktop/start",
            json={"redirect": "/desktop/workspaces"},
        )
        assert start_response.status_code == 200, start_response.text
        start_data = start_response.json()

        callback_response = await client.get(
            f"{BASE}/auth/dingtalk/desktop/callback",
            params={
                "code": "desktop-auth-code",
                "state": start_data["state"],
            },
        )
        assert callback_response.status_code == 200, callback_response.text
        assert "桌面端授权已确认" in callback_response.text

    status_response = await client.get(
        f"{BASE}/auth/dingtalk/desktop/status",
        params={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert status_response.status_code == 200, status_response.text
    assert status_response.json()["status"] == "authorized"


@pytest.mark.anyio
async def test_desktop_dingtalk_exchange_requires_authorization(client: AsyncClient):
    with patch(
        "app.services.dingtalk_desktop_login_service.resolve_runtime_login_config",
        new=AsyncMock(return_value=make_runtime_config()),
    ):
        start_response = await client.post(
            f"{BASE}/auth/dingtalk/desktop/start",
            json={"redirect": "/desktop/workspaces"},
        )
        assert start_response.status_code == 200, start_response.text
        start_data = start_response.json()

    exchange_response = await client.post(
        f"{BASE}/auth/dingtalk/desktop/exchange",
        json={
            "login_id": start_data["login_id"],
            "poll_token": start_data["poll_token"],
        },
    )
    assert exchange_response.status_code == 409, exchange_response.text
    assert "not authorized" in exchange_response.json()["detail"].lower()

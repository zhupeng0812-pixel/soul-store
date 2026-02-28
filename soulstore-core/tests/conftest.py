"""
API 测试 fixtures。
运行前请确保：1) PostgreSQL 已启动  2) 已执行 alembic upgrade head  3) 已执行 python -m seeds.seed
"""
import os

import pytest
from httpx import ASGITransport, AsyncClient

# 测试时使用 NullPool，避免 async 连接复用导致 "another operation in progress"
os.environ.setdefault("SOULSTORE_TEST", "1")

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        timeout=30.0,
    ) as ac:
        yield ac


@pytest.fixture
async def auth_headers(client: AsyncClient):
    """登录 superadmin，返回请求头。"""
    r = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    token = data["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def client_with_auth(client: AsyncClient, auth_headers: dict):
    """已带认证头的 client（通过 copy 默认 headers）。"""
    client.headers.update(auth_headers)
    yield client
    client.headers.pop("Authorization", None)

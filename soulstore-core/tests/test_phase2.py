"""
Phase 2 端到端测试：OpenClaw 实例 CRUD、Bridge WS、Chat API。

运行前：
  docker-compose up -d
  uv run alembic upgrade head
  uv run python -m seeds.seed
"""
import json
import uuid

import pytest
from httpx import AsyncClient

from tests.utils import response_items

BASE = "/api/v1"


# ── Shell 继承体系 & OpenClaw CRUD ───────────────────────────────


@pytest.mark.asyncio
async def test_create_generic_shell(client_with_auth: AsyncClient):
    """创建 generic 类型的壳。"""
    r = await client_with_auth.post(
        f"{BASE}/shells",
        json={"name": "test-generic-shell", "shell_type": "generic"},
    )
    assert r.status_code == 200
    data = response_items(r.json())
    assert data["shell_type"] == "generic"
    assert data["name"] == "test-generic-shell"


@pytest.mark.asyncio
async def test_list_shells_filter_by_type(client_with_auth: AsyncClient):
    """按 shell_type 过滤壳列表。"""
    await client_with_auth.post(
        f"{BASE}/shells",
        json={"name": "filter-test-generic", "shell_type": "generic"},
    )
    r = await client_with_auth.get(f"{BASE}/shells", params={"shell_type": "generic"})
    assert r.status_code == 200
    data = response_items(r.json())
    assert all(s["shell_type"] == "generic" for s in data)


@pytest.mark.asyncio
async def test_openclaw_instance_crud(client_with_auth: AsyncClient):
    """OpenClaw 实例完整 CRUD。"""
    # 先创建一个 ECS
    ecs_r = await client_with_auth.post(
        f"{BASE}/ecs",
        json={
            "name": "test-ecs-for-openclaw",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    assert ecs_r.status_code in (200, 201)
    ecs_id = ecs_r.json()["id"]

    # 创建 OpenClaw 实例
    r = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={
            "name": "test-openclaw-instance",
            "ecs_id": ecs_id,
            "model_provider": "anthropic",
            "model_name": "anthropic/claude-sonnet-4-20250514",
        },
    )
    assert r.status_code == 201
    instance = r.json()
    instance_id = instance["id"]
    assert instance["shell_type"] == "openclaw"
    assert instance["deploy_status"] == "pending"
    assert instance["bridge_token"] is not None
    assert instance["ecs_id"] == ecs_id

    # 列表
    r = await client_with_auth.get(f"{BASE}/shells/openclaw/list")
    assert r.status_code == 200
    ids = [i["id"] for i in response_items(r.json())]
    assert instance_id in ids

    # 详情
    r = await client_with_auth.get(f"{BASE}/shells/openclaw/{instance_id}")
    assert r.status_code == 200
    assert r.json()["id"] == instance_id

    # 更新
    r = await client_with_auth.put(
        f"{BASE}/shells/openclaw/{instance_id}",
        json={"name": "updated-openclaw-instance", "model_name": "anthropic/claude-sonnet-4-20250514"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "updated-openclaw-instance"

    # 通过 Shell 通用列表也能看到
    r = await client_with_auth.get(f"{BASE}/shells", params={"shell_type": "openclaw"})
    assert r.status_code == 200
    oc_shells = [s for s in response_items(r.json()) if s["id"] == instance_id]
    assert len(oc_shells) == 1
    assert oc_shells[0]["shell_type"] == "openclaw"

    # 删除
    r = await client_with_auth.delete(f"{BASE}/shells/{instance_id}")
    assert r.status_code == 204


# ── Bridge WS ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_bridge_ws_auth_failure(client_with_auth: AsyncClient):
    """Bridge WS 认证失败应返回 4001。"""
    from starlette.testclient import TestClient
    from app.main import app as fastapi_app

    with TestClient(fastapi_app) as tc:
        with tc.websocket_connect(f"{BASE}/bridge/ws") as ws:
            ws.send_json({
                "type": "req",
                "id": "connect",
                "method": "connect",
                "params": {"auth": {"token": "invalid-token-xxx"}},
            })
            resp = ws.receive_json()
            assert resp["ok"] is False
            assert resp["error"]["code"] == "AUTH_FAILED"


# ── Chat API ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_chat_send_offline_instance(client_with_auth: AsyncClient):
    """向离线实例发消息应返回 503。"""
    ecs_r = await client_with_auth.post(
        f"{BASE}/ecs",
        json={
            "name": "test-ecs-chat",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.2",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    ecs_id = ecs_r.json()["id"]

    inst_r = await client_with_auth.post(
        f"{BASE}/shells/openclaw",
        json={"name": "chat-test-instance", "ecs_id": ecs_id},
    )
    instance_id = inst_r.json()["id"]

    r = await client_with_auth.post(
        f"{BASE}/chat/send",
        json={"instance_id": instance_id, "message": "hello"},
    )
    assert r.status_code == 503

    # Cleanup
    await client_with_auth.delete(f"{BASE}/shells/{instance_id}")


@pytest.mark.asyncio
async def test_chat_messages_empty(client_with_auth: AsyncClient):
    """空 session 应返回空列表。"""
    r = await client_with_auth.get(
        f"{BASE}/chat/messages",
        params={
            "instance_id": str(uuid.uuid4()),
            "session_key": "nonexistent-session",
        },
    )
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.asyncio
async def test_chat_sessions_empty(client_with_auth: AsyncClient):
    """无消息的实例应返回空会话列表。"""
    r = await client_with_auth.get(
        f"{BASE}/chat/sessions",
        params={"instance_id": str(uuid.uuid4())},
    )
    assert r.status_code == 200
    assert r.json() == []

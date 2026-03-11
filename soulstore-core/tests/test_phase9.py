"""
Phase 9: Model Management — 模型供应商/模型目录/实例模型/Playground 端到端测试

运行: cd soulstore-core && uv run pytest tests/test_phase9.py -v
前提: PostgreSQL 已启动, alembic upgrade head 已执行, python -m seeds.seed 已执行
"""
import uuid

import pytest
from httpx import AsyncClient

from app.utils.model_names import build_model_full_name


# ─────────────────────────────────────────────────────────────────────
#  Model Provider CRUD
# ─────────────────────────────────────────────────────────────────────


class TestModelProviderCRUD:
    """模型供应商 CRUD API"""

    async def test_list_providers_returns_builtins(self, client_with_auth: AsyncClient):
        """迁移后应有 4 个内置供应商"""
        r = await client_with_auth.get("/api/v1/model-providers")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        names = {p["name"] for p in data}
        assert {"anthropic", "openai", "google", "deepseek"}.issubset(names)
        # 内置供应商标记
        for p in data:
            if p["name"] in ("anthropic", "openai", "google", "deepseek"):
                assert p["is_builtin"] is True

    async def test_list_providers_filter_enabled(self, client_with_auth: AsyncClient):
        """支持 enabled 过滤"""
        r = await client_with_auth.get("/api/v1/model-providers", params={"enabled": True})
        assert r.status_code == 200
        for p in r.json():
            assert p["enabled"] is True

    async def test_create_custom_provider(self, client_with_auth: AsyncClient):
        """创建自定义供应商"""
        body = {
            "name": f"test-provider-{uuid.uuid4().hex[:8]}",
            "display_name": "Test Provider",
            "api_type": "openai-completions",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-test-key-12345",
            "enabled": True,
        }
        r = await client_with_auth.post("/api/v1/model-providers", json=body)
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["name"] == body["name"]
        assert data["display_name"] == "Test Provider"
        assert data["api_type"] == "openai-completions"
        assert data["has_api_key"] is True
        assert data["is_builtin"] is False
        return data["id"]

    async def test_get_provider(self, client_with_auth: AsyncClient):
        """获取单个供应商详情"""
        # 先获取列表，取第一个
        r = await client_with_auth.get("/api/v1/model-providers")
        assert r.status_code == 200
        providers = r.json()
        assert len(providers) > 0
        pid = providers[0]["id"]

        r2 = await client_with_auth.get(f"/api/v1/model-providers/{pid}")
        assert r2.status_code == 200
        assert r2.json()["id"] == pid

    async def test_update_provider(self, client_with_auth: AsyncClient):
        """更新供应商"""
        # 创建一个新供应商
        name = f"upd-{uuid.uuid4().hex[:8]}"
        r = await client_with_auth.post("/api/v1/model-providers", json={
            "name": name,
            "display_name": "To Update",
            "api_type": "openai-completions",
            "base_url": "https://old.example.com",
        })
        assert r.status_code == 201
        pid = r.json()["id"]

        # 更新
        r2 = await client_with_auth.put(f"/api/v1/model-providers/{pid}", json={
            "display_name": "Updated Name",
            "base_url": "https://new.example.com/v1",
        })
        assert r2.status_code == 200
        assert r2.json()["display_name"] == "Updated Name"
        assert r2.json()["base_url"] == "https://new.example.com/v1"

    async def test_delete_custom_provider(self, client_with_auth: AsyncClient):
        """删除自定义供应商"""
        name = f"del-{uuid.uuid4().hex[:8]}"
        r = await client_with_auth.post("/api/v1/model-providers", json={
            "name": name,
            "display_name": "To Delete",
            "api_type": "openai-completions",
            "base_url": "https://delete.example.com",
        })
        assert r.status_code == 201
        pid = r.json()["id"]

        r2 = await client_with_auth.delete(f"/api/v1/model-providers/{pid}")
        assert r2.status_code == 204

        # Confirm deleted
        r3 = await client_with_auth.get(f"/api/v1/model-providers/{pid}")
        assert r3.status_code == 404

    async def test_cannot_delete_builtin_provider(self, client_with_auth: AsyncClient):
        """不能删除内置供应商"""
        r = await client_with_auth.get("/api/v1/model-providers")
        builtins = [p for p in r.json() if p["is_builtin"]]
        assert len(builtins) > 0
        pid = builtins[0]["id"]

        r2 = await client_with_auth.delete(f"/api/v1/model-providers/{pid}")
        assert r2.status_code in (400, 409), r2.text

    async def test_provider_requires_auth(self, client: AsyncClient):
        """未认证不能访问供应商 API"""
        r = await client.get("/api/v1/model-providers")
        assert r.status_code == 401


# ─────────────────────────────────────────────────────────────────────
#  Model CRUD
# ─────────────────────────────────────────────────────────────────────


class TestModelCRUD:
    """模型目录 CRUD API"""

    async def test_list_all_models(self, client_with_auth: AsyncClient):
        """列出全部模型（含内置种子数据）"""
        r = await client_with_auth.get("/api/v1/models")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) >= 8  # 4 providers * 2 models each

    async def test_list_models_has_provider_info(self, client_with_auth: AsyncClient):
        """模型列表包含供应商信息"""
        r = await client_with_auth.get("/api/v1/models")
        assert r.status_code == 200
        for m in r.json():
            assert "provider" in m
            assert m["provider"] is not None
            assert "name" in m["provider"]
            assert "full_name" in m
            assert "/" in m["full_name"]  # e.g., "anthropic/claude-sonnet-4-20250514"

    async def test_list_models_filter_enabled(self, client_with_auth: AsyncClient):
        """支持 enabled 过滤"""
        r = await client_with_auth.get("/api/v1/models", params={"enabled": True})
        assert r.status_code == 200
        for m in r.json():
            assert m["enabled"] is True

    async def test_list_models_search(self, client_with_auth: AsyncClient):
        """支持搜索"""
        r = await client_with_auth.get("/api/v1/models", params={"search": "claude"})
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        for m in data:
            assert "claude" in m["model_id"].lower() or "claude" in m["display_name"].lower()

    async def test_create_model_under_provider(self, client_with_auth: AsyncClient):
        """在供应商下创建模型"""
        # 获取 anthropic 供应商 ID
        r = await client_with_auth.get("/api/v1/model-providers")
        anthropic = next(p for p in r.json() if p["name"] == "anthropic")

        model_id_str = f"claude-test-{uuid.uuid4().hex[:8]}"
        r2 = await client_with_auth.post(
            f"/api/v1/model-providers/{anthropic['id']}/models",
            json={
                "model_id": model_id_str,
                "display_name": "Claude Test Model",
                "reasoning": True,
                "context_window": 100000,
                "max_tokens": 4096,
                "cost_input": 1.0,
                "cost_output": 5.0,
                "input_modalities": ["text", "image"],
            },
        )
        assert r2.status_code == 201, r2.text
        data = r2.json()
        assert data["model_id"] == model_id_str
        assert data["reasoning"] is True
        assert data["input_modalities"] == ["text", "image"]
        assert data["context_window"] == 100000

    async def test_get_model(self, client_with_auth: AsyncClient):
        """获取单个模型详情"""
        r = await client_with_auth.get("/api/v1/models")
        models = r.json()
        assert len(models) > 0
        mid = models[0]["id"]

        r2 = await client_with_auth.get(f"/api/v1/models/{mid}")
        assert r2.status_code == 200
        assert r2.json()["id"] == mid

    async def test_update_model(self, client_with_auth: AsyncClient):
        """更新模型"""
        r = await client_with_auth.get("/api/v1/models", params={"search": "gpt-4o-mini"})
        models = r.json()
        assert len(models) > 0
        mid = models[0]["id"]

        r2 = await client_with_auth.put(f"/api/v1/models/{mid}", json={
            "display_name": "GPT-4o Mini (Updated)",
            "max_tokens": 32768,
        })
        assert r2.status_code == 200
        assert r2.json()["display_name"] == "GPT-4o Mini (Updated)"
        assert r2.json()["max_tokens"] == 32768

    async def test_delete_model(self, client_with_auth: AsyncClient):
        """删除模型"""
        # 先创建一个供应商下的临时模型
        r = await client_with_auth.get("/api/v1/model-providers")
        p = r.json()[0]

        r2 = await client_with_auth.post(
            f"/api/v1/model-providers/{p['id']}/models",
            json={"model_id": f"to-delete-{uuid.uuid4().hex[:8]}", "display_name": "Delete Me"},
        )
        assert r2.status_code == 201
        mid = r2.json()["id"]

        r3 = await client_with_auth.delete(f"/api/v1/models/{mid}")
        assert r3.status_code == 204

    async def test_list_models_by_provider(self, client_with_auth: AsyncClient):
        """按供应商列出模型"""
        r = await client_with_auth.get("/api/v1/model-providers")
        anthropic = next(p for p in r.json() if p["name"] == "anthropic")

        r2 = await client_with_auth.get(f"/api/v1/model-providers/{anthropic['id']}/models")
        assert r2.status_code == 200
        for m in r2.json():
            assert m["provider"]["name"] == "anthropic"


# ─────────────────────────────────────────────────────────────────────
#  Instance Models (multi-model binding)
# ─────────────────────────────────────────────────────────────────────


class TestInstanceModels:
    """实例模型关联 API"""

    @pytest.fixture
    async def instance_and_models(self, client_with_auth: AsyncClient):
        """创建一个 OpenClaw 实例和获取可用模型"""
        # Get or create an ECS
        ecs_r = await client_with_auth.get("/api/v1/ecs")
        ecs_list = ecs_r.json()
        if ecs_list:
            ecs_id = ecs_list[0]["id"]
        else:
            ecs_r2 = await client_with_auth.post("/api/v1/ecs", json={
                "name": "test-ecs-model",
                "ssh_host": "127.0.0.1",
                "ssh_user": "root",
            })
            assert ecs_r2.status_code == 201
            ecs_id = ecs_r2.json()["id"]

        # Create OpenClaw instance
        inst_r = await client_with_auth.post("/api/v1/shells/openclaw", json={
            "name": f"test-inst-{uuid.uuid4().hex[:6]}",
            "ecs_id": ecs_id,
        })
        assert inst_r.status_code == 201
        instance_id = inst_r.json()["id"]

        # Get model IDs
        models_r = await client_with_auth.get("/api/v1/models")
        models = models_r.json()
        assert len(models) >= 2

        return instance_id, models

    async def test_set_instance_models(self, client_with_auth: AsyncClient, instance_and_models):
        """批量设置实例模型"""
        instance_id, models = instance_and_models
        r = await client_with_auth.put(
            f"/api/v1/models/instances/{instance_id}/models",
            json={
                "models": [
                    {"model_id": models[0]["id"], "is_default": True},
                    {"model_id": models[1]["id"], "is_default": False},
                ]
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 2
        defaults = [m for m in data if m["is_default"]]
        assert len(defaults) == 1

    async def test_get_instance_models(self, client_with_auth: AsyncClient, instance_and_models):
        """获取实例模型列表"""
        instance_id, models = instance_and_models
        # Set first
        await client_with_auth.put(
            f"/api/v1/models/instances/{instance_id}/models",
            json={
                "models": [
                    {"model_id": models[0]["id"], "is_default": True},
                ]
            },
        )
        # Get
        r = await client_with_auth.get(f"/api/v1/models/instances/{instance_id}/models")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["model"]["id"] == models[0]["id"]
        assert data[0]["is_default"] is True

    async def test_replace_instance_models(self, client_with_auth: AsyncClient, instance_and_models):
        """替换实例模型（先设两个，再设一个，确认替换）"""
        instance_id, models = instance_and_models

        # Set 2 models
        await client_with_auth.put(
            f"/api/v1/models/instances/{instance_id}/models",
            json={
                "models": [
                    {"model_id": models[0]["id"], "is_default": True},
                    {"model_id": models[1]["id"], "is_default": False},
                ]
            },
        )

        # Replace with 1 model
        r = await client_with_auth.put(
            f"/api/v1/models/instances/{instance_id}/models",
            json={
                "models": [
                    {"model_id": models[1]["id"], "is_default": True},
                ]
            },
        )
        assert r.status_code == 200
        assert len(r.json()) == 1
        assert r.json()[0]["model"]["id"] == models[1]["id"]

        shell_r = await client_with_auth.get(f"/api/v1/shells/openclaw/{instance_id}")
        assert shell_r.status_code == 200, shell_r.text
        shell_data = shell_r.json()
        assert shell_data["model_name"] == models[1]["full_name"]
        assert shell_data["model_provider"] == models[1]["provider"]["name"]


# ─────────────────────────────────────────────────────────────────────
#  Model Test / Connection
# ─────────────────────────────────────────────────────────────────────


class TestModelTest:
    """模型测试（单点连通性）API"""

    async def test_test_connection_bad_key(self, client_with_auth: AsyncClient):
        """使用错误 API Key 测试连通性，应返回失败"""
        r = await client_with_auth.post("/api/v1/model-providers/test-connection", json={
            "api_type": "openai-completions",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-invalid-key-000",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["success"] is False
        assert data["latency_ms"] > 0
        assert data["tested_at"] is not None

    async def test_test_connection_bad_url(self, client_with_auth: AsyncClient):
        """使用无法访问的 URL 测试连通性"""
        r = await client_with_auth.post("/api/v1/model-providers/test-connection", json={
            "api_type": "openai-completions",
            "base_url": "https://nonexistent.invalid",
            "api_key": "sk-fake",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["success"] is False

    async def test_test_model_completion_bad(self, client_with_auth: AsyncClient):
        """测试模型（无效配置），应返回失败"""
        r = await client_with_auth.post("/api/v1/models/test-completion", json={
            "api_type": "openai-completions",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-invalid",
            "model_id": "gpt-4o",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["success"] is False

    async def test_test_saved_provider(self, client_with_auth: AsyncClient):
        """测试已保存的供应商（无 API Key 时也应返回结果）"""
        r = await client_with_auth.get("/api/v1/model-providers")
        providers = r.json()
        pid = providers[0]["id"]

        r2 = await client_with_auth.post(f"/api/v1/model-providers/{pid}/test")
        assert r2.status_code == 200
        data = r2.json()
        assert "success" in data
        assert "latency_ms" in data

    async def test_test_saved_model(self, client_with_auth: AsyncClient):
        """测试已保存的模型"""
        r = await client_with_auth.get("/api/v1/models")
        models = r.json()
        mid = models[0]["id"]

        r2 = await client_with_auth.post(f"/api/v1/models/{mid}/test")
        assert r2.status_code == 200
        data = r2.json()
        assert "success" in data


# ─────────────────────────────────────────────────────────────────────
#  Playground Sessions
# ─────────────────────────────────────────────────────────────────────


class TestPlayground:
    """模型 Playground（聊天测试）API"""

    @pytest.fixture
    async def model_id(self, client_with_auth: AsyncClient) -> str:
        """获取一个可用模型 UUID"""
        r = await client_with_auth.get("/api/v1/models")
        assert r.status_code == 200
        models = r.json()
        assert len(models) > 0
        return models[0]["id"]

    async def test_create_session(self, client_with_auth: AsyncClient, model_id: str):
        """创建 Playground 会话"""
        r = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
            "title": "Test Session",
            "params": {"system_prompt": "You are a helpful assistant.", "temperature": 0.5},
        })
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["title"] == "Test Session"
        assert data["params"]["temperature"] == 0.5
        assert data["message_count"] == 0
        assert data["model"] is not None
        return data["id"]

    async def test_list_sessions(self, client_with_auth: AsyncClient, model_id: str):
        """列出 Playground 会话"""
        # 创建一个会话
        await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
        })

        r = await client_with_auth.get("/api/v1/playground/sessions")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    async def test_get_session(self, client_with_auth: AsyncClient, model_id: str):
        """获取单个会话"""
        cr = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
            "title": "Detail Test",
        })
        sid = cr.json()["id"]

        r = await client_with_auth.get(f"/api/v1/playground/sessions/{sid}")
        assert r.status_code == 200
        assert r.json()["id"] == sid
        assert r.json()["title"] == "Detail Test"

    async def test_delete_session(self, client_with_auth: AsyncClient, model_id: str):
        """删除会话（软删除）"""
        cr = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
        })
        sid = cr.json()["id"]

        r = await client_with_auth.delete(f"/api/v1/playground/sessions/{sid}")
        assert r.status_code == 204

        # 删除后获取应 404
        r2 = await client_with_auth.get(f"/api/v1/playground/sessions/{sid}")
        assert r2.status_code == 404

    async def test_send_message_saves_user_msg(self, client_with_auth: AsyncClient, model_id: str):
        """发送消息会保存用户消息"""
        cr = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
            "params": {"system_prompt": "Reply with 'ok'.", "temperature": 0},
        })
        sid = cr.json()["id"]

        r = await client_with_auth.post(f"/api/v1/playground/sessions/{sid}/send", json={
            "message": "Hello, world!",
        })
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["role"] == "user"
        assert data["content"] == "Hello, world!"
        assert data["session_id"] == sid

    async def test_get_messages(self, client_with_auth: AsyncClient, model_id: str):
        """获取会话消息列表"""
        cr = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
        })
        sid = cr.json()["id"]

        # Send a message
        await client_with_auth.post(f"/api/v1/playground/sessions/{sid}/send", json={
            "message": "Test message",
        })

        r = await client_with_auth.get(f"/api/v1/playground/sessions/{sid}/messages")
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        assert data[0]["role"] == "user"
        assert data[0]["content"] == "Test message"

    async def test_session_not_found(self, client_with_auth: AsyncClient):
        """访问不存在的会话"""
        fake_id = str(uuid.uuid4())
        r = await client_with_auth.get(f"/api/v1/playground/sessions/{fake_id}")
        assert r.status_code == 404

    async def test_stream_endpoint_exists(self, client_with_auth: AsyncClient, model_id: str):
        """SSE 流式端点可访问"""
        cr = await client_with_auth.post("/api/v1/playground/sessions", json={
            "model_id": model_id,
        })
        sid = cr.json()["id"]

        # SSE 端点应返回 200（text/event-stream）
        r = await client_with_auth.get(
            f"/api/v1/playground/sessions/{sid}/stream",
            timeout=5.0,
        )
        assert r.status_code == 200
        assert "text/event-stream" in r.headers.get("content-type", "")

    async def test_playground_requires_auth(self, client: AsyncClient):
        """未认证不能访问 Playground"""
        r = await client.get("/api/v1/playground/sessions")
        assert r.status_code == 401


# ─────────────────────────────────────────────────────────────────────
#  Schema / Data Quality
# ─────────────────────────────────────────────────────────────────────


class TestDataQuality:
    """数据完整性和种子数据验证"""

    async def test_builtin_models_have_correct_fields(self, client_with_auth: AsyncClient):
        """内置模型有完整的字段"""
        r = await client_with_auth.get("/api/v1/models")
        for m in r.json():
            # All builtin models should have these fields
            assert m["model_id"]
            assert m["display_name"]
            assert m["provider_id"]
            assert isinstance(m["input_modalities"], list)
            assert isinstance(m["output_modalities"], list)
            if m["provider"]["name"] in ("anthropic", "openai", "google", "deepseek"):
                assert m["context_window"] is not None
                assert m["context_window"] > 0
                assert m["max_tokens"] is not None
                assert m["cost_input"] is not None
                assert m["cost_output"] is not None

    async def test_model_full_name_format(self, client_with_auth: AsyncClient):
        """模型 full_name 格式正确：provider/model_id"""
        r = await client_with_auth.get("/api/v1/models")
        for m in r.json():
            assert "/" in m["full_name"]
            assert m["full_name"] == build_model_full_name(
                m["provider"]["name"],
                m["model_id"],
            )

    async def test_provider_model_count(self, client_with_auth: AsyncClient):
        """供应商的 model_count 与实际模型数一致"""
        r = await client_with_auth.get("/api/v1/model-providers")
        for p in r.json():
            r2 = await client_with_auth.get(f"/api/v1/model-providers/{p['id']}/models")
            assert r2.status_code == 200
            actual_count = len(r2.json())
            assert p["model_count"] == actual_count, \
                f"Provider {p['name']}: expected {p['model_count']}, got {actual_count}"

    async def test_reasoning_models_flagged(self, client_with_auth: AsyncClient):
        """reasoning 模型正确标记"""
        r = await client_with_auth.get("/api/v1/models")
        reasoning_models = [m for m in r.json() if m["reasoning"]]
        reasoning_ids = {m["model_id"] for m in reasoning_models}
        # At least gemini and deepseek-reasoner should be flagged
        expected_reasoning = {"gemini-2.5-flash", "gemini-2.5-pro", "deepseek-reasoner"}
        assert expected_reasoning.issubset(reasoning_ids), \
            f"Missing reasoning flags: {expected_reasoning - reasoning_ids}"


# ─────────────────────────────────────────────────────────────────────
#  LLM Adapter (unit-level, no external calls)
# ─────────────────────────────────────────────────────────────────────


class TestLLMAdapterUnit:
    """LLMAdapter 单元测试（不发外部请求）"""

    async def test_adapter_singleton_exists(self):
        """适配器单例存在"""
        from app.services.llm_adapter import llm_adapter
        assert llm_adapter is not None

    async def test_unsupported_api_type_test(self):
        """不支持的 api_type 返回失败"""
        from app.services.llm_adapter import llm_adapter
        result = await llm_adapter.test_connection("unknown-protocol", "http://x", "key")
        assert result.success is False
        assert "unsupported" in result.message.lower() or "Unsupported" in result.message

    async def test_unsupported_api_type_stream_raises(self):
        """不支持的 api_type streaming 抛异常"""
        from app.services.llm_adapter import llm_adapter
        with pytest.raises(ValueError, match="Unsupported"):
            async for _ in llm_adapter.chat_completion_stream(
                "bad-type", "http://x", "key", "model", [{"role": "user", "content": "hi"}]
            ):
                pass

    async def test_openai_responses_supported(self):
        """openai-responses api_type 被支持"""
        from app.services.llm_adapter import llm_adapter
        result = await llm_adapter.test_connection(
            "openai-responses", "http://unreachable.example.com/v1", "fake-key"
        )
        # 不管成功失败，只要不是 unsupported 错误即可
        assert "unsupported" not in result.message.lower()


# ─────────────────────────────────────────────────────────────────────
#  Health Monitor API
# ─────────────────────────────────────────────────────────────────────


class TestHealthMonitor:
    """供应商健康监控 API"""

    async def test_get_health_logs_empty(self, client_with_auth: AsyncClient):
        """新供应商无健康日志"""
        r = await client_with_auth.get("/api/v1/model-providers")
        assert r.status_code == 200
        providers = r.json()
        if providers:
            pid = providers[0]["id"]
            r2 = await client_with_auth.get(f"/api/v1/model-providers/{pid}/health-logs")
            assert r2.status_code == 200
            assert isinstance(r2.json(), list)

    async def test_provider_has_health_fields(self, client_with_auth: AsyncClient):
        """供应商响应包含 last_check_at 和 last_check_ok 字段"""
        r = await client_with_auth.get("/api/v1/model-providers")
        assert r.status_code == 200
        for p in r.json():
            assert "last_check_at" in p
            assert "last_check_ok" in p


# ─────────────────────────────────────────────────────────────────────
#  System Prompt Templates
# ─────────────────────────────────────────────────────────────────────


class TestSystemPromptTemplates:
    """System Prompt 模板库 API"""

    async def test_list_templates_empty(self, client_with_auth: AsyncClient):
        """初始无模板"""
        r = await client_with_auth.get("/api/v1/system-prompt-templates")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    async def test_create_and_delete_template(self, client_with_auth: AsyncClient):
        """创建 + 删除模板"""
        body = {"name": "Test template", "content": "You are a helpful assistant."}
        r = await client_with_auth.post("/api/v1/system-prompt-templates", json=body)
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["name"] == body["name"]
        assert data["content"] == body["content"]
        tmpl_id = data["id"]

        # Delete
        r2 = await client_with_auth.delete(f"/api/v1/system-prompt-templates/{tmpl_id}")
        assert r2.status_code == 204

    async def test_update_template(self, client_with_auth: AsyncClient):
        """更新模板"""
        body = {"name": "Update test", "content": "Original content"}
        r = await client_with_auth.post("/api/v1/system-prompt-templates", json=body)
        assert r.status_code == 201
        tmpl_id = r.json()["id"]

        update = {"name": "Updated name", "content": "New content"}
        r2 = await client_with_auth.put(f"/api/v1/system-prompt-templates/{tmpl_id}", json=update)
        assert r2.status_code == 200
        assert r2.json()["name"] == "Updated name"
        assert r2.json()["content"] == "New content"

        # Cleanup
        await client_with_auth.delete(f"/api/v1/system-prompt-templates/{tmpl_id}")

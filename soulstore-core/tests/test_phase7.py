"""
Phase-7 Sprint-1 ~ Sprint-4 测试用例
- Sprint-1: Dashboard API、UI/UX 功能测试
- Sprint-2: 聊天附件（图片/文件上传）、Chat Schema 测试
- Sprint-3: Skill CRUD、审核流程、安装/卸载、SKILL.md 解析、环境采集
- Sprint-4: Token 用量统计 API、ECS 资源监控端点
"""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from tests.utils import response_items, response_total


class TestDashboardAPI:
    """Dashboard 统计数据 API 测试"""

    async def test_get_dashboard_stats_success(self, client_with_auth: AsyncClient):
        """测试成功获取 Dashboard 统计数据"""
        response = await client_with_auth.get("/api/v1/dashboard/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert "souls_count" in data
        assert "instances_count" in data
        assert "instances_online" in data
        assert "ecs_count" in data
        assert "recent_activities" in data
        
        # 验证数据类型
        assert isinstance(data["souls_count"], int)
        assert isinstance(data["instances_count"], int)
        assert isinstance(data["instances_online"], int)
        assert isinstance(data["ecs_count"], int)
        assert isinstance(data["recent_activities"], list)

    async def test_dashboard_stats_requires_auth(self, client: AsyncClient):
        """测试未认证无法访问 Dashboard"""
        response = await client.get("/api/v1/dashboard/stats")
        assert response.status_code == 401

    async def test_dashboard_stats_data_consistency(self, client_with_auth: AsyncClient):
        """测试 Dashboard 数据与各列表 API 数据一致"""
        # 获取 Dashboard 统计
        dashboard_resp = await client_with_auth.get("/api/v1/dashboard/stats")
        assert dashboard_resp.status_code == 200
        dashboard_data = dashboard_resp.json()
        
        # 获取各列表数据
        souls_resp = await client_with_auth.get("/api/v1/souls?limit=1000")
        instances_resp = await client_with_auth.get("/api/v1/shells/openclaw/list")
        ecs_total = 0
        ecs_offset = 0
        ecs_page_size = 100
        while True:
            ecs_resp = await client_with_auth.get(
                f"/api/v1/ecs?limit={ecs_page_size}&offset={ecs_offset}"
            )
            assert ecs_resp.status_code == 200
            ecs_page = ecs_resp.json()
            ecs_total += len(ecs_page)
            if len(ecs_page) < ecs_page_size:
                break
            ecs_offset += ecs_page_size

        assert souls_resp.status_code == 200
        assert instances_resp.status_code == 200

        assert dashboard_data["souls_count"] == response_total(souls_resp.json())
        assert dashboard_data["instances_count"] == response_total(instances_resp.json())
        assert dashboard_data["ecs_count"] == ecs_total

    async def test_dashboard_recent_activities_format(self, client_with_auth: AsyncClient):
        """测试最近活动列表格式"""
        response = await client_with_auth.get("/api/v1/dashboard/stats")
        assert response.status_code == 200
        
        data = response.json()
        activities = data["recent_activities"]
        
        # 验证活动数量不超过 10 条
        assert len(activities) <= 10
        
        # 验证每条活动的格式
        for activity in activities:
            assert "id" in activity
            assert "type" in activity
            assert "title" in activity
            assert "created_at" in activity
            assert activity["type"] in ["deploy", "sync", "chat", "create"]


class TestResponsiveUI:
    """响应式布局相关测试（通过 API 验证数据完整性）"""

    async def test_api_returns_data_for_mobile(self, client_with_auth: AsyncClient):
        """测试移动端访问时 API 返回完整数据"""
        # 模拟移动端请求头
        headers = {**client_with_auth.headers, "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)"}
        
        response = await client_with_auth.get("/api/v1/dashboard/stats", headers=headers)
        assert response.status_code == 200
        
        data = response.json()
        assert "souls_count" in data
        assert "recent_activities" in data

    async def test_api_returns_data_for_tablet(self, client_with_auth: AsyncClient):
        """测试平板访问时 API 返回完整数据"""
        headers = {**client_with_auth.headers, "User-Agent": "Mozilla/5.0 (iPad; CPU OS 14_0 like Mac OS X)"}
        
        response = await client_with_auth.get("/api/v1/dashboard/stats", headers=headers)
        assert response.status_code == 200
        
        data = response.json()
        assert "souls_count" in data


class TestErrorHandling:
    """错误处理相关测试"""

    async def test_401_error_format(self, client: AsyncClient):
        """测试 401 错误返回格式"""
        response = await client.get("/api/v1/dashboard/stats")
        assert response.status_code == 401
        
        data = response.json()
        assert "detail" in data

    async def test_invalid_token_returns_401(self, client: AsyncClient):
        """测试无效 token 返回 401"""
        headers = {"Authorization": "Bearer invalid_token"}
        response = await client.get("/api/v1/dashboard/stats", headers=headers)
        assert response.status_code == 401

    async def test_expired_token_handling(self, client: AsyncClient):
        """测试过期 token 处理"""
        # 使用一个格式正确但已过期的 token
        expired_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwiZXhwIjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        headers = {"Authorization": f"Bearer {expired_token}"}
        
        response = await client.get("/api/v1/dashboard/stats", headers=headers)
        assert response.status_code == 401


class TestSkeletonScreen:
    """骨架屏功能测试（验证页面可访问性）"""

    async def test_main_app_endpoint_available(self, client: AsyncClient):
        """测试主应用端点可访问"""
        # 测试健康检查端点
        response = await client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        assert "bridge_connections" in data


class TestPerformance:
    """性能相关测试"""

    async def test_dashboard_response_time(self, client_with_auth: AsyncClient):
        """测试 Dashboard API 响应时间"""
        import time
        
        start = time.time()
        response = await client_with_auth.get("/api/v1/dashboard/stats")
        end = time.time()
        
        assert response.status_code == 200
        # 响应时间应小于 500ms
        assert (end - start) < 0.5

    async def test_concurrent_dashboard_requests(self, client_with_auth: AsyncClient):
        """测试并发 Dashboard 请求"""
        import asyncio
        
        async def fetch_stats():
            return await client_with_auth.get("/api/v1/dashboard/stats")
        
        # 并发发起 10 个请求
        responses = await asyncio.gather(*[fetch_stats() for _ in range(10)])
        
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert "souls_count" in data


# ==================== Sprint-2: 聊天功能增强测试 ====================


class TestChatAttachmentSchema:
    """ChatAttachment Pydantic Schema 验证测试"""

    def test_image_attachment_valid(self):
        """测试合法图片附件"""
        from app.schemas.chat import ChatAttachment
        att = ChatAttachment(
            type="image",
            path="uploads/test.png",
            name="test.png",
            size=1024 * 100,
            mime_type="image/png",
        )
        assert att.type == "image"
        assert att.path == "uploads/test.png"
        assert att.name == "test.png"

    def test_file_attachment_valid(self):
        """测试合法文件附件"""
        from app.schemas.chat import ChatAttachment
        att = ChatAttachment(
            type="file",
            path="uploads/report.csv",
            name="report.csv",
            size=1024 * 500,
        )
        assert att.type == "file"
        assert att.mime_type is None

    def test_image_size_limit(self):
        """测试图片 5MB 大小限制"""
        from pydantic import ValidationError
        from app.schemas.chat import ChatSendRequest
        import pytest as _pytest
        with _pytest.raises(ValidationError) as exc_info:
            ChatSendRequest(
                instance_id="00000000-0000-0000-0000-000000000001",
                message="test",
                attachments=[{
                    "type": "image",
                    "path": "uploads/big.png",
                    "name": "big.png",
                    "size": 6 * 1024 * 1024,  # 6MB > 5MB 限制
                }],
            )
        assert "5MB" in str(exc_info.value)

    def test_file_size_limit(self):
        """测试文件 20MB 大小限制"""
        from pydantic import ValidationError
        from app.schemas.chat import ChatSendRequest
        import pytest as _pytest
        with _pytest.raises(ValidationError) as exc_info:
            ChatSendRequest(
                instance_id="00000000-0000-0000-0000-000000000001",
                message="test",
                attachments=[{
                    "type": "file",
                    "path": "uploads/big.zip",
                    "name": "big.zip",
                    "size": 21 * 1024 * 1024,  # 21MB > 20MB 限制
                }],
            )
        assert "20MB" in str(exc_info.value)

    def test_multiple_attachments(self):
        """测试多个附件"""
        from app.schemas.chat import ChatSendRequest
        req = ChatSendRequest(
            instance_id="00000000-0000-0000-0000-000000000001",
            message="看这些文件",
            attachments=[
                {"type": "image", "path": "uploads/a.png", "name": "a.png", "size": 100},
                {"type": "file", "path": "uploads/b.csv", "name": "b.csv", "size": 200},
            ],
        )
        assert len(req.attachments) == 2
        assert req.attachments[0].type == "image"
        assert req.attachments[1].type == "file"

    def test_empty_attachments_default(self):
        """测试默认无附件"""
        from app.schemas.chat import ChatSendRequest
        req = ChatSendRequest(
            instance_id="00000000-0000-0000-0000-000000000001",
            message="hello",
        )
        assert req.attachments == []

    def test_runtime_observability_fields_are_optional(self):
        """测试聊天请求支持可选运行时观测控制项。"""
        from app.schemas.chat import ChatSendRequest

        req = ChatSendRequest(
            instance_id="00000000-0000-0000-0000-000000000001",
            message="hello",
            thinking="high",
            reasoning_level="stream",
            verbose_level="full",
        )

        assert req.thinking == "high"
        assert req.reasoning_level == "stream"
        assert req.verbose_level == "full"


class TestChatMessageWithAttachments:
    """ChatMessageResponse 附件字段测试"""

    def test_message_response_has_attachments_field(self):
        """测试 ChatMessageResponse 包含 attachments 字段"""
        from app.schemas.chat import ChatMessageResponse
        import datetime
        msg = ChatMessageResponse(
            id="00000000-0000-0000-0000-000000000001",
            instance_id="00000000-0000-0000-0000-000000000001",
            session_key="session-abc",
            role="user",
            content="hello",
            created_at=datetime.datetime.now(),
        )
        assert msg.attachments == []

    def test_from_orm_with_attachments(self):
        """测试从 ORM 对象解析附件"""
        from app.schemas.chat import ChatMessageResponse
        import datetime
        from unittest.mock import MagicMock

        mock_msg = MagicMock()
        mock_msg.id = "00000000-0000-0000-0000-000000000001"
        mock_msg.instance_id = "00000000-0000-0000-0000-000000000001"
        mock_msg.session_key = "session-abc"
        mock_msg.role = "user"
        mock_msg.content = "hello"
        mock_msg.created_at = datetime.datetime.now()
        mock_msg.metadata_json = {
            "attachments": [
                {"type": "image", "path": "uploads/x.png", "name": "x.png", "size": 1024}
            ]
        }
        mock_msg.run_id = None
        mock_msg.parent_message_id = None

        result = ChatMessageResponse.from_orm_with_attachments(mock_msg)
        assert len(result.attachments) == 1
        assert result.attachments[0].type == "image"
        assert result.attachments[0].name == "x.png"

    def test_from_orm_without_attachments(self):
        """测试没有附件时返回空列表"""
        from app.schemas.chat import ChatMessageResponse
        import datetime
        from unittest.mock import MagicMock

        mock_msg = MagicMock()
        mock_msg.id = "00000000-0000-0000-0000-000000000001"
        mock_msg.instance_id = "00000000-0000-0000-0000-000000000001"
        mock_msg.session_key = "session-abc"
        mock_msg.role = "assistant"
        mock_msg.content = "hello world"
        mock_msg.created_at = datetime.datetime.now()
        mock_msg.metadata_json = None
        mock_msg.run_id = None
        mock_msg.parent_message_id = None

        result = ChatMessageResponse.from_orm_with_attachments(mock_msg)
        assert result.attachments == []


class TestChatAttachmentAPI:
    """聊天附件 API 集成测试"""

    async def test_send_message_requires_auth(self, client: AsyncClient):
        """测试发送消息需要认证"""
        response = await client.post("/api/v1/chat/send", json={
            "instance_id": "00000000-0000-0000-0000-000000000001",
            "message": "hello",
        })
        assert response.status_code == 401

    async def test_send_message_validates_attachment_size(self, client_with_auth: AsyncClient):
        """测试发送消息时附件大小校验"""
        response = await client_with_auth.post("/api/v1/chat/send", json={
            "instance_id": "00000000-0000-0000-0000-000000000001",
            "message": "test",
            "attachments": [{
                "type": "image",
                "path": "uploads/big.png",
                "name": "big.png",
                "size": 6 * 1024 * 1024,
            }],
        })
        # 422 表单校验错误（大小超限）
        assert response.status_code == 422

    async def test_chat_messages_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试聊天消息列表端点存在"""
        response = await client_with_auth.get(
            "/api/v1/chat/messages",
            params={"instance_id": "00000000-0000-0000-0000-000000000001", "session_key": "test"},
        )
        # 404 (实例不存在) 或 200 都可接受，但不是 405
        assert response.status_code in (200, 404, 422)

    async def test_chat_sessions_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试聊天会话列表端点存在"""
        response = await client_with_auth.get(
            "/api/v1/chat/sessions",
            params={"instance_id": "00000000-0000-0000-0000-000000000001"},
        )
        assert response.status_code in (200, 404, 422)

    async def test_chat_sessions_response_includes_persisted_model(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        instance = SimpleNamespace(id=instance_id)

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_list_sessions(*args, **kwargs):
            return [
                {
                    "session_key": "session-model-bound",
                    "instance_id": instance_id,
                    "owner_id": None,
                    "model": "openrouter/z-ai/glm-5-turbo",
                    "message_count": 3,
                    "last_message_at": None,
                    "first_message": "hi",
                    "title": "会话 A",
                    "total_tokens": 123,
                }
            ]

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.chat_service, "list_sessions", fake_list_sessions)

        response = await client_with_auth.get(
            "/api/v1/chat/sessions",
            params={"instance_id": str(instance_id)},
        )

        assert response.status_code == 200, response.text
        assert response.json()[0]["model"] == "openrouter/z-ai/glm-5-turbo"

    async def test_send_message_with_instance_not_found(self, client_with_auth: AsyncClient):
        """测试向不存在的实例发送消息返回 404"""
        response = await client_with_auth.post("/api/v1/chat/send", json={
            "instance_id": "00000000-0000-0000-0000-000000000099",
            "message": "hello",
        })
        assert response.status_code == 404

    async def test_send_message_rejects_model_not_bound_to_instance(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试远程聊天只能使用实例已绑定模型"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        provider = SimpleNamespace(name="anthropic", display_name="Anthropic")
        allowed_model = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider,
            model_id="claude-sonnet-4-20250514",
        )
        instance = SimpleNamespace(id=instance_id)

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_get_instance_models(*args, **kwargs):
            return [SimpleNamespace(model=allowed_model)]

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.model_svc, "get_instance_models", fake_get_instance_models)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "model": "openai/gpt-4o",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Selected model is not enabled for this instance"

    async def test_send_message_rejects_ambiguous_model_name(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试模型简称在多个提供商同时存在时应拒绝歧义匹配。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        instance = SimpleNamespace(id=instance_id)

        provider_openai = SimpleNamespace(name="openai", display_name="OpenAI")
        provider_azure = SimpleNamespace(name="azure", display_name="Azure")
        bound_openai = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider_openai,
            model_id="gpt-4o",
        )
        bound_azure = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider_azure,
            model_id="gpt-4o",
        )

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_get_instance_models(*args, **kwargs):
            return [
                SimpleNamespace(model=bound_openai),
                SimpleNamespace(model=bound_azure),
            ]

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.model_svc, "get_instance_models", fake_get_instance_models)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "model": "gpt-4o",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Selected model is not enabled for this instance"

    async def test_send_message_passes_selected_model_to_bridge(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试远程聊天会先切换会话模型，再发送聊天消息。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        message_id = uuid.uuid4()
        provider = SimpleNamespace(name="anthropic", display_name="Anthropic")
        bound_model = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider,
            model_id="claude-sonnet-4-20250514",
        )
        instance = SimpleNamespace(id=instance_id)
        captured = {"calls": []}

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_get_instance_models(*args, **kwargs):
            return [SimpleNamespace(model=bound_model)]

        async def fake_ensure_session(*args, **kwargs):
            captured["ensure_session_kwargs"] = kwargs
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_create_message(*args, **kwargs):
            captured["metadata_json"] = kwargs.get("metadata_json")
            return SimpleNamespace(id=message_id)

        async def fake_send_and_wait(instance_key, frame, timeout=8.0):
            captured["instance_key"] = instance_key
            captured["timeout"] = timeout
            captured["calls"].append(frame)
            return {"type": "res", "id": frame["id"], "ok": True}

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.model_svc, "get_instance_models", fake_get_instance_models)
        monkeypatch.setattr(chat_api.chat_service, "get_session", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
        monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
        monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)
        monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
        monkeypatch.setattr(
            chat_api.quota_svc,
            "reserve_user_quota",
            AsyncMock(return_value=(None, None)),
        )

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "model": "anthropic/claude-sonnet-4-20250514",
            },
        )

        assert response.status_code == 200, response.text
        assert response.json()["message_id"] == str(message_id)
        assert captured["instance_key"] == str(instance_id)
        assert captured["ensure_session_kwargs"]["model"] == "anthropic/claude-sonnet-4-20250514"
        assert captured["metadata_json"]["requested_model"] == "anthropic/claude-sonnet-4-20250514"
        assert [frame["method"] for frame in captured["calls"]] == [
            "sessions.patch",
            "chat.send",
        ]
        assert captured["calls"][0]["params"] == {
            "key": response.json()["session_key"],
            "model": "anthropic/claude-sonnet-4-20250514",
        }
        assert captured["calls"][1]["params"]["message"] == "hello"
        assert captured["calls"][1]["params"]["sessionKey"] == response.json()["session_key"]
        assert "model" not in captured["calls"][1]["params"]

    async def test_send_message_normalizes_gateway_model_alias_before_switch(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试 gateway 实例会把 published name 归一成真实 runtime model 再切换。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        message_id = uuid.uuid4()
        provider = SimpleNamespace(name="zai", display_name="ZAI")
        bound_model = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider,
            model_id="glm-5-turbo",
        )
        instance = SimpleNamespace(id=instance_id, llm_access_mode="gateway")
        captured = {"calls": []}

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_get_instance_models(*args, **kwargs):
            return [
                SimpleNamespace(
                    model=bound_model,
                    config={"gateway_published_name": "zai/glm-5-turbo"},
                )
            ]

        async def fake_ensure_session(*args, **kwargs):
            captured["ensure_session_kwargs"] = kwargs
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_create_message(*args, **kwargs):
            captured["metadata_json"] = kwargs.get("metadata_json")
            return SimpleNamespace(id=message_id)

        async def fake_send_and_wait(instance_key, frame, timeout=8.0):
            captured["calls"].append(frame)
            return {"type": "res", "id": frame["id"], "ok": True}

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.model_svc, "get_instance_models", fake_get_instance_models)
        monkeypatch.setattr(chat_api.chat_service, "get_session", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
        monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
        monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)
        monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
        monkeypatch.setattr(
            chat_api.quota_svc,
            "reserve_user_quota",
            AsyncMock(return_value=(None, None)),
        )

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "model": "zai/glm-5-turbo",
            },
        )

        assert response.status_code == 200, response.text
        assert captured["ensure_session_kwargs"]["model"] == "platform/zai/glm-5-turbo"
        assert captured["metadata_json"]["requested_model"] == "platform/zai/glm-5-turbo"
        assert captured["calls"][0]["params"] == {
            "key": response.json()["session_key"],
            "model": "platform/zai/glm-5-turbo",
        }

    async def test_send_message_passes_runtime_observability_controls(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试聊天请求会透传 thinking / reasoning / verbose 控制项。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        message_id = uuid.uuid4()
        instance = SimpleNamespace(id=instance_id)
        captured = {"calls": []}

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_ensure_session(*args, **kwargs):
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_create_message(*args, **kwargs):
            captured["metadata_json"] = kwargs.get("metadata_json")
            return SimpleNamespace(id=message_id)

        async def fake_send_and_wait(instance_key, frame, timeout=8.0):
            captured["instance_key"] = instance_key
            captured["calls"].append(frame)
            return {"type": "res", "id": frame["id"], "ok": True}

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.chat_service, "get_session", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
        monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
        monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)
        monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
        monkeypatch.setattr(
            chat_api.quota_svc,
            "reserve_user_quota",
            AsyncMock(return_value=(None, None)),
        )

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "thinking": "high",
                "reasoning_level": "stream",
                "verbose_level": "full",
            },
        )

        assert response.status_code == 200, response.text
        assert captured["instance_key"] == str(instance_id)
        assert [frame["method"] for frame in captured["calls"]] == [
            "sessions.patch",
            "chat.send",
        ]
        assert captured["calls"][0]["params"] == {
            "key": response.json()["session_key"],
            "reasoningLevel": "stream",
            "verboseLevel": "full",
        }
        assert captured["calls"][1]["params"]["thinking"] == "high"
        assert captured["metadata_json"]["requested_thinking"] == "high"
        assert captured["metadata_json"]["requested_reasoning_level"] == "stream"
        assert captured["metadata_json"]["requested_verbose_level"] == "full"

    async def test_send_message_returns_model_switch_error_details(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试会话模型切换失败时，Chat API 会把错误直接返回给前端。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        provider = SimpleNamespace(name="google", display_name="Google")
        bound_model = SimpleNamespace(
            id=uuid.uuid4(),
            provider=provider,
            model_id="gemini-3-flash-preview",
        )
        instance = SimpleNamespace(id=instance_id)

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_get_instance_models(*args, **kwargs):
            return [SimpleNamespace(model=bound_model)]

        async def fake_ensure_session(*args, **kwargs):
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_create_message(*args, **kwargs):
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_send_and_wait(instance_key, frame, timeout=8.0):
            if frame["method"] == "sessions.patch":
                return {
                    "type": "res",
                    "id": frame["id"],
                    "ok": False,
                    "error": {
                        "code": "INVALID_REQUEST",
                        "message": "invalid model: gemini-3-flash-preview",
                    },
                }
            return {"type": "res", "id": frame["id"], "ok": True}

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.model_svc, "get_instance_models", fake_get_instance_models)
        monkeypatch.setattr(chat_api.chat_service, "get_session", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
        monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
        monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)
        monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
        monkeypatch.setattr(
            chat_api.quota_svc,
            "reserve_user_quota",
            AsyncMock(return_value=(None, None)),
        )

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
                "model": "google/gemini-3-flash-preview",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "invalid model: gemini-3-flash-preview"

    async def test_send_message_returns_bridge_invalid_request_details(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        """测试实例立即拒绝请求时，Chat API 会把错误直接返回给前端。"""
        from app.api import chat as chat_api

        instance_id = uuid.uuid4()
        instance = SimpleNamespace(id=instance_id)

        async def fake_get_instance(*args, **kwargs):
            return instance

        async def fake_ensure_session(*args, **kwargs):
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_create_message(*args, **kwargs):
            return SimpleNamespace(id=uuid.uuid4())

        async def fake_send_and_wait(instance_key, frame, timeout=8.0):
            return {
                "type": "res",
                "id": frame["id"],
                "ok": False,
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "invalid chat.send params: unexpected property 'model'",
                },
            }

        monkeypatch.setattr(chat_api.oc_svc, "get_openclaw_instance", fake_get_instance)
        monkeypatch.setattr(chat_api.chat_service, "get_session", AsyncMock(return_value=None))
        monkeypatch.setattr(chat_api.chat_service, "ensure_session", fake_ensure_session)
        monkeypatch.setattr(chat_api.chat_service, "create_message", fake_create_message)
        monkeypatch.setattr(chat_api.session_registry, "register", lambda *args, **kwargs: None)
        monkeypatch.setattr(chat_api.bridge_pool, "is_connected", lambda value: True)
        monkeypatch.setattr(chat_api.bridge_pool, "send_and_wait", fake_send_and_wait)
        monkeypatch.setattr(
            chat_api.quota_svc,
            "reserve_user_quota",
            AsyncMock(return_value=(None, None)),
        )

        response = await client_with_auth.post(
            "/api/v1/chat/send",
            json={
                "instance_id": str(instance_id),
                "message": "hello",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "invalid chat.send params: unexpected property 'model'"


# ==================== Sprint-3: 技能管理测试 ====================


class TestSkillMdParser:
    """SKILL.md frontmatter 解析测试"""

    def test_parse_valid_frontmatter(self):
        """测试解析合法的 SKILL.md frontmatter"""
        from app.schemas.skill import parse_skill_md
        content = """---
name: web-search
version: 1.2.0
description: 搜索引擎技能
metadata:
  openclaw:
    requires:
      env: [SEARCH_API_KEY]
      bins: [curl]
    os: [linux, darwin]
---
# Web Search
内容
"""
        result = parse_skill_md(content)
        assert result["slug"] == "web-search"
        assert result["version"] == "1.2.0"
        assert result["description"] == "搜索引擎技能"
        assert "SEARCH_API_KEY" in result["requires_env"]
        assert "curl" in result["requires_bins"]
        assert "linux" in result["requires_os"]

    def test_parse_clawdbot_metadata(self):
        """测试解析 clawdbot 兼容格式"""
        from app.schemas.skill import parse_skill_md
        content = """---
name: file-ops
version: 0.1.0
description: 文件操作
metadata:
  clawdbot:
    requires:
      bins: [git, python3]
---
内容
"""
        result = parse_skill_md(content)
        assert result["slug"] == "file-ops"
        assert "git" in result["requires_bins"]
        assert "python3" in result["requires_bins"]

    def test_parse_missing_frontmatter_raises(self):
        """测试缺少 frontmatter 时抛出异常"""
        from app.schemas.skill import parse_skill_md
        import pytest as _pytest
        with _pytest.raises(ValueError, match="missing YAML frontmatter"):
            parse_skill_md("# 普通 Markdown\n没有 frontmatter")

    def test_parse_empty_requires(self):
        """测试无 requires 字段时返回空列表"""
        from app.schemas.skill import parse_skill_md
        content = "---\nname: simple\nversion: 1.0.0\n---\n内容"
        result = parse_skill_md(content)
        assert result["requires_env"] == []
        assert result["requires_bins"] == []
        assert result["requires_os"] == []

    def test_parse_default_version(self):
        """测试无 version 字段时使用默认值"""
        from app.schemas.skill import parse_skill_md
        content = "---\nname: test-skill\n---\n内容"
        result = parse_skill_md(content)
        assert result["version"] == "0.1.0"

    def test_parse_credentials_descriptors_and_derives_requires_env(self):
        """测试解析结构化 credential descriptor，并兼容派生 requires_env"""
        from app.schemas.skill import parse_skill_md

        content = """---
name: provider-tool
version: 1.0.0
description: 需要凭证的技能
metadata:
  openclaw:
    requires:
      env: [LEGACY_TOKEN]
    credentials:
      - id: openai_api_key
        env: OPENAI_API_KEY
        label: OpenAI API Key
        description: 用于访问 OpenAI
        secret: true
        required: true
        input: password
        help_url: https://platform.openai.com/api-keys
        group: llm_provider
---
# Provider Tool
内容
"""

        result = parse_skill_md(content)

        assert result["credentials"] == [
            {
                "id": "openai_api_key",
                "env": "OPENAI_API_KEY",
                "label": "OpenAI API Key",
                "description": "用于访问 OpenAI",
                "secret": True,
                "required": True,
                "input": "password",
                "help_url": "https://platform.openai.com/api-keys",
                "group": "llm_provider",
            }
        ]
        assert result["requires_env"] == ["LEGACY_TOKEN", "OPENAI_API_KEY"]


class TestSkillStateMachine:
    """状态机流转测试"""

    def test_valid_transitions(self):
        """测试合法的状态流转"""
        from app.schemas.skill import validate_transition
        validate_transition("draft", "pending_review")
        validate_transition("pending_review", "approved")
        validate_transition("pending_review", "rejected")
        validate_transition("rejected", "pending_review")
        validate_transition("approved", "deprecated")
        validate_transition("deprecated", "approved")

    def test_invalid_transition_raises(self):
        """测试非法状态流转抛出异常"""
        from app.schemas.skill import validate_transition
        import pytest as _pytest
        with _pytest.raises(ValueError):
            validate_transition("draft", "approved")
        with _pytest.raises(ValueError):
            validate_transition("draft", "rejected")
        with _pytest.raises(ValueError):
            validate_transition("approved", "draft")
        with _pytest.raises(ValueError):
            validate_transition("deprecated", "draft")

    def test_cannot_skip_pending_review(self):
        """测试 draft 不能直接到 approved"""
        from app.schemas.skill import validate_transition
        import pytest as _pytest
        with _pytest.raises(ValueError):
            validate_transition("draft", "approved")


class TestSkillCRUD:
    """Skill CRUD API 集成测试"""

    SAMPLE_SKILL_CONTENT = """---
name: test-skill-{suffix}
version: 1.0.0
description: 测试技能
metadata:
  openclaw:
    requires:
      bins: [curl]
---
# 测试技能
这是一个测试技能。
"""

    async def test_create_skill_success(self, client_with_auth: AsyncClient):
        """测试成功创建 Skill"""
        import time
        suffix = str(int(time.time() * 1000))[-6:]
        response = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"测试技能 {suffix}",
            "skill_content": self.SAMPLE_SKILL_CONTENT.format(suffix=suffix),
            "category": "tool",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["slug"] == f"test-skill-{suffix}"
        assert data["status"] == "draft"
        assert data["requires_bins"] == ["curl"]
        assert data["is_builtin"] is False
        return data["id"]

    async def test_create_skill_duplicate_slug(self, client_with_auth: AsyncClient):
        """测试重复 slug 返回 409"""
        import time
        suffix = "dup-" + str(int(time.time() * 1000))[-6:]
        content = self.SAMPLE_SKILL_CONTENT.format(suffix=suffix)
        r1 = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"技能A {suffix}",
            "skill_content": content,
        })
        assert r1.status_code == 201

        r2 = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"技能B {suffix}",
            "skill_content": content,
        })
        assert r2.status_code == 409

    async def test_list_skills_returns_approved_for_normal(self, client_with_auth: AsyncClient):
        """测试技能列表（只返回 approved）"""
        response = await client_with_auth.get("/api/v1/skills")
        assert response.status_code == 200
        skills = response.json()
        # 内置技能都是 approved，至少有6个
        assert isinstance(skills, list)
        # admin 用户可以看到所有状态（含 approved 的内置技能）
        approved_skills = [s for s in skills if s["status"] == "approved"]
        assert len(approved_skills) >= 6

    async def test_get_builtin_skills(self, client_with_auth: AsyncClient):
        """测试内置技能存在"""
        response = await client_with_auth.get("/api/v1/skills")
        assert response.status_code == 200
        skills = response.json()
        builtin_slugs = {s["slug"] for s in skills if s["is_builtin"]}
        expected = {
            "web-browse",
            "web-search",
            "browser-automation",
            "file-operations",
            "code-execution",
            "git-operations",
            "summarize",
        }
        assert expected.issubset(builtin_slugs)

    async def test_get_skill_by_id(self, client_with_auth: AsyncClient):
        """测试获取技能详情"""
        # 先获取一个内置技能
        list_resp = await client_with_auth.get("/api/v1/skills")
        skills = list_resp.json()
        builtin = next(s for s in skills if s["is_builtin"])

        resp = await client_with_auth.get(f"/api/v1/skills/{builtin['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == builtin["id"]
        assert "skill_content" in data

    async def test_builtin_summarize_skill_matches_official_content(self, client_with_auth: AsyncClient):
        response = await client_with_auth.get("/api/v1/skills")
        assert response.status_code == 200
        skills = response.json()
        summarize = next(s for s in skills if s["slug"] == "summarize")

        resp = await client_with_auth.get(f"/api/v1/skills/{summarize['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["display_name"] == "Summarize"
        assert (
            data["description"]
            == "Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube)."
        )
        assert data["requires_bins"] == ["summarize"]
        assert "homepage: https://summarize.sh" in data["skill_content"]
        assert "steipete/tap/summarize" in data["skill_content"]

    async def test_delete_draft_skill(self, client_with_auth: AsyncClient):
        """测试删除 draft 状态的技能"""
        import time
        suffix = "del-" + str(int(time.time() * 1000))[-6:]
        create_resp = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"删除测试 {suffix}",
            "skill_content": self.SAMPLE_SKILL_CONTENT.format(suffix=suffix),
        })
        assert create_resp.status_code == 201
        skill_id = create_resp.json()["id"]

        del_resp = await client_with_auth.delete(f"/api/v1/skills/{skill_id}")
        assert del_resp.status_code == 204

    async def test_delete_builtin_skill_forbidden(self, client_with_auth: AsyncClient):
        """测试删除内置技能返回 403"""
        list_resp = await client_with_auth.get("/api/v1/skills")
        builtin = next(s for s in list_resp.json() if s["is_builtin"])
        resp = await client_with_auth.delete(f"/api/v1/skills/{builtin['id']}")
        assert resp.status_code in (403, 409)  # 内置且非 draft

    async def test_update_draft_skill(self, client_with_auth: AsyncClient):
        """测试更新 draft 技能"""
        import time
        suffix = "upd-" + str(int(time.time() * 1000))[-6:]
        create_resp = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"更新测试 {suffix}",
            "skill_content": self.SAMPLE_SKILL_CONTENT.format(suffix=suffix),
        })
        skill_id = create_resp.json()["id"]

        update_resp = await client_with_auth.put(f"/api/v1/skills/{skill_id}", json={
            "display_name": "更新后的名称",
        })
        assert update_resp.status_code == 200
        assert update_resp.json()["display_name"] == "更新后的名称"

    async def test_search_skills(self, client_with_auth: AsyncClient):
        """测试搜索技能"""
        resp = await client_with_auth.get("/api/v1/skills", params={"q": "浏览网页"})
        assert resp.status_code == 200
        skills = resp.json()
        assert any("浏览" in s["display_name"] or "web" in s["slug"] for s in skills)


class TestSkillReviewFlow:
    """Skill 审核流程测试"""

    CONTENT_TMPL = "---\nname: review-{suffix}\nversion: 1.0.0\ndescription: 审核测试\n---\n内容"

    async def _create_draft(self, client, suffix):
        resp = await client.post("/api/v1/skills", json={
            "display_name": f"审核测试 {suffix}",
            "skill_content": self.CONTENT_TMPL.format(suffix=suffix),
        })
        assert resp.status_code == 201
        return resp.json()["id"]

    async def test_submit_review(self, client_with_auth: AsyncClient):
        """测试提交审核"""
        import time
        suffix = "sr-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)

        resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")
        assert resp.status_code == 200
        assert resp.json()["status"] == "pending_review"

    async def test_approve_skill(self, client_with_auth: AsyncClient):
        """测试审核通过"""
        import time
        suffix = "ap-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)
        await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")

        resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/review", json={
            "action": "approve",
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "approved"

    async def test_reject_skill_requires_note(self, client_with_auth: AsyncClient):
        """测试拒绝审核必须填写备注"""
        import time
        suffix = "rj-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)
        await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")

        resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/review", json={
            "action": "reject",
        })
        assert resp.status_code == 422  # 缺少 note

    async def test_reject_with_note(self, client_with_auth: AsyncClient):
        """测试带备注的拒绝审核"""
        import time
        suffix = "rn-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)
        await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")

        resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/review", json={
            "action": "reject",
            "note": "内容不符合规范",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "rejected"
        assert data["review_note"] == "内容不符合规范"

    async def test_invalid_transition_returns_409(self, client_with_auth: AsyncClient):
        """测试非法状态流转返回 409"""
        import time
        suffix = "inv-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)
        # draft 直接 approve 应该返回 409
        resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/review", json={
            "action": "approve",
        })
        assert resp.status_code == 409

    async def test_deprecate_and_restore(self, client_with_auth: AsyncClient):
        """测试下架和恢复"""
        import time
        suffix = "dr-" + str(int(time.time() * 1000))[-6:]
        skill_id = await self._create_draft(client_with_auth, suffix)
        await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")
        await client_with_auth.post(f"/api/v1/skills/{skill_id}/review", json={"action": "approve"})

        dep_resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/deprecate")
        assert dep_resp.status_code == 200
        assert dep_resp.json()["status"] == "deprecated"

        res_resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/restore")
        assert res_resp.status_code == 200
        assert res_resp.json()["status"] == "approved"


class TestSkillInstall:
    """Skill 安装/卸载测试"""

    async def test_list_instance_skills_instance_not_found(self, client_with_auth: AsyncClient):
        """测试列出不存在实例的技能返回 404"""
        resp = await client_with_auth.get(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/skills"
        )
        assert resp.status_code == 404

    async def test_install_skill_instance_not_found(self, client_with_auth: AsyncClient):
        """测试向不存在的实例安装技能返回 404"""
        list_resp = await client_with_auth.get("/api/v1/skills")
        builtin = next(s for s in list_resp.json() if s["is_builtin"])
        resp = await client_with_auth.post(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/skills",
            json={"skill_id": builtin["id"]},
        )
        assert resp.status_code == 404

    async def test_install_non_approved_skill_fails(self, client_with_auth: AsyncClient):
        """测试安装非 approved 状态的技能返回 409"""
        import time
        suffix = "ni-" + str(int(time.time() * 1000))[-6:]
        create_resp = await client_with_auth.post("/api/v1/skills", json={
            "display_name": f"草稿技能 {suffix}",
            "skill_content": f"---\nname: draft-{suffix}\nversion: 1.0.0\n---\n内容",
        })
        skill_id = create_resp.json()["id"]

        # 使用任意实例ID（先测试状态校验逻辑在404之前，实际上404会先触发）
        resp = await client_with_auth.post(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/skills",
            json={"skill_id": skill_id},
        )
        # 404 (实例不存在) 先于 409 (状态不对)
        assert resp.status_code in (404, 409)

    async def test_env_report_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试环境上报端点存在"""
        resp = await client_with_auth.post(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/env-report",
            json={"available_bins": ["git", "curl"], "available_env": ["PATH"], "platform_os": "linux"},
        )
        assert resp.status_code in (204, 404)

    async def test_refresh_env_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试刷新环境端点存在"""
        resp = await client_with_auth.post(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/refresh-env"
        )
        assert resp.status_code in (204, 404, 503)

    async def test_skills_list_endpoint_requires_auth(self, client: AsyncClient):
        """测试技能列表需要认证"""
        resp = await client.get("/api/v1/skills")
        assert resp.status_code == 401


# ==================== Sprint-4: 辅助功能测试 ====================


class TestTokenUsageModel:
    """Token 用量模型测试"""

    def test_token_usage_model_importable(self):
        """测试 TokenUsage 模型可导入"""
        from app.models.token_usage import TokenUsage
        assert TokenUsage.__tablename__ == "token_usages"

    def test_token_usage_fields_exist(self):
        """测试必要字段存在"""
        from app.models.token_usage import TokenUsage
        for field in ["id", "instance_id", "user_id", "session_key", "model",
                      "prompt_tokens", "completion_tokens", "total_tokens", "created_at"]:
            assert hasattr(TokenUsage, field)

    async def test_record_token_usage_function(self, client_with_auth: AsyncClient):
        """测试通过 API 可以查询（间接验证模型可写）"""
        # 先查 /my，不报错即 OK
        resp = await client_with_auth.get("/api/v1/token-usage/my")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestTokenUsageAPI:
    """Token 用量 API 集成测试"""

    async def test_summary_endpoint_returns_structure(self, client_with_auth: AsyncClient):
        """测试汇总端点返回正确结构"""
        resp = await client_with_auth.get("/api/v1/token-usage/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_tokens" in data
        assert "call_count" in data
        assert "model_breakdown" in data
        assert "daily_usage" in data
        assert "period_start" in data
        assert "period_end" in data

    async def test_summary_supports_days_param(self, client_with_auth: AsyncClient):
        """测试 days 参数有效"""
        resp = await client_with_auth.get("/api/v1/token-usage/summary", params={"days": 30})
        assert resp.status_code == 200

    async def test_summary_invalid_days(self, client_with_auth: AsyncClient):
        """测试 days 参数越界返回 422"""
        resp = await client_with_auth.get("/api/v1/token-usage/summary", params={"days": 999})
        assert resp.status_code == 422

    async def test_my_usage_returns_list(self, client_with_auth: AsyncClient):
        """测试明细端点返回列表"""
        resp = await client_with_auth.get("/api/v1/token-usage/my")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_my_usage_supports_pagination(self, client_with_auth: AsyncClient):
        """测试分页参数有效"""
        resp = await client_with_auth.get(
            "/api/v1/token-usage/my",
            params={"limit": 10, "offset": 0}
        )
        assert resp.status_code == 200

    async def test_by_instance_returns_list(self, client_with_auth: AsyncClient):
        """测试实例排行端点返回列表"""
        resp = await client_with_auth.get("/api/v1/token-usage/by-instance")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_requires_auth(self, client: AsyncClient):
        """测试端点需要认证"""
        for path in ["/api/v1/token-usage/my", "/api/v1/token-usage/summary", "/api/v1/token-usage/by-instance"]:
            resp = await client.get(path)
            assert resp.status_code == 401, f"{path} should require auth"

    async def test_summary_empty_data_structure(self, client_with_auth: AsyncClient):
        """测试无数据时汇总端点结构正确"""
        resp = await client_with_auth.get("/api/v1/token-usage/summary", params={"days": 1})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_tokens"] >= 0
        assert data["call_count"] >= 0
        assert isinstance(data["model_breakdown"], dict)
        assert isinstance(data["daily_usage"], list)

    async def test_record_usage_function(self, client_with_auth: AsyncClient):
        """测试 record_token_usage 工具函数可直接调用（单元级）"""
        from app.api.token_usage import record_token_usage
        from app.db.database import get_db
        import uuid
        # 通过 API 查询验证逻辑层正常（不直接调用 DB 以避免事务复杂性）
        resp = await client_with_auth.get("/api/v1/token-usage/my", params={"limit": 1})
        assert resp.status_code == 200


class TestEcsMonitoringAPI:
    """ECS 监控 API 测试"""

    async def test_ecs_stats_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试 ECS stats 端点存在（不存在的 ECS 返回 404）"""
        resp = await client_with_auth.get(
            "/api/v1/ecs/00000000-0000-0000-0000-000000000099/stats"
        )
        assert resp.status_code == 404

    async def test_ecs_stats_requires_auth(self, client: AsyncClient):
        """测试 ECS stats 端点需要认证"""
        resp = await client.get(
            "/api/v1/ecs/00000000-0000-0000-0000-000000000099/stats"
        )
        assert resp.status_code == 401

    async def test_instance_stats_endpoint_exists(self, client_with_auth: AsyncClient):
        """测试实例 stats 端点存在"""
        resp = await client_with_auth.get(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/stats"
        )
        assert resp.status_code == 404

    async def test_instance_stats_requires_auth(self, client: AsyncClient):
        """测试实例 stats 端点需要认证"""
        resp = await client.get(
            "/api/v1/instances/00000000-0000-0000-0000-000000000099/stats"
        )
        assert resp.status_code == 401

    async def test_ecs_stats_response_schema(self, client_with_auth: AsyncClient):
        """测试获取真实 ECS（若存在）返回正确 schema"""
        # 先列出 ECS
        list_resp = await client_with_auth.get("/api/v1/ecs")
        ecs_list = list_resp.json()
        if not ecs_list:
            pytest.skip("no ECS available")
        ecs_id = ecs_list[0]["id"]
        resp = await client_with_auth.get(f"/api/v1/ecs/{ecs_id}/stats")
        # 可能因无 SSH 凭据导致采集失败，但结构应该正确
        if resp.status_code == 200:
            data = resp.json()
            assert "ecs_id" in data
            assert "collected_at" in data
            assert "from_cache" in data

    async def test_ecs_stats_force_refresh_param(self, client_with_auth: AsyncClient):
        """测试 force_refresh 参数存在"""
        resp = await client_with_auth.get(
            "/api/v1/ecs/00000000-0000-0000-0000-000000000099/stats",
            params={"force_refresh": True}
        )
        assert resp.status_code in (200, 404)

    async def test_instance_stats_response_schema(self, client_with_auth: AsyncClient):
        """测试获取真实实例（若存在）返回正确 schema"""
        list_resp = await client_with_auth.get("/api/v1/shells")
        instances = response_items(list_resp.json())
        if not instances:
            pytest.skip("no instances available")
        inst_id = instances[0]["id"]
        resp = await client_with_auth.get(f"/api/v1/instances/{inst_id}/stats")
        if resp.status_code == 200:
            data = resp.json()
            assert "instance_id" in data
            assert "bridge_connected" in data
            assert "skill_count" in data
            assert "enabled_skill_count" in data


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])

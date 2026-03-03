"""
Phase-7 Sprint-1 & Sprint-2 测试用例
- Sprint-1: Dashboard API 测试、UI/UX 相关功能测试
- Sprint-2: 聊天附件（图片/文件上传）、Chat Schema 测试
"""
import pytest
from httpx import AsyncClient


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
        ecs_resp = await client_with_auth.get("/api/v1/ecs")
        
        assert souls_resp.status_code == 200
        assert instances_resp.status_code == 200
        assert ecs_resp.status_code == 200
        
        # 对比数量（列表返回的是数组，统计是数字）
        souls_list = souls_resp.json()
        instances_list = instances_resp.json()
        ecs_list = ecs_resp.json()
        
        assert dashboard_data["souls_count"] == len(souls_list)
        assert dashboard_data["instances_count"] == len(instances_list)
        assert dashboard_data["ecs_count"] == len(ecs_list)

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

    async def test_send_message_with_instance_not_found(self, client_with_auth: AsyncClient):
        """测试向不存在的实例发送消息返回 404"""
        response = await client_with_auth.post("/api/v1/chat/send", json={
            "instance_id": "00000000-0000-0000-0000-000000000099",
            "message": "hello",
        })
        assert response.status_code == 404


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])

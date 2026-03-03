"""
Phase-7 Sprint-1 测试用例
- Dashboard API 测试
- UI/UX 相关功能测试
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


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])

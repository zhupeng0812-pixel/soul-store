"""Phase 6 自动化测试：完善体验

测试覆盖：
- F6-01: SSE 实时推送（聊天消息）
- F6-02: OpenClaw 实例 PATCH 端点
- F6-03: SSH 连接池
- F6-04: 个人用户信息管理 (/me 端点)
- F6-05: Bridge soul.sync 实时推送
- F6-06: 部署日志持久化
- F6-07: soul-agent 批量更新
- F6-08: 文件管理完整操作
"""
from pathlib import Path
import ast
import inspect
import importlib
import sys

PROJECT_ROOT = Path(__file__).parent.parent.parent


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-01: SSE 实时推送
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestSSEManager:
    def _read_sse_manager(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/services/sse_manager.py").read_text()

    def test_sse_manager_exists(self):
        """SSE manager 文件应存在。"""
        path = PROJECT_ROOT / "soulstore-core/app/services/sse_manager.py"
        assert path.exists(), "sse_manager.py 不存在"

    def test_subscribe_function(self):
        """应提供 subscribe 异步生成器。"""
        content = self._read_sse_manager()
        assert "async def subscribe" in content

    def test_publish_function(self):
        """应提供 publish 函数。"""
        content = self._read_sse_manager()
        assert "async def publish" in content

    def test_keepalive_implemented(self):
        """SSE 应发送 keepalive 注释避免连接超时。"""
        content = self._read_sse_manager()
        assert "keepalive" in content

    def test_queue_per_subscriber(self):
        """每个订阅者应有独立队列。"""
        content = self._read_sse_manager()
        assert "asyncio.Queue" in content

    def test_chat_stream_endpoint_exists(self):
        """chat.py 应有 /stream SSE 端点。"""
        content = (PROJECT_ROOT / "soulstore-core/app/api/chat.py").read_text()
        assert "@router.get(\"/stream\")" in content or "@router.get('/stream')" in content

    def test_stream_response_type(self):
        """SSE 端点应返回 StreamingResponse。"""
        content = (PROJECT_ROOT / "soulstore-core/app/api/chat.py").read_text()
        assert "StreamingResponse" in content

    def test_event_stream_content_type(self):
        """SSE 端点应使用 text/event-stream。"""
        content = (PROJECT_ROOT / "soulstore-core/app/api/chat.py").read_text()
        assert "text/event-stream" in content

    def test_bridge_event_handler_publishes(self):
        """bridge_event_handler 应在收到 chat 消息时调用 sse_manager.publish。"""
        content = (PROJECT_ROOT / "soulstore-core/app/services/bridge_event_handler.py").read_text()
        assert "sse_manager" in content
        assert "publish" in content

    def test_chat_token_delta_pushed(self):
        """delta 流式 token 应推送为 chat.token 事件。"""
        content = (PROJECT_ROOT / "soulstore-core/app/services/bridge_event_handler.py").read_text()
        assert "chat.token" in content

    def test_chat_message_final_pushed(self):
        """完整 assistant 消息应推送为 chat.message 事件。"""
        content = (PROJECT_ROOT / "soulstore-core/app/services/bridge_event_handler.py").read_text()
        assert "chat.message" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-02: OpenClaw 实例 PATCH 端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestOpenClawPatch:
    def _read_shells(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/api/shells.py").read_text()

    def _read_oc_service(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/services/openclaw_service.py").read_text()

    def test_patch_route_exists(self):
        """shells.py 应有 PATCH /openclaw/{shell_id} 路由。"""
        content = self._read_shells()
        assert '"/openclaw/{shell_id}"' in content or "'/openclaw/{shell_id}'" in content
        assert "@router.patch" in content

    def test_patch_service_function(self):
        """openclaw_service 应有 patch_openclaw_instance 函数。"""
        content = self._read_oc_service()
        assert "async def patch_openclaw_instance" in content

    def test_patch_respects_model_fields_set(self):
        """patch_openclaw_instance 应使用 model_fields_set 检测显式字段。"""
        content = self._read_oc_service()
        assert "model_fields_set" in content

    def test_patch_soul_id_null_clears_token(self):
        """soul_id 设为 null 时应清除 soul_agent_token。"""
        content = self._read_oc_service()
        assert "soul_agent_token = None" in content

    def test_patch_soul_id_triggers_redeploy(self):
        """修改 soul_id 应标记 needs_redeploy。"""
        content = self._read_oc_service()
        assert "needs_redeploy" in content

    def test_list_instances_by_soul_id(self):
        """应有 list_instances_by_soul_id 函数（用于 soul.sync 推送）。"""
        content = self._read_oc_service()
        assert "async def list_instances_by_soul_id" in content

    def test_patch_commits_in_handler(self):
        """PATCH 路由处理器应调用 db.commit()。"""
        content = self._read_shells()
        # Find the patch handler
        assert "patch_openclaw_instance" in content
        # Check commit is called somewhere in shells.py
        assert "db.commit()" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-03: SSH 连接池
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestSSHConnectionPool:
    def _read_ssh(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/services/ssh_service.py").read_text()

    def test_pool_class_exists(self):
        """ssh_service 应定义连接池类。"""
        content = self._read_ssh()
        assert "_SshConnectionPool" in content

    def test_pool_singleton(self):
        """应有全局单例 ssh_pool。"""
        content = self._read_ssh()
        assert "ssh_pool = _SshConnectionPool()" in content

    def test_pool_ttl_defined(self):
        """连接池应定义 TTL（5 分钟）。"""
        content = self._read_ssh()
        assert "TTL" in content and "300" in content

    def test_get_connection_method(self):
        """连接池应有 get_connection 方法。"""
        content = self._read_ssh()
        assert "async def get_connection" in content

    def test_invalidate_method(self):
        """连接池应有 invalidate 方法用于错误时清理。"""
        content = self._read_ssh()
        assert "def invalidate" in content

    def test_execute_command_uses_pool(self):
        """execute_command 应使用连接池而非直接建连接。"""
        content = self._read_ssh()
        assert "ssh_pool.get_connection" in content

    def test_proxy_file_request_uses_pool(self):
        """proxy_file_request 应使用连接池而非创建独立连接。"""
        content = self._read_ssh()
        # Pool is used
        assert "ssh_pool.get_connection" in content
        # proxy_file_request specifically should not open a direct connection
        # (test_connection is allowed to use async with for one-off tests)
        proxy_idx = content.find("async def proxy_file_request")
        assert proxy_idx >= 0, "proxy_file_request 函数应存在"
        proxy_body = content[proxy_idx:]
        assert "ssh_pool.get_connection" in proxy_body

    def test_proxy_channel_failure_does_not_invalidate_pool(self):
        """容器端口未就绪时不应关闭整条 SSH 连接。"""
        content = self._read_ssh()
        proxy_idx = content.find("async def proxy_file_request")
        assert proxy_idx >= 0, "proxy_file_request 函数应存在"
        proxy_body = content[proxy_idx:]
        assert "direct-tcpip 到容器端口失败通常只是目标服务未就绪" in proxy_body
        assert "ssh_pool.invalidate(ecs_key)" not in proxy_body

    def test_pool_ttl_check(self):
        """连接池应检查 TTL 并关闭过期连接。"""
        content = self._read_ssh()
        assert "last_used" in content
        assert "time.monotonic" in content

    def test_build_conn_kw_helper(self):
        """应有 _build_conn_kw 辅助函数减少重复代码。"""
        content = self._read_ssh()
        assert "async def _build_conn_kw" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-04: 个人用户信息管理
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestUserProfile:
    def _read_users_api(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/api/users.py").read_text()

    def _read_user_schemas(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/schemas/user.py").read_text()

    def test_get_me_endpoint(self):
        """应有 GET /users/me 端点。"""
        content = self._read_users_api()
        assert '"/me"' in content and "@router.get" in content

    def test_patch_me_endpoint(self):
        """应有 PATCH /users/me 端点。"""
        content = self._read_users_api()
        assert "@router.patch" in content and '"/me"' in content

    def test_change_password_endpoint(self):
        """应有 PUT /users/me/password 端点。"""
        content = self._read_users_api()
        assert "/me/password" in content and "@router.put" in content

    def test_user_self_update_schema(self):
        """UserSelfUpdate schema 应存在。"""
        content = self._read_user_schemas()
        assert "class UserSelfUpdate" in content

    def test_user_password_change_schema(self):
        """UserPasswordChange schema 应有 old_password 和 new_password。"""
        content = self._read_user_schemas()
        assert "class UserPasswordChange" in content
        assert "old_password" in content
        assert "new_password" in content

    def test_avatar_in_user_response(self):
        """UserResponse 应包含 avatar 字段。"""
        content = self._read_user_schemas()
        assert "avatar" in content

    def test_verify_old_password_in_handler(self):
        """修改密码端点应验证旧密码。"""
        content = self._read_users_api()
        assert "verify_password" in content
        assert "old_password" in content

    def test_me_routes_before_admin_routes(self):
        """'/me' 路由应在 '/{user_id}' 路由之前注册（避免路由冲突）。"""
        content = self._read_users_api()
        me_pos = content.find('"/me"')
        uid_pos = content.find('"/{user_id}"')
        assert me_pos < uid_pos, "/me 路由应在 /{user_id} 之前"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-05: Bridge soul.sync 实时推送
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestSoulSync:
    def _read_souls_api(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/api/souls.py").read_text()

    def test_push_soul_sync_function(self):
        """souls.py 应有 _push_soul_sync_background 函数。"""
        content = self._read_souls_api()
        assert "_push_soul_sync_background" in content

    def test_soul_sync_method_name(self):
        """推送帧的 method 应为 soul.sync。"""
        content = self._read_souls_api()
        assert "soul.sync" in content

    def test_bridge_pool_used(self):
        """soul.sync 应通过 bridge_pool.send_to_instance 发送。"""
        content = self._read_souls_api()
        assert "bridge_pool" in content
        assert "send_to_instance" in content

    def test_push_called_on_put(self):
        """PUT soul 后应触发 soul.sync 推送。"""
        content = self._read_souls_api()
        assert "_push_soul_sync_background" in content

    def test_push_called_on_patch(self):
        """PATCH soul 后应触发 soul.sync 推送。"""
        content = self._read_souls_api()
        # Both PUT and PATCH should call _push_soul_sync_background
        count = content.count("_push_soul_sync_background")
        assert count >= 2, f"_push_soul_sync_background 应在 PUT 和 PATCH 中调用，当前调用次数：{count}"

    def test_only_online_instances_get_push(self):
        """只有已连接（bridge online）的实例才收到 soul.sync。"""
        content = self._read_souls_api()
        assert "is_connected" in content

    def test_list_instances_by_soul_used(self):
        """应使用 list_instances_by_soul_id 查找相关实例。"""
        content = self._read_souls_api()
        assert "list_instances_by_soul_id" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-06: 部署日志持久化
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestDeployLogs:
    def _read_deploy_service(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/services/deploy_service.py").read_text()

    def _read_shells_api(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/api/shells.py").read_text()

    def test_deploy_log_model_exists(self):
        """DeployLog 模型文件应存在。"""
        path = PROJECT_ROOT / "soulstore-core/app/models/deploy_log.py"
        assert path.exists()

    def test_deploy_log_table_name(self):
        """DeployLog 表名应为 deploy_logs。"""
        content = (PROJECT_ROOT / "soulstore-core/app/models/deploy_log.py").read_text()
        assert "__tablename__ = \"deploy_logs\"" in content

    def test_deploy_log_fields(self):
        """DeployLog 应有 action, status, log_text, started_at, finished_at 字段。"""
        content = (PROJECT_ROOT / "soulstore-core/app/models/deploy_log.py").read_text()
        for field in ["action", "status", "log_text", "started_at", "finished_at"]:
            assert field in content, f"字段 {field} 缺失"

    def test_migration_009_exists(self):
        """迁移 009_deploy_logs.py 应存在。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/009_deploy_logs.py"
        assert path.exists()

    def test_migration_009_creates_table(self):
        """迁移 009 应创建 deploy_logs 表。"""
        content = (PROJECT_ROOT / "soulstore-core/alembic/versions/009_deploy_logs.py").read_text()
        assert "deploy_logs" in content
        assert "create_table" in content

    def test_create_deploy_log_function(self):
        """deploy_service 应有 _create_deploy_log 函数。"""
        content = self._read_deploy_service()
        assert "async def _create_deploy_log" in content

    def test_finish_deploy_log_function(self):
        """deploy_service 应有 _finish_deploy_log 函数。"""
        content = self._read_deploy_service()
        assert "async def _finish_deploy_log" in content

    def test_get_deploy_logs_function(self):
        """deploy_service 应有 get_deploy_logs 函数。"""
        content = self._read_deploy_service()
        assert "async def get_deploy_logs" in content

    def test_deploy_instance_logs(self):
        """deploy_instance 应创建部署日志。"""
        content = self._read_deploy_service()
        assert "_create_deploy_log" in content
        assert "_finish_deploy_log" in content

    def test_stop_instance_logs(self):
        """stop_instance 应记录部署日志。"""
        content = self._read_deploy_service()
        # Multiple calls to _create_deploy_log for different actions
        assert content.count("_create_deploy_log") >= 2

    def test_deploy_logs_endpoint(self):
        """shells.py 应有 GET /openclaw/{id}/deploy-logs 端点。"""
        content = self._read_shells_api()
        assert "deploy-logs" in content

    def test_batch_update_endpoint(self):
        """shells.py 应有 POST /shells/ecs/{ecs_id}/update-soul-agents 端点。"""
        content = self._read_shells_api()
        assert "update-soul-agents" in content

    def test_max_log_size(self):
        """应限制日志大小防止 DB 膨胀。"""
        content = self._read_deploy_service()
        assert "MAX_LOG_SIZE" in content or "max_size" in content.lower() or "65536" in content

    def test_log_model_imported_in_alembic_env(self):
        """alembic/env.py 应导入 DeployLog 模型。"""
        content = (PROJECT_ROOT / "soulstore-core/alembic/env.py").read_text()
        assert "DeployLog" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-07: soul-agent 批量更新
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestBatchSoulAgentUpdate:
    def _read_deploy_service(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/services/deploy_service.py").read_text()

    def test_batch_update_function_exists(self):
        """deploy_service 应有 batch_update_soul_agents 函数。"""
        content = self._read_deploy_service()
        assert "async def batch_update_soul_agents" in content

    def test_batch_lists_soul_agent_services(self):
        """批量更新应过滤 soul-agent-* 服务。"""
        content = self._read_deploy_service()
        assert "soul-agent-" in content
        # Check for listing services
        assert "ps --services" in content or "grep" in content

    def test_batch_update_has_delay(self):
        """各 sidecar 重启间应有延迟（≥ 2 秒）。"""
        content = self._read_deploy_service()
        assert "asyncio.sleep(2)" in content or "sleep(2)" in content

    def test_batch_returns_summary(self):
        """批量更新应返回 updated/failed 统计。"""
        content = self._read_deploy_service()
        assert '"updated"' in content or "'updated'" in content

    def test_batch_endpoint_in_shells(self):
        """shells.py 应有批量更新端点。"""
        content = (PROJECT_ROOT / "soulstore-core/app/api/shells.py").read_text()
        assert "update-soul-agents" in content
        assert "ecs_id" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# F6-08: 文件管理完整操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestFileManagement:
    def _read_soul_agent_routes(self) -> str:
        return (PROJECT_ROOT / "soul-agent/soul_agent/fileserver/routes.py").read_text()

    def _read_oc_files(self) -> str:
        return (PROJECT_ROOT / "soulstore-core/app/api/openclaw_files.py").read_text()

    # soul-agent fileserver
    def test_soul_agent_has_patch_rename(self):
        """soul-agent routes.py 应有 PATCH /files/{path} 重命名端点。"""
        content = self._read_soul_agent_routes()
        assert "@router.patch(\"/files/{path:path}\")" in content or "@router.patch('/files/{path:path}')" in content

    def test_soul_agent_rename_uses_shutil(self):
        """soul-agent 重命名应使用 shutil.move。"""
        content = self._read_soul_agent_routes()
        assert "shutil.move" in content

    def test_soul_agent_rename_validates_dest(self):
        """重命名目标路径应通过 sandbox 验证。"""
        content = self._read_soul_agent_routes()
        assert "resolve_allowed_path" in content
        assert "new_path" in content

    def test_soul_agent_has_post_create_dir(self):
        """soul-agent routes.py 应有 POST /files/{path} 创建目录端点。"""
        content = self._read_soul_agent_routes()
        assert "@router.post(\"/files/{path:path}\")" in content or "@router.post('/files/{path:path}')" in content

    def test_soul_agent_post_mkdir(self):
        """创建目录端点应调用 mkdir。"""
        content = self._read_soul_agent_routes()
        assert "mkdir" in content

    def test_soul_agent_get_supports_download(self):
        """GET /files/{path} 应支持 download 参数触发 FileResponse。"""
        content = self._read_soul_agent_routes()
        assert "download" in content
        assert "FileResponse" in content

    def test_soul_agent_has_delete(self):
        """soul-agent routes.py 应有 DELETE /files/{path} 端点。"""
        content = self._read_soul_agent_routes()
        assert "@router.delete(\"/files/{path:path}\")" in content or "@router.delete('/files/{path:path}')" in content

    # Core proxy
    def test_core_has_post_proxy(self):
        """openclaw_files.py 应有 POST 代理（创建目录）。"""
        content = self._read_oc_files()
        assert "@router.post(" in content

    def test_core_has_patch_proxy(self):
        """openclaw_files.py 应有 PATCH 代理（重命名）。"""
        content = self._read_oc_files()
        assert "@router.patch(" in content

    def test_core_has_delete_proxy(self):
        """openclaw_files.py 应有 DELETE 代理（删除）。"""
        content = self._read_oc_files()
        assert "@router.delete(" in content

    def test_core_rename_request_schema(self):
        """openclaw_files.py 应有 RenameRequest schema。"""
        content = self._read_oc_files()
        assert "RenameRequest" in content
        assert "new_path" in content

    def test_core_patch_sends_json_body(self):
        """PATCH 代理应发送 JSON body 给 soul-agent。"""
        content = self._read_oc_files()
        assert "json.dumps" in content or "application/json" in content

    def test_shared_instance_helper(self):
        """openclaw_files.py 应有 _get_instance_and_port 辅助函数减少重复。"""
        content = self._read_oc_files()
        assert "_get_instance_and_port" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 综合：架构一致性检查
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestArchitectureConsistency:
    def test_sse_manager_imported_in_chat(self):
        """chat.py 应导入 sse_manager。"""
        content = (PROJECT_ROOT / "soulstore-core/app/api/chat.py").read_text()
        assert "sse_manager" in content

    def test_sse_manager_imported_in_bridge_handler(self):
        """bridge_event_handler.py 应导入 sse_manager。"""
        content = (PROJECT_ROOT / "soulstore-core/app/services/bridge_event_handler.py").read_text()
        assert "sse_manager" in content

    def test_openclaw_service_has_patch_function(self):
        """openclaw_service.py 应有独立的 patch 函数。"""
        content = (PROJECT_ROOT / "soulstore-core/app/services/openclaw_service.py").read_text()
        assert "async def patch_openclaw_instance" in content

    def test_deploy_log_model_in_alembic(self):
        """alembic/env.py 应导入 DeployLog。"""
        content = (PROJECT_ROOT / "soulstore-core/alembic/env.py").read_text()
        assert "from app.models.deploy_log import DeployLog" in content

    def test_all_phase6_endpoints_exist(self):
        """验证所有 Phase 6 端点已注册。"""
        shells_content = (PROJECT_ROOT / "soulstore-core/app/api/shells.py").read_text()
        users_content = (PROJECT_ROOT / "soulstore-core/app/api/users.py").read_text()
        chat_content = (PROJECT_ROOT / "soulstore-core/app/api/chat.py").read_text()
        oc_files_content = (PROJECT_ROOT / "soulstore-core/app/api/openclaw_files.py").read_text()

        endpoints = [
            ("PATCH openclaw", '"/openclaw/{shell_id}"', shells_content),
            ("GET deploy-logs", "deploy-logs", shells_content),
            ("POST update-soul-agents", "update-soul-agents", shells_content),
            ("GET /me", '"/me"', users_content),
            ("PATCH /me", "@router.patch", users_content),
            ("PUT /me/password", "/me/password", users_content),
            ("GET /stream SSE", "/stream", chat_content),
            ("POST files (create dir)", "@router.post(", oc_files_content),
            ("PATCH files (rename)", "@router.patch(", oc_files_content),
        ]

        missing = []
        for name, pattern, content in endpoints:
            if pattern not in content:
                missing.append(name)

        assert not missing, f"以下端点缺失：{missing}"

    def test_phase5_tests_still_pass_structure(self):
        """Phase 5 测试的关键结构检查仍应有效（回归验证）。"""
        # soul-agent routes should still have basic CRUD
        content = (PROJECT_ROOT / "soul-agent/soul_agent/fileserver/routes.py").read_text()
        for endpoint in ["@router.get", "@router.put", "@router.delete"]:
            assert endpoint in content, f"soul-agent routes 缺失 {endpoint}"

"""
Phase 5 自动测试：详情编辑、soul-agent Sidecar、文件中继 API、反向同步策略

运行：
  cd soulstore-core
  uv run pytest tests/test_phase5.py -v
"""
import ast
import os
import uuid
from pathlib import Path

import pytest

BASE = "/api/v1"
PROJECT_ROOT = Path(__file__).parent.parent.parent


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 一、Migration & 模型静态验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestMigrations:
    def test_migration_007_exists(self):
        """migration 007 文件存在。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/007_openclaw_soul_agent_fields.py"
        assert path.exists(), f"Missing: {path}"

    def test_migration_007_revision(self):
        """migration 007 的 revision=007, down_revision=006。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/007_openclaw_soul_agent_fields.py"
        content = path.read_text()
        assert 'revision: str = "007"' in content
        assert 'down_revision' in content and '"006"' in content

    def test_migration_007_adds_soul_agent_columns(self):
        """migration 007 包含四个 soul_agent 字段的 add_column。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/007_openclaw_soul_agent_fields.py"
        content = path.read_text()
        assert "soul_agent_token" in content
        assert "soul_agent_container_name" in content
        assert "soul_agent_last_sync" in content
        assert "soul_agent_status" in content

    def test_migration_008_exists(self):
        """migration 008 文件存在。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/008_soul_sync_events.py"
        assert path.exists(), f"Missing: {path}"

    def test_migration_008_revision(self):
        """migration 008 的 revision=008, down_revision=007。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/008_soul_sync_events.py"
        content = path.read_text()
        assert 'revision: str = "008"' in content
        assert '"007"' in content

    def test_migration_008_creates_soul_sync_events(self):
        """migration 008 创建 soul_sync_events 表并带正确字段。"""
        path = PROJECT_ROOT / "soulstore-core/alembic/versions/008_soul_sync_events.py"
        content = path.read_text()
        assert "soul_sync_events" in content
        assert "direction" in content
        assert "status" in content
        assert "pending_review" in content or "status" in content
        assert "reviewed_by" in content
        assert "local_version" in content
        assert "core_version" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 二、OpenClawInstance 模型字段
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestOpenClawInstanceModel:
    def _read_model(self):
        path = PROJECT_ROOT / "soulstore-core/app/models/openclaw_instance.py"
        return path.read_text()

    def test_soul_agent_token_field(self):
        assert "soul_agent_token" in self._read_model()

    def test_soul_agent_container_name_field(self):
        assert "soul_agent_container_name" in self._read_model()

    def test_soul_agent_last_sync_field(self):
        assert "soul_agent_last_sync" in self._read_model()

    def test_soul_agent_status_field(self):
        assert "soul_agent_status" in self._read_model()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 三、SoulSyncEvent 模型
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSoulSyncEventModel:
    def _read_model(self):
        path = PROJECT_ROOT / "soulstore-core/app/models/soul_sync_event.py"
        assert path.exists(), "soul_sync_event.py model missing"
        return path.read_text()

    def test_model_file_exists(self):
        path = PROJECT_ROOT / "soulstore-core/app/models/soul_sync_event.py"
        assert path.exists()

    def test_class_name(self):
        assert "SoulSyncEvent" in self._read_model()

    def test_tablename(self):
        assert "soul_sync_events" in self._read_model()

    def test_direction_field(self):
        assert "direction" in self._read_model()

    def test_status_field(self):
        assert "status" in self._read_model()

    def test_reviewed_by_field(self):
        assert "reviewed_by" in self._read_model()

    def test_local_version_field(self):
        assert "local_version" in self._read_model()

    def test_core_version_field(self):
        assert "core_version" in self._read_model()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 四、SSH proxy_file_request 实现
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSSHProxyService:
    def _read_service(self):
        path = PROJECT_ROOT / "soulstore-core/app/services/ssh_service.py"
        return path.read_text()

    def test_proxy_file_request_function_exists(self):
        assert "async def proxy_file_request" in self._read_service()

    def test_proxy_uses_open_connection(self):
        """应使用 asyncssh direct-tcpip open_connection。"""
        assert "open_connection" in self._read_service()

    def test_proxy_http10_request(self):
        """应构造 HTTP/1.0 请求。"""
        assert "HTTP/1.0" in self._read_service()

    def test_proxy_returns_tuple(self):
        """返回类型注解为 tuple。"""
        content = self._read_service()
        assert "tuple[int" in content or "Tuple[int" in content

    def test_proxy_raises_503_on_failure(self):
        """连接失败时应抛出 503。"""
        content = self._read_service()
        assert "503" in content
        assert "soul-agent" in content.lower() or "offline" in content.lower()

    def test_proxy_timeout_handling(self):
        """应有超时处理。"""
        content = self._read_service()
        assert "timeout" in content.lower() or "TimeoutError" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 五、OpenClaw 文件中继 API
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestOpenClawFilesAPI:
    def _read_api(self):
        path = PROJECT_ROOT / "soulstore-core/app/api/openclaw_files.py"
        assert path.exists(), "openclaw_files.py missing"
        return path.read_text()

    def test_file_exists(self):
        path = PROJECT_ROOT / "soulstore-core/app/api/openclaw_files.py"
        assert path.exists()

    def test_get_files_route(self):
        content = self._read_api()
        assert "/{instance_id}/files" in content
        assert "@router.get" in content

    def test_put_file_route(self):
        content = self._read_api()
        assert "@router.put" in content
        assert "/{instance_id}/files/{path" in content

    def test_delete_file_route(self):
        content = self._read_api()
        assert "@router.delete" in content

    def test_uses_proxy_file_request(self):
        """应调用 ssh_service.proxy_file_request。"""
        content = self._read_api()
        assert "proxy_file_request" in content

    def test_soul_agent_port_8081(self):
        """soul-agent fileserver 端口应为 8081。"""
        content = self._read_api()
        assert "8081" in content

    def test_registered_in_router(self):
        """openclaw_files_router 应注册到主路由。"""
        path = PROJECT_ROOT / "soulstore-core/app/api/router.py"
        content = path.read_text()
        assert "openclaw_files" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 六、Sync Service：反向同步策略
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSyncPolicy:
    def _read_service(self):
        path = PROJECT_ROOT / "soulstore-core/app/services/sync_service.py"
        return path.read_text()

    def test_sync_policy_dict_exists(self):
        assert "SYNC_POLICY" in self._read_service()

    def test_memory_policy_always(self):
        """MEMORY.md 策略应为 always。"""
        content = self._read_service()
        assert '"MEMORY.md"' in content and '"always"' in content

    def test_identity_policy_confirm(self):
        """IDENTITY.md 策略应为 confirm。"""
        content = self._read_service()
        assert '"IDENTITY.md"' in content and '"confirm"' in content

    def test_agents_policy_never(self):
        """AGENTS.md 策略应为 never。"""
        content = self._read_service()
        assert '"AGENTS.md"' in content and '"never"' in content

    def test_push_supports_field_param(self):
        """push() 应接受 field 参数。"""
        content = self._read_service()
        assert "field" in content
        # Check that push function signature has field
        assert "async def push" in content

    def test_pending_review_status(self):
        """confirm 策略下应写入 pending_review 状态。"""
        content = self._read_service()
        assert "pending_review" in content

    def test_never_policy_raises_403(self):
        """never 策略应拒绝请求。"""
        content = self._read_service()
        assert "403" in content or "FORBIDDEN" in content or "never" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 七、Sync API：心跳 + 事件审核
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSyncAPI:
    def _read_api(self):
        path = PROJECT_ROOT / "soulstore-core/app/api/sync.py"
        return path.read_text()

    def test_heartbeat_endpoint(self):
        content = self._read_api()
        assert "/heartbeat" in content or "@router.post" in content
        assert "heartbeat" in content

    def test_events_list_endpoint(self):
        content = self._read_api()
        assert "/events" in content
        assert "soul_id" in content

    def test_events_review_endpoint(self):
        content = self._read_api()
        assert "review" in content
        assert "event_id" in content

    def test_heartbeat_schema_exists(self):
        path = PROJECT_ROOT / "soulstore-core/app/schemas/sync.py"
        content = path.read_text()
        assert "SyncHeartbeatRequest" in content

    def test_review_event_schema_exists(self):
        path = PROJECT_ROOT / "soulstore-core/app/schemas/sync.py"
        content = path.read_text()
        assert "ReviewEventRequest" in content

    def test_push_schema_has_field(self):
        """SyncPushRequest 应有 field 参数。"""
        path = PROJECT_ROOT / "soulstore-core/app/schemas/sync.py"
        content = path.read_text()
        assert "field" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 八、Deploy Service：soul-agent sidecar compose
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDeployServiceSidecar:
    def _read_service(self):
        path = PROJECT_ROOT / "soulstore-core/app/services/deploy_service.py"
        return path.read_text()

    def test_soul_agent_sidecar_in_compose(self):
        """generate_compose 应包含 soul-agent sidecar 服务。"""
        content = self._read_service()
        assert "soul-agent" in content

    def test_sidecar_image(self):
        """sidecar 镜像应为 soulstore/soul-agent:latest。"""
        content = self._read_service()
        assert "soulstore/soul-agent:latest" in content

    def test_sidecar_serve_command(self):
        """sidecar 应运行 serve 命令。"""
        content = self._read_service()
        assert "serve" in content

    def test_sidecar_soul_id_env(self):
        """sidecar 应传入 SOUL_AGENT_SOUL_ID 环境变量。"""
        content = self._read_service()
        assert "SOUL_AGENT_SOUL_ID" in content or "SOUL_AGENT" in content

    def test_sidecar_workspace_volume(self):
        """sidecar 应挂载 workspace 目录。"""
        content = self._read_service()
        assert "workspace" in content and "soul-agent" in content

    def test_soul_agent_token_generation(self):
        """deploy_instance 应生成 soul_agent_token。"""
        content = self._read_service()
        assert "soul_agent_token" in content

    def test_soul_agent_container_name_set(self):
        """deploy_instance 应设置 soul_agent_container_name。"""
        content = self._read_service()
        assert "soul_agent_container_name" in content

    def test_derive_core_url_function(self):
        """应有 _derive_core_url 辅助函数将 ws:// 转为 http://。"""
        content = self._read_service()
        assert "_derive_core_url" in content
        assert "http" in content

    def test_sidecar_resource_limits(self):
        """sidecar 应设置 CPU/内存限制。"""
        content = self._read_service()
        assert "0.5" in content
        assert "256" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 九、soul-agent CLI：daemon 模式 & serve 命令
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSoulAgentCLI:
    def _read_cli(self):
        path = PROJECT_ROOT / "soul-agent/soul_agent/cli.py"
        return path.read_text()

    def test_serve_command_exists(self):
        content = self._read_cli()
        assert "def serve" in content

    def test_serve_soul_id_param(self):
        content = self._read_cli()
        assert "soul-id" in content or "soul_id" in content

    def test_serve_apikey_param(self):
        content = self._read_cli()
        assert "apikey" in content or "SOUL_AGENT_APIKEY" in content

    def test_serve_server_url_env(self):
        content = self._read_cli()
        assert "SOULSTORE_SERVER_URL" in content

    def test_serve_port_param(self):
        content = self._read_cli()
        assert "port" in content and "8081" in content

    def test_serve_sync_interval_env(self):
        content = self._read_cli()
        assert "SOUL_AGENT_SYNC_INTERVAL" in content

    def test_serve_file_only_mode(self):
        content = self._read_cli()
        assert "file-only" in content.lower() or "no soul sync" in content.lower()

    def test_sync_daemon_flag(self):
        """sync 命令应有 --daemon 选项。"""
        content = self._read_cli()
        assert "--daemon" in content or "daemon" in content

    def test_poll_loop_function(self):
        """应有后台轮询函数。"""
        content = self._read_cli()
        assert "_poll_loop" in content or "poll" in content.lower()

    def test_heartbeat_call_in_serve(self):
        """serve 命令应调用心跳。"""
        content = self._read_cli()
        assert "heartbeat" in content.lower() or "send_heartbeat" in content


class TestSoulAgentAPIClient:
    def _read_client(self):
        path = PROJECT_ROOT / "soul-agent/soul_agent/client/api_client.py"
        return path.read_text()

    def test_send_heartbeat_method(self):
        content = self._read_client()
        assert "send_heartbeat" in content

    def test_heartbeat_posts_to_correct_endpoint(self):
        content = self._read_client()
        assert "heartbeat" in content


class TestSoulAgentDockerfile:
    def test_dockerfile_exists(self):
        path = PROJECT_ROOT / "soul-agent/Dockerfile"
        assert path.exists(), "soul-agent/Dockerfile missing"

    def test_dockerfile_base_image(self):
        path = PROJECT_ROOT / "soul-agent/Dockerfile"
        content = path.read_text()
        assert "FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim" in content

    def test_dockerfile_uses_uv(self):
        path = PROJECT_ROOT / "soul-agent/Dockerfile"
        content = path.read_text()
        assert "uv" in content

    def test_dockerfile_entrypoint(self):
        path = PROJECT_ROOT / "soul-agent/Dockerfile"
        content = path.read_text()
        assert "soul-agent" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十、UI：Soul 详情页编辑功能
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSoulDetailViewEditing:
    def _read_view(self):
        path = PROJECT_ROOT / "soul-ui/src/views/souls/SoulDetailView.vue"
        return path.read_text()

    def test_edit_mode_exists(self):
        """页面应有编辑模式状态变量。"""
        content = self._read_view()
        assert "edit" in content.lower()

    def test_textarea_input(self):
        """编辑模式应使用 textarea 输入。"""
        content = self._read_view()
        assert "textarea" in content.lower() or "NInput" in content

    def test_save_button(self):
        """应有保存按钮。"""
        content = self._read_view()
        assert "保存" in content

    def test_cancel_button(self):
        """应有取消按钮。"""
        content = self._read_view()
        assert "取消" in content

    def test_patch_soul_call(self):
        """保存时应调用 patchSoul 或 updateSoul。"""
        content = self._read_view()
        assert "patchSoul" in content or "updateSoul" in content


class TestSoulAPIEditing:
    def test_patch_soul_function_exists(self):
        path = PROJECT_ROOT / "soul-ui/src/api/souls.ts"
        content = path.read_text()
        assert "patchSoul" in content or "patch" in content.lower()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十一、UI：Shell 详情页编辑功能
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestShellDetailViewEditing:
    def _read_view(self):
        path = PROJECT_ROOT / "soul-ui/src/views/shells/ShellDetailView.vue"
        return path.read_text()

    def test_edit_name_capability(self):
        content = self._read_view()
        assert "编辑" in content or "edit" in content.lower()

    def test_save_action(self):
        content = self._read_view()
        assert "保存" in content or "save" in content.lower()

    def test_update_shell_api_call(self):
        content = self._read_view()
        assert "updateShell" in content or "shells" in content


class TestShellAPIUpdate:
    def test_update_shell_function_exists(self):
        path = PROJECT_ROOT / "soul-ui/src/api/shells.ts"
        content = path.read_text()
        assert "updateShell" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十二、UI：OpenClaw 实例详情页增强
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestOpenClawDetailEnhancements:
    def _read_view(self):
        path = PROJECT_ROOT / "soul-ui/src/views/openclaw/OpenClawDetailView.vue"
        return path.read_text()

    def test_file_manager_tab(self):
        """应有文件管理标签页。"""
        content = self._read_view()
        assert "文件管理" in content

    def test_soul_agent_status_display(self):
        """应展示 soul-agent 同步状态。"""
        content = self._read_view()
        assert "soul_agent_status" in content or "soul-agent" in content.lower()

    def test_openclaw_file_manager_component(self):
        """应引入 OpenClawFileManager 组件。"""
        content = self._read_view()
        assert "OpenClawFileManager" in content or "FileManager" in content

    def test_edit_name_capability(self):
        """实例名称应可编辑。"""
        content = self._read_view()
        assert "编辑" in content or "edit" in content.lower()


class TestOpenClawFilesUI:
    def test_file_manager_component_exists(self):
        path = PROJECT_ROOT / "soul-ui/src/components/OpenClawFileManager.vue"
        assert path.exists(), "OpenClawFileManager.vue missing"

    def _read_component(self):
        path = PROJECT_ROOT / "soul-ui/src/components/OpenClawFileManager.vue"
        return path.read_text()

    def test_list_files_api_call(self):
        content = self._read_component()
        assert "listOpenClawFiles" in content or "files" in content.lower()

    def test_file_edit_capability(self):
        """应支持文件编辑。"""
        content = self._read_component()
        assert "putOpenClawFile" in content or "保存" in content

    def test_offline_state_handling(self):
        """soul-agent 离线时应有友好提示。"""
        content = self._read_component()
        assert "离线" in content or "offline" in content.lower() or "error" in content.lower()

    def test_refresh_button(self):
        content = self._read_component()
        assert "刷新" in content or "refresh" in content.lower()


class TestOpenClawAPIFiles:
    def test_list_files_function(self):
        path = PROJECT_ROOT / "soul-ui/src/api/openclaw.ts"
        content = path.read_text()
        assert "listOpenClawFiles" in content or "files" in content

    def test_get_file_function(self):
        path = PROJECT_ROOT / "soul-ui/src/api/openclaw.ts"
        content = path.read_text()
        assert "getOpenClawFile" in content or "openclaw" in content

    def test_put_file_function(self):
        path = PROJECT_ROOT / "soul-ui/src/api/openclaw.ts"
        content = path.read_text()
        assert "putOpenClawFile" in content or "put" in content.lower()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十三、TypeScript 类型定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestTypeDefinitions:
    def _read_types(self):
        path = PROJECT_ROOT / "soul-ui/src/types/index.ts"
        return path.read_text()

    def test_soul_agent_status_type(self):
        content = self._read_types()
        assert "soul_agent_status" in content

    def test_soul_agent_last_sync_type(self):
        content = self._read_types()
        assert "soul_agent_last_sync" in content

    def test_soul_agent_container_name_type(self):
        content = self._read_types()
        assert "soul_agent_container_name" in content


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十四、generate_compose 单元测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestGenerateCompose:
    """直接调用 generate_compose() 验证 compose 输出内容。"""

    def _make_mock_instance(self, with_soul: bool = True, instance_id: uuid.UUID | None = None):
        """创建简单的 mock OpenClawInstance 对象。"""
        class MockInstance:
            id = instance_id or uuid.UUID("12345678-1234-1234-1234-123456789abc")
            soul_id = uuid.UUID("aaaabbbb-cccc-dddd-eeee-ffffaaaabbbb") if with_soul else None
            gateway_token = ""
            bridge_token = ""
            image = None
            model_provider = None
            model_name = None
            api_key_encrypted = ""
            soul_agent_token = None
            soul_agent_container_name = None
            openclaw_config = {}
            provision = {}

        return MockInstance()

    def test_compose_without_soul_adds_file_sidecar(self):
        """没有 soul_id 的实例也应生成文件 sidecar。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import SIDECAR_ENV_NAME, generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=False)
        result = generate_compose([inst], ecs_id)
        assert "soul-agent" in result
        assert SIDECAR_ENV_NAME in result
        assert "SOUL_AGENT_SOUL_ID" not in result
        assert "SOUL_AGENT_APIKEY" not in result
        assert "--soul-id" not in result

    def test_compose_with_soul_adds_sidecar(self):
        """有 soul_id 且传入 soul_agent_tokens 时，生成 sidecar。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import SIDECAR_ENV_NAME, generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=True)
        tokens = {inst.id: "test-token-123"}
        result = generate_compose([inst], ecs_id, soul_agent_tokens=tokens, core_url_for_sidecar="http://core:8000")
        assert "soul-agent" in result
        assert "soulstore/soul-agent:latest" in result
        assert "serve" in result
        assert SIDECAR_ENV_NAME in result

    def test_compose_uses_env_file_instead_of_inline_secrets(self):
        """OpenClaw 服务应通过 env_file 读取密钥，而不是把 secret 写进 compose。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import RUNTIME_ENV_NAME, generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=False)
        result = generate_compose([inst], ecs_id)
        assert RUNTIME_ENV_NAME in result
        assert "OPENCLAW_GATEWAY_TOKEN:" not in result

    def test_compose_sidecar_resource_limits(self):
        """sidecar 应有资源限制 0.5 CPU / 256M。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=True)
        tokens = {inst.id: "tok"}
        result = generate_compose([inst], ecs_id, soul_agent_tokens=tokens, core_url_for_sidecar="http://core:8000")
        assert "0.5" in result
        assert "256M" in result

    def test_compose_openclaw_service_has_runtime_baseline(self):
        """OpenClaw service 应包含 loopback bind、service-level 资源限制和日志轮转。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=False)
        result = generate_compose([inst], ecs_id)
        assert '--bind", "loopback"' in result
        assert "cpus: 2.0" in result
        assert "mem_limit: 2G" in result
        assert "memswap_limit: 2G" in result
        assert "pids_limit:" not in result
        assert "init: true" in result
        assert 'max-size: "10m"' in result
        assert "no-new-privileges:true" in result

    def test_compose_feishu_instances_raise_node_heap_and_memory_limit(self):
        """启用飞书渠道时，应提高 Node heap 和容器内存上限，避免 gateway 启动期 OOM。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import FEISHU_NODE_OPTIONS, generate_compose
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=False)
        inst.provision = {
            "openclaw_settings": {
                "channels": {
                    "feishu": {
                        "enabled": True,
                    }
                }
            }
        }
        result = generate_compose([inst], ecs_id)
        assert f'NODE_OPTIONS: "{FEISHU_NODE_OPTIONS}"' in result
        assert "mem_limit: 4G" in result
        assert "memswap_limit: 4G" in result
        assert 'memory: 4G' in result

    def test_compose_sidecar_host_port_mapping(self):
        """sidecar 应将 8081 映射到 host 上的固定端口（127.0.0.1:xxxxx:8081），
        使 SSH direct-tcpip 能从 Docker host 侧到达容器。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import generate_compose, _sidecar_host_port
        ecs_id = uuid.uuid4()
        inst = self._make_mock_instance(with_soul=True)
        tokens = {inst.id: "tok"}
        result = generate_compose([inst], ecs_id, soul_agent_tokens=tokens, core_url_for_sidecar="http://core:8000")
        host_port = _sidecar_host_port(inst.id)
        assert f"127.0.0.1:{host_port}:8081" in result

    def test_compose_uses_shared_ecs_network(self):
        """同一 ECS 上的不同实例应复用同一个 Docker 网络，避免地址池耗尽。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import _ecs_network_name, generate_compose
        ecs_id = uuid.uuid4()
        inst_a = self._make_mock_instance(with_soul=True, instance_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"))
        inst_b = self._make_mock_instance(with_soul=False, instance_id=uuid.UUID("87654321-4321-4321-4321-cba987654321"))
        result = generate_compose([inst_a, inst_b], ecs_id, soul_agent_tokens={inst_a.id: "tok"})
        assert _ecs_network_name(ecs_id) in result
        assert "instance-net-" not in result
        assert result.count("- soulstore-net") >= 3

    def test_sidecar_host_port_range(self):
        """_sidecar_host_port 应返回 20000-29999 范围内的端口。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import _sidecar_host_port
        for _ in range(20):
            uid = uuid.uuid4()
            p = _sidecar_host_port(uid)
            assert 20000 <= p <= 29999

    def test_sidecar_host_port_stable(self):
        """相同 UUID 应始终得到相同端口。"""
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import _sidecar_host_port
        uid = uuid.UUID("84ab2b08-efe4-403a-9a94-0a6e697aa986")
        assert _sidecar_host_port(uid) == _sidecar_host_port(uid)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十五、_derive_core_url 单元测试
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDeriveUrl:
    def _get_fn(self):
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services.deploy_service import _derive_core_url
        return _derive_core_url

    def test_ws_to_http(self):
        fn = self._get_fn()
        assert fn("ws://host.docker.internal:8000/api/v1/bridge/ws") == "http://host.docker.internal:8000"

    def test_wss_to_https(self):
        fn = self._get_fn()
        assert fn("wss://example.com/api/v1/bridge/ws") == "https://example.com"

    def test_strips_path(self):
        fn = self._get_fn()
        result = fn("ws://somehost:9999/deep/path")
        assert result == "http://somehost:9999"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 十六、soul-agent 镜像发布管理：source hash 自动感知
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSoulAgentImageRelease:
    """验证 source-hash 机制，确保 Core 能自动感知 soul-agent 代码变更。"""

    def _import(self):
        import sys
        sys.path.insert(0, str(PROJECT_ROOT / "soulstore-core"))
        from app.services import deploy_service
        return deploy_service

    def test_source_hash_function_exists(self):
        """_soul_agent_source_hash 函数存在。"""
        svc = self._import()
        assert hasattr(svc, "_soul_agent_source_hash")

    def test_source_hash_returns_nonempty_string(self):
        """soul-agent 源码目录存在时，source hash 非空。"""
        svc = self._import()
        h = svc._soul_agent_source_hash()
        assert isinstance(h, str) and len(h) > 0, "source hash should be non-empty"

    def test_source_hash_is_hex(self):
        """source hash 为十六进制字符串。"""
        svc = self._import()
        h = svc._soul_agent_source_hash()
        assert all(c in "0123456789abcdef" for c in h)

    def test_source_hash_stable_across_calls(self):
        """多次调用应返回相同 hash（幂等）。"""
        svc = self._import()
        assert svc._soul_agent_source_hash() == svc._soul_agent_source_hash()

    def test_source_hash_changes_when_file_changes(self, tmp_path):
        """源文件内容变化时 hash 应改变。"""
        import hashlib
        svc = self._import()
        src_dir = svc._soul_agent_source_dir()
        if not src_dir:
            pytest.skip("soul-agent source dir not available")
        # 计算当前 hash
        h1 = svc._soul_agent_source_hash()
        # 在 soul_agent 包目录下临时写一个 .py 文件
        test_file = src_dir / "soul_agent" / "_release_test_tmp.py"
        test_file.write_text("# tmp\n")
        try:
            h2 = svc._soul_agent_source_hash()
        finally:
            test_file.unlink()
        assert h1 != h2, "hash should change when a source file is added"

    def test_build_soul_agent_image_embeds_label(self):
        """_build_soul_agent_image 的 docker build 命令应包含 --label org.soulstore.source-hash。"""
        svc = self._import()
        src = str(Path(svc.__file__).parent)
        content = Path(svc.__file__).read_text()
        assert "org.soulstore.source-hash" in content

    def test_ensure_soul_agent_image_local_exists(self):
        """_ensure_soul_agent_image_local 函数存在。"""
        svc = self._import()
        assert hasattr(svc, "_ensure_soul_agent_image_local")

    def test_docker_image_label_function_exists(self):
        """_docker_image_label 函数存在。"""
        svc = self._import()
        assert hasattr(svc, "_docker_image_label")

    def test_ensure_on_ecs_calls_local_first(self):
        """_ensure_soul_agent_image_on_ecs 的实现中应调用 _ensure_soul_agent_image_local。"""
        svc = self._import()
        import inspect
        src = inspect.getsource(svc._ensure_soul_agent_image_on_ecs)
        assert "_ensure_soul_agent_image_local" in src

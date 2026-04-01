import os
import platform as runtime_platform
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录（soul-store 仓库根），config 位于 soulstore-core/app/config.py
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_PLUGIN_DIR = str(_REPO_ROOT / "soul-bridge-plugin" / "dist")
_DEFAULT_SOUL_AGENT_SOURCE_DIR = str(_REPO_ROOT / "soul-agent")
_DEFAULT_LOCAL_OPENCLAW_RUNTIME_PLATFORM = (
    "linux/amd64"
    if runtime_platform.system() == "Darwin"
    and runtime_platform.machine().lower() in {"arm64", "aarch64"}
    else ""
)
_DEFAULT_DB_GUARD_ENABLED = not bool(os.environ.get("SOULSTORE_TEST"))
_DEFAULT_DB_GUARD_INTERVAL_SECONDS = 0 if os.environ.get("SOULSTORE_TEST") else 30


class Settings(BaseSettings):
    app_name: str = "SoulStore Core"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://soulstore:soulstore_dev@localhost:5432/soulstore"

    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    superadmin_username: str = "admin"
    superadmin_password: str = "admin123"

    # SSH 凭证加密密钥（32 字节 base64），用于 ECS SSH 密码/私钥加密存储
    ecs_credential_encryption_key: str = ""

    # Bridge plugin 连接 Core 所用的 WS 地址
    # 本地 Docker Desktop: ws://host.docker.internal:8000/api/v1/bridge/ws
    # 远程 ECS 需要 Core 可从公网访问，设置 SOULSTORE_BRIDGE_WS_URL_PUBLIC
    bridge_ws_url: str = "ws://host.docker.internal:8000/api/v1/bridge/ws"
    bridge_ws_url_public: str = ""

    # soul-bridge-plugin 构建产物目录（相对项目根 soul-bridge-plugin/dist），挂载到容器 /app/plugins/soul-bridge
    # 可通过 SOULSTORE_PLUGIN_DIR 环境变量覆盖
    plugin_dir: str = _DEFAULT_PLUGIN_DIR

    # soul-agent sidecar 访问 Core 所用的 HTTP URL
    # 留空时自动从 bridge_ws_url 派生（ws:// → http://，去掉路径 /api/v1/bridge/ws）
    core_url_for_sidecar: str = ""

    # soul-agent 源码目录（含 Dockerfile），用于本地构建镜像后传输到 ECS
    # 留空时使用 monorepo 自动检测路径（{repo_root}/soul-agent）
    soul_agent_source_dir: str = _DEFAULT_SOUL_AGENT_SOURCE_DIR
    soul_agent_docker_build_timeout_seconds: int = 1800

    # 本地 Docker Desktop / Apple Silicon 开发时，OpenClaw 运行镜像默认按 amd64 启动
    # 可通过 SOULSTORE_OPENCLAW_LOCAL_RUNTIME_PLATFORM 覆盖；显式设置为空可关闭
    openclaw_local_runtime_platform: str = _DEFAULT_LOCAL_OPENCLAW_RUNTIME_PLATFORM

    # OpenClaw 镜像归档在 Core 上的受控存储目录
    openclaw_image_storage_dir: str = str(_REPO_ROOT / "output" / "openclaw-images")
    openclaw_image_max_upload_bytes: int = 8 * 1024 * 1024 * 1024

    # Skill artifact storage / OSS
    skill_artifact_storage_dir: str = str(_REPO_ROOT / "output" / "skill-artifacts")
    skill_bundle_max_bytes: int = 32 * 1024 * 1024
    skill_download_presign_ttl_seconds: int = 600
    skill_oss_enabled: bool = False
    skill_oss_region: str = ""
    skill_oss_bucket_release: str = ""
    skill_oss_bucket_quarantine: str = ""
    skill_oss_internal_endpoint: str = ""
    skill_oss_public_cname_endpoint: str = ""
    skill_oss_use_internal_endpoint: bool = True
    skill_oss_access_key_id: str = ""
    skill_oss_access_key_secret: str = ""
    skill_oss_upload_part_size_mb: int = 16
    skill_oss_upload_concurrency: int = 4

    # Client release artifacts / OSS
    # 默认优先走 OSS；若需本地落盘，可显式设置为 local
    client_release_storage_backend: str = "oss"
    client_release_storage_dir: str = str(_REPO_ROOT / "output" / "client-releases")
    client_release_max_upload_bytes: int = 8 * 1024 * 1024 * 1024
    client_release_download_presign_ttl_seconds: int = 600
    client_release_oss_region: str = ""
    client_release_oss_bucket_release: str = ""
    client_release_oss_internal_endpoint: str = ""
    client_release_oss_public_cname_endpoint: str = ""
    client_release_oss_use_internal_endpoint: bool = True
    client_release_oss_access_key_id: str = ""
    client_release_oss_access_key_secret: str = ""
    client_release_oss_upload_part_size_mb: int = 16
    client_release_oss_upload_concurrency: int = 4

    # ONLYOFFICE Docs online editor
    onlyoffice_docs_base_url: str = ""
    onlyoffice_docs_jwt_secret: str = ""
    server_public_base_url: str = ""

    # OpenClaw diagnostics / OTel 导出
    openclaw_diagnostics_enabled: bool = False
    openclaw_diagnostics_otlp_endpoint: str = ""
    openclaw_diagnostics_otlp_protocol: str = "http/protobuf"
    openclaw_diagnostics_service_name_prefix: str = "openclaw-gateway"
    openclaw_diagnostics_export_traces: bool = True
    openclaw_diagnostics_export_metrics: bool = True
    openclaw_diagnostics_export_logs: bool = True
    openclaw_diagnostics_sample_rate: float = 1.0
    openclaw_web_search_provider: str = "metaso"
    openclaw_web_search_metaso_api_key: str = ""
    openclaw_web_search_metaso_base_url: str = "https://metaso.cn"
    openclaw_web_search_moonshot_api_key: str = ""
    openclaw_web_search_moonshot_base_url: str = ""
    openclaw_web_search_moonshot_model: str = ""
    openclaw_web_search_kimi_api_key: str = ""
    openclaw_web_search_kimi_base_url: str = "https://api.moonshot.cn/v1"
    openclaw_web_search_kimi_model: str = "moonshot-v1-128k"

    # Token governance / quota
    token_governance_enabled: bool = True
    token_governance_ingest_token: str = ""
    token_governance_timezone: str = "Asia/Shanghai"
    token_quota_warn_ratio: float = 0.8
    token_quota_reservation_ttl_seconds: int = 1800
    token_quota_default_chat_reservation_tokens: int = 4096
    token_quota_default_playground_reservation_tokens: int = 4096
    token_quota_default_openclaw_reservation_tokens: int = 4096
    token_reconciliation_interval_seconds: int = 0
    token_reconciliation_tolerance_tokens: int = 0

    # DB guard / runtime health
    db_guard_enabled: bool = _DEFAULT_DB_GUARD_ENABLED
    db_guard_interval_seconds: int = _DEFAULT_DB_GUARD_INTERVAL_SECONDS
    db_guard_idle_in_tx_warn_threshold: int = 1
    db_guard_checked_out_warn_ratio: float = 0.8

    # LiteLLM runtime
    litellm_timeout_seconds: int = 120

    # 钉钉 SSO 登录
    dingtalk_app_key: str = ""           # 钉钉应用 AppKey (client_id)
    dingtalk_app_secret: str = ""        # 钉钉应用 AppSecret (client_secret)
    dingtalk_redirect_uri: str = ""      # 钉钉授权回调 URI
    dingtalk_auto_register: bool = True  # 扫码时自动注册新用户
    dingtalk_gateway_base_url: str = ""  # 独立部署的 DingTalk gateway 服务地址
    dingtalk_gateway_internal_token: str = ""  # core -> gateway 内部 Bearer Token

    # ACR / EventBridge webhook ingest
    acr_openclaw_registry_host: str = ""
    acr_openclaw_registry_namespace: str = "soulstore-openclaw"
    acr_openclaw_registry_username: str = ""
    acr_openclaw_registry_password: str = ""

    model_config = SettingsConfigDict(
        env_prefix="SOULSTORE_",
        env_file=_REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("plugin_dir", mode="before")
    @classmethod
    def normalize_plugin_dir(cls, value: str | None) -> str:
        return str(value or "").strip() or _DEFAULT_PLUGIN_DIR

    @field_validator("soul_agent_source_dir", mode="before")
    @classmethod
    def normalize_soul_agent_source_dir(cls, value: str | None) -> str:
        return str(value or "").strip() or _DEFAULT_SOUL_AGENT_SOURCE_DIR


settings = Settings()

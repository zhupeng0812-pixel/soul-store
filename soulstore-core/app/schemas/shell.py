import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ShellCreate(BaseModel):
    name: str
    shell_type: str = "generic"
    agent_type: str = "openclaw"
    source: str = "manual"
    provision: dict = {}
    endpoints: dict = {}
    network: dict = {}
    capabilities: dict = {}
    hardware: dict = {}
    org_id: uuid.UUID | None = None
    ecs_id: uuid.UUID | None = None
    soul_id: uuid.UUID | None = None


class ShellUpdate(BaseModel):
    name: str | None = None
    agent_type: str | None = None
    provision: dict | None = None
    endpoints: dict | None = None
    network: dict | None = None
    capabilities: dict | None = None
    hardware: dict | None = None
    soul_id: uuid.UUID | None = None


class ShellHeartbeatUpdate(BaseModel):
    health: dict = {}
    endpoints: dict | None = None


class ShellResponse(BaseModel):
    id: uuid.UUID
    name: str
    shell_type: str
    agent_type: str
    source: str
    provision: dict
    endpoints: dict
    network: dict
    capabilities: dict
    hardware: dict
    health: dict
    org_id: uuid.UUID | None
    owner_id: uuid.UUID | None
    ecs_id: uuid.UUID | None
    soul_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ShellListResponse(BaseModel):
    id: uuid.UUID
    name: str
    shell_type: str
    agent_type: str
    health: dict
    org_id: uuid.UUID | None
    owner_id: uuid.UUID | None
    ecs_id: uuid.UUID | None
    soul_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedShellListResponse(BaseModel):
    total: int
    items: list[ShellListResponse]


# ── OpenClaw 专属 ──────────────────────────────────────────────


class OpenClawInstanceCreate(BaseModel):
    """创建 OpenClaw 类型的壳"""
    name: str
    source: Literal["platform", "local_manual"] = "platform"
    ecs_id: uuid.UUID | None = None
    soul_id: uuid.UUID | None = None
    org_id: uuid.UUID | None = None
    image_id: uuid.UUID | None = None
    llm_access_mode: Literal["gateway", "direct"] = "gateway"

    # AI 模型配置
    model_provider: str = "anthropic"
    model_name: str = "anthropic/claude-sonnet-4-20250514"
    api_key: str | None = None
    model_base_url: str | None = None

    # 可选覆盖
    provision: dict = {}
    endpoints: dict = {}
    network: dict = {}
    capabilities: dict = {}
    hardware: dict = {}
    browser_enabled: bool | None = None
    kimi_web_search_enabled: bool | None = None


class OpenClawInstanceUpdate(BaseModel):
    name: str | None = None
    soul_id: uuid.UUID | None = None
    image_id: uuid.UUID | None = None
    llm_access_mode: Literal["gateway", "direct"] | None = None
    model_provider: str | None = None
    model_name: str | None = None
    api_key: str | None = None
    model_base_url: str | None = None
    browser_enabled: bool | None = None
    kimi_web_search_enabled: bool | None = None


class OpenClawLocalRegistrationRequest(BaseModel):
    name: str | None = None
    platform_os: str | None = None
    endpoints: dict = Field(default_factory=dict)
    network: dict = Field(default_factory=dict)
    capabilities: dict = Field(default_factory=dict)
    hardware: dict = Field(default_factory=dict)
    health: dict = Field(default_factory=dict)


class OpenClawInstanceResponse(ShellResponse):
    """Shell 基础字段 + OpenClaw 扩展字段"""
    gateway_token: str | None = None
    bridge_token: str | None = None
    image_id: uuid.UUID | None = None
    image_name: str | None = None
    image_source_type: str | None = None
    image_ref: str | None = None
    llm_access_mode: str = "gateway"
    llm_client_key_id: uuid.UUID | None = None
    llm_last_synced_at: datetime | None = None
    llm_sync_error: str | None = None
    model_provider: str | None = None
    model_name: str | None = None
    deploy_status: str = "pending"
    deployed_at: datetime | None = None
    bridge_connected: bool = False
    platform_os: str | None = None
    chat_ready: bool = False
    chat_ready_blockers: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class OpenClawInstanceListResponse(ShellListResponse):
    image_id: uuid.UUID | None = None
    image_name: str | None = None
    image_source_type: str | None = None
    image_ref: str | None = None
    llm_access_mode: str = "gateway"
    llm_client_key_id: uuid.UUID | None = None
    deploy_status: str = "pending"
    bridge_connected: bool = False
    model_provider: str | None = None
    model_name: str | None = None
    platform_os: str | None = None
    chat_ready: bool = False
    chat_ready_blockers: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class PaginatedOpenClawInstanceListResponse(BaseModel):
    total: int
    items: list[OpenClawInstanceListResponse]


class OpenClawFeishuChannelConfig(BaseModel):
    enabled: bool = False
    app_id: str = ""
    app_secret: str = ""
    bot_name: str | None = None
    domain: str | None = None
    connection_mode: Literal["websocket", "webhook"] = "websocket"
    verification_token: str | None = None
    encrypt_key: str | None = None
    dm_policy: Literal["pairing", "allowlist", "open", "disabled"] = "pairing"
    allow_from: list[str] = Field(default_factory=list)
    group_policy: Literal["open", "allowlist", "disabled"] = "open"
    group_allow_from: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_required_fields(self) -> "OpenClawFeishuChannelConfig":
        if not self.enabled:
            return self
        if not self.app_id.strip():
            raise ValueError("feishu.app_id is required when enabled")
        if not self.app_secret.strip():
            raise ValueError("feishu.app_secret is required when enabled")
        if self.connection_mode == "webhook" and not (self.verification_token or "").strip():
            raise ValueError("feishu.verification_token is required in webhook mode")
        return self


class OpenClawDiscordChannelConfig(BaseModel):
    enabled: bool = False
    token: str = ""
    dm_policy: Literal["open", "allowlist", "disabled"] = "open"
    allow_from: list[str] = Field(default_factory=list)
    group_mode: Literal["open", "disabled"] = "open"
    require_mention: bool = True

    @model_validator(mode="after")
    def validate_required_fields(self) -> "OpenClawDiscordChannelConfig":
        if not self.enabled:
            return self
        if not self.token.strip():
            raise ValueError("discord.token is required when enabled")
        return self


class OpenClawDingtalkChannelConfig(BaseModel):
    enabled: bool = False
    client_id: str = ""
    client_secret: str = ""
    dm_policy: Literal["open", "pairing", "allowlist"] = "open"
    allow_from: list[str] = Field(default_factory=list)
    group_policy: Literal["open", "allowlist"] = "open"
    separate_session_by_conversation: bool = True
    shared_memory_across_conversations: bool = False
    enable_media_upload: bool = True
    system_prompt: str = ""
    async_mode: bool = False
    ack_text: str = ""
    session_timeout_ms: int = 1_800_000

    @model_validator(mode="after")
    def validate_required_fields(self) -> "OpenClawDingtalkChannelConfig":
        if not self.enabled:
            return self
        if not self.client_id.strip():
            raise ValueError("dingtalk.client_id is required when enabled")
        if not self.client_secret.strip():
            raise ValueError("dingtalk.client_secret is required when enabled")
        if self.session_timeout_ms <= 0:
            raise ValueError("dingtalk.session_timeout_ms must be greater than 0")
        return self


class OpenClawChannelSettingsUpdate(BaseModel):
    feishu: OpenClawFeishuChannelConfig = Field(default_factory=OpenClawFeishuChannelConfig)
    dingtalk: OpenClawDingtalkChannelConfig = Field(default_factory=OpenClawDingtalkChannelConfig)
    discord: OpenClawDiscordChannelConfig = Field(default_factory=OpenClawDiscordChannelConfig)


class OpenClawChannelSettingsResponse(OpenClawChannelSettingsUpdate):
    config_mode: Literal["generated", "manual"] = "generated"
    remote_synced: bool = False
    remote_sync_error: str | None = None
    remote_path: str | None = None
    runtime_applied: bool = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None


class OpenClawSecretEnvItemResponse(BaseModel):
    key: str
    has_value: bool = False
    masked: str = ""
    source: Literal["instance"] = "instance"


class OpenClawSecretEnvResponse(BaseModel):
    items: list[OpenClawSecretEnvItemResponse] = Field(default_factory=list)
    remote_synced: bool = False
    remote_sync_error: str | None = None
    remote_path: str | None = None
    runtime_applied: bool = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None


class OpenClawSecretEnvUpdateRequest(BaseModel):
    values: dict[str, str | None] = Field(default_factory=dict)
    clear_keys: list[str] = Field(default_factory=list)


class OpenClawEnvironmentCapability(BaseModel):
    key: str
    label: str
    installed: bool = False
    version: str | None = None
    source: str | None = None
    health: str = "unknown"


class OpenClawEnvironmentOverviewResponse(BaseModel):
    instance_id: uuid.UUID
    instance_name: str
    runtime_type: str = "docker_openclaw"
    platform_os: str = "linux"
    package_manager: str | None = None
    supports_managed_install: bool = False
    live_probe_ok: bool = False
    persistence_mode: str = "runtime_only"
    available_bins: list[str] = Field(default_factory=list)
    available_env: list[str] = Field(default_factory=list)
    capabilities: list[OpenClawEnvironmentCapability] = Field(default_factory=list)
    last_environment_change_at: datetime | None = None
    notes: list[str] = Field(default_factory=list)


class OpenClawEnvironmentRecipeResponse(BaseModel):
    recipe_key: str
    label: str
    description: str
    capability_keys: list[str] = Field(default_factory=list)
    supported: bool = False
    unavailable_reason: str | None = None
    requires_restart: bool = False
    requires_rebuild: bool = True
    persistence_mode: str = "runtime_only"


class OpenClawEnvironmentMissingCapability(BaseModel):
    key: str
    label: str
    requirement_type: str
    required_values: list[str] = Field(default_factory=list)
    recipe_key: str | None = None
    supported: bool = False
    message: str


class OpenClawEnvironmentDiagnosisRequest(BaseModel):
    skill_id: uuid.UUID | None = None
    skill_slug: str | None = None


class OpenClawEnvironmentDiagnosisResponse(BaseModel):
    scope: Literal["instance", "skill"] = "instance"
    instance_id: uuid.UUID
    instance_name: str
    skill_id: uuid.UUID | None = None
    skill_slug: str | None = None
    skill_display_name: str | None = None
    platform_os: str = "linux"
    supports_managed_install: bool = False
    missing_capabilities: list[OpenClawEnvironmentMissingCapability] = Field(default_factory=list)
    unsupported_requirements: list[str] = Field(default_factory=list)
    recommended_recipes: list[OpenClawEnvironmentRecipeResponse] = Field(default_factory=list)
    needs_restart: bool = False
    requires_rebuild: bool = True
    persistence_mode: str = "runtime_only"
    notes: list[str] = Field(default_factory=list)


class OpenClawEnvironmentTaskCreateRequest(BaseModel):
    recipe_key: str
    trigger_source: str = "manual"
    skill_id: uuid.UUID | None = None
    skill_slug: str | None = None


class OpenClawEnvironmentTaskResponse(BaseModel):
    id: str
    instance_id: str
    instance_name: str
    recipe_key: str
    recipe_label: str
    capability_keys: list[str] = Field(default_factory=list)
    trigger_source: str
    skill_id: str | None = None
    skill_slug: str | None = None
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    logs: list[str] = Field(default_factory=list)
    error: str | None = None
    requires_restart: bool = False
    requires_rebuild: bool = True
    persistence_mode: str = "runtime_only"


class OpenClawJsonConfigUpdate(BaseModel):
    mode: Literal["generated", "manual"] = "generated"
    config: dict | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> "OpenClawJsonConfigUpdate":
        if self.mode == "manual" and not isinstance(self.config, dict):
            raise ValueError("manual mode requires config")
        return self


class OpenClawJsonConfigResponse(BaseModel):
    mode: Literal["generated", "manual"] = "generated"
    generated_config: dict
    manual_config: dict | None = None
    effective_config: dict
    remote_synced: bool = False
    remote_sync_error: str | None = None
    remote_path: str | None = None
    runtime_applied: bool = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None


class OpenClawRuntimeModelResponse(BaseModel):
    full_name: str
    model_id: str | None = None
    provider_name: str | None = None
    provider_display_name: str | None = None
    model_name: str
    display_name: str
    input_modalities: list[str] = Field(default_factory=lambda: ["text"])
    reasoning: bool = False
    is_default: bool = False
    sort_order: int = 0
    config: dict = Field(default_factory=dict)


class OpenClawRuntimeModelsResponse(BaseModel):
    mode: Literal["generated", "manual"] = "generated"
    primary_model_full_name: str | None = None
    models: list[OpenClawRuntimeModelResponse] = Field(default_factory=list)

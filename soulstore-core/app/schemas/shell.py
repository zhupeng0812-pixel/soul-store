import uuid
from datetime import datetime
from pydantic import BaseModel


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


# ── OpenClaw 专属 ──────────────────────────────────────────────


class OpenClawInstanceCreate(BaseModel):
    """创建 OpenClaw 类型的壳"""
    name: str
    ecs_id: uuid.UUID
    soul_id: uuid.UUID | None = None
    org_id: uuid.UUID | None = None
    image_id: uuid.UUID | None = None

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


class OpenClawInstanceUpdate(BaseModel):
    name: str | None = None
    soul_id: uuid.UUID | None = None
    image_id: uuid.UUID | None = None
    model_provider: str | None = None
    model_name: str | None = None
    api_key: str | None = None
    model_base_url: str | None = None


class OpenClawInstanceResponse(ShellResponse):
    """Shell 基础字段 + OpenClaw 扩展字段"""
    gateway_token: str | None = None
    bridge_token: str | None = None
    image_id: uuid.UUID | None = None
    image_name: str | None = None
    image_source_type: str | None = None
    image_ref: str | None = None
    model_provider: str | None = None
    model_name: str | None = None
    deploy_status: str = "pending"
    deployed_at: datetime | None = None
    bridge_connected: bool = False

    model_config = {"from_attributes": True}


class OpenClawInstanceListResponse(ShellListResponse):
    image_id: uuid.UUID | None = None
    image_name: str | None = None
    image_source_type: str | None = None
    image_ref: str | None = None
    deploy_status: str = "pending"
    bridge_connected: bool = False
    model_provider: str | None = None
    model_name: str | None = None

    model_config = {"from_attributes": True}

import uuid
from datetime import datetime

from pydantic import BaseModel


class SoulCreate(BaseModel):
    name: str
    owner_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    soul: str = ""
    identity: str = ""
    user: str = ""
    agents: str = ""
    bootstrap: str = ""
    tools: str = ""
    heartbeat: str = ""
    memory: str = ""

class SoulUpdate(BaseModel):
    name: str | None = None
    soul: str | None = None
    identity: str | None = None
    user: str | None = None
    agents: str | None = None
    bootstrap: str | None = None
    tools: str | None = None
    heartbeat: str | None = None
    memory: str | None = None

class SoulResponse(BaseModel):
    id: uuid.UUID
    name: str
    version: int
    template_id: uuid.UUID | None
    soul: str
    identity: str
    user: str
    agents: str
    bootstrap: str
    tools: str
    heartbeat: str
    memory: str
    owner_id: uuid.UUID
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

class SoulListResponse(BaseModel):
    id: uuid.UUID
    name: str
    version: int
    template_id: uuid.UUID | None
    owner_id: uuid.UUID
    owner_display_name: str | None = None
    owner_username: str | None = None
    owner_department_ids: list[uuid.UUID] = []
    owner_department_names: list[str] = []
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedSoulListResponse(BaseModel):
    total: int
    items: list[SoulListResponse]


class SoulImportRequest(BaseModel):
    """导入灵魂，与 SoulCreate 结构一致（兼容 OpenClaw/Nanobot 导出 JSON）"""
    name: str
    owner_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    soul: str = ""
    identity: str = ""
    user: str = ""
    agents: str = ""
    bootstrap: str = ""
    tools: str = ""
    heartbeat: str = ""
    memory: str = ""


class SoulVersionResponse(BaseModel):
    id: uuid.UUID
    soul_id: uuid.UUID
    version: int
    soul: str
    identity: str
    user: str
    agents: str
    bootstrap: str
    tools: str
    heartbeat: str
    memory: str
    changed_by: uuid.UUID | None
    change_summary: str
    created_at: datetime

    model_config = {"from_attributes": True}

import uuid
from datetime import datetime
from pydantic import BaseModel


class ShellCreate(BaseModel):
    name: str
    agent_type: str = "openclaw"
    source: str = "manual"
    provision: dict = {}
    endpoints: dict = {}
    network: dict = {}
    capabilities: dict = {}
    hardware: dict = {}
    org_id: uuid.UUID | None = None


class ShellUpdate(BaseModel):
    name: str | None = None
    agent_type: str | None = None
    provision: dict | None = None
    endpoints: dict | None = None
    network: dict | None = None
    capabilities: dict | None = None
    hardware: dict | None = None


class ShellHeartbeatUpdate(BaseModel):
    health: dict = {}
    endpoints: dict | None = None


class ShellResponse(BaseModel):
    id: uuid.UUID
    name: str
    agent_type: str
    source: str
    provision: dict
    endpoints: dict
    network: dict
    capabilities: dict
    hardware: dict
    health: dict
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ShellListResponse(BaseModel):
    id: uuid.UUID
    name: str
    agent_type: str
    health: dict
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

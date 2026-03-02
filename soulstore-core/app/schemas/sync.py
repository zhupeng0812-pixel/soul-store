import uuid
from typing import Optional

from pydantic import BaseModel


class SyncStatusResponse(BaseModel):
    soul_id: uuid.UUID
    version: int
    has_update: bool = False


class SyncPullRequest(BaseModel):
    soul_id: uuid.UUID
    from_version: int = 0


class SyncPullResponse(BaseModel):
    soul_id: uuid.UUID
    version: int
    soul: str = ""
    identity: str = ""
    user: str = ""
    agents: str = ""
    bootstrap: str = ""
    tools: str = ""
    heartbeat: str = ""
    memory: str = ""
    change_summary: str = ""


class SyncPushRequest(BaseModel):
    soul_id: uuid.UUID
    base_version: int
    name: str | None = None
    soul: str | None = None
    identity: str | None = None
    user: str | None = None
    agents: str | None = None
    bootstrap: str | None = None
    tools: str | None = None
    heartbeat: str | None = None
    memory: str | None = None
    change_summary: str = ""
    field: str | None = None  # e.g. "MEMORY.md" – triggers policy check


class SyncPushResponse(BaseModel):
    soul_id: uuid.UUID
    new_version: int
    status: str = "ok"


class SyncHeartbeatRequest(BaseModel):
    instance_id: Optional[uuid.UUID] = None  # optional: sidecar may not know its instance_id
    soul_id: uuid.UUID
    local_version: int = 0
    status: str = "ok"
    soul_agent_version: Optional[str] = None


class SyncEventResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    soul_id: uuid.UUID
    instance_id: Optional[uuid.UUID] = None
    direction: str
    field: Optional[str] = None
    content: Optional[str] = None
    local_version: int
    core_version: int
    status: str
    reviewed_by: Optional[uuid.UUID] = None
    reviewed_at: Optional[str] = None
    change_summary: Optional[str] = None


class ReviewEventRequest(BaseModel):
    action: str  # "accept" | "reject"

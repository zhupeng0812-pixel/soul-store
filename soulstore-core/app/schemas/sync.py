import uuid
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


class SyncPushResponse(BaseModel):
    soul_id: uuid.UUID
    new_version: int
    status: str = "ok"

import uuid
from datetime import datetime
from pydantic import BaseModel

class TemplateCreate(BaseModel):
    name: str
    description: str = ""
    category: str = "general"
    tags: list[str] = []
    icon: str = "🤖"
    soul: str = ""
    identity: str = ""
    user: str = ""
    agents: str = ""
    bootstrap: str = ""
    tools: str = ""
    heartbeat: str = ""

class TemplateUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    icon: str | None = None
    soul: str | None = None
    identity: str | None = None
    user: str | None = None
    agents: str | None = None
    bootstrap: str | None = None
    tools: str | None = None
    heartbeat: str | None = None

class TemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    category: str
    tags: list[str]
    icon: str
    is_builtin: bool
    soul: str
    identity: str
    user: str
    agents: str
    bootstrap: str
    tools: str
    heartbeat: str
    usage_count: int
    author_id: uuid.UUID | None
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

class TemplateListResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    category: str
    tags: list[str]
    icon: str
    is_builtin: bool
    usage_count: int
    author_id: uuid.UUID | None
    org_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

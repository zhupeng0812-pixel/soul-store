import uuid
from datetime import datetime
from pydantic import BaseModel


class RoleCreate(BaseModel):
    name: str
    display_name: str
    description: str = ""
    org_id: uuid.UUID | None = None
    permissions: list[str] = []


class RoleUpdate(BaseModel):
    name: str | None = None
    display_name: str | None = None
    description: str | None = None
    permissions: list[str] | None = None


class RoleResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    name: str
    display_name: str
    description: str
    is_builtin: bool
    permissions: list
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RoleListResponse(BaseModel):
    id: uuid.UUID
    name: str
    display_name: str
    is_builtin: bool
    org_id: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}

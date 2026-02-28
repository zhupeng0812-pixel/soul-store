import uuid
from datetime import datetime
from pydantic import BaseModel


class OrgCreate(BaseModel):
    name: str
    logo: str | None = None
    plan: str = "free"
    settings: dict = {}


class OrgUpdate(BaseModel):
    name: str | None = None
    logo: str | None = None
    plan: str | None = None
    settings: dict | None = None


class OrgResponse(BaseModel):
    id: uuid.UUID
    name: str
    logo: str | None
    owner_id: uuid.UUID | None
    plan: str
    settings: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrgListResponse(BaseModel):
    id: uuid.UUID
    name: str
    plan: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DepartmentCreate(BaseModel):
    name: str
    parent_id: uuid.UUID | None = None
    sort_order: int = 0
    leader_user_id: uuid.UUID | None = None


class DepartmentUpdate(BaseModel):
    name: str | None = None
    parent_id: uuid.UUID | None = None
    sort_order: int | None = None
    leader_user_id: uuid.UUID | None = None


class DepartmentMembersUpdate(BaseModel):
    user_ids: list[uuid.UUID]


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    name: str
    parent_id: uuid.UUID | None
    sort_order: int
    leader_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

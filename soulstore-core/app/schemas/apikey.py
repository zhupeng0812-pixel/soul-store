import uuid
from datetime import datetime
from pydantic import BaseModel


class ApiKeyCreate(BaseModel):
    name: str
    permissions: list[str] = []


class ApiKeyCreateResponse(BaseModel):
    id: uuid.UUID
    name: str
    key: str  # 仅创建时返回一次，后续不可再获取
    key_prefix: str
    permissions: list[str]
    created_at: datetime


class ApiKeyResponse(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    permissions: list
    last_used_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApiKeyListResponse(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    last_used_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}

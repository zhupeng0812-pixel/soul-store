import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

OpenClawImageSourceType = Literal["registry", "uploaded_archive", "remote_archive"]


class OpenClawImageCreate(BaseModel):
    name: str
    source_type: OpenClawImageSourceType
    image_ref: str
    archive_url: str | None = None
    note: str | None = None
    enabled: bool = True


class OpenClawImageUpdate(BaseModel):
    name: str | None = None
    source_type: OpenClawImageSourceType | None = None
    image_ref: str | None = None
    archive_url: str | None = None
    note: str | None = None
    enabled: bool | None = None


class OpenClawImageResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    name: str
    source_type: OpenClawImageSourceType
    image_ref: str
    archive_url: str | None
    original_file_name: str | None
    stored_path: str | None
    file_size_bytes: int | None
    file_sha256: str | None
    note: str | None
    uploaded_by: uuid.UUID | None
    uploaded_by_name: str | None = None
    is_builtin: bool
    enabled: bool
    instance_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


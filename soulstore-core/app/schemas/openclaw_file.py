from datetime import datetime

from pydantic import BaseModel


class OpenClawRemoteTextFileResponse(BaseModel):
    kind: str = "text"
    path: str
    content: str
    size: int
    updated_at: datetime | None = None
    version_token: str
    content_type: str = "text/plain"


class OpenClawRemoteTextFileWriteRequest(BaseModel):
    content: str
    base_version_token: str | None = None
    force: bool = False


class OpenClawRemoteTextFileWriteResponse(BaseModel):
    ok: bool = True
    path: str
    size: int
    updated_at: datetime | None = None
    version_token: str


class OpenClawRemoteFileConflictResponse(BaseModel):
    detail: str = "remote file has changed"
    error_code: str = "remote_file_conflict"
    current_version_token: str | None = None
    remote_updated_at: datetime | None = None
    remote_size: int | None = None
    can_force: bool = True

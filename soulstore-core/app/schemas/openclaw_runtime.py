import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OpenClawSkillRoot(BaseModel):
    scope: str
    path: str
    exists: bool = False


class OpenClawAppSkillEntry(BaseModel):
    slug: str
    path: str
    updated_at: datetime | None = None
    description: str | None = None
    scope: str = "bundled"
    source_root: str | None = None


class OpenClawAppSkillListResponse(BaseModel):
    root: str
    root_exists: bool
    roots: list[OpenClawSkillRoot] = Field(default_factory=list)
    entries: list[OpenClawAppSkillEntry]


class OpenClawRuntimePlatformSkillRef(BaseModel):
    id: uuid.UUID
    slug: str
    display_name: str
    description: str | None = None
    category: str
    is_builtin: bool = False
    source_type: str | None = None
    visibility: str | None = None


class OpenClawRuntimePlatformReleaseRef(BaseModel):
    id: uuid.UUID
    version: str
    release_status: str


class OpenClawRuntimePlatformInstallRef(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    release_id: uuid.UUID | None = None
    enabled: bool
    config: dict[str, Any] = Field(default_factory=dict)
    install_state: str
    runtime_status: str | None = None
    last_synced_at: datetime | None = None
    last_error: str | None = None
    installed_at: datetime
    updated_at: datetime
    skill: OpenClawRuntimePlatformSkillRef | None = None
    release: OpenClawRuntimePlatformReleaseRef | None = None


class OpenClawRuntimeSkillEntry(BaseModel):
    slug: str
    path: str
    updated_at: datetime | None = None
    description: str | None = None
    scope: str = "bundled"
    source_root: str | None = None
    enabled: bool = False
    config: dict[str, Any] = Field(default_factory=dict)
    platform_install: OpenClawRuntimePlatformInstallRef | None = None


class OpenClawRuntimeSkillMismatch(BaseModel):
    slug: str
    reason: str
    enabled: bool = False
    config: dict[str, Any] = Field(default_factory=dict)
    platform_install: OpenClawRuntimePlatformInstallRef


class OpenClawRuntimeSkillUpdateRequest(BaseModel):
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class OpenClawRuntimeSkillInstallFromUrlRequest(BaseModel):
    download_url: str
    namespace: str | None = None
    name: str | None = None
    version: str | None = None


class OpenClawRuntimeSkillListResponse(BaseModel):
    root: str
    root_exists: bool
    roots: list[OpenClawSkillRoot] = Field(default_factory=list)
    current_agent_id: str = "main"
    config_path: str | None = None
    config_exists: bool = False
    config_loaded: bool = False
    config_error: str | None = None
    entries: list[OpenClawRuntimeSkillEntry] = Field(default_factory=list)
    mismatches: list[OpenClawRuntimeSkillMismatch] = Field(default_factory=list)

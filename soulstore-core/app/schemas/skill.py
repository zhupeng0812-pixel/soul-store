"""Skill and release Pydantic schemas."""
import re
import uuid
from datetime import datetime
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


_ALLOWED_CREDENTIAL_INPUTS = {"password", "text", "url"}


def _normalize_string(value: object) -> str:
    return str(value or "").strip()


def _normalize_string_list(values: object) -> list[str]:
    if not isinstance(values, list):
        return []
    items: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = _normalize_string(raw_value)
        if not value or value in seen:
            continue
        seen.add(value)
        items.append(value)
    return items


def _normalize_bool(value: object, *, default: bool) -> bool:
    if value is None:
        return default
    return bool(value)


def _build_credential_id(raw_value: object, env_name: str) -> str:
    normalized = _normalize_string(raw_value)
    if normalized:
        return normalized
    generated = re.sub(r"[^a-z0-9]+", "_", env_name.lower()).strip("_")
    return generated or "credential"


def normalize_skill_credentials(raw_credentials: object) -> list[dict[str, Any]]:
    if not isinstance(raw_credentials, list):
        return []

    items: list[dict[str, Any]] = []
    seen_envs: set[str] = set()
    for raw_item in raw_credentials:
        if not isinstance(raw_item, dict):
            continue

        env_name = _normalize_string(raw_item.get("env"))
        if not env_name or env_name in seen_envs:
            continue

        secret = _normalize_bool(raw_item.get("secret"), default=True)
        input_kind = _normalize_string(raw_item.get("input")).lower()
        if input_kind not in _ALLOWED_CREDENTIAL_INPUTS:
            input_kind = "password" if secret else "text"

        items.append(
            {
                "id": _build_credential_id(raw_item.get("id"), env_name),
                "env": env_name,
                "label": _normalize_string(raw_item.get("label")) or env_name,
                "description": _normalize_string(raw_item.get("description")),
                "secret": secret,
                "required": _normalize_bool(raw_item.get("required"), default=True),
                "input": input_kind,
                "help_url": _normalize_string(raw_item.get("help_url")) or None,
                "group": _normalize_string(raw_item.get("group")) or None,
            }
        )
        seen_envs.add(env_name)

    return items


def parse_skill_md(content: str) -> dict:
    """Parse SKILL.md frontmatter and extract normalized metadata."""
    normalized = (content or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"^(?:[ \t]*\n)+", "", normalized)
    match = re.match(r"^[ \t]*---\s*\n(.*?)\n[ \t]*---(?:\s*\n|$)", normalized, re.DOTALL)
    if not match:
        raise ValueError("Invalid SKILL.md: missing YAML frontmatter (expected --- block)")

    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid SKILL.md: YAML parse error: {e}")

    openclaw_meta: dict = (
        (meta.get("metadata") or {}).get("openclaw")
        or (meta.get("metadata") or {}).get("clawdbot")
        or {}
    )
    requires: dict = openclaw_meta.get("requires") or {}
    credentials = normalize_skill_credentials(openclaw_meta.get("credentials"))
    requires_env = _normalize_string_list(requires.get("env"))
    for credential in credentials:
        env_name = credential.get("env")
        if env_name and env_name not in requires_env:
            requires_env.append(env_name)

    return {
        "slug": str(meta.get("name", "")).strip(),
        "description": str(meta.get("description", "")).strip(),
        "version": str(meta.get("version", "0.1.0")).strip(),
        "credentials": credentials,
        "requires_env": requires_env,
        "requires_bins": _normalize_string_list(requires.get("bins")),
        "requires_os": _normalize_string_list(openclaw_meta.get("os")),
    }


VALID_TRANSITIONS: dict[str, list[str]] = {
    "draft": ["pending_review"],
    "pending_review": ["approved", "rejected"],
    "rejected": ["pending_review"],
    "approved": ["deprecated"],
    "deprecated": ["approved"],
}

VALID_RELEASE_TRANSITIONS: dict[str, list[str]] = {
    "draft": ["pending_review"],
    "pending_review": ["approved", "rejected"],
    "rejected": ["pending_review"],
    "approved": ["deprecated"],
    "deprecated": ["approved"],
}


def validate_transition(current: str, target: str) -> None:
    allowed = VALID_TRANSITIONS.get(current, [])
    if target not in allowed:
        raise ValueError(
            f"Cannot transition from '{current}' to '{target}'. Allowed: {allowed}"
        )


def validate_release_transition(current: str, target: str) -> None:
    allowed = VALID_RELEASE_TRANSITIONS.get(current, [])
    if target not in allowed:
        raise ValueError(
            f"Cannot transition from '{current}' to '{target}'. Allowed: {allowed}"
        )


class SkillCreate(BaseModel):
    display_name: str
    skill_content: str
    category: str = "tool"
    tags: list[str] = Field(default_factory=list)
    extra_files: dict[str, str] = Field(default_factory=dict)
    slug: str | None = None
    description: str | None = None
    version: str | None = None
    requires_env: list[str] | None = None
    requires_bins: list[str] | None = None
    requires_os: list[str] | None = None
    source_type: str = "upload_bundle"
    visibility: str = "private"

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        allowed = {"tool", "strategy", "integration", "workflow"}
        if v not in allowed:
            raise ValueError(f"category must be one of {allowed}")
        return v


class SkillUpdate(BaseModel):
    display_name: str | None = None
    skill_content: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    extra_files: dict[str, str] | None = None
    description: str | None = None
    version: str | None = None
    requires_env: list[str] | None = None
    requires_bins: list[str] | None = None
    requires_os: list[str] | None = None
    visibility: str | None = None


class SkillReleaseCreate(BaseModel):
    skill_content: str
    extra_files: dict[str, str] = Field(default_factory=dict)
    description: str | None = None
    version: str | None = None
    requires_env: list[str] | None = None
    requires_bins: list[str] | None = None
    requires_os: list[str] | None = None
    source_ref: dict[str, Any] = Field(default_factory=dict)


class SkillArtifactResponse(BaseModel):
    id: uuid.UUID
    release_id: uuid.UUID
    artifact_type: str
    storage_backend: str
    oss_bucket: str | None
    oss_key: str | None
    sha256: str
    size: int
    compressed_size: int
    content_type: str | None
    install_required: bool
    lazy_download: bool
    artifact_manifest_json: dict[str, Any]
    created_at: datetime
    download_url: str | None = None
    download_path: str | None = None

    model_config = {"from_attributes": True}


class SkillPackageRef(BaseModel):
    id: uuid.UUID
    slug: str
    display_name: str
    description: str | None
    version: str
    category: str
    tags: list[str]
    status: str
    is_builtin: bool
    install_count: int
    created_at: datetime
    requires_bins: list[str]
    requires_env: list[str]
    source_type: str
    visibility: str
    latest_release_id: uuid.UUID | None = None
    latest_approved_release_id: uuid.UUID | None = None
    latest_release_status: str | None = None
    latest_approved_version: str | None = None

    model_config = {"from_attributes": True}


class SkillReleaseResponse(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    version: str
    release_status: str
    manifest_json: dict[str, Any]
    skill_content_snapshot: str
    extra_files_snapshot: dict[str, Any]
    source_ref_json: dict[str, Any]
    validation_summary: dict[str, Any]
    review_note: str | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    created_by: uuid.UUID | None
    artifact_digest: str | None
    artifact_count: int
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    artifacts: list[SkillArtifactResponse] = Field(default_factory=list)
    skill: SkillPackageRef | None = None

    model_config = {"from_attributes": True}


class SkillListItem(SkillPackageRef):
    pass


class SkillResponse(BaseModel):
    id: uuid.UUID
    slug: str
    display_name: str
    description: str | None
    version: str
    author_id: uuid.UUID | None
    category: str
    tags: list[str]
    status: str
    source_type: str
    visibility: str
    skill_content: str
    extra_files: dict
    requires_env: list[str]
    requires_bins: list[str]
    requires_os: list[str]
    is_builtin: bool
    review_note: str | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    install_count: int
    latest_release_id: uuid.UUID | None = None
    latest_approved_release_id: uuid.UUID | None = None
    latest_release: SkillReleaseResponse | None = None
    latest_approved_release: SkillReleaseResponse | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SkillReviewRequest(BaseModel):
    action: str
    note: str | None = None

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("approve", "reject"):
            raise ValueError("action must be 'approve' or 'reject'")
        return v


class SkillInstallRequest(BaseModel):
    skill_id: uuid.UUID | None = None
    release_id: uuid.UUID | None = None
    config: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_identity(self) -> "SkillInstallRequest":
        if self.release_id is None and self.skill_id is None:
            raise ValueError("either skill_id or release_id is required")
        return self


class SkillUpdateRequest(BaseModel):
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class SkillSyncReportRequest(BaseModel):
    install_id: uuid.UUID | None = None
    skill_id: uuid.UUID | None = None
    runtime_status: str
    last_error: str | None = None
    synced_at: datetime | None = None

    @field_validator("runtime_status")
    @classmethod
    def validate_runtime_status(cls, v: str) -> str:
        allowed = {"pending", "synced", "failed", "disabled"}
        if v not in allowed:
            raise ValueError(f"runtime_status must be one of {sorted(allowed)}")
        return v


class InstanceSkillResponse(BaseModel):
    id: uuid.UUID
    instance_id: uuid.UUID
    skill_id: uuid.UUID
    release_id: uuid.UUID | None
    enabled: bool
    config: dict
    install_state: str
    runtime_status: str | None
    last_synced_at: datetime | None
    last_error: str | None
    installed_at: datetime
    updated_at: datetime
    skill: SkillListItem | None = None
    release: SkillReleaseResponse | None = None

    model_config = {"from_attributes": True}


class InstanceSkillCatalogItem(BaseModel):
    skill: SkillListItem
    latest_approved_release: SkillReleaseResponse | None = None
    compatible: bool
    missing_bins: list[str] = Field(default_factory=list)
    missing_env: list[str] = Field(default_factory=list)
    os_mismatch: bool = False


class EnvReportRequest(BaseModel):
    available_bins: list[str] = Field(default_factory=list)
    available_env: list[str] = Field(default_factory=list)
    platform_os: str = "linux"

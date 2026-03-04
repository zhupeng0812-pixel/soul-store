"""Skill Pydantic Schemas。"""
import re
import uuid
from datetime import datetime
from typing import Any

import yaml
from pydantic import BaseModel, field_validator

# ─── SKILL.md 解析器 ──────────────────────────────────────────────────────────

def parse_skill_md(content: str) -> dict:
    """解析 SKILL.md frontmatter，提取元数据。

    Returns 包含 slug/description/version/requires_* 的字典。
    """
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        raise ValueError("Invalid SKILL.md: missing YAML frontmatter (expected --- block)")

    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid SKILL.md: YAML parse error: {e}")

    # 兼容 openclaw / clawdbot 两种 metadata key
    openclaw_meta: dict = (
        (meta.get("metadata") or {}).get("openclaw")
        or (meta.get("metadata") or {}).get("clawdbot")
        or {}
    )
    requires: dict = openclaw_meta.get("requires") or {}

    return {
        "slug": str(meta.get("name", "")).strip(),
        "description": str(meta.get("description", "")).strip(),
        "version": str(meta.get("version", "0.1.0")).strip(),
        "requires_env": [str(e) for e in requires.get("env", [])],
        "requires_bins": [str(b) for b in requires.get("bins", [])],
        "requires_os": [str(o) for o in openclaw_meta.get("os", [])],
    }


# ─── 状态机 ───────────────────────────────────────────────────────────────────

VALID_TRANSITIONS: dict[str, list[str]] = {
    "draft": ["pending_review"],
    "pending_review": ["approved", "rejected"],
    "rejected": ["pending_review"],
    "approved": ["deprecated"],
    "deprecated": ["approved"],
}

ALL_STATUSES = list(VALID_TRANSITIONS.keys())


def validate_transition(current: str, target: str) -> None:
    """校验状态机流转是否合法。"""
    allowed = VALID_TRANSITIONS.get(current, [])
    if target not in allowed:
        raise ValueError(
            f"Cannot transition from '{current}' to '{target}'. "
            f"Allowed: {allowed}"
        )


# ─── CRUD Schemas ─────────────────────────────────────────────────────────────

class SkillCreate(BaseModel):
    display_name: str
    skill_content: str
    category: str = "tool"
    tags: list[str] = []
    extra_files: dict[str, str] = {}

    # 以下字段若不传，从 frontmatter 解析
    slug: str | None = None
    description: str | None = None
    version: str | None = None
    requires_env: list[str] | None = None
    requires_bins: list[str] | None = None
    requires_os: list[str] | None = None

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
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SkillListItem(BaseModel):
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

    model_config = {"from_attributes": True}


# ─── 审核 Schemas ─────────────────────────────────────────────────────────────

class SkillReviewRequest(BaseModel):
    action: str  # "approve" | "reject"
    note: str | None = None

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("approve", "reject"):
            raise ValueError("action must be 'approve' or 'reject'")
        return v


# ─── 安装 Schemas ─────────────────────────────────────────────────────────────

class SkillInstallRequest(BaseModel):
    skill_id: uuid.UUID
    config: dict[str, Any] = {}


class SkillUpdateRequest(BaseModel):
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class InstanceSkillResponse(BaseModel):
    id: uuid.UUID
    instance_id: uuid.UUID
    skill_id: uuid.UUID
    enabled: bool
    config: dict
    installed_at: datetime
    skill: SkillListItem | None = None

    model_config = {"from_attributes": True}


# ─── 环境上报 Schemas ─────────────────────────────────────────────────────────

class EnvReportRequest(BaseModel):
    available_bins: list[str] = []
    available_env: list[str] = []
    platform_os: str = "linux"

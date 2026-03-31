"""Skill, release, artifact, and install data models."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Skill(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "skills"

    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="0.1.0")
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="tool")
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(64)), nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="upload_bundle", server_default="upload_bundle"
    )
    visibility: Mapped[str] = mapped_column(
        String(32), nullable=False, default="private", server_default="private"
    )

    # Compatibility fields preserved for the existing UI/API.
    skill_content: Mapped[str] = mapped_column(Text, nullable=False)
    extra_files: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    requires_env: Mapped[list[str]] = mapped_column(
        ARRAY(String(128)), nullable=False, default=list
    )
    requires_bins: Mapped[list[str]] = mapped_column(
        ARRAY(String(128)), nullable=False, default=list
    )
    requires_os: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), nullable=False, default=list
    )

    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    install_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    latest_release_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_releases.id", ondelete="SET NULL"),
        nullable=True,
    )
    latest_approved_release_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_releases.id", ondelete="SET NULL"),
        nullable=True,
    )

    releases: Mapped[list["SkillRelease"]] = relationship(
        "SkillRelease",
        back_populates="skill",
        cascade="all, delete-orphan",
        foreign_keys="SkillRelease.skill_id",
    )
    latest_release: Mapped["SkillRelease | None"] = relationship(
        "SkillRelease",
        foreign_keys=[latest_release_id],
        post_update=True,
    )
    latest_approved_release: Mapped["SkillRelease | None"] = relationship(
        "SkillRelease",
        foreign_keys=[latest_approved_release_id],
        post_update=True,
    )
    instance_skills: Mapped[list["InstanceSkill"]] = relationship(
        "InstanceSkill",
        back_populates="skill",
        cascade="all, delete-orphan",
    )


class SkillRelease(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "skill_releases"
    __table_args__ = (
        UniqueConstraint("skill_id", "version", name="uq_skill_releases_skill_version"),
    )

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    release_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default="draft"
    )
    manifest_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    skill_content_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    extra_files_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    source_ref_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    validation_summary: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    artifact_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    artifact_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    skill: Mapped["Skill"] = relationship(
        "Skill",
        back_populates="releases",
        foreign_keys=[skill_id],
    )
    artifacts: Mapped[list["SkillArtifact"]] = relationship(
        "SkillArtifact",
        back_populates="release",
        cascade="all, delete-orphan",
    )
    review_events: Mapped[list["SkillReviewEvent"]] = relationship(
        "SkillReviewEvent",
        back_populates="release",
        cascade="all, delete-orphan",
    )
    installs: Mapped[list["InstanceSkill"]] = relationship(
        "InstanceSkill",
        back_populates="release",
        foreign_keys="InstanceSkill.release_id",
    )


class SkillArtifact(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "skill_artifacts"

    release_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skill_releases.id", ondelete="CASCADE"), nullable=False
    )
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_backend: Mapped[str] = mapped_column(
        String(32), nullable=False, default="local", server_default="local"
    )
    oss_bucket: Mapped[str | None] = mapped_column(String(128), nullable=True)
    oss_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    local_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256: Mapped[str] = mapped_column(String(128), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    compressed_size: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    install_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    lazy_download: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    artifact_manifest_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    release: Mapped["SkillRelease"] = relationship("SkillRelease", back_populates="artifacts")


class SkillReviewEvent(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "skill_review_events"

    release_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skill_releases.id", ondelete="CASCADE"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    validation_summary: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    release: Mapped["SkillRelease"] = relationship("SkillRelease", back_populates="review_events")


class InstanceSkill(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "instance_skills"
    __table_args__ = (
        UniqueConstraint("instance_id", "skill_id", name="uq_instance_skills"),
    )

    instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    release_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skill_releases.id", ondelete="SET NULL"), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    install_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="installed", server_default="installed"
    )
    runtime_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    installed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    skill: Mapped["Skill"] = relationship("Skill", back_populates="instance_skills")
    release: Mapped["SkillRelease | None"] = relationship(
        "SkillRelease",
        back_populates="installs",
        foreign_keys=[release_id],
    )

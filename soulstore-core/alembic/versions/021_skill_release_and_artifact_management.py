"""Add skill release, artifact, and install governance tables.

Revision ID: 021
Revises: 020
Create Date: 2026-03-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "021"
down_revision: Union[str, None] = "020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "skill_releases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("release_status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("manifest_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("skill_content_snapshot", sa.Text(), nullable=False),
        sa.Column("extra_files_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("source_ref_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("validation_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("artifact_digest", sa.String(length=128), nullable=True),
        sa.Column("artifact_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("skill_id", "version", name="uq_skill_releases_skill_version"),
    )
    op.create_index("idx_skill_releases_skill", "skill_releases", ["skill_id"])
    op.create_index("idx_skill_releases_status", "skill_releases", ["release_status"])

    op.create_table(
        "skill_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("release_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("artifact_type", sa.String(length=32), nullable=False),
        sa.Column("storage_backend", sa.String(length=32), nullable=False, server_default="local"),
        sa.Column("oss_bucket", sa.String(length=128), nullable=True),
        sa.Column("oss_key", sa.String(length=512), nullable=True),
        sa.Column("local_path", sa.String(length=512), nullable=True),
        sa.Column("sha256", sa.String(length=128), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("compressed_size", sa.Integer(), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("install_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("lazy_download", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("artifact_manifest_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["release_id"], ["skill_releases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_skill_artifacts_release", "skill_artifacts", ["release_id"])

    op.create_table(
        "skill_review_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("release_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("validation_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["release_id"], ["skill_releases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_skill_review_events_release", "skill_review_events", ["release_id"])

    op.add_column("skills", sa.Column("source_type", sa.String(length=32), nullable=False, server_default="upload_bundle"))
    op.add_column("skills", sa.Column("visibility", sa.String(length=32), nullable=False, server_default="private"))
    op.add_column("skills", sa.Column("latest_release_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("skills", sa.Column("latest_approved_release_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_skills_latest_release_id",
        "skills",
        "skill_releases",
        ["latest_release_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_skills_latest_approved_release_id",
        "skills",
        "skill_releases",
        ["latest_approved_release_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column("instance_skills", sa.Column("release_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("instance_skills", sa.Column("install_state", sa.String(length=32), nullable=False, server_default="installed"))
    op.add_column("instance_skills", sa.Column("runtime_status", sa.String(length=32), nullable=True))
    op.add_column("instance_skills", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("instance_skills", sa.Column("last_error", sa.Text(), nullable=True))
    op.add_column("instance_skills", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_foreign_key(
        "fk_instance_skills_release_id",
        "instance_skills",
        "skill_releases",
        ["release_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("idx_instance_skills_release", "instance_skills", ["release_id"])


def downgrade() -> None:
    op.drop_index("idx_instance_skills_release", table_name="instance_skills")
    op.drop_constraint("fk_instance_skills_release_id", "instance_skills", type_="foreignkey")
    op.drop_column("instance_skills", "updated_at")
    op.drop_column("instance_skills", "last_error")
    op.drop_column("instance_skills", "last_synced_at")
    op.drop_column("instance_skills", "runtime_status")
    op.drop_column("instance_skills", "install_state")
    op.drop_column("instance_skills", "release_id")

    op.drop_constraint("fk_skills_latest_approved_release_id", "skills", type_="foreignkey")
    op.drop_constraint("fk_skills_latest_release_id", "skills", type_="foreignkey")
    op.drop_column("skills", "latest_approved_release_id")
    op.drop_column("skills", "latest_release_id")
    op.drop_column("skills", "visibility")
    op.drop_column("skills", "source_type")

    op.drop_index("idx_skill_review_events_release", table_name="skill_review_events")
    op.drop_table("skill_review_events")

    op.drop_index("idx_skill_artifacts_release", table_name="skill_artifacts")
    op.drop_table("skill_artifacts")

    op.drop_index("idx_skill_releases_status", table_name="skill_releases")
    op.drop_index("idx_skill_releases_skill", table_name="skill_releases")
    op.drop_table("skill_releases")

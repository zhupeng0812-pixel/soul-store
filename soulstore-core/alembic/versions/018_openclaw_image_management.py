"""Add OpenClaw image management

Revision ID: 018
Revises: 017
Create Date: 2026-03-08

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "openclaw_images",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("image_ref", sa.String(length=255), nullable=False),
        sa.Column("archive_url", sa.Text(), nullable=True),
        sa.Column("original_file_name", sa.String(length=255), nullable=True),
        sa.Column("stored_path", sa.Text(), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('registry', 'uploaded_archive', 'remote_archive')",
            name="ck_openclaw_images_source_type",
        ),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "name", name="uq_openclaw_images_org_name"),
    )
    op.create_index("ix_openclaw_images_org_id", "openclaw_images", ["org_id"])
    op.add_column(
        "openclaw_instances",
        sa.Column("image_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_openclaw_instances_image_id", "openclaw_instances", ["image_id"])
    op.create_foreign_key(
        "fk_openclaw_instances_image_id",
        "openclaw_instances",
        "openclaw_images",
        ["image_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_openclaw_instances_image_id", "openclaw_instances", type_="foreignkey")
    op.drop_index("ix_openclaw_instances_image_id", table_name="openclaw_instances")
    op.drop_column("openclaw_instances", "image_id")
    op.drop_index("ix_openclaw_images_org_id", table_name="openclaw_images")
    op.drop_table("openclaw_images")


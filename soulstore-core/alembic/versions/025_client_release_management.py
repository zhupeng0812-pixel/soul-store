"""Add client release management tables.

Revision ID: 025b
Revises: 024
Create Date: 2026-03-15
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "025b"
down_revision: Union[str, None] = "024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "client_releases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("product", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("build_number", sa.Integer(), nullable=True),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="stable"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("release_notes_markdown", sa.Text(), nullable=False, server_default=""),
        sa.Column("upgrade_notes_markdown", sa.Text(), nullable=False, server_default=""),
        sa.Column("force_update", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("product IN ('desktop', 'mobile')", name="ck_client_releases_product"),
        sa.CheckConstraint("channel IN ('stable', 'beta', 'internal')", name="ck_client_releases_channel"),
        sa.CheckConstraint("status IN ('draft', 'published', 'archived')", name="ck_client_releases_status"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product", "channel", "version", name="uq_client_releases_product_channel_version"),
    )
    op.create_index("idx_client_releases_product", "client_releases", ["product"])
    op.create_index("idx_client_releases_status", "client_releases", ["status"])
    op.create_index("idx_client_releases_channel", "client_releases", ["channel"])

    op.create_table(
        "client_release_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("release_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("asset_role", sa.String(length=32), nullable=False),
        sa.Column("delivery_type", sa.String(length=32), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("label", sa.String(length=255), nullable=True),
        sa.Column("original_file_name", sa.String(length=255), nullable=True),
        sa.Column("storage_backend", sa.String(length=32), nullable=False, server_default="external"),
        sa.Column("local_path", sa.String(length=512), nullable=True),
        sa.Column("oss_bucket", sa.String(length=128), nullable=True),
        sa.Column("oss_key", sa.String(length=512), nullable=True),
        sa.Column("external_url", sa.Text(), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("platform IN ('windows', 'macos', 'android', 'ios')", name="ck_client_release_assets_platform"),
        sa.CheckConstraint(
            "asset_role IN ('installer', 'package', 'store_link', 'manifest', 'blockmap')",
            name="ck_client_release_assets_role",
        ),
        sa.CheckConstraint(
            "delivery_type IN ('uploaded_file', 'external_url')",
            name="ck_client_release_assets_delivery_type",
        ),
        sa.CheckConstraint(
            "storage_backend IN ('local', 'aliyun_oss', 'external')",
            name="ck_client_release_assets_storage_backend",
        ),
        sa.ForeignKeyConstraint(["release_id"], ["client_releases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_client_release_assets_release", "client_release_assets", ["release_id"])
    op.create_index("idx_client_release_assets_platform", "client_release_assets", ["platform"])
    op.create_index(
        "uq_client_release_assets_release_platform_primary",
        "client_release_assets",
        ["release_id", "platform"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )


def downgrade() -> None:
    op.drop_index("uq_client_release_assets_release_platform_primary", table_name="client_release_assets")
    op.drop_index("idx_client_release_assets_platform", table_name="client_release_assets")
    op.drop_index("idx_client_release_assets_release", table_name="client_release_assets")
    op.drop_table("client_release_assets")

    op.drop_index("idx_client_releases_channel", table_name="client_releases")
    op.drop_index("idx_client_releases_status", table_name="client_releases")
    op.drop_index("idx_client_releases_product", table_name="client_releases")
    op.drop_table("client_releases")

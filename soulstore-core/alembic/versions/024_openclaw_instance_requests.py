"""Create openclaw instance requests table

Revision ID: 024
Revises: 023
Create Date: 2026-03-10
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "024"
down_revision = "023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    table_name = "openclaw_instance_requests"

    if not inspector.has_table(table_name):
        op.create_table(
            table_name,
            sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("target_ecs_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("image_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("default_model_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("soul_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("requested_model_ids", sa.JSON(), nullable=False, server_default="[]"),
            sa.Column("model_provider", sa.String(length=128), nullable=True),
            sa.Column("model_name", sa.String(length=255), nullable=True),
            sa.Column("model_base_url", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_review"),
            sa.Column("approval_mode", sa.String(length=32), nullable=False, server_default="auto_default"),
            sa.Column("review_note", sa.Text(), nullable=True),
            sa.Column("failure_reason", sa.Text(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.CheckConstraint(
                "status IN ('pending_review', 'approved', 'rejected', 'provisioning', 'fulfilled', 'failed', 'cancelled')",
                name="ck_openclaw_instance_requests_status",
            ),
            sa.CheckConstraint(
                "approval_mode IN ('auto_default', 'manual')",
                name="ck_openclaw_instance_requests_approval_mode",
            ),
            sa.ForeignKeyConstraint(["default_model_id"], ["models.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["image_id"], ["openclaw_images.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
            sa.ForeignKeyConstraint(["requester_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"]),
            sa.ForeignKeyConstraint(["soul_id"], ["souls.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["target_ecs_id"], ["ecs_instances.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    existing_indexes = {index["name"] for index in inspector.get_indexes(table_name)}
    indexes = {
        "ix_openclaw_instance_requests_org_id": ["org_id"],
        "ix_openclaw_instance_requests_requester_id": ["requester_id"],
        "ix_openclaw_instance_requests_status": ["status"],
        "ix_openclaw_instance_requests_instance_id": ["instance_id"],
        "ix_openclaw_instance_requests_target_ecs_id": ["target_ecs_id"],
        "ix_openclaw_instance_requests_image_id": ["image_id"],
        "ix_openclaw_instance_requests_updated_at": ["updated_at"],
    }
    for index_name, columns in indexes.items():
        if index_name not in existing_indexes:
            op.create_index(index_name, table_name, columns)


def downgrade() -> None:
    op.drop_index("ix_openclaw_instance_requests_updated_at", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_image_id", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_target_ecs_id", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_instance_id", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_status", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_requester_id", table_name="openclaw_instance_requests")
    op.drop_index("ix_openclaw_instance_requests_org_id", table_name="openclaw_instance_requests")
    op.drop_table("openclaw_instance_requests")

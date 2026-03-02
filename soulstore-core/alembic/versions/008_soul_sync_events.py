"""Create soul_sync_events table

Revision ID: 008
Revises: 007
Create Date: 2026-03-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "soul_sync_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("soul_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("direction", sa.String(), nullable=False),
        sa.Column("field", sa.String(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("local_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("core_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("change_summary", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["soul_id"], ["souls.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_soul_sync_events_soul_id", "soul_sync_events", ["soul_id"])
    op.create_index("ix_soul_sync_events_instance_id", "soul_sync_events", ["instance_id"])
    op.create_index("ix_soul_sync_events_status", "soul_sync_events", ["status"])
    op.create_index("ix_soul_sync_events_direction", "soul_sync_events", ["direction"])


def downgrade() -> None:
    op.drop_index("ix_soul_sync_events_direction", table_name="soul_sync_events")
    op.drop_index("ix_soul_sync_events_status", table_name="soul_sync_events")
    op.drop_index("ix_soul_sync_events_instance_id", table_name="soul_sync_events")
    op.drop_index("ix_soul_sync_events_soul_id", table_name="soul_sync_events")
    op.drop_table("soul_sync_events")

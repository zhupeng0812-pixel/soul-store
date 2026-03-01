"""Add shell_type, ecs_id, soul_id to shells; create openclaw_instances table

Revision ID: 004
Revises: 003
Create Date: 2026-03-01

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -- shells: add shell_type discriminator, ecs_id FK, soul_id FK
    op.add_column("shells", sa.Column("shell_type", sa.String(), server_default="generic", nullable=False))
    op.add_column("shells", sa.Column("ecs_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("shells", sa.Column("soul_id", postgresql.UUID(as_uuid=True), nullable=True))

    op.create_foreign_key("fk_shells_ecs_id", "shells", "ecs_instances", ["ecs_id"], ["id"])
    op.create_foreign_key("fk_shells_soul_id", "shells", "souls", ["soul_id"], ["id"])

    # -- openclaw_instances: joined table for OpenClaw-specific fields
    op.create_table(
        "openclaw_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gateway_token", sa.Text(), nullable=True),
        sa.Column("bridge_token", sa.Text(), nullable=True),
        sa.Column("model_provider", sa.String(), nullable=True),
        sa.Column("model_name", sa.String(), nullable=True),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("openclaw_config", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("docker_compose_hash", sa.String(), nullable=True),
        sa.Column("deploy_status", sa.String(), server_default="pending", nullable=False),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bridge_connected", sa.Boolean(), server_default="false", nullable=False),
        sa.ForeignKeyConstraint(["id"], ["shells.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("ix_openclaw_instances_bridge_token", "openclaw_instances", ["bridge_token"], unique=True)
    op.create_index("ix_shells_shell_type", "shells", ["shell_type"])
    op.create_index("ix_shells_ecs_id", "shells", ["ecs_id"])
    op.create_index("ix_shells_soul_id", "shells", ["soul_id"])


def downgrade() -> None:
    op.drop_index("ix_shells_soul_id", table_name="shells")
    op.drop_index("ix_shells_ecs_id", table_name="shells")
    op.drop_index("ix_shells_shell_type", table_name="shells")
    op.drop_index("ix_openclaw_instances_bridge_token", table_name="openclaw_instances")
    op.drop_table("openclaw_instances")
    op.drop_constraint("fk_shells_soul_id", "shells", type_="foreignkey")
    op.drop_constraint("fk_shells_ecs_id", "shells", type_="foreignkey")
    op.drop_column("shells", "soul_id")
    op.drop_column("shells", "ecs_id")
    op.drop_column("shells", "shell_type")

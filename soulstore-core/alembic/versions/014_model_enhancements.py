"""model enhancements: health_logs, system_prompt_templates, cost_usd

Revision ID: 014
Revises: 013
Create Date: 2026-03-04

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. model_provider_health_logs
    op.create_table(
        "model_provider_health_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["provider_id"], ["model_providers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_health_logs_provider_checked",
        "model_provider_health_logs",
        ["provider_id", "checked_at"],
    )

    # 2. system_prompt_templates
    op.create_table(
        "system_prompt_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_spt_org_id", "system_prompt_templates", ["org_id"])

    # 3. cost_usd column on model_test_messages
    op.add_column(
        "model_test_messages",
        sa.Column("cost_usd", sa.Numeric(12, 8), nullable=True),
    )

    # 4. last_health_check_at + last_health_success on model_providers
    op.add_column(
        "model_providers",
        sa.Column("last_check_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "model_providers",
        sa.Column("last_check_ok", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("model_providers", "last_check_ok")
    op.drop_column("model_providers", "last_check_at")
    op.drop_column("model_test_messages", "cost_usd")
    op.drop_table("system_prompt_templates")
    op.drop_table("model_provider_health_logs")

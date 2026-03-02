"""Add soul_agent fields to openclaw_instances

Revision ID: 007
Revises: 006
Create Date: 2026-03-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "openclaw_instances",
        sa.Column("soul_agent_token", sa.Text(), nullable=True),
    )
    op.add_column(
        "openclaw_instances",
        sa.Column("soul_agent_container_name", sa.String(), nullable=True),
    )
    op.add_column(
        "openclaw_instances",
        sa.Column("soul_agent_last_sync", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "openclaw_instances",
        sa.Column("soul_agent_status", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("openclaw_instances", "soul_agent_status")
    op.drop_column("openclaw_instances", "soul_agent_last_sync")
    op.drop_column("openclaw_instances", "soul_agent_container_name")
    op.drop_column("openclaw_instances", "soul_agent_token")

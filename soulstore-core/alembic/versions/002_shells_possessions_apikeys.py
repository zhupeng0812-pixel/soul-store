"""shells, possessions, api_keys

Revision ID: 002
Revises: 001
Create Date: 2025-02-28

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shells",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("agent_type", sa.String(), nullable=False, server_default="openclaw"),
        sa.Column("source", sa.String(), nullable=False, server_default="manual"),
        sa.Column("provision", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("endpoints", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("network", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("capabilities", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("hardware", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("health", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default='{"status": "unknown"}'),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "possessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("soul_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shell_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["soul_id"], ["souls.id"]),
        sa.ForeignKeyConstraint(["shell_id"], ["shells.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("soul_id", "shell_id", name="uq_possession_soul_shell"),
    )

    op.create_table(
        "api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("key_prefix", sa.String(), nullable=False),
        sa.Column("key_hash", sa.String(), nullable=False),
        sa.Column("permissions", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("api_keys")
    op.drop_table("possessions")
    op.drop_table("shells")

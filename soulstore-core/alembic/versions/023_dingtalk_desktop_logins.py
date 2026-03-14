"""Add DingTalk desktop login transactions.

Revision ID: 023
Revises: 022
Create Date: 2026-03-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "023"
down_revision: Union[str, None] = "022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dingtalk_desktop_logins",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("redirect_path", sa.String(length=512), nullable=False, server_default="/desktop/workspaces"),
        sa.Column("app_key_snapshot", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("redirect_uri_snapshot", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("poll_token_hash", sa.String(length=64), nullable=False),
        sa.Column("completed_source", sa.String(length=32), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exchanged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("poll_token_hash", name="uq_dingtalk_desktop_logins_poll_token_hash"),
    )
    op.create_index("idx_dingtalk_desktop_logins_status", "dingtalk_desktop_logins", ["status"])
    op.create_index("idx_dingtalk_desktop_logins_expires_at", "dingtalk_desktop_logins", ["expires_at"])


def downgrade() -> None:
    op.drop_index("idx_dingtalk_desktop_logins_expires_at", table_name="dingtalk_desktop_logins")
    op.drop_index("idx_dingtalk_desktop_logins_status", table_name="dingtalk_desktop_logins")
    op.drop_table("dingtalk_desktop_logins")

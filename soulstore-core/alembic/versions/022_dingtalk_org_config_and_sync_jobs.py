"""Add organization-level DingTalk config and sync jobs.

Revision ID: 022
Revises: 021
Create Date: 2026-03-10
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "022"
down_revision: Union[str, None] = "021"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "org_dingtalk_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("app_key", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("app_secret_encrypted", sa.Text(), nullable=True),
        sa.Column("redirect_uri", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("login_policy", sa.String(length=64), nullable=False, server_default="synced_only"),
        sa.Column("corp_id", sa.String(length=255), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_result_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", name="uq_org_dingtalk_configs_org"),
    )
    op.create_index("idx_org_dingtalk_configs_enabled", "org_dingtalk_configs", ["enabled"])

    op.create_table(
        "dingtalk_sync_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trigger_mode", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("started_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["started_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_dingtalk_sync_jobs_org", "dingtalk_sync_jobs", ["org_id"])
    op.create_index("idx_dingtalk_sync_jobs_status", "dingtalk_sync_jobs", ["status"])

    op.execute(
        "CREATE INDEX idx_users_dingtalk_union_id_expr ON users ((external_ids->>'dingtalk_union_id'))"
    )
    op.execute(
        "CREATE INDEX idx_users_dingtalk_user_id_expr ON users ((external_ids->>'dingtalk_user_id'))"
    )
    op.execute(
        "CREATE INDEX idx_departments_dingtalk_dept_id_expr ON departments ((external_ids->>'dingtalk_dept_id'))"
    )
    op.execute(
        "CREATE INDEX idx_organizations_dingtalk_corp_id_expr ON organizations ((external_ids->>'dingtalk_corp_id'))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_organizations_dingtalk_corp_id_expr")
    op.execute("DROP INDEX IF EXISTS idx_departments_dingtalk_dept_id_expr")
    op.execute("DROP INDEX IF EXISTS idx_users_dingtalk_user_id_expr")
    op.execute("DROP INDEX IF EXISTS idx_users_dingtalk_union_id_expr")

    op.drop_index("idx_dingtalk_sync_jobs_status", table_name="dingtalk_sync_jobs")
    op.drop_index("idx_dingtalk_sync_jobs_org", table_name="dingtalk_sync_jobs")
    op.drop_table("dingtalk_sync_jobs")

    op.drop_index("idx_org_dingtalk_configs_enabled", table_name="org_dingtalk_configs")
    op.drop_table("org_dingtalk_configs")

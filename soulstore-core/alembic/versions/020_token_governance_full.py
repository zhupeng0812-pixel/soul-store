"""token governance full implementation

Revision ID: 020
Revises: 019
Create Date: 2026-03-09
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("token_usages", "model", existing_type=sa.String(length=64), type_=sa.String(length=128))
    op.add_column("token_usages", sa.Column("source_request_id", sa.String(length=128), nullable=True))
    op.add_column("token_usages", sa.Column("source_event_id", sa.String(length=128), nullable=True))
    op.add_column("token_usages", sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("token_usages", sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("token_usages", sa.Column("usage_payload_raw", postgresql.JSON(astext_type=sa.Text()), nullable=True))
    op.add_column("token_usages", sa.Column("charged_tokens", sa.Integer(), nullable=True))
    op.add_column("token_usages", sa.Column("cost_usd_snapshot", sa.Numeric(precision=12, scale=8), nullable=True))
    op.add_column("token_usages", sa.Column("quota_period_start", sa.DateTime(timezone=True), nullable=True))
    op.add_column("token_usages", sa.Column("quota_period_end", sa.DateTime(timezone=True), nullable=True))

    op.create_foreign_key(
        "fk_token_usages_provider_id_model_providers",
        "token_usages",
        "model_providers",
        ["provider_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_token_usages_model_id_models",
        "token_usages",
        "models",
        ["model_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("idx_token_usages_source_request", "token_usages", ["source_request_id"])
    op.create_index("idx_token_usages_source_event", "token_usages", ["source_event_id"], unique=True)
    op.create_index("idx_token_usages_provider_ref", "token_usages", ["provider_id", "created_at"])
    op.create_index("idx_token_usages_model_ref", "token_usages", ["model_id", "created_at"])
    op.create_index("idx_token_usages_user_period", "token_usages", ["user_id", "created_at"])

    op.create_table(
        "token_usage_raw_events",
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_key", sa.String(length=256), nullable=True),
        sa.Column("session_id", sa.String(length=128), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("source_request_id", sa.String(length=128), nullable=True),
        sa.Column("trace_id", sa.String(length=128), nullable=True),
        sa.Column("span_id", sa.String(length=128), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd_snapshot", sa.Numeric(precision=12, scale=8), nullable=True),
        sa.Column("payload_json", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("record_status", sa.String(length=32), nullable=False, server_default="ingested"),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", name="uq_token_usage_raw_events_event_id"),
    )
    op.create_index(
        "idx_token_usage_raw_events_instance_session",
        "token_usage_raw_events",
        ["instance_id", "session_key", "created_at"],
    )
    op.create_index(
        "idx_token_usage_raw_events_user_created",
        "token_usage_raw_events",
        ["user_id", "created_at"],
    )

    op.create_table(
        "user_token_quotas",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("monthly_budget_tokens", sa.Integer(), nullable=False),
        sa.Column("warning_threshold_ratio", sa.Numeric(precision=4, scale=3), nullable=False, server_default="0.800"),
        sa.Column("hard_limit_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("default_chat_reservation_tokens", sa.Integer(), nullable=True),
        sa.Column("default_playground_reservation_tokens", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_token_quotas_user_id"),
    )
    op.create_index("idx_user_token_quotas_org", "user_token_quotas", ["org_id"])

    op.create_table(
        "user_token_reservations",
        sa.Column("quota_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_key", sa.String(length=256), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("source_request_id", sa.String(length=128), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("reserved_tokens", sa.Integer(), nullable=False),
        sa.Column("settled_tokens", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="reserved"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("quota_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("quota_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["quota_id"], ["user_token_quotas.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_user_token_reservations_user_status",
        "user_token_reservations",
        ["user_id", "status", "created_at"],
    )
    op.create_index(
        "idx_user_token_reservations_request",
        "user_token_reservations",
        ["source_request_id"],
    )
    op.create_index(
        "idx_user_token_reservations_session",
        "user_token_reservations",
        ["instance_id", "session_key", "status"],
    )

    op.create_table(
        "openclaw_session_token_snapshots",
        sa.Column("snapshot_id", sa.String(length=128), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_key", sa.String(length=256), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("context_tokens", sa.Integer(), nullable=True),
        sa.Column("payload_json", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("snapshot_id", name="uq_openclaw_session_token_snapshots_snapshot_id"),
    )
    op.create_index(
        "idx_openclaw_session_token_snapshots_instance_session",
        "openclaw_session_token_snapshots",
        ["instance_id", "session_key", "observed_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_openclaw_session_token_snapshots_instance_session", table_name="openclaw_session_token_snapshots")
    op.drop_table("openclaw_session_token_snapshots")

    op.drop_index("idx_user_token_reservations_session", table_name="user_token_reservations")
    op.drop_index("idx_user_token_reservations_request", table_name="user_token_reservations")
    op.drop_index("idx_user_token_reservations_user_status", table_name="user_token_reservations")
    op.drop_table("user_token_reservations")

    op.drop_index("idx_user_token_quotas_org", table_name="user_token_quotas")
    op.drop_table("user_token_quotas")

    op.drop_index("idx_token_usage_raw_events_user_created", table_name="token_usage_raw_events")
    op.drop_index("idx_token_usage_raw_events_instance_session", table_name="token_usage_raw_events")
    op.drop_table("token_usage_raw_events")

    op.drop_index("idx_token_usages_user_period", table_name="token_usages")
    op.drop_index("idx_token_usages_model_ref", table_name="token_usages")
    op.drop_index("idx_token_usages_provider_ref", table_name="token_usages")
    op.drop_index("idx_token_usages_source_event", table_name="token_usages")
    op.drop_index("idx_token_usages_source_request", table_name="token_usages")
    op.drop_constraint("fk_token_usages_model_id_models", "token_usages", type_="foreignkey")
    op.drop_constraint("fk_token_usages_provider_id_model_providers", "token_usages", type_="foreignkey")
    op.drop_column("token_usages", "quota_period_end")
    op.drop_column("token_usages", "quota_period_start")
    op.drop_column("token_usages", "cost_usd_snapshot")
    op.drop_column("token_usages", "charged_tokens")
    op.drop_column("token_usages", "usage_payload_raw")
    op.drop_column("token_usages", "model_id")
    op.drop_column("token_usages", "provider_id")
    op.drop_column("token_usages", "source_event_id")
    op.drop_column("token_usages", "source_request_id")
    op.alter_column("token_usages", "model", existing_type=sa.String(length=128), type_=sa.String(length=64))

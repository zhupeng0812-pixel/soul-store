"""Repair token governance schema drift on partially migrated databases.

Revision ID: 028
Revises: 027a
Create Date: 2026-03-15
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "028"
down_revision: Union[str, None] = "027a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _inspector(bind):
    return sa.inspect(bind)


def _has_table(bind, table_name: str) -> bool:
    return _inspector(bind).has_table(table_name)


def _column_names(bind, table_name: str) -> set[str]:
    return {column["name"] for column in _inspector(bind).get_columns(table_name)}


def _index_names(bind, table_name: str) -> set[str]:
    return {index["name"] for index in _inspector(bind).get_indexes(table_name)}


def _foreign_key_names(bind, table_name: str) -> set[str]:
    return {fk["name"] for fk in _inspector(bind).get_foreign_keys(table_name) if fk.get("name")}


def _ensure_token_usages(bind) -> None:
    table_name = "token_usages"
    columns = _column_names(bind, table_name)

    additions: list[sa.Column] = []
    if "org_id" not in columns:
        additions.append(sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))
    if "run_id" not in columns:
        additions.append(sa.Column("run_id", sa.String(length=128), nullable=True))
    if "provider" not in columns:
        additions.append(sa.Column("provider", sa.String(length=64), nullable=True))
    if "source_type" not in columns:
        additions.append(
            sa.Column("source_type", sa.String(length=32), nullable=False, server_default="unknown")
        )
    if "record_status" not in columns:
        additions.append(
            sa.Column("record_status", sa.String(length=32), nullable=False, server_default="recorded")
        )
    if "source_request_id" not in columns:
        additions.append(sa.Column("source_request_id", sa.String(length=128), nullable=True))
    if "source_event_id" not in columns:
        additions.append(sa.Column("source_event_id", sa.String(length=128), nullable=True))
    if "provider_id" not in columns:
        additions.append(sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=True))
    if "model_id" not in columns:
        additions.append(sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=True))
    if "usage_payload_raw" not in columns:
        additions.append(sa.Column("usage_payload_raw", postgresql.JSON(astext_type=sa.Text()), nullable=True))
    if "charged_tokens" not in columns:
        additions.append(sa.Column("charged_tokens", sa.Integer(), nullable=True))
    if "cost_usd_snapshot" not in columns:
        additions.append(sa.Column("cost_usd_snapshot", sa.Numeric(precision=12, scale=8), nullable=True))
    if "quota_period_start" not in columns:
        additions.append(sa.Column("quota_period_start", sa.DateTime(timezone=True), nullable=True))
    if "quota_period_end" not in columns:
        additions.append(sa.Column("quota_period_end", sa.DateTime(timezone=True), nullable=True))

    for column in additions:
        op.add_column(table_name, column)

    op.alter_column(table_name, "model", existing_type=sa.String(length=64), type_=sa.String(length=128))
    op.alter_column(table_name, "session_key", existing_type=sa.String(length=128), type_=sa.String(length=256))

    fk_names = _foreign_key_names(bind, table_name)
    if "fk_token_usages_org_id_organizations" not in fk_names:
        op.create_foreign_key(
            "fk_token_usages_org_id_organizations",
            table_name,
            "organizations",
            ["org_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_token_usages_provider_id_model_providers" not in fk_names:
        op.create_foreign_key(
            "fk_token_usages_provider_id_model_providers",
            table_name,
            "model_providers",
            ["provider_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_token_usages_model_id_models" not in fk_names:
        op.create_foreign_key(
            "fk_token_usages_model_id_models",
            table_name,
            "models",
            ["model_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_token_usages_client_key_id_llm_client_keys" not in fk_names:
        op.create_foreign_key(
            "fk_token_usages_client_key_id_llm_client_keys",
            table_name,
            "llm_client_keys",
            ["client_key_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_token_usages_gateway_request_id_llm_gateway_requests" not in fk_names:
        op.create_foreign_key(
            "fk_token_usages_gateway_request_id_llm_gateway_requests",
            table_name,
            "llm_gateway_requests",
            ["gateway_request_id"],
            ["id"],
            ondelete="SET NULL",
        )

    index_names = _index_names(bind, table_name)
    indexes: dict[str, list[str]] = {
        "idx_token_usages_org": ["org_id", "created_at"],
        "idx_token_usages_provider": ["provider", "created_at"],
        "idx_token_usages_run": ["run_id"],
        "idx_token_usages_source_request": ["source_request_id"],
        "idx_token_usages_source_event": ["source_event_id"],
        "idx_token_usages_provider_ref": ["provider_id", "created_at"],
        "idx_token_usages_model_ref": ["model_id", "created_at"],
        "idx_token_usages_user_period": ["user_id", "created_at"],
        "idx_token_usages_client_key_period": ["client_key_id", "created_at"],
        "idx_token_usages_gateway_request": ["gateway_request_id"],
    }
    for index_name, cols in indexes.items():
        if index_name not in index_names:
            op.create_index(index_name, table_name, cols, unique=index_name == "idx_token_usages_source_event")


def _ensure_token_usage_raw_events(bind) -> None:
    table_name = "token_usage_raw_events"
    if not _has_table(bind, table_name):
        op.create_table(
            table_name,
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

    index_names = _index_names(bind, table_name)
    if "idx_token_usage_raw_events_instance_session" not in index_names:
        op.create_index(
            "idx_token_usage_raw_events_instance_session",
            table_name,
            ["instance_id", "session_key", "created_at"],
        )
    if "idx_token_usage_raw_events_user_created" not in index_names:
        op.create_index("idx_token_usage_raw_events_user_created", table_name, ["user_id", "created_at"])


def _ensure_user_token_quotas(bind) -> None:
    table_name = "user_token_quotas"
    if not _has_table(bind, table_name):
        op.create_table(
            table_name,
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

    index_names = _index_names(bind, table_name)
    if "idx_user_token_quotas_org" not in index_names:
        op.create_index("idx_user_token_quotas_org", table_name, ["org_id"])


def _ensure_user_token_reservations(bind) -> None:
    table_name = "user_token_reservations"
    if not _has_table(bind, table_name):
        op.create_table(
            table_name,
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

    index_names = _index_names(bind, table_name)
    if "idx_user_token_reservations_user_status" not in index_names:
        op.create_index("idx_user_token_reservations_user_status", table_name, ["user_id", "status", "created_at"])
    if "idx_user_token_reservations_request" not in index_names:
        op.create_index("idx_user_token_reservations_request", table_name, ["source_request_id"])
    if "idx_user_token_reservations_session" not in index_names:
        op.create_index("idx_user_token_reservations_session", table_name, ["instance_id", "session_key", "status"])


def _ensure_openclaw_session_token_snapshots(bind) -> None:
    table_name = "openclaw_session_token_snapshots"
    if not _has_table(bind, table_name):
        op.create_table(
            table_name,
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

    index_names = _index_names(bind, table_name)
    if "idx_openclaw_session_token_snapshots_instance_session" not in index_names:
        op.create_index(
            "idx_openclaw_session_token_snapshots_instance_session",
            table_name,
            ["instance_id", "session_key", "observed_at"],
        )


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_token_usages(bind)
    _ensure_token_usage_raw_events(bind)
    _ensure_user_token_quotas(bind)
    _ensure_user_token_reservations(bind)
    _ensure_openclaw_session_token_snapshots(bind)


def downgrade() -> None:
    pass

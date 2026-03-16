"""llm gateway core data model

Revision ID: 025a
Revises: 024
Create Date: 2026-03-15
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "025a"
down_revision = "024"
branch_labels = None
depends_on = None


def _inspector() -> sa.Inspector:
    return sa.inspect(op.get_bind())


def _has_table(table_name: str) -> bool:
    return _inspector().has_table(table_name)


def _column_names(table_name: str) -> set[str]:
    if not _has_table(table_name):
        return set()
    return {column["name"] for column in _inspector().get_columns(table_name)}


def _index_names(table_name: str) -> set[str]:
    if not _has_table(table_name):
        return set()
    return {index["name"] for index in _inspector().get_indexes(table_name)}


def _foreign_key_names(table_name: str) -> set[str]:
    if not _has_table(table_name):
        return set()
    return {fk["name"] for fk in _inspector().get_foreign_keys(table_name) if fk.get("name")}


def upgrade() -> None:
    if not _has_table("llm_client_keys"):
        op.create_table(
        "llm_client_keys",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("key_prefix", sa.String(length=24), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("key_secret_encrypted", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="user"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("allowed_endpoints", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("allowed_models", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("metadata_json", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key_hash", name="uq_llm_client_keys_key_hash"),
        )
    llm_client_key_indexes = _index_names("llm_client_keys")
    if "idx_llm_client_keys_user_status" not in llm_client_key_indexes:
        op.create_index(
            "idx_llm_client_keys_user_status",
            "llm_client_keys",
            ["user_id", "status", "created_at"],
        )
    if "idx_llm_client_keys_org_status" not in llm_client_key_indexes:
        op.create_index(
            "idx_llm_client_keys_org_status",
            "llm_client_keys",
            ["org_id", "status", "created_at"],
        )

    if not _has_table("llm_model_routes"):
        op.create_table(
        "llm_model_routes",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("published_name", sa.String(length=128), nullable=False),
        sa.Column("litellm_model", sa.String(length=256), nullable=False),
        sa.Column("provider_name_snapshot", sa.String(length=64), nullable=True),
        sa.Column("model_name_snapshot", sa.String(length=128), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["provider_id"], ["model_providers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "published_name", name="uq_llm_model_routes_org_published_name"),
        )
    if "idx_llm_model_routes_enabled" not in _index_names("llm_model_routes"):
        op.create_index(
            "idx_llm_model_routes_enabled",
            "llm_model_routes",
            ["enabled", "published_name"],
        )

    if not _has_table("llm_gateway_requests"):
        op.create_table(
        "llm_gateway_requests",
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("client_key_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("route_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_key", sa.String(length=256), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="external_app"),
        sa.Column("endpoint", sa.String(length=64), nullable=False),
        sa.Column("http_method", sa.String(length=16), nullable=False, server_default="POST"),
        sa.Column("model_requested", sa.String(length=128), nullable=True),
        sa.Column("model_published", sa.String(length=128), nullable=True),
        sa.Column("litellm_model", sa.String(length=256), nullable=True),
        sa.Column("provider_name", sa.String(length=64), nullable=True),
        sa.Column("stream", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("upstream_request_id", sa.String(length=128), nullable=True),
        sa.Column("response_status_code", sa.Integer(), nullable=True),
        sa.Column("upstream_status_code", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("record_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("error_type", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("usage_payload_raw", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["client_key_id"], ["llm_client_keys.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["provider_id"], ["model_providers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["route_id"], ["llm_model_routes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id", name="uq_llm_gateway_requests_request_id"),
        )
    llm_gateway_indexes = _index_names("llm_gateway_requests")
    if "idx_llm_gateway_requests_user_created" not in llm_gateway_indexes:
        op.create_index(
            "idx_llm_gateway_requests_user_created",
            "llm_gateway_requests",
            ["user_id", "created_at"],
        )
    if "idx_llm_gateway_requests_key_created" not in llm_gateway_indexes:
        op.create_index(
            "idx_llm_gateway_requests_key_created",
            "llm_gateway_requests",
            ["client_key_id", "created_at"],
        )
    if "idx_llm_gateway_requests_instance_created" not in llm_gateway_indexes:
        op.create_index(
            "idx_llm_gateway_requests_instance_created",
            "llm_gateway_requests",
            ["instance_id", "created_at"],
        )
    if "idx_llm_gateway_requests_status_created" not in llm_gateway_indexes:
        op.create_index(
            "idx_llm_gateway_requests_status_created",
            "llm_gateway_requests",
            ["record_status", "created_at"],
        )

    openclaw_columns = _column_names("openclaw_instances")
    if "llm_client_key_id" not in openclaw_columns:
        op.add_column(
            "openclaw_instances",
            sa.Column("llm_client_key_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if "llm_access_mode" not in openclaw_columns:
        op.add_column(
            "openclaw_instances",
            sa.Column("llm_access_mode", sa.String(length=32), nullable=False, server_default="gateway"),
        )
    if "llm_last_synced_at" not in openclaw_columns:
        op.add_column(
            "openclaw_instances",
            sa.Column("llm_last_synced_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "llm_sync_error" not in openclaw_columns:
        op.add_column(
            "openclaw_instances",
            sa.Column("llm_sync_error", sa.Text(), nullable=True),
        )
    openclaw_fks = _foreign_key_names("openclaw_instances")
    if "fk_openclaw_instances_llm_client_key_id" not in openclaw_fks:
        op.create_foreign_key(
            "fk_openclaw_instances_llm_client_key_id",
            "openclaw_instances",
            "llm_client_keys",
            ["llm_client_key_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "idx_openclaw_instances_llm_access_mode" not in _index_names("openclaw_instances"):
        op.create_index(
            "idx_openclaw_instances_llm_access_mode",
            "openclaw_instances",
            ["llm_access_mode"],
        )

    token_usage_columns = _column_names("token_usages")
    if "client_key_id" not in token_usage_columns:
        op.add_column(
            "token_usages",
            sa.Column("client_key_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if "gateway_request_id" not in token_usage_columns:
        op.add_column(
            "token_usages",
            sa.Column("gateway_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    token_usage_fks = _foreign_key_names("token_usages")
    if "fk_token_usages_client_key_id_llm_client_keys" not in token_usage_fks:
        op.create_foreign_key(
            "fk_token_usages_client_key_id_llm_client_keys",
            "token_usages",
            "llm_client_keys",
            ["client_key_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_token_usages_gateway_request_id_llm_gateway_requests" not in token_usage_fks:
        op.create_foreign_key(
            "fk_token_usages_gateway_request_id_llm_gateway_requests",
            "token_usages",
            "llm_gateway_requests",
            ["gateway_request_id"],
            ["id"],
            ondelete="SET NULL",
        )
    token_usage_indexes = _index_names("token_usages")
    if "idx_token_usages_client_key_period" not in token_usage_indexes:
        op.create_index(
            "idx_token_usages_client_key_period",
            "token_usages",
            ["client_key_id", "created_at"],
        )
    if "idx_token_usages_gateway_request" not in token_usage_indexes:
        op.create_index(
            "idx_token_usages_gateway_request",
            "token_usages",
            ["gateway_request_id"],
        )


def downgrade() -> None:
    token_usage_columns = _column_names("token_usages")
    token_usage_indexes = _index_names("token_usages")
    token_usage_fks = _foreign_key_names("token_usages")
    if "idx_token_usages_gateway_request" in token_usage_indexes:
        op.drop_index("idx_token_usages_gateway_request", table_name="token_usages")
    if "idx_token_usages_client_key_period" in token_usage_indexes:
        op.drop_index("idx_token_usages_client_key_period", table_name="token_usages")
    if "fk_token_usages_gateway_request_id_llm_gateway_requests" in token_usage_fks:
        op.drop_constraint(
            "fk_token_usages_gateway_request_id_llm_gateway_requests",
            "token_usages",
            type_="foreignkey",
        )
    if "fk_token_usages_client_key_id_llm_client_keys" in token_usage_fks:
        op.drop_constraint(
            "fk_token_usages_client_key_id_llm_client_keys",
            "token_usages",
            type_="foreignkey",
        )
    if "gateway_request_id" in token_usage_columns:
        op.drop_column("token_usages", "gateway_request_id")
    if "client_key_id" in token_usage_columns:
        op.drop_column("token_usages", "client_key_id")

    openclaw_columns = _column_names("openclaw_instances")
    openclaw_indexes = _index_names("openclaw_instances")
    openclaw_fks = _foreign_key_names("openclaw_instances")
    if "idx_openclaw_instances_llm_access_mode" in openclaw_indexes:
        op.drop_index("idx_openclaw_instances_llm_access_mode", table_name="openclaw_instances")
    if "fk_openclaw_instances_llm_client_key_id" in openclaw_fks:
        op.drop_constraint(
            "fk_openclaw_instances_llm_client_key_id",
            "openclaw_instances",
            type_="foreignkey",
        )
    if "llm_sync_error" in openclaw_columns:
        op.drop_column("openclaw_instances", "llm_sync_error")
    if "llm_last_synced_at" in openclaw_columns:
        op.drop_column("openclaw_instances", "llm_last_synced_at")
    if "llm_access_mode" in openclaw_columns:
        op.drop_column("openclaw_instances", "llm_access_mode")
    if "llm_client_key_id" in openclaw_columns:
        op.drop_column("openclaw_instances", "llm_client_key_id")

    llm_gateway_indexes = _index_names("llm_gateway_requests")
    if "idx_llm_gateway_requests_status_created" in llm_gateway_indexes:
        op.drop_index("idx_llm_gateway_requests_status_created", table_name="llm_gateway_requests")
    if "idx_llm_gateway_requests_instance_created" in llm_gateway_indexes:
        op.drop_index("idx_llm_gateway_requests_instance_created", table_name="llm_gateway_requests")
    if "idx_llm_gateway_requests_key_created" in llm_gateway_indexes:
        op.drop_index("idx_llm_gateway_requests_key_created", table_name="llm_gateway_requests")
    if "idx_llm_gateway_requests_user_created" in llm_gateway_indexes:
        op.drop_index("idx_llm_gateway_requests_user_created", table_name="llm_gateway_requests")
    if _has_table("llm_gateway_requests"):
        op.drop_table("llm_gateway_requests")

    if "idx_llm_model_routes_enabled" in _index_names("llm_model_routes"):
        op.drop_index("idx_llm_model_routes_enabled", table_name="llm_model_routes")
    if _has_table("llm_model_routes"):
        op.drop_table("llm_model_routes")

    llm_client_key_indexes = _index_names("llm_client_keys")
    if "idx_llm_client_keys_org_status" in llm_client_key_indexes:
        op.drop_index("idx_llm_client_keys_org_status", table_name="llm_client_keys")
    if "idx_llm_client_keys_user_status" in llm_client_key_indexes:
        op.drop_index("idx_llm_client_keys_user_status", table_name="llm_client_keys")
    if _has_table("llm_client_keys"):
        op.drop_table("llm_client_keys")

"""model management: providers, models, instance_models, playground

Revision ID: 013
Revises: 012
Create Date: 2026-03-04

"""
from typing import Sequence, Union
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ---------------------------------------------------------------------------
# Builtin seed data
# ---------------------------------------------------------------------------

BUILTIN_PROVIDERS = [
    {
        "name": "anthropic",
        "display_name": "Anthropic",
        "api_type": "anthropic-messages",
        "base_url": "https://api.anthropic.com",
    },
    {
        "name": "openai",
        "display_name": "OpenAI",
        "api_type": "openai-completions",
        "base_url": "https://api.openai.com/v1",
    },
    {
        "name": "google",
        "display_name": "Google",
        "api_type": "google-generative-ai",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
    },
    {
        "name": "deepseek",
        "display_name": "DeepSeek",
        "api_type": "openai-completions",
        "base_url": "https://api.deepseek.com",
    },
]

# model_id, display_name, context_window, max_tokens, cost_input, cost_output, reasoning
BUILTIN_MODELS: dict[str, list[tuple]] = {
    "anthropic": [
        ("claude-sonnet-4-20250514", "Claude Sonnet 4", 200000, 8192, 3.0, 15.0, False),
        ("claude-haiku-3-20250506", "Claude Haiku 3", 200000, 4096, 0.25, 1.25, False),
    ],
    "openai": [
        ("gpt-4o", "GPT-4o", 128000, 16384, 2.5, 10.0, False),
        ("gpt-4o-mini", "GPT-4o Mini", 128000, 16384, 0.15, 0.6, False),
    ],
    "google": [
        ("gemini-2.5-flash", "Gemini 2.5 Flash", 1048576, 8192, 0.15, 0.6, True),
        ("gemini-2.5-pro", "Gemini 2.5 Pro", 1048576, 8192, 1.25, 10.0, True),
    ],
    "deepseek": [
        ("deepseek-chat", "DeepSeek Chat", 65536, 8192, 0.27, 1.10, False),
        ("deepseek-reasoner", "DeepSeek Reasoner", 65536, 8192, 0.55, 2.19, True),
    ],
}


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. model_providers
    # ------------------------------------------------------------------
    op.create_table(
        "model_providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("api_type", sa.String(32), nullable=False, server_default="openai-completions"),
        sa.Column("base_url", sa.Text(), nullable=False),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "name", name="uq_model_provider_org_name"),
    )
    op.create_index("ix_model_providers_name", "model_providers", ["name"])

    # ------------------------------------------------------------------
    # 2. models
    # ------------------------------------------------------------------
    op.create_table(
        "models",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_id", sa.String(128), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("reasoning", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("input_modalities", postgresql.ARRAY(sa.String(32)), nullable=False, server_default="{text}"),
        sa.Column("output_modalities", postgresql.ARRAY(sa.String(32)), nullable=False, server_default="{text}"),
        sa.Column("context_window", sa.Integer(), nullable=True),
        sa.Column("max_tokens", sa.Integer(), nullable=True),
        sa.Column("cost_input", sa.Numeric(10, 6), nullable=True),
        sa.Column("cost_output", sa.Numeric(10, 6), nullable=True),
        sa.Column("cost_cache_read", sa.Numeric(10, 6), nullable=True),
        sa.Column("cost_cache_write", sa.Numeric(10, 6), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["provider_id"], ["model_providers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_id", "model_id", name="uq_model_provider_model"),
    )
    op.create_index("ix_models_provider_id", "models", ["provider_id"])
    op.create_index("ix_models_model_id", "models", ["model_id"])

    # ------------------------------------------------------------------
    # 3. instance_models
    # ------------------------------------------------------------------
    op.create_table(
        "instance_models",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_id", "model_id", name="uq_instance_model"),
    )
    op.create_index("ix_instance_models_instance_id", "instance_models", ["instance_id"])

    # ------------------------------------------------------------------
    # 4. model_test_sessions
    # ------------------------------------------------------------------
    op.create_table(
        "model_test_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(256), nullable=True),
        sa.Column("params", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("message_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["model_record_id"], ["models.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_model_test_sessions_user_id", "model_test_sessions", ["user_id"])

    # ------------------------------------------------------------------
    # 5. model_test_messages
    # ------------------------------------------------------------------
    op.create_table(
        "model_test_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("token_input", sa.Integer(), nullable=True),
        sa.Column("token_output", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("first_token_ms", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["model_test_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_model_test_messages_session_id", "model_test_messages", ["session_id"])

    # ------------------------------------------------------------------
    # 6. Seed builtin providers & models
    # ------------------------------------------------------------------
    conn = op.get_bind()

    # provider name -> generated UUID
    provider_ids: dict[str, str] = {}
    for p in BUILTIN_PROVIDERS:
        pid = str(uuid4())
        provider_ids[p["name"]] = pid
        conn.execute(
            sa.text(
                "INSERT INTO model_providers (id, org_id, name, display_name, api_type, base_url, is_builtin, enabled, config) "
                "VALUES (:id, NULL, :name, :display_name, :api_type, :base_url, true, true, '{}')"
            ),
            {
                "id": pid,
                "name": p["name"],
                "display_name": p["display_name"],
                "api_type": p["api_type"],
                "base_url": p["base_url"],
            },
        )

    # model_id -> generated UUID  (for migration step)
    model_uuid_map: dict[str, str] = {}
    for provider_name, model_list in BUILTIN_MODELS.items():
        pid = provider_ids[provider_name]
        for sort_idx, m in enumerate(model_list):
            mid = str(uuid4())
            model_id_str = m[0]
            model_uuid_map[f"{provider_name}/{model_id_str}"] = mid
            # Also store by bare model_id for migration matching
            model_uuid_map[model_id_str] = mid
            conn.execute(
                sa.text(
                    "INSERT INTO models (id, provider_id, model_id, display_name, reasoning, "
                    "context_window, max_tokens, cost_input, cost_output, sort_order) "
                    "VALUES (:id, :provider_id, :model_id, :display_name, :reasoning, "
                    ":context_window, :max_tokens, :cost_input, :cost_output, :sort_order)"
                ),
                {
                    "id": mid,
                    "provider_id": pid,
                    "model_id": model_id_str,
                    "display_name": m[1],
                    "reasoning": m[6],
                    "context_window": m[2],
                    "max_tokens": m[3],
                    "cost_input": m[4],
                    "cost_output": m[5],
                    "sort_order": sort_idx,
                },
            )

    # ------------------------------------------------------------------
    # 7. Migrate existing OpenClaw instances that have model_provider set
    # ------------------------------------------------------------------
    rows = conn.execute(
        sa.text(
            "SELECT id, model_provider, model_name, api_key_encrypted "
            "FROM openclaw_instances "
            "WHERE model_provider IS NOT NULL AND model_provider != ''"
        )
    ).fetchall()

    for row in rows:
        instance_id = str(row[0])
        old_provider = row[1].lower().strip()
        old_model_name = (row[2] or "").strip()
        old_api_key = row[3]

        # Resolve provider id: use builtin if matched, otherwise create a new custom one
        if old_provider in provider_ids:
            pid = provider_ids[old_provider]
        else:
            # Create a custom provider for unrecognized provider names
            pid = str(uuid4())
            provider_ids[old_provider] = pid
            conn.execute(
                sa.text(
                    "INSERT INTO model_providers (id, org_id, name, display_name, api_type, base_url, is_builtin, enabled, config) "
                    "VALUES (:id, NULL, :name, :display_name, 'openai-completions', '', false, true, '{}')"
                ),
                {"id": pid, "name": old_provider, "display_name": old_provider.title()},
            )

        # Resolve model: strip provider prefix (e.g. "google/gemini-2.5-flash-preview-04-17" -> "gemini-2.5-flash-preview-04-17")
        bare_model = old_model_name
        if "/" in bare_model:
            bare_model = bare_model.split("/", 1)[1]

        # Try exact match first, then prefix match against seeded models
        matched_model_id = None
        if old_model_name in model_uuid_map:
            matched_model_id = model_uuid_map[old_model_name]
        elif bare_model in model_uuid_map:
            matched_model_id = model_uuid_map[bare_model]
        else:
            # Prefix match: e.g. "gemini-2.5-flash-preview-04-17" starts with "gemini-2.5-flash"
            for seeded_key, seeded_uuid in model_uuid_map.items():
                if bare_model.startswith(seeded_key):
                    matched_model_id = seeded_uuid
                    break

        if matched_model_id is None:
            # Create a new model record for the unrecognized model
            matched_model_id = str(uuid4())
            conn.execute(
                sa.text(
                    "INSERT INTO models (id, provider_id, model_id, display_name, reasoning, sort_order) "
                    "VALUES (:id, :provider_id, :model_id, :display_name, false, 99)"
                ),
                {
                    "id": matched_model_id,
                    "provider_id": pid,
                    "model_id": bare_model or old_model_name or "unknown",
                    "display_name": bare_model or old_model_name or "Unknown",
                },
            )

        # Create instance_models entry
        conn.execute(
            sa.text(
                "INSERT INTO instance_models (id, instance_id, model_id, is_default, api_key_encrypted, sort_order) "
                "VALUES (:id, :instance_id, :model_id, true, :api_key_encrypted, 0)"
            ),
            {
                "id": str(uuid4()),
                "instance_id": instance_id,
                "model_id": matched_model_id,
                "api_key_encrypted": old_api_key,
            },
        )


def downgrade() -> None:
    op.drop_table("model_test_messages")
    op.drop_table("model_test_sessions")
    op.drop_table("instance_models")
    op.drop_table("models")
    op.drop_table("model_providers")

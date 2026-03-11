"""Add request model selection fields to openclaw instance requests

Revision ID: 020
Revises: 019
Create Date: 2026-03-10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "openclaw_instance_requests",
        sa.Column("requested_model_ids", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "openclaw_instance_requests",
        sa.Column("default_model_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_openclaw_instance_requests_default_model_id_models",
        "openclaw_instance_requests",
        "models",
        ["default_model_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_openclaw_instance_requests_default_model_id_models",
        "openclaw_instance_requests",
        type_="foreignkey",
    )
    op.drop_column("openclaw_instance_requests", "default_model_id")
    op.drop_column("openclaw_instance_requests", "requested_model_ids")

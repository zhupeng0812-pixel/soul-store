"""Extend token_usages for governance phase A

Revision ID: 019
Revises: 018
Create Date: 2026-03-09
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "019"
down_revision = "018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "token_usages",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "token_usages",
        sa.Column("run_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "token_usages",
        sa.Column("provider", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "token_usages",
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="unknown"),
    )
    op.add_column(
        "token_usages",
        sa.Column("record_status", sa.String(length=32), nullable=False, server_default="recorded"),
    )

    op.create_foreign_key(
        "fk_token_usages_org_id_organizations",
        "token_usages",
        "organizations",
        ["org_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "idx_token_usages_org",
        "token_usages",
        ["org_id", "created_at"],
    )
    op.create_index(
        "idx_token_usages_provider",
        "token_usages",
        ["provider", "created_at"],
    )
    op.create_index(
        "idx_token_usages_run",
        "token_usages",
        ["run_id"],
    )

    op.alter_column("token_usages", "source_type", server_default=None)
    op.alter_column("token_usages", "record_status", server_default=None)


def downgrade() -> None:
    op.drop_index("idx_token_usages_run", table_name="token_usages")
    op.drop_index("idx_token_usages_provider", table_name="token_usages")
    op.drop_index("idx_token_usages_org", table_name="token_usages")
    op.drop_constraint("fk_token_usages_org_id_organizations", "token_usages", type_="foreignkey")

    op.drop_column("token_usages", "record_status")
    op.drop_column("token_usages", "source_type")
    op.drop_column("token_usages", "provider")
    op.drop_column("token_usages", "run_id")
    op.drop_column("token_usages", "org_id")

"""add model column to chat sessions

Revision ID: 029_chat_session_model_binding
Revises: 028
Create Date: 2026-03-23 16:45:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "029_chat_session_model_binding"
down_revision = "028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("chat_sessions", sa.Column("model", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("chat_sessions", "model")

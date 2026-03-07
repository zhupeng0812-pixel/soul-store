"""add users.type constraint

Revision ID: 016
Revises: 015
Create Date: 2026-03-07

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE users
            SET type = 'normal'
            WHERE type IS NULL
               OR type NOT IN ('superadmin', 'admin', 'normal')
            """
        )
    )
    op.create_check_constraint(
        "ck_users_type_valid",
        "users",
        "type IN ('superadmin', 'admin', 'normal')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_type_valid", "users", type_="check")

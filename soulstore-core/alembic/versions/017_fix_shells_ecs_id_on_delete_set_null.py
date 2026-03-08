"""Fix shells.ecs_id FK to ON DELETE SET NULL

Revision ID: 017
Revises: 016
Create Date: 2026-03-08

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "017"
down_revision: Union[str, None] = "016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the existing FK without ON DELETE behavior, then recreate with SET NULL
    op.drop_constraint("fk_shells_ecs_id", "shells", type_="foreignkey")
    op.create_foreign_key(
        "fk_shells_ecs_id",
        "shells",
        "ecs_instances",
        ["ecs_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_shells_ecs_id", "shells", type_="foreignkey")
    op.create_foreign_key(
        "fk_shells_ecs_id",
        "shells",
        "ecs_instances",
        ["ecs_id"],
        ["id"],
    )

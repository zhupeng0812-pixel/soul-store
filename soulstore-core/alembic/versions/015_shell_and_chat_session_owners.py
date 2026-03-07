"""add owner_id to shells and chat_sessions

Revision ID: 015
Revises: 014
Create Date: 2026-03-07

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("shells", sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_shells_owner_id", "shells", "users", ["owner_id"], ["id"])
    op.create_index("ix_shells_owner_id", "shells", ["owner_id"])

    op.add_column(
        "chat_sessions",
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_sessions_owner_id",
        "chat_sessions",
        "users",
        ["owner_id"],
        ["id"],
    )
    op.create_index("ix_chat_sessions_owner_id", "chat_sessions", ["owner_id"])

    op.execute(
        sa.text(
            """
            UPDATE shells AS s
            SET owner_id = e.owner_id
            FROM ecs_instances AS e
            WHERE s.ecs_id = e.id
              AND s.owner_id IS NULL
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE shells AS s
            SET owner_id = soul.owner_id
            FROM souls AS soul
            WHERE s.soul_id = soul.id
              AND s.owner_id IS NULL
            """
        )
    )

    op.execute(
        sa.text(
            """
            UPDATE chat_sessions AS cs
            SET owner_id = s.owner_id
            FROM shells AS s
            WHERE s.id = cs.instance_id
              AND cs.owner_id IS NULL
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_chat_sessions_owner_id", table_name="chat_sessions")
    op.drop_constraint("fk_chat_sessions_owner_id", "chat_sessions", type_="foreignkey")
    op.drop_column("chat_sessions", "owner_id")

    op.drop_index("ix_shells_owner_id", table_name="shells")
    op.drop_constraint("fk_shells_owner_id", "shells", type_="foreignkey")
    op.drop_column("shells", "owner_id")

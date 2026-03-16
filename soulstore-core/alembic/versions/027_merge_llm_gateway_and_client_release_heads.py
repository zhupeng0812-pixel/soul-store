"""Merge llm gateway and client release migration heads.

Revision ID: 027a
Revises: 025a, 026a
Create Date: 2026-03-15
"""

from typing import Sequence, Union


revision: str = "027a"
down_revision: Union[str, tuple[str, str], None] = (
    "025a",
    "026a",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

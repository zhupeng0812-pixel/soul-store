"""soul_templates 唯一约束：同名内置模板只保留一套，按 (name, org_id) 去重

Revision ID: 006
Revises: 005
Create Date: 2026-03-02

"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    # 内置模板去重：同名(org_id IS NULL)只保留 id 最小的一条，先把 souls 引用改到保留的 id
    conn.execute(
        text("""
        UPDATE souls SET template_id = sub.keep_id
        FROM (
            SELECT a.id AS dup_id,
                (SELECT b.id FROM soul_templates b
                 WHERE b.org_id IS NULL AND b.name = a.name
                 ORDER BY b.id LIMIT 1) AS keep_id
            FROM soul_templates a
            WHERE a.org_id IS NULL
              AND a.id <> (SELECT b.id FROM soul_templates b
                           WHERE b.org_id IS NULL AND b.name = a.name
                           ORDER BY b.id LIMIT 1)
        ) sub
        WHERE souls.template_id = sub.dup_id
        """)
    )
    conn.execute(
        text("""
        DELETE FROM soul_templates a
        USING soul_templates b
        WHERE a.org_id IS NULL AND b.org_id IS NULL AND a.name = b.name AND a.id > b.id
        """)
    )
    # 组织内模板去重：同 (name, org_id) 只保留 id 最小的一条
    conn.execute(
        text("""
        UPDATE souls SET template_id = sub.keep_id
        FROM (
            SELECT a.id AS dup_id,
                (SELECT b.id FROM soul_templates b
                 WHERE b.org_id IS NOT NULL AND b.name = a.name AND b.org_id = a.org_id
                 ORDER BY b.id LIMIT 1) AS keep_id
            FROM soul_templates a
            WHERE a.org_id IS NOT NULL
              AND a.id <> (SELECT b.id FROM soul_templates b
                           WHERE b.org_id IS NOT NULL AND b.name = a.name AND b.org_id = a.org_id
                           ORDER BY b.id LIMIT 1)
        ) sub
        WHERE souls.template_id = sub.dup_id
        """)
    )
    conn.execute(
        text("""
        DELETE FROM soul_templates a
        USING soul_templates b
        WHERE a.org_id IS NOT NULL AND b.org_id IS NOT NULL
          AND a.name = b.name AND a.org_id = b.org_id AND a.id > b.id
        """)
    )
    # 内置模板 (org_id IS NULL)：同一 name 只允许一条
    op.create_index(
        "ix_soul_templates_builtin_name_unique",
        "soul_templates",
        ["name"],
        unique=True,
        postgresql_where=text("org_id IS NULL"),
    )
    # 组织内模板 (org_id NOT NULL)：同一 (name, org_id) 只允许一条
    op.create_index(
        "ix_soul_templates_org_name_unique",
        "soul_templates",
        ["name", "org_id"],
        unique=True,
        postgresql_where=text("org_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_soul_templates_org_name_unique", table_name="soul_templates")
    op.drop_index("ix_soul_templates_builtin_name_unique", table_name="soul_templates")

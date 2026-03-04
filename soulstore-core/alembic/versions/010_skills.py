"""Create skills, instance_skills tables; extend openclaw_instances and souls

Revision ID: 010
Revises: 009
Create Date: 2026-03-04

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ─── skills 表 ───────────────────────────────────────────────────────────
    op.create_table(
        "skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("slug", sa.String(128), nullable=False),
        sa.Column("display_name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("version", sa.String(32), nullable=False, server_default="0.1.0"),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(32), nullable=False, server_default="tool"),
        sa.Column("tags", postgresql.ARRAY(sa.String(64)), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("skill_content", sa.Text(), nullable=False),
        sa.Column("extra_files", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("requires_env", postgresql.ARRAY(sa.String(128)), nullable=False, server_default="{}"),
        sa.Column("requires_bins", postgresql.ARRAY(sa.String(128)), nullable=False, server_default="{}"),
        sa.Column("requires_os", postgresql.ARRAY(sa.String(32)), nullable=False, server_default="{}"),
        sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("install_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_skills_slug"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("idx_skills_status", "skills", ["status"])
    op.create_index("idx_skills_category", "skills", ["category"])

    # ─── instance_skills 表 ──────────────────────────────────────────────────
    op.create_table(
        "instance_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("config", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_id", "skill_id", name="uq_instance_skills"),
        sa.ForeignKeyConstraint(["instance_id"], ["shells.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_instance_skills_instance", "instance_skills", ["instance_id"])

    # ─── openclaw_instances: 环境信息字段 ─────────────────────────────────────
    op.add_column("openclaw_instances", sa.Column(
        "available_bins",
        postgresql.ARRAY(sa.String(128)),
        nullable=False,
        server_default="{}",
    ))
    op.add_column("openclaw_instances", sa.Column(
        "available_env",
        postgresql.ARRAY(sa.String(128)),
        nullable=False,
        server_default="{}",
    ))
    op.add_column("openclaw_instances", sa.Column(
        "platform_os",
        sa.String(32),
        nullable=False,
        server_default="linux",
    ))

    # ─── souls: 可见性字段 ────────────────────────────────────────────────────
    op.add_column("souls", sa.Column(
        "visibility",
        sa.String(16),
        nullable=False,
        server_default="public",
    ))

    # ─── 内置 Skill 种子数据 ─────────────────────────────────────────────────
    op.execute("""
        INSERT INTO skills (slug, display_name, description, version, category, tags, status, is_builtin, skill_content, requires_bins, requires_env, requires_os)
        VALUES
        ('web-browse', '浏览网页', '访问 URL、提取网页内容，支持 JavaScript 渲染页面', '1.0.0', 'tool',
         ARRAY['web', 'browser'], 'approved', true,
         '---\nname: web-browse\nversion: 1.0.0\ndescription: 访问 URL、提取网页内容\nmetadata:\n  openclaw:\n    requires:\n      bins: [chromium]\n---\n# 浏览网页技能\n\n通过 Chromium 浏览器访问 URL 并提取页面内容。\n\n## 使用方式\n\n调用此技能时提供 URL，将返回页面的主要文本内容。',
         ARRAY['chromium'], ARRAY[]::varchar[], ARRAY[]::varchar[]),

        ('web-search', '搜索引擎', '执行搜索查询并返回结果列表', '1.0.0', 'tool',
         ARRAY['search', 'web'], 'approved', true,
         '---\nname: web-search\nversion: 1.0.0\ndescription: 执行搜索查询并返回结果\nmetadata:\n  openclaw:\n    requires:\n      env: [SEARCH_API_KEY]\n---\n# 搜索引擎技能\n\n通过搜索 API 执行查询并返回结果列表。\n\n## 配置\n\n需要设置 SEARCH_API_KEY 环境变量。',
         ARRAY[]::varchar[], ARRAY['SEARCH_API_KEY'], ARRAY[]::varchar[]),

        ('browser-automation', '浏览器操作', '截图、表单填写、页面交互等浏览器自动化', '1.0.0', 'tool',
         ARRAY['browser', 'automation'], 'approved', true,
         '---\nname: browser-automation\nversion: 1.0.0\ndescription: 截图、表单填写、页面交互\nmetadata:\n  openclaw:\n    requires:\n      bins: [chromium]\n---\n# 浏览器操作技能\n\n执行浏览器自动化任务：截图、填写表单、点击元素等。',
         ARRAY['chromium'], ARRAY[]::varchar[], ARRAY[]::varchar[]),

        ('file-operations', '文件操作', '文件/目录的读写和管理', '1.0.0', 'tool',
         ARRAY['file', 'system'], 'approved', true,
         '---\nname: file-operations\nversion: 1.0.0\ndescription: 文件/目录的读写和管理\n---\n# 文件操作技能\n\n读取、写入、复制、移动、删除文件和目录。',
         ARRAY[]::varchar[], ARRAY[]::varchar[], ARRAY[]::varchar[]),

        ('code-execution', '代码执行', '运行 Python/Node/Shell 脚本', '1.0.0', 'tool',
         ARRAY['code', 'python', 'node'], 'approved', true,
         '---\nname: code-execution\nversion: 1.0.0\ndescription: 运行 Python/Node/Shell 脚本\nmetadata:\n  openclaw:\n    requires:\n      bins: [python3, node]\n---\n# 代码执行技能\n\n执行 Python、Node.js 或 Shell 脚本。',
         ARRAY['python3', 'node'], ARRAY[]::varchar[], ARRAY[]::varchar[]),

        ('git-operations', 'Git 操作', '仓库克隆、提交、分支管理', '1.0.0', 'tool',
         ARRAY['git', 'vcs'], 'approved', true,
         '---\nname: git-operations\nversion: 1.0.0\ndescription: 仓库克隆、提交、分支管理\nmetadata:\n  openclaw:\n    requires:\n      bins: [git]\n---\n# Git 操作技能\n\n执行 Git 操作：克隆、提交、推送、分支管理。',
         ARRAY['git'], ARRAY[]::varchar[], ARRAY[]::varchar[])
        ON CONFLICT (slug) DO NOTHING
    """)


def downgrade() -> None:
    op.drop_column("souls", "visibility")
    op.drop_column("openclaw_instances", "platform_os")
    op.drop_column("openclaw_instances", "available_env")
    op.drop_column("openclaw_instances", "available_bins")
    op.drop_index("idx_instance_skills_instance", "instance_skills")
    op.drop_table("instance_skills")
    op.drop_index("idx_skills_category", "skills")
    op.drop_index("idx_skills_status", "skills")
    op.drop_table("skills")

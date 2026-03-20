import uuid

from app.models.template import SoulTemplate
from seeds import seed


def test_default_template_uses_workspace_openclaw_cn_files() -> None:
    spec = seed.build_default_template_spec()

    for field, filename in seed.WORKSPACE_TEMPLATE_FIELD_FILE_MAP.items():
        expected = (seed.WORKSPACE_OPENCLAW_CN_DIR / filename).read_text(encoding="utf-8").strip() + "\n"
        assert getattr(spec, field) == expected


def test_role_template_renders_workspace_markdown_shape() -> None:
    spec = next(item for item in seed.build_role_template_specs() if item.name == "软件工程师")

    assert spec.soul.startswith("# SOUL.md - 你是谁\n")
    assert "你正在成为一位软件工程师型伙伴" in spec.soul
    assert spec.identity.startswith("# IDENTITY.md - 我是谁？\n")
    assert "Python/TypeScript/Go" in spec.identity
    assert spec.user.startswith("# USER.md - 关于你的主人\n")
    assert "技术负责人" in spec.user
    assert spec.agents.startswith("# AGENTS.md - 你的工作区\n")
    assert "## 这个模板的额外约定" in spec.agents
    assert "**code_reviewer**" in spec.agents
    assert spec.bootstrap.startswith("# BOOTSTRAP.md - 你好，世界\n")
    assert "解答编程问题和调试bug" in spec.bootstrap
    assert spec.tools.startswith("# TOOLS.md - 本地笔记\n")
    assert "**code_executor**" in spec.tools
    assert spec.heartbeat.startswith("# HEARTBEAT.md - 定期关注事项\n")
    assert "**complexity_alert**" in spec.heartbeat


def test_apply_builtin_template_spec_is_idempotent() -> None:
    spec = seed.build_default_template_spec()
    author_id = uuid.uuid4()
    tpl = SoulTemplate(
        name="default",
        description="old",
        category="legacy",
        tags=["legacy"],
        icon="x",
        is_builtin=False,
        soul="old soul",
        identity="old identity",
        user="old user",
        agents="old agents",
        bootstrap="old bootstrap",
        tools="old tools",
        heartbeat="old heartbeat",
        usage_count=7,
        author_id=None,
        org_id=uuid.uuid4(),
    )

    changed = seed.apply_builtin_template_spec(tpl, spec, author_id)
    assert changed is True
    assert tpl.name == "default"
    assert tpl.description == spec.description
    assert tpl.category == spec.category
    assert tpl.tags == spec.tags
    assert tpl.icon == spec.icon
    assert tpl.is_builtin is True
    assert tpl.soul == spec.soul
    assert tpl.heartbeat == spec.heartbeat
    assert tpl.author_id == author_id
    assert tpl.org_id is None
    assert tpl.usage_count == 7

    changed_again = seed.apply_builtin_template_spec(tpl, spec, author_id)
    assert changed_again is False

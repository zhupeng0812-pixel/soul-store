import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.parent.parent
DOCKER_ROOT = PROJECT_ROOT / "docker" / "openclaw"
RUNTIME_SKILLS_ROOT = DOCKER_ROOT / "runtime-skills"
METASO_PLUGIN_ROOT = DOCKER_ROOT / "plugins" / "metaso"
ROOT_CONTEXT_RUNTIME_SKILLS_ROOT = PROJECT_ROOT / "runtime-skills"
ROOT_CONTEXT_METASO_PLUGIN_ROOT = PROJECT_ROOT / "plugins" / "metaso"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _assert_contains_in_order(content: str, *snippets: str) -> None:
    position = -1
    for snippet in snippets:
        next_position = content.find(snippet, position + 1)
        assert next_position != -1, f"Missing {snippet!r}"
        position = next_position


def _non_comment_lines(content: str) -> list[str]:
    return [
        line.strip()
        for line in content.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def _assert_smoke_script_contract(content: str) -> None:
    command_lines = "\n".join(_non_comment_lines(content))
    _assert_contains_in_order(
        command_lines,
        "test -d /app/skills/summarize",
        "test -f /app/skills/summarize/_meta.json",
        "grep -q 'steipete/tap/summarize' /app/skills/summarize/SKILL.md",
        "test ! -d /app/skills/apple-notes",
        "test ! -d /app/skills/spotify-player",
        "test -f /app/plugins/metaso/openclaw.plugin.json",
        'openclaw plugins list --json | grep -q \'"metaso"\'',
    )


def test_openclaw_runtime_directories_exist():
    assert (DOCKER_ROOT / "base").exists()
    assert (DOCKER_ROOT / "devtools").exists()
    assert (DOCKER_ROOT / "browser").exists()
    assert METASO_PLUGIN_ROOT.exists()
    assert (RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md").exists()
    assert (RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json").exists()


def test_metaso_runtime_plugin_bundle_exists():
    assert (METASO_PLUGIN_ROOT / "package.json").exists()
    assert (METASO_PLUGIN_ROOT / "openclaw.plugin.json").exists()
    assert (METASO_PLUGIN_ROOT / "index.ts").exists()
    assert (METASO_PLUGIN_ROOT / "src" / "metaso-web-search-provider.ts").exists()


def test_summarize_runtime_skill_matches_official_clawhub_bundle():
    skill_md = _read(RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md")
    assert "homepage: https://summarize.sh" in skill_md
    assert "Summarize URLs or files with the summarize CLI" in skill_md
    assert "steipete/tap/summarize" in skill_md
    assert '"requires":{"bins":["summarize"]}' in skill_md

    meta = json.loads(_read(RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json"))
    assert meta["slug"] == "summarize"
    assert meta["version"] == "1.0.0"


def test_runtime_whitelist_assets_exist_and_include_expected_skills():
    whitelist = _read(DOCKER_ROOT / "runtime-skill-whitelist.txt").splitlines()
    assert whitelist == [
        "coding-agent",
        "github",
        "gh-issues",
        "healthcheck",
        "session-logs",
        "skill-creator",
        "summarize",
        "tmux",
    ]

    script_lines = [
        line.strip()
        for line in _read(DOCKER_ROOT / "rebuild-runtime-skills.sh").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert script_lines == [
        "set -euo pipefail",
        'WHITELIST_FILE="${1:-/tmp/runtime-skill-whitelist.txt}"',
        'SOURCE_ROOT="${2:-/app/skills}"',
        'STAGING_ROOT="${3:-/tmp/office-runtime-skills}"',
        'TARGET_ROOT="${4:-/app/skills}"',
        'rm -rf "${STAGING_ROOT}"',
        'mkdir -p "${STAGING_ROOT}"',
        'while IFS= read -r skill || [[ -n "${skill}" ]]; do',
        '[[ -z "${skill}" ]] && continue',
        'test -d "${SOURCE_ROOT}/${skill}"',
        'cp -a "${SOURCE_ROOT}/${skill}" "${STAGING_ROOT}/${skill}"',
        'done < "${WHITELIST_FILE}"',
        'rm -rf "${TARGET_ROOT}"',
        'mkdir -p "${TARGET_ROOT}"',
        'cp -a "${STAGING_ROOT}/." "${TARGET_ROOT}/"',
        'rm -rf "${STAGING_ROOT}"',
    ]

    staging_removals = [
        index for index, line in enumerate(script_lines) if line == 'rm -rf "${STAGING_ROOT}"'
    ]
    assert len(staging_removals) == 2

    source_to_staging = script_lines.index('cp -a "${SOURCE_ROOT}/${skill}" "${STAGING_ROOT}/${skill}"')
    remove_target = script_lines.index('rm -rf "${TARGET_ROOT}"')
    copy_target = script_lines.index('cp -a "${STAGING_ROOT}/." "${TARGET_ROOT}/"')

    assert staging_removals[0] < source_to_staging
    assert source_to_staging < remove_target < copy_target < staging_removals[-1]


def test_root_context_assets_exist_and_match_docker_openclaw_assets():
    assert (PROJECT_ROOT / "runtime-skill-whitelist.txt").exists()
    assert (PROJECT_ROOT / "rebuild-runtime-skills.sh").exists()
    assert (ROOT_CONTEXT_RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md").exists()
    assert (ROOT_CONTEXT_RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json").exists()
    assert (ROOT_CONTEXT_METASO_PLUGIN_ROOT / "package.json").exists()
    assert (ROOT_CONTEXT_METASO_PLUGIN_ROOT / "openclaw.plugin.json").exists()
    assert (ROOT_CONTEXT_METASO_PLUGIN_ROOT / "index.ts").exists()
    assert (ROOT_CONTEXT_METASO_PLUGIN_ROOT / "src" / "metaso-web-search-provider.ts").exists()

    assert _read(PROJECT_ROOT / "runtime-skill-whitelist.txt") == _read(
        DOCKER_ROOT / "runtime-skill-whitelist.txt"
    )
    assert _read(PROJECT_ROOT / "rebuild-runtime-skills.sh") == _read(
        DOCKER_ROOT / "rebuild-runtime-skills.sh"
    )
    assert _read(ROOT_CONTEXT_RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md") == _read(
        RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md"
    )
    assert _read(ROOT_CONTEXT_RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json") == _read(
        RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json"
    )
    assert _read(ROOT_CONTEXT_METASO_PLUGIN_ROOT / "package.json") == _read(
        METASO_PLUGIN_ROOT / "package.json"
    )
    assert _read(ROOT_CONTEXT_METASO_PLUGIN_ROOT / "openclaw.plugin.json") == _read(
        METASO_PLUGIN_ROOT / "openclaw.plugin.json"
    )
    assert _read(ROOT_CONTEXT_METASO_PLUGIN_ROOT / "index.ts") == _read(
        METASO_PLUGIN_ROOT / "index.ts"
    )
    assert _read(
        ROOT_CONTEXT_METASO_PLUGIN_ROOT / "src" / "metaso-web-search-provider.ts"
    ) == _read(METASO_PLUGIN_ROOT / "src" / "metaso-web-search-provider.ts")


def test_image_subdir_context_assets_exist_and_match_shared_assets():
    for image in ("base", "devtools", "browser"):
        image_root = DOCKER_ROOT / image
        image_runtime_skills_root = image_root / "runtime-skills"
        image_metaso_plugin_root = image_root / "plugins" / "metaso"

        assert (image_root / "runtime-skill-whitelist.txt").exists()
        assert (image_root / "rebuild-runtime-skills.sh").exists()
        assert (image_runtime_skills_root / "summarize" / "SKILL.md").exists()
        assert (image_runtime_skills_root / "summarize" / "_meta.json").exists()
        assert (image_metaso_plugin_root / "package.json").exists()
        assert (image_metaso_plugin_root / "openclaw.plugin.json").exists()
        assert (image_metaso_plugin_root / "index.ts").exists()
        assert (image_metaso_plugin_root / "src" / "metaso-web-search-provider.ts").exists()

        assert _read(image_root / "runtime-skill-whitelist.txt") == _read(
            DOCKER_ROOT / "runtime-skill-whitelist.txt"
        )
        assert _read(image_root / "rebuild-runtime-skills.sh") == _read(
            DOCKER_ROOT / "rebuild-runtime-skills.sh"
        )
        assert _read(image_runtime_skills_root / "summarize" / "SKILL.md") == _read(
            RUNTIME_SKILLS_ROOT / "summarize" / "SKILL.md"
        )
        assert _read(image_runtime_skills_root / "summarize" / "_meta.json") == _read(
            RUNTIME_SKILLS_ROOT / "summarize" / "_meta.json"
        )
        assert _read(image_metaso_plugin_root / "package.json") == _read(
            METASO_PLUGIN_ROOT / "package.json"
        )
        assert _read(image_metaso_plugin_root / "openclaw.plugin.json") == _read(
            METASO_PLUGIN_ROOT / "openclaw.plugin.json"
        )
        assert _read(image_metaso_plugin_root / "index.ts") == _read(
            METASO_PLUGIN_ROOT / "index.ts"
        )
        assert _read(
            image_metaso_plugin_root / "src" / "metaso-web-search-provider.ts"
        ) == _read(METASO_PLUGIN_ROOT / "src" / "metaso-web-search-provider.ts")


def test_base_dockerfile_uses_upstream_arg_and_restores_node_user():
    content = _read(DOCKER_ROOT / "base" / "Dockerfile")
    assert "ARG OPENCLAW_UPSTREAM_IMAGE=" in content
    assert "FROM ${OPENCLAW_UPSTREAM_IMAGE}" in content
    assert "COPY --chown=node:node plugins/metaso/ /app/plugins/metaso/" in content
    assert "openclaw plugins install -l /app/plugins/metaso" in content
    assert "USER root" in content
    assert "USER node" in content


def test_devtools_dockerfile_installs_required_binaries():
    content = _read(DOCKER_ROOT / "devtools" / "Dockerfile")
    assert "FROM ghcr.io/openclaw/openclaw@sha256:05f1a6f1c2fa6abde75a64a99e465b16c62a95579173416fdee97045fc0f48e0" in content
    assert "COPY --chown=node:node plugins/metaso/ /app/plugins/metaso/" in content
    assert "openclaw plugins install -l /app/plugins/metaso" in content
    for package in ("git", "curl", "jq", "ripgrep", "python3", "zip", "unzip", "procps"):
        assert package in content


def test_browser_dockerfile_installs_chromium_and_fonts():
    content = _read(DOCKER_ROOT / "browser" / "Dockerfile")
    assert "FROM ghcr.io/openclaw/openclaw@sha256:05f1a6f1c2fa6abde75a64a99e465b16c62a95579173416fdee97045fc0f48e0" in content
    assert "COPY --chown=node:node plugins/metaso/ /app/plugins/metaso/" in content
    assert "openclaw plugins install -l /app/plugins/metaso" in content
    for package in ("chromium", "fonts-noto-cjk", "fonts-noto-color-emoji", "fonts-liberation"):
        assert package in content
    for package in ("git", "jq", "ripgrep", "python3", "zip", "unzip", "procps"):
        assert package in content
    assert "@steipete/summarize@" in content
    assert "COPY --chown=node:node runtime-skills/ /app/skills/" in content


def test_runtime_dockerfiles_use_shared_whitelist_rebuild():
    for name in ("base", "devtools", "browser"):
        content = _read(DOCKER_ROOT / name / "Dockerfile")
        _assert_contains_in_order(
            content,
            "COPY runtime-skill-whitelist.txt /tmp/runtime-skill-whitelist.txt",
            "COPY rebuild-runtime-skills.sh /tmp/rebuild-runtime-skills.sh",
            "RUN bash /tmp/rebuild-runtime-skills.sh /tmp/runtime-skill-whitelist.txt",
            "COPY --chown=node:node runtime-skills/ /app/skills/",
        )


def test_runtime_dockerfiles_normalize_metaso_plugin_permissions():
    for name in ("base", "devtools", "browser"):
        content = _read(DOCKER_ROOT / name / "Dockerfile")
        _assert_contains_in_order(
            content,
            "COPY --chown=node:node plugins/metaso/ /app/plugins/metaso/",
            "RUN chmod -R u=rwX,go=rX /app/plugins/metaso",
            "USER node",
        )


def test_runtime_smoke_scripts_cover_expected_positive_and_negative_skills():
    for name in ("base", "devtools", "browser"):
        content = _read(DOCKER_ROOT / name / "smoke.sh")
        _assert_smoke_script_contract(content)


def test_openclaw_readme_states_default_whitelist_and_on_demand_skills():
    content = _read(DOCKER_ROOT / "README.md")
    assert "默认办公白名单" in content
    assert "coding-agent" in content
    assert "github" in content
    assert "gh-issues" in content
    assert "healthcheck" in content
    assert "session-logs" in content
    assert "skill-creator" in content
    assert "summarize" in content
    assert "tmux" in content
    assert "非白名单 skill" in content
    assert "按需安装" in content
    assert "apple-notes" not in content
    assert "spotify-player" not in content


def test_smoke_scripts_exist():
    assert (DOCKER_ROOT / "base" / "smoke.sh").exists()
    assert (DOCKER_ROOT / "devtools" / "smoke.sh").exists()
    assert (DOCKER_ROOT / "browser" / "smoke.sh").exists()


def test_browser_smoke_script_checks_summarize_cli():
    content = _read(DOCKER_ROOT / "browser" / "smoke.sh")
    assert "summarize --help" in content
    assert "test -d /app/skills/summarize" in content
    assert "steipete/tap/summarize" in content
    assert "openclaw plugins list --json" in content
    assert "metaso" in content


def test_openclaw_local_template_and_compose_enable_metaso():
    template = _read(PROJECT_ROOT / "openclaw-local" / "openclaw.json.template")
    compose = _read(PROJECT_ROOT / "openclaw-local" / "docker-compose.yml")

    assert '"provider": "metaso"' in template
    assert "/app/plugins/metaso" in template
    assert '"apiKey": "${METASO_API_KEY}"' in template
    assert "METASO_API_KEY" in compose
    assert "../docker/openclaw/plugins/metaso:/app/plugins/metaso:ro" in compose


def test_readme_records_repo_mapping_and_ocr_deferred():
    content = _read(DOCKER_ROOT / "README.md")
    assert "openclaw-base" in content
    assert "openclaw-devtools" in content
    assert "openclaw-browser" in content
    assert "openclaw-ocr" in content
    assert "openclaw-browser-(?<imageTag>[A-Za-z0-9._-]+)" in content
    assert "预留，暂未落地" in content


def test_readme_documents_docker_openclaw_as_build_context():
    content = _read(DOCKER_ROOT / "README.md")
    assert "当前 ACR 自动构建实际使用的口径" in content
    assert "各镜像子目录自身" in content
    assert "docker build -f docker/openclaw/base/Dockerfile -t soulstore/openclaw-base:local ." in content
    assert "docker build -f docker/openclaw/devtools/Dockerfile -t soulstore/openclaw-devtools:local ." in content
    assert "docker build -f docker/openclaw/browser/Dockerfile -t soulstore/openclaw-browser:local ." in content
    assert "docker build -f docker/openclaw/base/Dockerfile -t soulstore/openclaw-base:local docker/openclaw" in content
    assert "docker build -f docker/openclaw/devtools/Dockerfile -t soulstore/openclaw-devtools:local docker/openclaw" in content
    assert "docker build -f docker/openclaw/browser/Dockerfile -t soulstore/openclaw-browser:local docker/openclaw" in content
    assert "cd docker/openclaw/base && docker build -f Dockerfile -t soulstore/openclaw-base:local ." in content
    assert "cd docker/openclaw/devtools && docker build -f Dockerfile -t soulstore/openclaw-devtools:local ." in content
    assert "cd docker/openclaw/browser && docker build -f Dockerfile -t soulstore/openclaw-browser:local ." in content

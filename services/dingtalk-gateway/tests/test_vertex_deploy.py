from __future__ import annotations

import importlib.util
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_render_compose_targets_expected_remote_layout():
    module = _load_module(
        REPO_ROOT / "services/dingtalk-gateway/tools/vertex_deploy.py",
        "vertex_deploy",
    )

    rendered = module.render_compose(remote_root="/opt/dingtalk-gateway", port=8096)

    assert "services:" in rendered
    assert "dingtalk-gateway-api:" in rendered
    assert "dingtalk-gateway-stream:" in rendered
    assert "image: core-soulstore-core:latest" in rendered
    assert "entrypoint:" in rendered
    assert "- python" in rendered
    assert "- ./app:/app" in rendered
    assert "- ./.env" in rendered
    assert "- \"8096:8096\"" in rendered
    assert "- /opt/dingtalk-gateway/data:/data" in rendered
    assert "- /opt/dingtalk-gateway/logs:/logs" in rendered
    assert "app.stream_worker" in rendered


def test_collect_local_gateway_env_prefers_earlier_candidates_and_normalizes_remote_db_path(tmp_path: Path):
    module = _load_module(
        REPO_ROOT / "services/dingtalk-gateway/tools/vertex_deploy.py",
        "vertex_deploy_env",
    )
    service_env = tmp_path / "service.env"
    repo_env = tmp_path / "repo.env"
    service_env.write_text(
        "\n".join(
            [
                "DINGTALK_GATEWAY_APP_KEY=svc-app-key",
                "DINGTALK_GATEWAY_INTERNAL_TOKEN=svc-token",
                "DINGTALK_GATEWAY_STREAM_LOCAL_IP=10.0.0.7",
                "DINGTALK_GATEWAY_BASE_URL=https://soulstore.ciqtek.com",
                "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE=Wiki.Node.Read",
                "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE=Document.Workbook.Read",
                "DINGTALK_GATEWAY_DOCS_EXECUTION_LAUNCH_TTL_SECONDS=180",
            ]
        ),
        encoding="utf-8",
    )
    repo_env.write_text(
        "\n".join(
            [
                "SOULSTORE_DINGTALK_GATEWAY_BASE_URL=https://fallback.example.com",
                "DINGTALK_GATEWAY_APP_KEY=root-app-key",
                "DINGTALK_GATEWAY_APP_SECRET=root-app-secret",
                "SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI=https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
                "SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE=Document.WorkspaceDocument.Write",
                "SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE=Document.Workbook.Write",
                "UNRELATED_ENV=ignore-me",
            ]
        ),
        encoding="utf-8",
    )

    collected = module.collect_local_gateway_env([service_env, repo_env])
    rendered = module.render_remote_env(collected, remote_root="/opt/dingtalk-gateway")

    assert collected["DINGTALK_GATEWAY_APP_KEY"] == "svc-app-key"
    assert collected["DINGTALK_GATEWAY_APP_SECRET"] == "root-app-secret"
    assert collected["DINGTALK_GATEWAY_INTERNAL_TOKEN"] == "svc-token"
    assert collected["DINGTALK_GATEWAY_STREAM_LOCAL_IP"] == "10.0.0.7"
    assert collected["DINGTALK_GATEWAY_BASE_URL"] == "https://soulstore.ciqtek.com"
    assert collected["DINGTALK_GATEWAY_DOCS_READ_META_SCOPE"] == "Wiki.Node.Read"
    assert collected["DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE"] == "Document.Workbook.Read"
    assert (
        collected["DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI"]
        == "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback"
    )
    assert collected["DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE"] == "Document.WorkspaceDocument.Write"
    assert collected["DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE"] == "Document.Workbook.Write"
    assert collected["DINGTALK_GATEWAY_DOCS_EXECUTION_LAUNCH_TTL_SECONDS"] == "180"
    assert "UNRELATED_ENV" not in collected
    assert "DINGTALK_GATEWAY_DATABASE_PATH=/data/dingtalk-gateway.sqlite3" in rendered
    assert "DINGTALK_GATEWAY_STREAM_LOCAL_IP=10.0.0.7" in rendered
    assert "DINGTALK_GATEWAY_BASE_URL=https://soulstore.ciqtek.com" in rendered
    assert "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE=Wiki.Node.Read" in rendered
    assert "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE=Document.Workbook.Read" in rendered
    assert (
        "DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI="
        "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback"
    ) in rendered
    assert "DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE=Document.WorkspaceDocument.Write" in rendered
    assert "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE=Document.Workbook.Write" in rendered
    assert "DINGTALK_GATEWAY_DOCS_EXECUTION_LAUNCH_TTL_SECONDS=180" in rendered


def test_append_deployment_record_creates_markdown_history_entry(tmp_path: Path):
    module = _load_module(
        REPO_ROOT / "services/dingtalk-gateway/tools/vertex_deploy.py",
        "vertex_deploy_docs",
    )
    record_path = tmp_path / "deployment-records.md"
    record_path.write_text(
        "\n".join(
            [
                "# DingTalk Gateway Deployment Records",
                "",
                "## Active Target",
                "",
                "- Last Status: `pending`",
                "",
                "## History",
                "",
                "暂无实际部署记录。",
                "",
            ]
        ),
        encoding="utf-8",
    )

    module.append_deployment_record(
        record_path,
        {
            "timestamp": "2026-03-25 19:00:00 +0800",
            "server_name": "vertex阿里云转发",
            "host": "116.62.87.16",
            "remote_root": "/opt/dingtalk-gateway",
            "port": 8096,
            "script_path": "scripts/deploy/deploy-dingtalk-gateway-vertex.sh",
            "status": "success",
            "healthz": '{"ok": true}',
            "notes": "initial deploy",
        },
    )

    content = record_path.read_text(encoding="utf-8")

    assert "# DingTalk Gateway Deployment Records" in content
    assert "## Active Target" in content
    assert "vertex阿里云转发" in content
    assert "/opt/dingtalk-gateway" in content
    assert "8096" in content
    assert "scripts/deploy/deploy-dingtalk-gateway-vertex.sh" in content
    assert "initial deploy" in content
    assert "暂无实际部署记录。" not in content


def test_compose_rollout_command_removes_orphans_before_start():
    module = _load_module(
        REPO_ROOT / "services/dingtalk-gateway/tools/vertex_deploy.py",
        "vertex_deploy_rollout",
    )

    command = module.compose_rollout_command(remote_root="/opt/dingtalk-gateway")

    assert "cd /opt/dingtalk-gateway" in command
    assert "docker compose down --remove-orphans" in command
    assert "docker compose up -d" in command


def test_create_service_archive_requires_cool_app_dist(monkeypatch, tmp_path: Path):
    module = _load_module(
        REPO_ROOT / "services/dingtalk-gateway/tools/vertex_deploy.py",
        "vertex_deploy_archive",
    )
    missing_dist = tmp_path / "missing-dist"
    monkeypatch.setattr(module, "COOL_APP_DIST_ROOT", missing_dist)

    try:
        module.create_service_archive()
    except FileNotFoundError as exc:
        assert "cool app dist not found" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected FileNotFoundError when cool app dist is missing")

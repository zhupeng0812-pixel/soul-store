import json
import shlex
import shutil
import subprocess
import time

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api import openclaw_files
from app.db.database import async_session
from app.models.openclaw_instance import OpenClawInstance
from app.schemas.ecs import SshExecResponse
from tests.test_skill_release_management import _approve_skill, _create_skill


def test_build_runtime_skill_roots_uses_home_node_defaults_only():
    paths = [item["path"] for item in openclaw_files._build_runtime_skill_roots()]
    assert "/home/node/.openclaw/workspace/skills" in paths
    assert "/home/node/.openclaw/skills" in paths
    assert "/app/skills" in paths
    assert "/root/.openclaw/workspace/skills" not in paths
    assert "/root/.openclaw/skills" not in paths


def test_build_runtime_skill_roots_keeps_configured_root_paths():
    paths = [
        item["path"]
        for item in openclaw_files._build_runtime_skill_roots(
            {
                "agents": {
                    "defaults": {
                        "workspace": "/root/.openclaw/workspace",
                    }
                }
            }
        )
    ]
    assert "/root/.openclaw/workspace/skills" in paths
    assert "/root/.openclaw/skills" in paths
    assert "/app/skills" in paths


@pytest.mark.skipif(shutil.which("node") is None, reason="node is required")
def test_build_app_skills_inspect_command_skips_permission_denied_root(tmp_path):
    blocked_home = tmp_path / "blocked-home"
    blocked_home.mkdir()
    blocked_root = blocked_home / "skills"

    visible_root = tmp_path / "visible-skills"
    skill_dir = visible_root / "alpha"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\ndescription: Alpha skill\n---\n", encoding="utf-8")

    command = openclaw_files._build_app_skills_inspect_command(
        "openclaw-test",
        [
            {"scope": "workspace", "path": str(blocked_root)},
            {"scope": "bundled", "path": str(visible_root)},
        ],
    )
    script = shlex.split(command.split(" node -e ", 1)[1])[0]

    blocked_home.chmod(0)
    try:
        result = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        blocked_home.chmod(0o755)

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    blocked_root_item = next(item for item in payload["roots"] if item["path"] == str(blocked_root))
    assert blocked_root_item["exists"] is False
    assert [item["slug"] for item in payload["entries"]] == ["alpha"]
    assert payload["entries"][0]["description"] == "Alpha skill"


async def _create_openclaw_instance(client_with_auth: AsyncClient) -> str:
    suffix = str(int(time.time() * 1000))[-6:]
    ecs_resp = await client_with_auth.post(
        "/api/v1/ecs",
        json={
            "name": f"test-ecs-runtime-skills-{suffix}",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.1",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    assert ecs_resp.status_code in (200, 201), ecs_resp.text
    ecs_id = ecs_resp.json()["id"]

    instance_resp = await client_with_auth.post(
        "/api/v1/shells/openclaw",
        json={
            "name": f"runtime-skills-instance-{suffix}",
            "ecs_id": ecs_id,
            "model_provider": "anthropic",
            "model_name": "anthropic/claude-sonnet-4-20250514",
        },
    )
    assert instance_resp.status_code == 201, instance_resp.text
    return instance_resp.json()["id"]


@pytest.mark.asyncio
async def test_list_instance_app_skills_returns_container_dirs(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    captured: dict[str, str] = {}

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        captured["command"] = command
        return SshExecResponse(
            exit_code=0,
            stdout=json.dumps(
                {
                    "root": "/app/skills",
                    "root_exists": True,
                    "entries": [
                        {
                            "slug": "beta",
                            "path": "/app/skills/beta",
                            "updated_at": "2026-03-12T10:00:00.000Z",
                            "description": "Beta skill description",
                        },
                        {
                            "slug": "alpha",
                            "path": "/app/skills/alpha",
                            "updated_at": "2026-03-12T09:00:00.000Z",
                            "description": "Alpha skill description",
                        },
                    ],
                }
            ),
            stderr="",
            duration_ms=12,
        )

    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/app-skills")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["root"] == "/app/skills"
    assert data["root_exists"] is True
    assert data["roots"] == []
    assert [item["slug"] for item in data["entries"]] == ["beta", "alpha"]
    assert data["entries"][0]["description"] == "Beta skill description"
    assert "docker exec openclaw-" in captured["command"]
    assert "/app/skills" in captured["command"]
    assert "/home/node/.openclaw/skills" in captured["command"]


@pytest.mark.asyncio
async def test_list_instance_app_skills_handles_missing_root(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        return SshExecResponse(
            exit_code=0,
            stdout=json.dumps(
                {
                    "root": "/app/skills",
                    "root_exists": False,
                    "entries": [],
                }
            ),
            stderr="",
            duration_ms=5,
        )

    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/app-skills")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {
        "root": "/app/skills",
        "root_exists": False,
        "roots": [],
        "entries": [],
    }


@pytest.mark.asyncio
async def test_list_instance_app_skills_returns_503_when_container_is_offline(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        return SshExecResponse(
            exit_code=1,
            stdout="",
            stderr="Error response from daemon: No such container: openclaw-deadbeef",
            duration_ms=8,
        )

    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/app-skills")
    assert resp.status_code == 503
    assert resp.json()["detail"] == "OpenClaw container is offline"


@pytest.mark.asyncio
async def test_list_instance_runtime_skills_merges_runtime_and_platform_state(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    skill = await _create_skill(client_with_auth, f"runtime-alpha-{int(time.time() * 1000)}")
    approved = await _approve_skill(client_with_auth, skill["id"])

    env_resp = await client_with_auth.post(
        f"/api/v1/instances/{instance_id}/env-report",
        json={
            "available_bins": ["curl"],
            "available_env": [],
            "platform_os": "linux",
        },
    )
    assert env_resp.status_code == 204, env_resp.text

    install_resp = await client_with_auth.post(
        f"/api/v1/instances/{instance_id}/skills",
        json={"release_id": approved["latest_approved_release"]["id"]},
    )
    assert install_resp.status_code == 201, install_resp.text
    installed = install_resp.json()

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        if "docker exec openclaw-" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "root": "/app/skills",
                        "root_exists": True,
                        "entries": [
                            {
                                "slug": skill["slug"],
                                "path": f"/app/skills/{skill['slug']}",
                                "updated_at": "2026-03-12T10:00:00.000Z",
                                "description": "Runtime managed skill",
                            },
                            {
                                "slug": "manual-only",
                                "path": "/app/skills/manual-only",
                                "updated_at": "2026-03-12T09:00:00.000Z",
                                "description": "Manual only description",
                            },
                        ],
                    }
                ),
                stderr="",
                duration_ms=10,
            )
        if "openclaw.json" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "agents": {
                            "list": [
                                {"id": "main", "default": True},
                            ]
                        },
                        "skills": {
                            "entries": {
                                skill["slug"]: {
                                    "enabled": True,
                                    "config": {"apiKey": "masked"},
                                },
                                "manual-only": {
                                    "enabled": False,
                                    "config": {},
                                },
                            }
                        },
                    }
                ),
                stderr="",
                duration_ms=8,
            )
        raise AssertionError(f"unexpected command: {command}")

    monkeypatch.setattr(openclaw_files, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/runtime-skills")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["current_agent_id"] == "main"
    assert data["config_exists"] is True
    assert data["config_loaded"] is True
    assert data["mismatches"] == []
    assert [item["slug"] for item in data["entries"]] == [skill["slug"], "manual-only"]

    managed_entry = next(item for item in data["entries"] if item["slug"] == skill["slug"])
    assert managed_entry["enabled"] is True
    assert managed_entry["description"] == "Runtime managed skill"
    assert managed_entry["config"] == {"apiKey": "masked"}
    assert managed_entry["scope"] == "bundled"
    assert managed_entry["platform_install"]["id"] == installed["id"]
    assert managed_entry["platform_install"]["skill"]["slug"] == skill["slug"]

    manual_entry = next(item for item in data["entries"] if item["slug"] == "manual-only")
    assert manual_entry["enabled"] is False
    assert manual_entry["description"] == "Manual only description"
    assert manual_entry["scope"] == "bundled"
    assert manual_entry["platform_install"] is None


@pytest.mark.asyncio
async def test_list_instance_runtime_skills_includes_openclaw_managed_skills(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        if "docker exec openclaw-" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "root": "/home/node/.openclaw/skills",
                        "root_exists": True,
                        "roots": [
                            {
                                "scope": "workspace",
                                "path": "/home/node/.openclaw/workspace/skills",
                                "exists": False,
                            },
                            {
                                "scope": "managed",
                                "path": "/home/node/.openclaw/skills",
                                "exists": True,
                            },
                            {
                                "scope": "bundled",
                                "path": "/app/skills",
                                "exists": True,
                            },
                        ],
                        "entries": [
                            {
                                "slug": "clawhub-local",
                                "path": "/home/node/.openclaw/skills/clawhub-local",
                                "updated_at": "2026-03-12T10:00:00.000Z",
                                "description": "Installed by OpenClaw",
                                "scope": "managed",
                                "source_root": "/home/node/.openclaw/skills",
                            },
                            {
                                "slug": "builtin-alpha",
                                "path": "/app/skills/builtin-alpha",
                                "updated_at": "2026-03-12T09:00:00.000Z",
                                "description": "Bundled skill",
                                "scope": "bundled",
                                "source_root": "/app/skills",
                            },
                        ],
                    }
                ),
                stderr="",
                duration_ms=10,
            )
        if "openclaw.json" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "agents": {
                            "defaults": {
                                "workspace": "/home/node/.openclaw/workspace",
                            },
                            "list": [
                                {"id": "main", "default": True},
                            ],
                        },
                        "skills": {
                            "entries": {
                                "clawhub-local": {
                                    "enabled": True,
                                    "config": {"region": "cn"},
                                },
                            }
                        },
                    }
                ),
                stderr="",
                duration_ms=8,
            )
        raise AssertionError(f"unexpected command: {command}")

    monkeypatch.setattr(openclaw_files, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/runtime-skills")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["root"] == "/home/node/.openclaw/skills"
    assert [item["path"] for item in data["roots"]] == [
        "/home/node/.openclaw/workspace/skills",
        "/home/node/.openclaw/skills",
        "/app/skills",
    ]
    managed_entry = next(item for item in data["entries"] if item["slug"] == "clawhub-local")
    assert managed_entry["scope"] == "managed"
    assert managed_entry["source_root"] == "/home/node/.openclaw/skills"
    assert managed_entry["enabled"] is True
    assert managed_entry["config"] == {"region": "cn"}


@pytest.mark.asyncio
async def test_list_instance_runtime_skills_reports_mismatch_when_platform_record_has_no_directory(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    skill = await _create_skill(client_with_auth, f"runtime-mismatch-{int(time.time() * 1000)}")
    approved = await _approve_skill(client_with_auth, skill["id"])

    env_resp = await client_with_auth.post(
        f"/api/v1/instances/{instance_id}/env-report",
        json={
            "available_bins": ["curl"],
            "available_env": [],
            "platform_os": "linux",
        },
    )
    assert env_resp.status_code == 204, env_resp.text

    install_resp = await client_with_auth.post(
        f"/api/v1/instances/{instance_id}/skills",
        json={"release_id": approved["latest_approved_release"]["id"]},
    )
    assert install_resp.status_code == 201, install_resp.text
    installed = install_resp.json()

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        if "docker exec openclaw-" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "root": "/app/skills",
                        "root_exists": True,
                        "entries": [],
                    }
                ),
                stderr="",
                duration_ms=6,
            )
        if "openclaw.json" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "skills": {
                            "entries": {
                                skill["slug"]: {
                                    "enabled": True,
                                    "config": {"region": "cn"},
                                }
                            }
                        }
                    }
                ),
                stderr="",
                duration_ms=6,
            )
        raise AssertionError(f"unexpected command: {command}")

    monkeypatch.setattr(openclaw_files, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)

    resp = await client_with_auth.get(f"/api/v1/openclaw/{instance_id}/runtime-skills")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["entries"] == []
    assert len(data["mismatches"]) == 1
    mismatch = data["mismatches"][0]
    assert mismatch["slug"] == skill["slug"]
    assert mismatch["enabled"] is True
    assert mismatch["config"] == {"region": "cn"}
    assert mismatch["platform_install"]["id"] == installed["id"]
    assert mismatch["reason"] == "平台安装记录存在，但当前运行时技能目录中不存在该技能目录。"


@pytest.mark.asyncio
async def test_update_instance_runtime_skill_enables_local_skill(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    captured: dict[str, object] = {}

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        if "docker exec openclaw-" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "root": "/app/skills",
                        "root_exists": True,
                        "entries": [
                            {
                                "slug": "local-only",
                                "path": "/app/skills/local-only",
                                "updated_at": "2026-03-12T10:00:00.000Z",
                                "description": "Local runtime skill",
                            },
                        ],
                    }
                ),
                stderr="",
                duration_ms=5,
            )
        if "openclaw.json" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "skills": {
                            "entries": {
                                "local-only": {
                                    "enabled": False,
                                    "config": {"region": "cn"},
                                }
                            }
                        }
                    }
                ),
                stderr="",
                duration_ms=5,
            )
        if "runtime.env" in command:
            return SshExecResponse(
                exit_code=0,
                stdout="",
                stderr="",
                duration_ms=5,
            )
        raise AssertionError(f"unexpected command: {command}")

    async def fake_sync_effective_openclaw_config_to_remote(db, instance, config, **kwargs):
        captured["config"] = config
        return "/opt/soulstore/instances/runtime/config/openclaw.json", None

    monkeypatch.setattr(openclaw_files, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(
        openclaw_files,
        "sync_effective_openclaw_config_to_remote",
        fake_sync_effective_openclaw_config_to_remote,
    )
    monkeypatch.setattr(openclaw_files.bridge_pool, "is_connected", lambda instance_id: False)

    resp = await client_with_auth.patch(
        f"/api/v1/openclaw/{instance_id}/runtime-skills/local-only",
        json={"enabled": True},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["slug"] == "local-only"
    assert data["enabled"] is True
    assert data["description"] == "Local runtime skill"
    assert data["scope"] == "bundled"
    assert data["config"] == {"region": "cn"}
    assert data["platform_install"] is None
    assert captured["config"]["skills"]["entries"]["local-only"]["enabled"] is True
    mismatch = {"reason": "平台安装记录存在，但当前运行时技能目录中不存在该技能目录。"}
    assert "不存在该技能目录" in mismatch["reason"]


@pytest.mark.asyncio
async def test_update_instance_runtime_skill_persists_bundled_skill_state(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        if "docker exec openclaw-" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "root": "/app/skills",
                        "root_exists": True,
                        "entries": [
                            {
                                "slug": "summarize",
                                "path": "/app/skills/summarize",
                                "updated_at": "2026-03-24T10:00:00.000Z",
                                "description": "Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube).",
                                "scope": "bundled",
                                "source_root": "/app/skills",
                            },
                        ],
                    }
                ),
                stderr="",
                duration_ms=5,
            )
        if "openclaw.json" in command:
            return SshExecResponse(
                exit_code=0,
                stdout=json.dumps(
                    {
                        "skills": {
                            "entries": {
                                "summarize": {
                                    "enabled": True,
                                    "config": {},
                                }
                            }
                        }
                    }
                ),
                stderr="",
                duration_ms=5,
            )
        if "runtime.env" in command:
            return SshExecResponse(
                exit_code=0,
                stdout="",
                stderr="",
                duration_ms=5,
            )
        raise AssertionError(f"unexpected command: {command}")

    async def fake_sync_effective_openclaw_config_to_remote(db, instance, config, **kwargs):
        return "/opt/soulstore/instances/runtime/config/openclaw.json", None

    monkeypatch.setattr(openclaw_files, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(openclaw_files.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(
        openclaw_files,
        "sync_effective_openclaw_config_to_remote",
        fake_sync_effective_openclaw_config_to_remote,
    )
    monkeypatch.setattr(openclaw_files.bridge_pool, "is_connected", lambda instance_id: False)

    resp = await client_with_auth.patch(
        f"/api/v1/openclaw/{instance_id}/runtime-skills/summarize",
        json={"enabled": False},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["enabled"] is False
    assert (
        resp.json()["description"]
        == "Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube)."
    )

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == instance_id))
        ).scalar_one()
        bundled_skills = (
            ((reloaded.provision or {}).get("openclaw_settings") or {}).get("bundled_skills") or {}
        )
        assert bundled_skills["summarize"]["enabled"] is False

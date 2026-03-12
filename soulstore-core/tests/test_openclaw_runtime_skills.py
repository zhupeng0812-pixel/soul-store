import json
import time

import pytest
from httpx import AsyncClient

from app.api import openclaw_files
from app.schemas.ecs import SshExecResponse
from tests.test_skill_release_management import _approve_skill, _create_skill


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

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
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
                        },
                        {
                            "slug": "alpha",
                            "path": "/app/skills/alpha",
                            "updated_at": "2026-03-12T09:00:00.000Z",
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
    assert [item["slug"] for item in data["entries"]] == ["beta", "alpha"]
    assert "docker exec openclaw-" in captured["command"]
    assert "/app/skills" in captured["command"]


@pytest.mark.asyncio
async def test_list_instance_app_skills_handles_missing_root(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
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
        "entries": [],
    }


@pytest.mark.asyncio
async def test_list_instance_app_skills_returns_503_when_container_is_offline(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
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

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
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
                            },
                            {
                                "slug": "manual-only",
                                "path": "/app/skills/manual-only",
                                "updated_at": "2026-03-12T09:00:00.000Z",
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
    assert managed_entry["config"] == {"apiKey": "masked"}
    assert managed_entry["platform_install"]["id"] == installed["id"]
    assert managed_entry["platform_install"]["skill"]["slug"] == skill["slug"]

    manual_entry = next(item for item in data["entries"] if item["slug"] == "manual-only")
    assert manual_entry["enabled"] is False
    assert manual_entry["platform_install"] is None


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

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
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
    assert "不存在该技能目录" in mismatch["reason"]

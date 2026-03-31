import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services import deploy_service


def _make_plugin_dir(tmp_path: Path) -> Path:
    plugin_dir = tmp_path / "dist"
    plugin_dir.mkdir()
    (plugin_dir / "index.js").write_text("export {};\n")
    (plugin_dir / "openclaw.plugin.json").write_text('{"name":"soul-bridge"}\n')
    (plugin_dir / "bridge-service.js").write_text("export const bridge = true;\n")
    return plugin_dir


@pytest.mark.asyncio
async def test_resolve_plugin_dir_returns_local_build_for_local_ecs(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    plugin_dir = _make_plugin_dir(tmp_path)
    monkeypatch.setattr(settings, "plugin_dir", str(plugin_dir))

    async def unexpected_execute_command(*args, **kwargs):
        raise AssertionError("execute_command should not be called for local plugin mount")

    async def unexpected_upload_directory(*args, **kwargs):
        raise AssertionError("upload_directory should not be called for local plugin mount")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", unexpected_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_directory", unexpected_upload_directory)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=True)

    assert result == str(plugin_dir)


@pytest.mark.asyncio
async def test_resolve_plugin_dir_refreshes_remote_plugin_dir_when_local_build_available(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    plugin_dir = _make_plugin_dir(tmp_path)
    monkeypatch.setattr(settings, "plugin_dir", str(plugin_dir))

    commands: list[str] = []
    uploads: list[tuple[str, str]] = []

    async def fake_execute_command(db, ecs_id, command, timeout=10, working_directory=None, **kwargs):
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_upload_directory(
        db,
        ecs_id,
        local_path,
        remote_path,
        *,
        isolated_credential_lookup=False,
        **kwargs,
    ):
        uploads.append((local_path, remote_path))

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_directory", fake_upload_directory)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=False)

    assert result == "/opt/soulstore/plugins/soul-bridge/dist"
    assert uploads == [(str(plugin_dir), "/opt/soulstore/plugins/soul-bridge")]
    assert len(commands) == 1
    assert "mkdir -p /opt/soulstore/plugins/soul-bridge" in commands[0]
    assert "rm -rf /opt/soulstore/plugins/soul-bridge/dist" in commands[0]


@pytest.mark.asyncio
async def test_resolve_plugin_dir_falls_back_to_existing_remote_candidate_when_local_build_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    monkeypatch.setattr(settings, "plugin_dir", str(tmp_path / "missing-dist"))
    monkeypatch.setattr(deploy_service, "_resolve_local_plugin_build_dir", lambda: None)

    async def fake_execute_command(db, ecs_id, command, timeout=10, working_directory=None, **kwargs):
        if 'eval D="/opt/soulstore/plugins/soul-bridge"' in command and 'test -f "$D/openclaw.plugin.json"' in command:
            return SimpleNamespace(exit_code=0, stdout="/opt/soulstore/plugins/soul-bridge\n", stderr="")
        return SimpleNamespace(exit_code=1, stdout="", stderr="")

    async def unexpected_upload_directory(*args, **kwargs):
        raise AssertionError("upload_directory should not be called when no local plugin build exists")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_directory", unexpected_upload_directory)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=False)

    assert result == "/opt/soulstore/plugins/soul-bridge"

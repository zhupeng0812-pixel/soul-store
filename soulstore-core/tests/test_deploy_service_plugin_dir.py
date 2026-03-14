import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services import deploy_service


@pytest.mark.asyncio
async def test_resolve_plugin_dir_prefers_existing_remote_candidate(monkeypatch: pytest.MonkeyPatch):
    async def fake_execute_command(db, ecs_id, command, timeout=10):
        if 'eval D="/opt/soulstore/plugins/soul-bridge"' in command and 'test -f "$D/openclaw.plugin.json"' in command:
            return SimpleNamespace(exit_code=0, stdout="/opt/soulstore/plugins/soul-bridge\n", stderr="")
        return SimpleNamespace(exit_code=1, stdout="", stderr="")

    async def unexpected_upload_file(*args, **kwargs):
        raise AssertionError("upload_file should not be called when remote plugin already exists")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", unexpected_upload_file)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=False)

    assert result == "/opt/soulstore/plugins/soul-bridge"


@pytest.mark.asyncio
async def test_resolve_plugin_dir_uploads_build_contents_to_fallback_dir(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    plugin_dir = tmp_path / "dist"
    plugin_dir.mkdir()
    (plugin_dir / "index.js").write_text("export {};\n")
    (plugin_dir / "openclaw.plugin.json").write_text('{"name":"soul-bridge"}\n')
    (plugin_dir / "bridge-service.js").write_text("export const bridge = true;\n")
    nested_dir = plugin_dir / "assets"
    nested_dir.mkdir()
    (nested_dir / "manifest.json").write_text("{}\n")

    monkeypatch.setattr(settings, "plugin_dir", str(plugin_dir))

    mkdir_commands: list[str] = []
    chmod_commands: list[str] = []
    uploads: list[tuple[str, str]] = []

    async def fake_execute_command(db, ecs_id, command, timeout=10):
        if 'test -f "$D/openclaw.plugin.json"' in command:
            return SimpleNamespace(exit_code=1, stdout="", stderr="")
        if 'eval D="/opt/soulstore/plugins/soul-bridge"' in command and 'test -w "$D"' in command:
            return SimpleNamespace(exit_code=1, stdout="", stderr="")
        if 'eval D="$HOME/.soulstore/plugins/soul-bridge"' in command and 'test -w "$D"' in command:
            return SimpleNamespace(exit_code=0, stdout="/home/ubuntu/.soulstore/plugins/soul-bridge\n", stderr="")
        if "mkdir -p" in command:
            mkdir_commands.append(command)
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        if "find /home/ubuntu/.soulstore/plugins/soul-bridge -type d -exec chmod 755" in command:
            chmod_commands.append(command)
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        raise AssertionError(f"Unexpected command: {command}")

    async def fake_upload_file(db, ecs_id, local_path, remote_path):
        uploads.append((Path(local_path).name, remote_path))

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", fake_upload_file)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=False)

    assert result == "/home/ubuntu/.soulstore/plugins/soul-bridge"
    assert ("index.js", "/home/ubuntu/.soulstore/plugins/soul-bridge/index.js") in uploads
    assert ("openclaw.plugin.json", "/home/ubuntu/.soulstore/plugins/soul-bridge/openclaw.plugin.json") in uploads
    assert ("bridge-service.js", "/home/ubuntu/.soulstore/plugins/soul-bridge/bridge-service.js") in uploads
    assert ("manifest.json", "/home/ubuntu/.soulstore/plugins/soul-bridge/assets/manifest.json") in uploads
    assert all("/dist/" not in remote_path for _, remote_path in uploads)
    assert mkdir_commands, "expected remote directories to be created before upload"
    assert chmod_commands, "expected plugin permissions to be normalized after upload"


@pytest.mark.asyncio
async def test_resolve_plugin_dir_stages_local_build_when_local_mount_is_unsafe(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    plugin_dir = tmp_path / "dist"
    plugin_dir.mkdir()
    (plugin_dir / "index.js").write_text("export {};\n")
    (plugin_dir / "openclaw.plugin.json").write_text('{"name":"soul-bridge"}\n')
    (plugin_dir / "bridge-service.js").write_text("export const bridge = true;\n")

    monkeypatch.setattr(settings, "plugin_dir", str(plugin_dir))
    monkeypatch.setattr(deploy_service, "_plugin_bind_mount_is_safe", lambda _path: False)

    chmod_commands: list[str] = []
    uploads: list[tuple[str, str]] = []

    async def fake_execute_command(db, ecs_id, command, timeout=10):
        if 'eval D="/opt/soulstore/plugins/soul-bridge"' in command and 'test -w "$D"' in command:
            return SimpleNamespace(exit_code=1, stdout="", stderr="")
        if 'eval D="$HOME/.soulstore/plugins/soul-bridge"' in command and 'test -w "$D"' in command:
            return SimpleNamespace(exit_code=0, stdout="/home/ubuntu/.soulstore/plugins/soul-bridge\n", stderr="")
        if "mkdir -p" in command:
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        if "find /home/ubuntu/.soulstore/plugins/soul-bridge -type d -exec chmod 755" in command:
            chmod_commands.append(command)
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        raise AssertionError(f"Unexpected command: {command}")

    async def fake_upload_file(db, ecs_id, local_path, remote_path):
        uploads.append((Path(local_path).name, remote_path))

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", fake_upload_file)

    result = await deploy_service._resolve_plugin_dir(None, uuid.uuid4(), is_local=True)

    assert result == "/home/ubuntu/.soulstore/plugins/soul-bridge"
    assert ("index.js", "/home/ubuntu/.soulstore/plugins/soul-bridge/index.js") in uploads
    assert ("openclaw.plugin.json", "/home/ubuntu/.soulstore/plugins/soul-bridge/openclaw.plugin.json") in uploads
    assert chmod_commands, "expected staged local plugin permissions to be normalized"

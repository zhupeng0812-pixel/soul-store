import uuid
from types import SimpleNamespace

import pytest

from app.services import deploy_service


@pytest.mark.asyncio
async def test_inject_soul_to_workspace_can_preserve_existing_files(monkeypatch: pytest.MonkeyPatch):
    instance = SimpleNamespace(id=uuid.uuid4(), ecs_id=uuid.uuid4(), soul_id=uuid.uuid4())
    commands: list[str] = []

    async def fake_get_soul(db, soul_id):
        return SimpleNamespace(name="max", identity="# IDENTITY", memory="# MEMORY", soul="")

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(deploy_service.soul_service, "get_soul", fake_get_soul)
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    await deploy_service._inject_soul_to_workspace(
        None,
        instance,
        "/opt/soulstore/instances",
        overwrite_existing=False,
    )

    assert commands
    command = commands[0]
    assert "test -e" in command
    assert "IDENTITY.md" in command
    assert "MEMORY.md" in command


@pytest.mark.asyncio
async def test_inject_soul_to_workspace_overwrites_by_default(monkeypatch: pytest.MonkeyPatch):
    instance = SimpleNamespace(id=uuid.uuid4(), ecs_id=uuid.uuid4(), soul_id=uuid.uuid4())
    commands: list[str] = []

    async def fake_get_soul(db, soul_id):
        return SimpleNamespace(name="max", identity="# IDENTITY", memory="# MEMORY", soul="")

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None, **kwargs):
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(deploy_service.soul_service, "get_soul", fake_get_soul)
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    await deploy_service._inject_soul_to_workspace(
        None,
        instance,
        "/opt/soulstore/instances",
    )

    assert commands
    command = commands[0]
    assert "test -e" not in command
    assert ": >" in command
    assert "SOUL.md" in command
    assert "IDENTITY.md" in command
    assert "MEMORY.md" in command

import io
import zipfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api import openclaw_files
from app.schemas.ecs import SshExecResponse
from app.schemas.openclaw_runtime import (
    OpenClawAppSkillEntry,
    OpenClawAppSkillListResponse,
)


def _build_skill_home_bundle(*, name: str = "test", version: str = "1.0.0") -> bytes:
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        root = f"{name}/"
        zf.writestr(
            f"{root}SKILL.md",
            f"---\nname: {name}\nversion: {version}\ndescription: {name} description\n---\nBody\n",
        )
        zf.writestr(f"{root}files/guide.txt", "hello world")
    return payload.getvalue()


class _FakeDownloadResponse:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def raise_for_status(self) -> None:
        return None


class _FakeAsyncClient:
    def __init__(self, content: bytes) -> None:
        self._content = content

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url: str):
        return _FakeDownloadResponse(self._content)


@pytest.mark.asyncio
async def test_install_runtime_skill_from_url_syncs_bundle_to_workspace(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    bundle_bytes = _build_skill_home_bundle(name="test")
    captured: dict[str, object] = {}

    monkeypatch.setattr(openclaw_files.httpx, "AsyncClient", lambda **_: _FakeAsyncClient(bundle_bytes))

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_upload_directory(db, ecs_id, local_path, remote_path, *, isolated_credential_lookup=False):
        captured["local_path"] = local_path
        captured["remote_path"] = remote_path
        captured["uploaded_files"] = sorted(
            str(path.relative_to(local_path))
            for path in Path(local_path).rglob("*")
            if path.is_file()
        )

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        captured.setdefault("commands", []).append(command)
        return SshExecResponse(exit_code=0, stdout="", stderr="", duration_ms=5)

    async def fake_inspect_instance_app_skills(db, instance_id_value, current_user):
        assert instance_id_value == instance_id
        return (
            instance,
            OpenClawAppSkillListResponse(
                root="/home/node/.openclaw/workspace/skills",
                root_exists=True,
                roots=[],
                entries=[
                    OpenClawAppSkillEntry(
                        slug="test",
                        path="/home/node/.openclaw/workspace/skills/test",
                        description="test description",
                        scope="workspace",
                        source_root="/home/node/.openclaw/workspace/skills",
                    )
                ],
            ),
        )

    monkeypatch.setattr(
        openclaw_files,
        "deploy_svc",
        SimpleNamespace(
            _resolve_base_dir=fake_resolve_base_dir,
            _deploy_upload_directory=fake_upload_directory,
            _deploy_execute_command=fake_execute_command,
        ),
        raising=False,
    )
    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files, "_inspect_instance_app_skills", fake_inspect_instance_app_skills)

    request = openclaw_files.OpenClawRuntimeSkillInstallFromUrlRequest(
        download_url="https://example.test/skill-home/api/v1/download/demo/test/1.0.0",
        namespace="demo",
        name="test",
        version="1.0.0",
    )
    response = await openclaw_files.install_runtime_skill_from_url(
        instance_id=instance_id,
        body=request,
        db=object(),
        current_user=SimpleNamespace(type="superadmin", org_id=None),
    )

    assert response.slug == "test"
    assert response.path == "/home/node/.openclaw/workspace/skills/test"
    assert captured["remote_path"] == f"/opt/soulstore/instances/{instance_id}/workspace/skills"
    assert Path(captured["local_path"]).name == "test"
    assert captured["uploaded_files"] == ["SKILL.md", "guide.txt"]
    assert any("workspace/skills" in command for command in captured["commands"])


@pytest.mark.asyncio
async def test_uninstall_runtime_skill_removes_workspace_directory(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    captured: dict[str, object] = {}

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        captured["command"] = command
        return SshExecResponse(exit_code=0, stdout="", stderr="", duration_ms=4)

    monkeypatch.setattr(
        openclaw_files,
        "deploy_svc",
        SimpleNamespace(
            _resolve_base_dir=fake_resolve_base_dir,
            _deploy_execute_command=fake_execute_command,
        ),
        raising=False,
    )

    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)

    response = await openclaw_files.uninstall_runtime_skill(
        instance_id=instance_id,
        slug="test",
        db=object(),
        current_user=SimpleNamespace(type="superadmin", org_id=None),
    )

    assert response is None
    assert "workspace/skills/test" in str(captured["command"])

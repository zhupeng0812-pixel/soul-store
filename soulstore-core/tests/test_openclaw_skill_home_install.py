import io
import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from app.api import openclaw_files
from app.main import app as fastapi_app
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


@pytest.fixture
def runtime_http_overrides():
    async def fake_get_db():
        yield object()

    async def fake_get_current_user():
        return SimpleNamespace(type="superadmin", org_id=None)

    fastapi_app.dependency_overrides[openclaw_files.get_db] = fake_get_db
    fastapi_app.dependency_overrides[openclaw_files.get_current_user] = fake_get_current_user
    try:
        yield
    finally:
        fastapi_app.dependency_overrides.pop(openclaw_files.get_db, None)
        fastapi_app.dependency_overrides.pop(openclaw_files.get_current_user, None)


@pytest.mark.asyncio
async def test_install_runtime_skill_from_url_syncs_bundle_to_workspace(
    monkeypatch: pytest.MonkeyPatch,
    runtime_http_overrides,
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

    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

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
                        slug="@demo/test",
                        path="/home/node/.openclaw/workspace/skills/@demo/test",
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
    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files, "_inspect_instance_app_skills", fake_inspect_instance_app_skills)

    async with AsyncClient(
        transport=ASGITransport(app=fastapi_app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/openclaw/{instance_id}/runtime-skills/install-from-url",
            json={
                "download_url": "https://example.test/skill-home/api/v1/download/demo/test/1.0.0",
                "namespace": "demo",
                "name": "test",
                "version": "1.0.0",
            },
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["slug"] == "@demo/test"
    assert payload["path"] == "/home/node/.openclaw/workspace/skills/@demo/test"
    assert captured["remote_path"] == f"/opt/soulstore/instances/{instance_id}/workspace/skills"
    assert Path(captured["local_path"]).name == "@demo"
    assert captured["uploaded_files"] == ["test/SKILL.md", "test/guide.txt"]
    assert any("workspace/skills" in command for command in captured["commands"])


@pytest.mark.asyncio
async def test_uninstall_runtime_skill_removes_workspace_directory(
    monkeypatch: pytest.MonkeyPatch,
    runtime_http_overrides,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    captured: dict[str, object] = {}

    async def fake_resolve_base_dir(db, ecs_id):
        return "/opt/soulstore/instances"

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        captured["command"] = command
        return SshExecResponse(exit_code=0, stdout="", stderr="", duration_ms=4)

    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

    monkeypatch.setattr(
        openclaw_files,
        "deploy_svc",
        SimpleNamespace(
            _resolve_base_dir=fake_resolve_base_dir,
            _deploy_execute_command=fake_execute_command,
        ),
        raising=False,
    )
    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)

    async with AsyncClient(
        transport=ASGITransport(app=fastapi_app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/openclaw/{instance_id}/runtime-skills/@demo%2Ftest"
        )

    assert response.status_code == 200, response.text
    assert response.json() == {"ok": True, "slug": "@demo/test"}
    assert "workspace/skills/@demo/test" in str(captured["command"])

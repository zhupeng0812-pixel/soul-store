import io
import json
import shlex
import shutil
import subprocess
import tempfile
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


def _extract_node_script(command: str) -> str:
    return shlex.split(command.split(" node -e ", 1)[1])[0]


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


class _FakeScalarResult:
    def scalars(self):
        return self

    def first(self):
        return None

    def all(self):
        return []


class _FakeDb:
    async def execute(self, *args, **kwargs):
        return _FakeScalarResult()


@pytest.fixture
def runtime_http_overrides():
    async def fake_get_db():
        yield _FakeDb()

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
    tmp_path: Path,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    bundle_bytes = _build_skill_home_bundle(name="test")
    captured: dict[str, object] = {}
    remote_base_dir = tmp_path / "remote"
    namespace_dir = remote_base_dir / str(instance_id) / "workspace" / "skills" / "@demo"
    sibling_dir = namespace_dir / "other"
    sibling_dir.mkdir(parents=True)
    (sibling_dir / "SKILL.md").write_text("---\nname: other\n---\n", encoding="utf-8")

    monkeypatch.setattr(openclaw_files.httpx, "AsyncClient", lambda **_: _FakeAsyncClient(bundle_bytes))

    async def fake_resolve_base_dir(db, ecs_id):
        assert ecs_id == instance.ecs_id
        return str(remote_base_dir)

    async def fake_upload_directory(db, ecs_id, local_path, remote_path, *, isolated_credential_lookup=False):
        captured["local_path"] = local_path
        captured["remote_path"] = remote_path
        src = Path(local_path)
        dst_root = Path(remote_path)
        target = dst_root / src.name if dst_root.exists() and dst_root.is_dir() else dst_root
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(src, target)
        captured["uploaded_files"] = sorted(
            str(path.relative_to(local_path))
            for path in Path(local_path).rglob("*")
            if path.is_file()
        )

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        captured.setdefault("commands", []).append(command)
        if "mkdir -p" in command and "rm -rf" in command:
            namespace_dir.mkdir(parents=True, exist_ok=True)
            leaf_dir = namespace_dir / "test"
            if leaf_dir.exists():
                shutil.rmtree(leaf_dir)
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
    assert captured["remote_path"] == str(namespace_dir)
    assert Path(captured["local_path"]).parts[-2:] == ("@demo", "test")
    assert captured["uploaded_files"] == ["SKILL.md", "guide.txt"]
    assert any("workspace/skills" in command for command in captured["commands"])
    assert (namespace_dir / "other").exists()
    assert (namespace_dir / "test" / "SKILL.md").exists()


@pytest.mark.asyncio
async def test_uninstall_runtime_skill_removes_workspace_directory(
    monkeypatch: pytest.MonkeyPatch,
    runtime_http_overrides,
    tmp_path: Path,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    captured: dict[str, object] = {}
    remote_base_dir = tmp_path / "remote"
    leaf_dir = remote_base_dir / str(instance_id) / "workspace" / "skills" / "@demo" / "test"
    leaf_dir.mkdir(parents=True)
    (leaf_dir / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")
    namespace_dir = leaf_dir.parent

    async def fake_resolve_base_dir(db, ecs_id):
        assert ecs_id == instance.ecs_id
        return str(remote_base_dir)

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        captured["command"] = command
        if "rm -rf" in command:
            shutil.rmtree(leaf_dir, ignore_errors=True)
        if "rmdir" in command:
            try:
                namespace_dir.rmdir()
            except OSError:
                pass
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
    assert not namespace_dir.exists()


@pytest.mark.asyncio
async def test_uninstall_runtime_skill_rejects_platform_installed_skill(
    monkeypatch: pytest.MonkeyPatch,
    runtime_http_overrides,
    tmp_path: Path,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    captured: dict[str, object] = {}
    remote_base_dir = tmp_path / "remote"
    leaf_dir = remote_base_dir / str(instance_id) / "workspace" / "skills" / "@demo" / "test"
    leaf_dir.mkdir(parents=True)
    (leaf_dir / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")

    class _PlatformInstallResult:
        def scalars(self):
            return self

        def first(self):
            return object()

    async def fake_resolve_base_dir(db, ecs_id):
        raise AssertionError("platform-installed skills should be rejected before workspace cleanup")

    async def fake_execute_command(db, ecs_id, command, timeout=30, working_directory=None):
        raise AssertionError("platform-installed skills should not reach workspace cleanup")

    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

    async def fake_db_execute(*args, **kwargs):
        return _PlatformInstallResult()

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
    monkeypatch.setattr(_FakeDb, "execute", fake_db_execute, raising=False)

    async with AsyncClient(
        transport=ASGITransport(app=fastapi_app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/openclaw/{instance_id}/runtime-skills/@demo%2Ftest"
        )

    assert response.status_code == 409, response.text
    assert "platform" in response.json()["detail"].lower()
    assert leaf_dir.exists()


@pytest.mark.asyncio
async def test_update_runtime_skill_accepts_namespaced_slug(
    monkeypatch: pytest.MonkeyPatch,
    runtime_http_overrides,
):
    instance_id = uuid.uuid4()
    instance = SimpleNamespace(id=instance_id, ecs_id=uuid.uuid4())
    captured: dict[str, object] = {}

    async def fake_get_instance_and_port(db, requested_instance_id, org_id, owner_id):
        assert requested_instance_id == instance_id
        return instance, 8081, "openclaw-test"

    async def fake_db_execute(*args, **kwargs):
        return _FakeScalarResult()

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

    async def fake_read_remote_openclaw_config(db, instance_value):
        return "/opt/soulstore/instances/config/openclaw.json", True, True, None, {
            "skills": {
                "entries": {
                    "@demo/test": {
                        "enabled": False,
                        "config": {},
                    }
                }
            }
        }

    async def fake_read_remote_runtime_env(db, instance_value):
        return {}

    async def fake_sync_effective_openclaw_config_to_remote(db, instance_value, config_data, seed_runtime_env=None):
        captured["config_data"] = config_data
        return "/opt/soulstore/instances/config/openclaw.json", None

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files, "_inspect_instance_app_skills", fake_inspect_instance_app_skills)
    monkeypatch.setattr(openclaw_files, "_read_remote_openclaw_config", fake_read_remote_openclaw_config)
    monkeypatch.setattr(openclaw_files, "_read_remote_runtime_env", fake_read_remote_runtime_env)
    monkeypatch.setattr(openclaw_files, "sync_effective_openclaw_config_to_remote", fake_sync_effective_openclaw_config_to_remote)
    monkeypatch.setattr(openclaw_files.bridge_pool, "is_connected", lambda _instance_id: False)
    monkeypatch.setattr(_FakeDb, "execute", fake_db_execute, raising=False)

    async with AsyncClient(
        transport=ASGITransport(app=fastapi_app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/openclaw/{instance_id}/runtime-skills/@demo%2Ftest",
            json={"enabled": True},
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["slug"] == "@demo/test"
    assert payload["enabled"] is True
    assert captured["config_data"]["skills"]["entries"]["@demo/test"]["enabled"] is True


def test_app_skills_inspector_skips_empty_namespace_root():
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        (root / "@demo").mkdir()
        (root / "@demo" / "test").mkdir(parents=True, exist_ok=True)
        (root / "@demo" / "test" / "SKILL.md").write_text(
            "---\nname: test\ndescription: Test\n---\nBody\n",
            encoding="utf-8",
        )
        command = openclaw_files._build_app_skills_inspect_command(
            "openclaw-test",
            [{"scope": "workspace", "path": str(root)}],
        )
        script = _extract_node_script(command)

        result = subprocess.run(
            ["node", "-e", script],
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        payload = json.loads(result.stdout)
        assert [item["slug"] for item in payload["entries"]] == ["@demo/test"]

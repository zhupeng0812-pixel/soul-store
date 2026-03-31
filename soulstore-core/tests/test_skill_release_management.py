import asyncio
import time
import io
import uuid
import zipfile
from unittest.mock import AsyncMock

from httpx import AsyncClient
import pytest
from sqlalchemy import select

from app.api import skills as skills_api
from app.db.database import async_session
from app.models.openclaw_instance import OpenClawInstance
from app.models.skill import Skill
from tests.utils import response_items


def _suffix(prefix: str) -> str:
    return f"{prefix}-{str(int(time.time() * 1000))[-6:]}"


def _skill_content(slug: str, version: str = "1.0.0") -> str:
    return f"""---
name: {slug}
version: {version}
description: 测试技能 {slug}
metadata:
  openclaw:
    requires:
      bins: [curl]
---
# {slug}
这是一个测试技能。
"""


def _bundle_bytes(
    slug: str,
    version: str = "1.0.0",
    *,
    extra_files: dict[str, bytes] | None = None,
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("SKILL.md", _skill_content(slug, version))
        zf.writestr("files/README.txt", b"hello from bundle")
        for path, content in (extra_files or {}).items():
            zf.writestr(path, content)
    return buffer.getvalue()


async def _create_skill(
    client_with_auth: AsyncClient,
    slug: str,
    version: str = "1.0.0",
    *,
    requires_env: list[str] | None = None,
) -> dict:
    resp = await client_with_auth.post(
        "/api/v1/skills",
        json={
            "display_name": f"测试技能 {slug}",
            "skill_content": _skill_content(slug, version),
            "category": "tool",
            "extra_files": {"README.txt": "hello"},
            "requires_env": requires_env or [],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _approve_skill(client_with_auth: AsyncClient, skill_id: str) -> dict:
    submit_resp = await client_with_auth.post(f"/api/v1/skills/{skill_id}/submit-review")
    assert submit_resp.status_code == 200, submit_resp.text
    review_resp = await client_with_auth.post(
        f"/api/v1/skills/{skill_id}/review",
        json={"action": "approve"},
    )
    assert review_resp.status_code == 200, review_resp.text
    return review_resp.json()


async def _seed_instance_id(client_with_auth: AsyncClient) -> str:
    resp = await client_with_auth.get("/api/v1/shells/openclaw/list")
    assert resp.status_code == 200, resp.text
    items = response_items(resp.json())
    assert items, "seed should provide at least one openclaw instance"
    managed = next((item for item in items if item.get("ecs_id")), None)
    return (managed or items[0])["id"]


class TestSkillReleaseLifecycle:
    async def test_upload_bundle_creates_skill_release_and_artifact(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-upload")
        bundle = _bundle_bytes(
            slug,
            "1.0.0",
            extra_files={"assets/logo.bin": b"\x00\x01\x02"},
        )

        resp = await client_with_auth.post(
            "/api/v1/skills/upload-bundle",
            data={
                "display_name": f"上传技能 {slug}",
                "category": "tool",
                "visibility": "private",
                "tags": '["upload","bundle"]',
            },
            files={"bundle": ("skill-bundle.zip", bundle, "application/zip")},
        )
        assert resp.status_code == 201, resp.text
        skill = resp.json()
        assert skill["latest_release"]["artifact_count"] == 1
        assert skill["latest_release"]["source_ref_json"]["upload"]["filename"] == "skill-bundle.zip"
        snapshot = skill["latest_release"]["extra_files_snapshot"]
        assert snapshot["README.txt"]["kind"] == "binary" or snapshot["README.txt"]["kind"] == "text"
        assert snapshot["assets/logo.bin"]["kind"] == "binary"

        artifact_resp = await client_with_auth.get(skill["latest_release"]["artifacts"][0]["download_path"])
        assert artifact_resp.status_code == 200, artifact_resp.text
        with zipfile.ZipFile(io.BytesIO(artifact_resp.content), "r") as zf:
            assert "SKILL.md" in zf.namelist()
            assert "files/README.txt" in zf.namelist()
            assert "files/assets/logo.bin" in zf.namelist()

    async def test_create_skill_creates_initial_release_and_artifact(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-release")
        skill = await _create_skill(client_with_auth, slug)
        assert skill["latest_release_id"]
        assert skill["latest_release"]["version"] == "1.0.0"
        assert skill["latest_release"]["artifact_count"] == 1
        assert skill["latest_release"]["artifacts"][0]["artifact_type"] == "main_bundle"
        assert skill["latest_release"]["artifacts"][0]["download_path"]

    async def test_list_skill_releases_returns_initial_release(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-release-list")
        skill = await _create_skill(client_with_auth, slug)
        resp = await client_with_auth.get(f"/api/v1/skills/{skill['id']}/releases")
        assert resp.status_code == 200, resp.text
        releases = resp.json()
        assert len(releases) >= 1
        assert releases[0]["version"] == "1.0.0"
        assert releases[0]["skill_content_snapshot"].startswith("---")
        assert releases[0]["skill"]["id"] == skill["id"]
        assert releases[0]["artifacts"][0]["artifact_type"] == "main_bundle"

    async def test_list_all_skill_releases_supports_review_queue(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-release-queue")
        skill = await _create_skill(client_with_auth, slug)
        release_resp = await client_with_auth.post(
            f"/api/v1/skills/{skill['id']}/releases",
            json={
                "skill_content": _skill_content(slug, "1.2.0"),
                "extra_files": {"notes.txt": "needs review"},
            },
        )
        assert release_resp.status_code == 201, release_resp.text
        release = release_resp.json()

        submit_resp = await client_with_auth.post(f"/api/v1/skill-releases/{release['id']}/submit-review")
        assert submit_resp.status_code == 200, submit_resp.text

        queue_resp = await client_with_auth.get("/api/v1/skill-releases", params={"status": "pending_review"})
        assert queue_resp.status_code == 200, queue_resp.text
        queue = queue_resp.json()
        item = next(row for row in queue if row["id"] == release["id"])
        assert item["release_status"] == "pending_review"
        assert item["skill"]["slug"] == slug
        assert item["skill"]["latest_release_status"] == "pending_review"

    async def test_release_endpoints_can_promote_new_release(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-release-review")
        skill = await _create_skill(client_with_auth, slug)

        create_release_resp = await client_with_auth.post(
            f"/api/v1/skills/{skill['id']}/releases",
            json={
                "skill_content": _skill_content(slug, "1.1.0"),
                "extra_files": {"notes.txt": "release-1.1.0"},
            },
        )
        assert create_release_resp.status_code == 201, create_release_resp.text
        release = create_release_resp.json()

        submit_resp = await client_with_auth.post(
            f"/api/v1/skill-releases/{release['id']}/submit-review"
        )
        assert submit_resp.status_code == 200, submit_resp.text
        review_resp = await client_with_auth.post(
            f"/api/v1/skill-releases/{release['id']}/review",
            json={"action": "approve"},
        )
        assert review_resp.status_code == 200, review_resp.text
        approved_release = review_resp.json()
        assert approved_release["release_status"] == "approved"

        detail_resp = await client_with_auth.get(f"/api/v1/skills/{skill['id']}")
        assert detail_resp.status_code == 200, detail_resp.text
        detail = detail_resp.json()
        assert detail["version"] == "1.1.0"
        assert detail["latest_approved_release_id"] == release["id"]

    async def test_upload_bundle_can_create_new_release(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-upload-release")
        skill = await _create_skill(client_with_auth, slug)
        bundle = _bundle_bytes(
            slug,
            "1.3.0",
            extra_files={"guides/notes.txt": b"release 1.3.0"},
        )

        resp = await client_with_auth.post(
            f"/api/v1/skills/{skill['id']}/releases/upload-bundle",
            data={"version": "1.3.0"},
            files={"bundle": ("release-bundle.zip", bundle, "application/zip")},
        )
        assert resp.status_code == 201, resp.text
        release = resp.json()
        assert release["version"] == "1.3.0"
        assert release["source_ref_json"]["upload"]["filename"] == "release-bundle.zip"
        assert release["artifacts"][0]["artifact_type"] == "main_bundle"
        assert release["extra_files_snapshot"]["guides/notes.txt"]["kind"] == "binary" or release["extra_files_snapshot"]["guides/notes.txt"]["kind"] == "text"

    async def test_instance_catalog_install_and_sync_report(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-install-release")
        required_env = f"{slug.upper().replace('-', '_')}_KEY"
        skill = await _create_skill(client_with_auth, slug, requires_env=[required_env])
        approved = await _approve_skill(client_with_auth, skill["id"])
        instance_id = await _seed_instance_id(client_with_auth)

        catalog_resp = await client_with_auth.get(f"/api/v1/instances/{instance_id}/skills/catalog")
        assert catalog_resp.status_code == 200, catalog_resp.text
        catalog = catalog_resp.json()
        catalog_item = next(item for item in catalog if item["skill"]["id"] == skill["id"])
        assert catalog_item["latest_approved_release"]["id"] == approved["latest_approved_release"]["id"]
        assert catalog_item["compatible"] is False

        env_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/env-report",
            json={
                "available_bins": ["curl"],
                "available_env": [required_env],
                "platform_os": "linux",
            },
        )
        assert env_resp.status_code == 204, env_resp.text

        install_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/skills",
            json={"release_id": approved["latest_approved_release"]["id"]},
        )
        assert install_resp.status_code == 201, install_resp.text
        install = install_resp.json()
        assert install["release_id"] == approved["latest_approved_release"]["id"]
        assert install["release"]["version"] == "1.0.0"

        sync_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/skills/sync-report",
            json={
                "install_id": install["id"],
                "runtime_status": "synced",
            },
        )
        assert sync_resp.status_code == 200, sync_resp.text
        assert sync_resp.json()["runtime_status"] == "synced"

        effective_resp = await client_with_auth.get(f"/api/v1/instances/{instance_id}/skills/effective")
        assert effective_resp.status_code == 200, effective_resp.text
        effective = effective_resp.json()
        assert any(item["id"] == install["id"] for item in effective)

    async def test_install_skill_syncs_bundle_into_workspace(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        slug = _suffix("skill-workspace-install")
        skill = await _create_skill(client_with_auth, slug)
        approved = await _approve_skill(client_with_auth, skill["id"])
        instance_id = await _seed_instance_id(client_with_auth)

        env_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/env-report",
            json={
                "available_bins": ["curl"],
                "available_env": [],
                "platform_os": "linux",
            },
        )
        assert env_resp.status_code == 204, env_resp.text

        async with async_session() as db:
            instance = (
                await db.execute(
                    select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id))
                )
            ).scalar_one()
            instance.deploy_status = "online"
            await db.commit()

        sync_mock = AsyncMock(return_value=f"/opt/soulstore/instances/{instance_id}/workspace/skills/{slug}")
        monkeypatch.setattr(skills_api.deploy_svc, "sync_instance_skill_to_workspace", sync_mock)
        monkeypatch.setattr(skills_api.bridge_pool, "is_connected", lambda _instance_id: False)

        install_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/skills",
            json={"release_id": approved["latest_approved_release"]["id"]},
        )
        assert install_resp.status_code == 201, install_resp.text
        sync_mock.assert_awaited_once()
        assert sync_mock.await_args.kwargs["slug"] == slug

    async def test_disable_skill_removes_workspace_copy(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        slug = _suffix("skill-workspace-disable")
        skill = await _create_skill(client_with_auth, slug)
        approved = await _approve_skill(client_with_auth, skill["id"])
        instance_id = await _seed_instance_id(client_with_auth)

        env_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/env-report",
            json={
                "available_bins": ["curl"],
                "available_env": [],
                "platform_os": "linux",
            },
        )
        assert env_resp.status_code == 204, env_resp.text

        async with async_session() as db:
            instance = (
                await db.execute(
                    select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id))
                )
            ).scalar_one()
            instance.deploy_status = "online"
            await db.commit()

        sync_mock = AsyncMock(return_value=f"/opt/soulstore/instances/{instance_id}/workspace/skills/{slug}")
        remove_mock = AsyncMock(return_value=f"/opt/soulstore/instances/{instance_id}/workspace/skills/{slug}")
        monkeypatch.setattr(skills_api.deploy_svc, "sync_instance_skill_to_workspace", sync_mock)
        monkeypatch.setattr(skills_api.deploy_svc, "remove_instance_skill_from_workspace", remove_mock)
        monkeypatch.setattr(skills_api.bridge_pool, "is_connected", lambda _instance_id: False)

        install_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/skills",
            json={"release_id": approved["latest_approved_release"]["id"]},
        )
        assert install_resp.status_code == 201, install_resp.text
        sync_mock.reset_mock()

        update_resp = await client_with_auth.patch(
            f"/api/v1/instances/{instance_id}/skills/{skill['id']}",
            json={"enabled": False},
        )
        assert update_resp.status_code == 200, update_resp.text
        remove_mock.assert_awaited_once()
        assert remove_mock.await_args.kwargs["slug"] == slug

    async def test_uninstall_skill_removes_workspace_copy(
        self,
        client_with_auth: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ):
        slug = _suffix("skill-workspace-uninstall")
        skill = await _create_skill(client_with_auth, slug)
        approved = await _approve_skill(client_with_auth, skill["id"])
        instance_id = await _seed_instance_id(client_with_auth)

        env_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/env-report",
            json={
                "available_bins": ["curl"],
                "available_env": [],
                "platform_os": "linux",
            },
        )
        assert env_resp.status_code == 204, env_resp.text

        async with async_session() as db:
            instance = (
                await db.execute(
                    select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id))
                )
            ).scalar_one()
            instance.deploy_status = "online"
            await db.commit()

        sync_mock = AsyncMock(return_value=f"/opt/soulstore/instances/{instance_id}/workspace/skills/{slug}")
        remove_mock = AsyncMock(return_value=f"/opt/soulstore/instances/{instance_id}/workspace/skills/{slug}")
        monkeypatch.setattr(skills_api.deploy_svc, "sync_instance_skill_to_workspace", sync_mock)
        monkeypatch.setattr(skills_api.deploy_svc, "remove_instance_skill_from_workspace", remove_mock)
        monkeypatch.setattr(skills_api.bridge_pool, "is_connected", lambda _instance_id: False)

        install_resp = await client_with_auth.post(
            f"/api/v1/instances/{instance_id}/skills",
            json={"release_id": approved["latest_approved_release"]["id"]},
        )
        assert install_resp.status_code == 201, install_resp.text
        remove_mock.reset_mock()

        uninstall_resp = await client_with_auth.delete(
            f"/api/v1/instances/{instance_id}/skills/{skill['id']}"
        )
        assert uninstall_resp.status_code == 204, uninstall_resp.text
        remove_mock.assert_awaited_once()
        assert remove_mock.await_args.kwargs["slug"] == slug

    async def test_skill_artifact_download(self, client_with_auth: AsyncClient):
        slug = _suffix("skill-artifact")
        skill = await _create_skill(client_with_auth, slug)
        artifact = skill["latest_release"]["artifacts"][0]
        resp = await client_with_auth.get(artifact["download_path"])
        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"].startswith("application/")
        assert len(resp.content) > 0

    async def test_detail_and_release_requests_reuse_existing_release_backfill(
        self, client_with_auth: AsyncClient
    ):
        slug = _suffix("skill-legacy-backfill")
        skill = await _create_skill(client_with_auth, slug)

        async with async_session() as db:
            stored_skill = await db.get(Skill, skill["id"])
            assert stored_skill is not None
            stored_skill.latest_release_id = None
            stored_skill.latest_approved_release_id = None
            await db.commit()

        detail_resp, releases_resp = await asyncio.gather(
            client_with_auth.get(f"/api/v1/skills/{skill['id']}"),
            client_with_auth.get(f"/api/v1/skills/{skill['id']}/releases"),
        )
        assert detail_resp.status_code == 200, detail_resp.text
        assert releases_resp.status_code == 200, releases_resp.text
        assert detail_resp.json()["latest_release"]["version"] == "1.0.0"
        assert len(releases_resp.json()) == 1

        async with async_session() as db:
            stored_skill = await db.get(Skill, skill["id"])
            assert stored_skill is not None
            assert stored_skill.latest_release_id is not None

import time
import uuid

from httpx import AsyncClient

from app.config import settings


def _suffix(prefix: str) -> str:
    return f"{prefix}-{str(int(time.time() * 1000))[-6:]}-{uuid.uuid4().hex[:8]}"


def _version(base: str, prefix: str) -> str:
    return f"{base}-{_suffix(prefix)}"


class TestClientReleaseManagement:
    async def test_release_publish_catalog_update_check_and_download(
        self,
        client: AsyncClient,
        client_with_auth: AsyncClient,
        tmp_path,
        monkeypatch,
    ):
        monkeypatch.setattr(settings, "client_release_storage_backend", "local")
        monkeypatch.setattr(settings, "client_release_storage_dir", str(tmp_path / "client-releases"))

        version = _version("1.0.0", "desktop-release")
        create_resp = await client_with_auth.post(
            "/api/v1/client-releases",
            json={
                "product": "desktop",
                "version": version,
                "build_number": 102,
                "channel": "stable",
                "title": "Soul Desktop Stable",
                "release_notes_markdown": "desktop stable release",
                "upgrade_notes_markdown": "fix login callback",
                "force_update": False,
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        release = create_resp.json()

        asset_resp = await client_with_auth.post(
            f"/api/v1/client-releases/{release['id']}/assets",
            data={
                "platform": "windows",
                "asset_role": "installer",
                "delivery_type": "uploaded_file",
                "is_primary": "true",
                "is_public": "true",
                "label": "Windows Installer",
                "sort_order": "0",
                "note": "正式版安装包",
            },
            files={"file": ("SoulSetup.1.1.exe", b"desktop-installer", "application/octet-stream")},
        )
        assert asset_resp.status_code == 201, asset_resp.text
        asset = asset_resp.json()
        assert asset["download_url"]
        assert asset["original_file_name"] == "SoulSetup.1.1.exe"

        blockmap_resp = await client_with_auth.post(
            f"/api/v1/client-releases/{release['id']}/assets",
            data={
                "platform": "windows",
                "asset_role": "blockmap",
                "delivery_type": "uploaded_file",
                "is_primary": "false",
                "is_public": "false",
                "label": "Windows Blockmap",
                "sort_order": "1",
            },
            files={"file": ("SoulSetup.1.1.exe.blockmap", b"desktop-blockmap", "application/octet-stream")},
        )
        assert blockmap_resp.status_code == 201, blockmap_resp.text

        publish_resp = await client_with_auth.post(f"/api/v1/client-releases/{release['id']}/publish")
        assert publish_resp.status_code == 200, publish_resp.text
        published = publish_resp.json()
        assert published["status"] == "published"
        assert published["asset_count"] == 2

        catalog_resp = await client.get("/api/v1/public/client-downloads/catalog")
        assert catalog_resp.status_code == 200, catalog_resp.text
        catalog = catalog_resp.json()
        windows_item = catalog["desktop"]["windows"]
        assert windows_item["status"] == "ready"
        assert windows_item["version"] == release["version"]
        assert windows_item["download_url"] == asset["download_url"]

        latest_resp = await client.get(
            "/api/v1/public/client-downloads/latest",
            params={"product": "desktop", "platform": "windows", "channel": "stable"},
        )
        assert latest_resp.status_code == 200, latest_resp.text
        latest = latest_resp.json()
        assert latest["status"] == "ready"
        assert latest["build_number"] == 102

        check_resp = await client.get(
            "/api/v1/public/client-updates/check",
            params={
                "product": "desktop",
                "platform": "windows",
                "channel": "stable",
                "current_version": "1.0.0",
                "current_build_number": 100,
            },
        )
        assert check_resp.status_code == 200, check_resp.text
        check = check_resp.json()
        assert check["has_update"] is True
        assert check["latest_version"] == release["version"]
        assert check["latest_build_number"] == 102
        assert check["download_url"] == asset["download_url"]

        download_resp = await client.get(asset["download_url"])
        assert download_resp.status_code == 200, download_resp.text
        assert download_resp.content == b"desktop-installer"

        edit_resp = await client_with_auth.put(
            f"/api/v1/client-releases/{release['id']}",
            json={"title": "should fail after publish"},
        )
        assert edit_resp.status_code == 400, edit_resp.text

    async def test_external_url_asset_redirects_for_public_download(
        self,
        client: AsyncClient,
        client_with_auth: AsyncClient,
        monkeypatch,
    ):
        monkeypatch.setattr(settings, "client_release_storage_backend", "local")
        version = _version("0.3.0-beta.1", "mobile-beta")

        create_resp = await client_with_auth.post(
            "/api/v1/client-releases",
            json={
                "product": "mobile",
                "version": version,
                "build_number": 31,
                "channel": "beta",
                "title": "Soul Mobile Beta",
                "upgrade_notes_markdown": "iOS testflight",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        release = create_resp.json()

        asset_resp = await client_with_auth.post(
            f"/api/v1/client-releases/{release['id']}/assets",
            data={
                "platform": "ios",
                "asset_role": "store_link",
                "delivery_type": "external_url",
                "is_primary": "true",
                "is_public": "true",
                "label": "iOS TestFlight",
                "external_url": "https://example.com/testflight",
                "note": "通过 TestFlight 获取内测版",
            },
        )
        assert asset_resp.status_code == 201, asset_resp.text
        asset = asset_resp.json()

        publish_resp = await client_with_auth.post(f"/api/v1/client-releases/{release['id']}/publish")
        assert publish_resp.status_code == 200, publish_resp.text

        download_resp = await client.get(asset["download_url"], follow_redirects=False)
        assert download_resp.status_code == 307, download_resp.text
        assert download_resp.headers["location"] == "https://example.com/testflight"

    async def test_macos_release_asset_is_exposed_in_public_catalog(
        self,
        client: AsyncClient,
        client_with_auth: AsyncClient,
        tmp_path,
        monkeypatch,
    ):
        monkeypatch.setattr(settings, "client_release_storage_backend", "local")
        monkeypatch.setattr(settings, "client_release_storage_dir", str(tmp_path / "client-releases"))

        version = _version("1.2.0", "desktop-macos")
        create_resp = await client_with_auth.post(
            "/api/v1/client-releases",
            json={
                "product": "desktop",
                "version": version,
                "build_number": 205,
                "channel": "stable",
                "title": "Soul Desktop macOS",
                "upgrade_notes_markdown": "macOS arm64 build",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        release = create_resp.json()

        asset_resp = await client_with_auth.post(
            f"/api/v1/client-releases/{release['id']}/assets",
            data={
                "platform": "macos",
                "asset_role": "installer",
                "delivery_type": "uploaded_file",
                "is_primary": "true",
                "is_public": "true",
                "label": "macOS DMG",
                "sort_order": "0",
                "note": "Apple Silicon 本机验证包",
            },
            files={"file": ("SoulDesktop-arm64.dmg", b"mac-desktop-installer", "application/octet-stream")},
        )
        assert asset_resp.status_code == 201, asset_resp.text
        asset = asset_resp.json()

        publish_resp = await client_with_auth.post(f"/api/v1/client-releases/{release['id']}/publish")
        assert publish_resp.status_code == 200, publish_resp.text

        catalog_resp = await client.get("/api/v1/public/client-downloads/catalog")
        assert catalog_resp.status_code == 200, catalog_resp.text
        catalog = catalog_resp.json()
        macos_item = catalog["desktop"]["macos"]
        assert macos_item["status"] == "ready"
        assert macos_item["version"] == release["version"]
        assert macos_item["download_url"] == asset["download_url"]
        assert macos_item["label"] == "macOS DMG"

        latest_resp = await client.get(
            "/api/v1/public/client-downloads/latest",
            params={"product": "desktop", "platform": "macos", "channel": "stable"},
        )
        assert latest_resp.status_code == 200, latest_resp.text
        latest = latest_resp.json()
        assert latest["status"] == "ready"
        assert latest["download_url"] == asset["download_url"]

        download_resp = await client.get(asset["download_url"])
        assert download_resp.status_code == 200, download_resp.text
        assert download_resp.content == b"mac-desktop-installer"

    async def test_missing_local_asset_returns_404_for_public_download(
        self,
        client: AsyncClient,
        client_with_auth: AsyncClient,
        tmp_path,
        monkeypatch,
    ):
        monkeypatch.setattr(settings, "client_release_storage_backend", "local")
        monkeypatch.setattr(settings, "client_release_storage_dir", str(tmp_path / "client-releases"))

        version = _version("1.1.0", "desktop-missing")
        create_resp = await client_with_auth.post(
            "/api/v1/client-releases",
            json={
                "product": "desktop",
                "version": version,
                "build_number": 203,
                "channel": "stable",
                "title": "Soul Desktop Missing File",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        release = create_resp.json()

        asset_resp = await client_with_auth.post(
            f"/api/v1/client-releases/{release['id']}/assets",
            data={
                "platform": "windows",
                "asset_role": "installer",
                "delivery_type": "uploaded_file",
                "is_primary": "true",
                "is_public": "true",
            },
            files={"file": ("SoulSetup.exe", b"desktop-installer", "application/octet-stream")},
        )
        assert asset_resp.status_code == 201, asset_resp.text
        asset = asset_resp.json()

        publish_resp = await client_with_auth.post(f"/api/v1/client-releases/{release['id']}/publish")
        assert publish_resp.status_code == 200, publish_resp.text

        stored_path = tmp_path / "client-releases" / "desktop" / release["version"] / "windows"
        for file_path in stored_path.glob("*"):
            file_path.unlink()

        download_resp = await client.get(asset["download_url"], follow_redirects=False)
        assert download_resp.status_code == 404, download_resp.text
        assert download_resp.json()["detail"] == "download source not found"

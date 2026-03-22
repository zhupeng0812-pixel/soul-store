import pytest

from app.api import openclaw_files
from tests.test_openclaw_runtime_skills import _create_openclaw_instance


@pytest.mark.parametrize(
    ('relative_path', 'expected_document_type'),
    [
        ('docs/demo.docx', 'word'),
        ('docs/demo.wps', 'word'),
        ('docs/template.wpt', 'word'),
        ('docs/report.xlsx', 'cell'),
        ('docs/report.xlsm', 'cell'),
        ('docs/report.ods', 'cell'),
        ('docs/report.csv', 'cell'),
        ('docs/report.et', 'cell'),
        ('docs/report.ett', 'cell'),
        ('docs/slides/demo.ppt', 'slide'),
        ('docs/slides/demo.pptx', 'slide'),
        ('docs/slides/demo.dps', 'slide'),
        ('docs/slides/demo.dpt', 'slide'),
    ],
)
def test_resolve_onlyoffice_document_type(relative_path: str, expected_document_type: str):
    assert openclaw_files._resolve_onlyoffice_document_type(relative_path) == expected_document_type


def test_resolve_onlyoffice_document_type_unknown_extension_falls_back_to_none():
    assert openclaw_files._resolve_onlyoffice_document_type("docs/note.txt") is None


def test_onlyoffice_document_key_is_stable_for_same_version():
    instance_id = "9df530f7-cbc4-4f2c-9c4d-1c94d40e9e9d"
    key_one = openclaw_files._build_onlyoffice_document_key(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        version_hint="size=1024;mtime=1742369696.123456",
    )
    key_two = openclaw_files._build_onlyoffice_document_key(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        version_hint="size=1024;mtime=1742369696.123456",
    )

    assert key_one == key_two


def test_onlyoffice_document_key_changes_when_document_version_changes():
    instance_id = "9df530f7-cbc4-4f2c-9c4d-1c94d40e9e9d"
    old_key = openclaw_files._build_onlyoffice_document_key(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        version_hint="size=1024;mtime=1742369696.123456",
    )
    new_key = openclaw_files._build_onlyoffice_document_key(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        version_hint="size=2048;mtime=1742369700.500000",
    )

    assert old_key != new_key


@pytest.mark.asyncio
async def test_onlyoffice_force_save_waiter_round_trip():
    request_id = "force-save-round-trip"
    waiter = openclaw_files._register_onlyoffice_force_save_waiter(request_id)

    try:
        openclaw_files._resolve_onlyoffice_force_save_waiter(
            request_id,
            {
                "status": "saved",
                "callbackStatus": 6,
            },
        )
        assert await waiter == {
            "status": "saved",
            "callbackStatus": 6,
        }
    finally:
        openclaw_files._discard_onlyoffice_force_save_waiter(request_id)


@pytest.mark.asyncio
async def test_wait_for_onlyoffice_force_save_returns_resolved_waiter_payload():
    waiter = openclaw_files._register_onlyoffice_force_save_waiter("waiter-payload")
    try:
        openclaw_files._resolve_onlyoffice_force_save_waiter(
            "waiter-payload",
            {
                "status": "saved",
                "callbackStatus": 6,
            },
        )
        result = await openclaw_files._wait_for_onlyoffice_force_save(
            waiter,
            db=None,
            instance=None,
            host_port=0,
            container_name="",
            relative_path="docs/demo.docx",
            version_hint_before=None,
        )
        assert result == {
            "status": "saved",
            "callbackStatus": 6,
        }
    finally:
        openclaw_files._discard_onlyoffice_force_save_waiter("waiter-payload")


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_fallback_without_docs_server(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "")

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/demo.docx",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "fallback"
    assert payload["config"] is None
    assert "ONLYOFFICE Docs" in payload["fallbackReason"]


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=1024;mtime=1742369696.123456"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/demo.docx",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["docsBaseUrl"] == "https://services.example.com/office"
    assert payload["fallbackReason"] is None
    assert payload["config"]["documentType"] == "word"
    assert payload["config"]["document"]["title"] == "demo.docx"
    assert payload["config"]["document"]["url"].startswith(
        f"https://soul.example.com/api/v1/openclaw/{instance_id}/office/file/docs/demo.docx?access_token="
    )
    assert payload["config"]["editorConfig"]["callbackUrl"].startswith(
        f"https://soul.example.com/api/v1/openclaw/{instance_id}/office/callback/docs/demo.docx?access_token="
    )
    assert payload["config"]["document"]["key"] == openclaw_files._build_onlyoffice_document_key(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        version_hint="size=1024;mtime=1742369696.123456",
    )
    assert isinstance(payload["config"]["token"], str)
    assert payload["config"]["token"]


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_wps_document(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=1024;mtime=1742369696.123456"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/demo.wps",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "word"
    assert payload["config"]["document"]["title"] == "demo.wps"
    assert payload["config"]["document"]["fileType"] == "wps"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_unknown_document_type(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=333;mtime=1742369730.000000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/notes.txt",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "fallback"
    assert payload["docsBaseUrl"] is None
    assert payload["config"] is None
    assert payload["fallbackReason"] == "当前在线编辑仅支持 Word、表格、演示文档（含 WPS 兼容格式）。"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_spreadsheet(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=2048;mtime=1742369700.500000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/report.xlsx",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "cell"
    assert payload["config"]["document"]["title"] == "report.xlsx"
    assert payload["config"]["document"]["fileType"] == "xlsx"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_wps_spreadsheet(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=2048;mtime=1742369700.500000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/report.et",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "cell"
    assert payload["config"]["document"]["title"] == "report.et"
    assert payload["config"]["document"]["fileType"] == "et"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_csv(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=512;mtime=1742369710.250000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/docs/report.csv",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "cell"
    assert payload["config"]["document"]["title"] == "report.csv"
    assert payload["config"]["document"]["fileType"] == "csv"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_wps_presentation(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=3072;mtime=1742369720.875000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/slides/roadmap.dps",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "slide"
    assert payload["config"]["document"]["title"] == "roadmap.dps"
    assert payload["config"]["document"]["fileType"] == "dps"


@pytest.mark.asyncio
async def test_get_office_editor_config_returns_online_payload_for_presentation(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_jwt_secret", "docs-secret")
    monkeypatch.setattr(openclaw_files.settings, "server_public_base_url", "https://soul.example.com")

    async def fake_version_hint(*args, **kwargs):
        return "size=3072;mtime=1742369720.875000"

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{instance_id}/office/config/slides/roadmap.pptx",
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "online"
    assert payload["config"]["documentType"] == "slide"
    assert payload["config"]["document"]["title"] == "roadmap.pptx"
    assert payload["config"]["document"]["fileType"] == "pptx"


@pytest.mark.asyncio
async def test_office_callback_downloads_and_writes_remote_document(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    captured: dict[str, object] = {}

    async def fake_download(url: str) -> bytes:
        captured["url"] = url
        return b"updated-docx"

    async def fake_write(db, *, instance, host_port, container_name, relative_path, body, content_type):
        captured["instance_id"] = str(instance.id)
        captured["relative_path"] = relative_path
        captured["body"] = body
        captured["content_type"] = content_type

    monkeypatch.setattr(openclaw_files, "_download_onlyoffice_callback_document", fake_download)
    monkeypatch.setattr(openclaw_files, "_write_remote_instance_file", fake_write)

    access_token = openclaw_files._build_office_access_token(
        instance_id=instance_id,
        relative_path="docs/demo.docx",
        scope="callback",
    )
    response = await client_with_auth.post(
        f"/api/v1/openclaw/{instance_id}/office/callback/docs/demo.docx",
        params={"access_token": access_token},
        json={
            "status": 2,
            "url": "https://services.example.com/cache/result.docx",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"error": 0}
    assert captured["url"] == "https://services.example.com/cache/result.docx"
    assert captured["instance_id"] == instance_id
    assert captured["relative_path"] == "docs/demo.docx"
    assert captured["body"] == b"updated-docx"
    assert captured["content_type"] == "application/octet-stream"


@pytest.mark.asyncio
async def test_force_save_endpoint_returns_no_changes_when_onlyoffice_reports_no_change(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")

    async def fake_send(payload: dict[str, object]) -> dict[str, object]:
        assert payload["c"] == "forcesave"
        assert payload["key"] == "doc-key"
        assert payload["userdata"]
        return {"error": 4}

    monkeypatch.setattr(openclaw_files, "_send_onlyoffice_command", fake_send)

    response = await client_with_auth.post(
        f"/api/v1/openclaw/{instance_id}/office/forcesave/docs/demo.docx",
        json={"document_key": "doc-key"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "ok": True,
        "status": "no_changes",
        "callbackStatus": None,
    }


@pytest.mark.asyncio
async def test_force_save_endpoint_waits_for_callback_completion(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    monkeypatch.setattr(openclaw_files.settings, "onlyoffice_docs_base_url", "https://services.example.com/office/")

    async def fake_version_hint(*args, **kwargs):
        return "size=1024;mtime=1742369696.123456"

    async def fake_send(payload: dict[str, object]) -> dict[str, object]:
        openclaw_files._resolve_onlyoffice_force_save_waiter(
            str(payload["userdata"]),
            {
                "status": "saved",
                "callbackStatus": 6,
            },
        )
        return {"error": 0}

    monkeypatch.setattr(openclaw_files, "_resolve_onlyoffice_document_version_hint", fake_version_hint)
    monkeypatch.setattr(openclaw_files, "_send_onlyoffice_command", fake_send)

    response = await client_with_auth.post(
        f"/api/v1/openclaw/{instance_id}/office/forcesave/docs/demo.docx",
        json={"document_key": "doc-key"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "ok": True,
        "status": "saved",
        "callbackStatus": 6,
    }


@pytest.mark.asyncio
async def test_office_callback_resolves_force_save_waiter(
    client_with_auth,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    request_id = "force-save-request"
    waiter = openclaw_files._register_onlyoffice_force_save_waiter(request_id)
    captured: dict[str, object] = {}

    async def fake_download(url: str) -> bytes:
        captured["url"] = url
        return b"updated-docx"

    async def fake_write(db, *, instance, host_port, container_name, relative_path, body, content_type):
        captured["relative_path"] = relative_path
        captured["body"] = body
        captured["content_type"] = content_type

    monkeypatch.setattr(openclaw_files, "_download_onlyoffice_callback_document", fake_download)
    monkeypatch.setattr(openclaw_files, "_write_remote_instance_file", fake_write)

    try:
        access_token = openclaw_files._build_office_access_token(
            instance_id=instance_id,
            relative_path="docs/demo.docx",
            scope="callback",
        )
        response = await client_with_auth.post(
            f"/api/v1/openclaw/{instance_id}/office/callback/docs/demo.docx",
            params={"access_token": access_token},
            json={
                "status": 6,
                "url": "https://services.example.com/cache/result.docx",
                "userdata": request_id,
            },
        )

        assert response.status_code == 200, response.text
        assert response.json() == {"error": 0}
        assert waiter.done()
        assert waiter.result() == {
            "status": "saved",
            "callbackStatus": 6,
        }
        assert captured["url"] == "https://services.example.com/cache/result.docx"
        assert captured["relative_path"] == "docs/demo.docx"
        assert captured["body"] == b"updated-docx"
        assert captured["content_type"] == "application/octet-stream"
    finally:
        openclaw_files._discard_onlyoffice_force_save_waiter(request_id)

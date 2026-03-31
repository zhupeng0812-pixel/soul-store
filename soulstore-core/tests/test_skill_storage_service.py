from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.services import skill_storage_service as storage_service


def test_generate_download_url_uses_timedelta(monkeypatch):
    captured: dict = {}

    class FakeClient:
        def presign(self, request, *, expires, method):
            captured["bucket"] = request.bucket
            captured["key"] = request.key
            captured["expires"] = expires
            captured["method"] = method
            return SimpleNamespace(url="http://example.com/download")

    monkeypatch.setattr(storage_service, "_create_oss_client", lambda use_public_endpoint=False: FakeClient())
    monkeypatch.setattr(storage_service.settings, "skill_download_presign_ttl_seconds", 600)

    artifact = SimpleNamespace(
        id=uuid4(),
        release_id=uuid4(),
        storage_backend="aliyun_oss",
        oss_bucket="bucket-a",
        oss_key="skills/releases/demo/1.0.0/main-bundle.zip",
        local_path=None,
        sha256="abc",
        size=123,
        compressed_size=123,
        content_type="application/zip",
        install_required=True,
        lazy_download=False,
        artifact_manifest_json={},
        created_at=datetime.now(timezone.utc),
    )

    url = storage_service.generate_download_url(artifact)
    assert url == "http://example.com/download"
    assert captured["bucket"] == "bucket-a"
    assert captured["key"] == "skills/releases/demo/1.0.0/main-bundle.zip"
    assert captured["method"] == "GET"
    assert captured["expires"] == timedelta(seconds=600)

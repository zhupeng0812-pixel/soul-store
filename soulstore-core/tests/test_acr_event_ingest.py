import uuid

import pytest
from httpx import AsyncClient


BASE = "/api/v1/integrations/acr/events"


def _event_payload(
    *,
    event_type: str,
    repo_name: str,
    tag: str,
    namespace: str = "soulstore-openclaw",
    build_status: str | None = None,
    digest: str | None = None,
) -> dict:
    data = {
        "RepoNamespaceName": namespace,
        "RepoName": repo_name,
        "Tag": tag,
        "RegionId": "cn-hangzhou",
        "InstanceId": "cri-xxx",
    }
    if build_status is not None:
        data["BuildStatus"] = build_status
    if digest is not None:
        data["Digest"] = digest
    return {
        "id": str(uuid.uuid4()),
        "source": "acs.cr",
        "specversion": "1.0",
        "type": event_type,
        "data": data,
    }


async def _list_images(client: AsyncClient, auth_headers: dict) -> list[dict]:
    resp = await client.get("/api/v1/openclaw-images", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_acr_event_requires_valid_json_payload(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )

    resp = await client.post(BASE, content="not-json", headers={"content-type": "application/json"})
    assert resp.status_code == 400, resp.text


@pytest.mark.asyncio
async def test_acr_build_success_registers_registry_image(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_namespace",
        "soulstore-openclaw",
    )

    tag = f"pytest-{uuid.uuid4().hex[:8]}"
    payload = _event_payload(
        event_type="cr:Artifact:BuildCompleted",
        repo_name="openclaw-runtime-devtools",
        tag=tag,
        build_status="SUCCESS",
    )
    resp = await client.post(
        BASE,
        json=payload,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "registered"
    assert body["name"] == f"openclaw-runtime-devtools:{tag}"
    assert body["image_ref"] == (
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/"
        f"soulstore-openclaw/openclaw-runtime-devtools:{tag}"
    )

    images = await _list_images(client, auth_headers)
    created = next((item for item in images if item["name"] == f"openclaw-runtime-devtools:{tag}"), None)
    assert created is not None
    assert created["source_type"] == "registry"
    assert created["enabled"] is True


@pytest.mark.asyncio
async def test_acr_build_failed_event_is_ignored(
    client: AsyncClient,
    auth_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )

    tag = f"pytest-failed-{uuid.uuid4().hex[:8]}"
    payload = _event_payload(
        event_type="cr:Artifact:BuildCompleted",
        repo_name="openclaw-runtime-devtools",
        tag=tag,
        build_status="FAILED",
    )
    resp = await client.post(
        BASE,
        json=payload,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "ignored"
    assert resp.json()["reason"] == "build_not_success"

    images = await _list_images(client, auth_headers)
    assert not any(item["name"] == f"openclaw-runtime-devtools:{tag}" for item in images)


@pytest.mark.asyncio
async def test_acr_push_completed_updates_image_ref_to_digest(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )
    monkeypatch.setattr(
        "app.services.acr_event_service.settings.acr_openclaw_registry_namespace",
        "soulstore-openclaw",
    )

    tag = f"pytest-push-{uuid.uuid4().hex[:8]}"
    build_payload = _event_payload(
        event_type="cr:Artifact:BuildCompleted",
        repo_name="openclaw-runtime-browser",
        tag=tag,
        build_status="SUCCESS",
    )
    build_resp = await client.post(
        BASE,
        json=build_payload,
    )
    assert build_resp.status_code == 200, build_resp.text

    digest = "d34db33fd34db33fd34db33fd34db33fd34db33fd34db33fd34db33fd34db33f"
    push_payload = _event_payload(
        event_type="cr:Artifact:PushCompleted",
        repo_name="openclaw-runtime-browser",
        tag=tag,
        digest=digest,
    )
    push_resp = await client.post(
        BASE,
        json=push_payload,
    )
    assert push_resp.status_code == 200, push_resp.text
    body = push_resp.json()
    assert body["status"] == "updated"
    assert body["image_ref"] == (
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/"
        "soulstore-openclaw/openclaw-runtime-browser"
        f"@sha256:{digest}"
    )

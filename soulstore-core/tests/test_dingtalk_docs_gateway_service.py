from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from app.services import dingtalk_docs_gateway_service as svc


def _patch_gateway_client(monkeypatch: pytest.MonkeyPatch, handler):
    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def build_client(*args, **kwargs):
        return real_async_client(transport=transport)

    monkeypatch.setattr(svc.httpx, "AsyncClient", build_client)


@pytest.mark.anyio
async def test_start_current_user_docs_authorization_posts_principal_and_capabilities(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://gateway.test/api/v1/internal/docs/authorizations/start"
        assert request.headers["Authorization"] == "Bearer gateway-internal-token"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "principal_ref": {
                "soul_user_id": "user-1",
                "union_id": "union-1",
                "staff_id": "staff-1",
            },
            "capability_set": ["docs.overwrite", "docs.read_meta"],
        }
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "auth_request_id": "docauthreq-123",
                    "status": "pending",
                    "auth_url": "https://login.dingtalk.com/oauth2/auth?state=docauthstate-123",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.start_current_user_dingtalk_docs_authorization(
        current_user=SimpleNamespace(
            id="user-1",
            external_ids={
                "dingtalk_union_id": "union-1",
                "dingtalk_user_id": "staff-1",
            },
        ),
        capability_set=["docs.overwrite", "docs.read_meta"],
    )

    assert payload["data"]["auth_request_id"] == "docauthreq-123"


@pytest.mark.anyio
async def test_get_current_user_docs_authorization_status_sends_current_user_query(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.params["soul_user_id"] == "user-2"
        assert request.url.params["capability_set"] == "docs.create_folder,docs.read_meta"
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "status": "pending",
                    "auth_request_id": "docauthreq-456",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.get_current_user_dingtalk_docs_authorization_status(
        current_user=SimpleNamespace(id="user-2", external_ids={}),
        capability_set=["docs.read_meta", "docs.create_folder"],
    )

    assert payload["data"]["status"] == "pending"


@pytest.mark.anyio
async def test_get_current_user_docs_authorization_request_rejects_foreign_request(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "auth_request_id": "docauthreq-789",
                    "principal_ref": {
                        "soul_user_id": "other-user",
                    },
                    "status": "pending",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    with pytest.raises(HTTPException) as exc_info:
        await svc.get_current_user_dingtalk_docs_authorization_request(
            current_user=SimpleNamespace(id="user-3", external_ids={}),
            auth_request_id="docauthreq-789",
        )

    assert exc_info.value.status_code == 404


@pytest.mark.anyio
async def test_get_current_user_docs_resource_sends_principal_query(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert str(request.url) == (
            "http://gateway.test/api/v1/internal/docs/resources/node-001"
            "?soul_user_id=user-4&union_id=union-4&staff_id=staff-4"
        )
        assert request.headers["Authorization"] == "Bearer gateway-internal-token"
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "resource_id": "node-001",
                    "authorization_status": "granted",
                    "mode": "wiki_node",
                    "resource": {
                        "node_id": "node-001",
                        "workspace_id": "workspace-001",
                        "name": "评审纪要",
                    },
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.get_current_user_dingtalk_docs_resource(
        current_user=SimpleNamespace(
            id="user-4",
            external_ids={
                "dingtalk_union_id": "union-4",
                "dingtalk_user_id": "staff-4",
            },
        ),
        resource_id="node-001",
    )

    assert payload["data"]["mode"] == "wiki_node"
    assert payload["data"]["resource"]["workspace_id"] == "workspace-001"


@pytest.mark.anyio
async def test_create_current_user_docs_folder_posts_current_user_principal(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://gateway.test/api/v1/internal/docs/folders"
        assert request.headers["Authorization"] == "Bearer gateway-internal-token"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "principal_ref": {
                "soul_user_id": "user-5",
                "union_id": "union-5",
                "corp_id": "corp-5",
            },
            "workspace_id": "workspace-001",
            "name": "项目资料",
            "parent_resource_id": "parent-001",
        }
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "authorization_status": "granted",
                    "mode": "knowledge_folder",
                    "folder": {
                        "resource_id": "folder-001",
                        "workspace_id": "workspace-001",
                        "name": "项目资料",
                    },
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.create_current_user_dingtalk_docs_folder(
        current_user=SimpleNamespace(
            id="user-5",
            external_ids={
                "dingtalk_union_id": "union-5",
                "dingtalk_corp_id": "corp-5",
            },
        ),
        workspace_id="workspace-001",
        name="项目资料",
        parent_resource_id="parent-001",
    )

    assert payload["data"]["folder"]["resource_id"] == "folder-001"


@pytest.mark.anyio
async def test_create_current_user_docs_edit_session_posts_current_user_principal(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://gateway.test/api/v1/internal/docs/edit-sessions"
        assert request.headers["Authorization"] == "Bearer gateway-internal-token"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "principal_ref": {
                "soul_user_id": "user-6",
                "union_id": "union-6",
                "staff_id": "staff-6",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容",
            "change_request": "把方案改成方案 A，并追加结论",
            "proposed_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                },
                {
                    "op": "append",
                    "content": "## 结论\n同意按方案 A 推进。",
                },
            ],
            "trace_id": "trace-edit-001",
        }
        return httpx.Response(
            201,
            json={
                "ok": True,
                "data": {
                    "edit_session_id": "docedit-001",
                    "principal_ref": {
                        "soul_user_id": "user-6",
                        "union_id": "union-6",
                        "staff_id": "staff-6",
                    },
                    "status": "open",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.create_current_user_dingtalk_docs_edit_session(
        current_user=SimpleNamespace(
            id="user-6",
            external_ids={
                "dingtalk_union_id": "union-6",
                "dingtalk_user_id": "staff-6",
            },
        ),
        resource_id="doc-001",
        source_content="# 原始内容",
        workspace_id="workspace-001",
        resource_name="需求评审",
        source_version="v1",
        source_content_hash="sha256:source-001",
        change_request="把方案改成方案 A，并追加结论",
        proposed_operations=[
            {
                "op": "replace_block",
                "selector": "方案",
                "content": "- 方案 A",
            },
            {
                "op": "append",
                "content": "## 结论\n同意按方案 A 推进。",
            },
        ],
        trace_id="trace-edit-001",
    )

    assert payload["data"]["edit_session_id"] == "docedit-001"


@pytest.mark.anyio
async def test_get_current_user_docs_edit_session_rejects_foreign_session(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "edit_session_id": "docedit-foreign",
                    "principal_ref": {
                        "soul_user_id": "other-user",
                    },
                    "status": "open",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    with pytest.raises(HTTPException) as exc_info:
        await svc.get_current_user_dingtalk_docs_edit_session(
            current_user=SimpleNamespace(id="user-7", external_ids={}),
            edit_session_id="docedit-foreign",
        )

    assert exc_info.value.status_code == 404


@pytest.mark.anyio
async def test_submit_current_user_docs_edit_session_result_posts_result_payload(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://gateway.test/api/v1/internal/docs/edit-sessions/docedit-001/result"
        assert request.headers["Authorization"] == "Bearer gateway-internal-token"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "status": "conflicted",
            "executor": "dingtalk_cool_app",
            "result_version": "v2",
            "conflict_reason": "source_version_mismatch",
            "error_message": "目标文档版本已经从 v1 变化到 v2",
            "applied_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
        }
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "edit_session_id": "docedit-001",
                    "principal_ref": {
                        "soul_user_id": "user-8",
                    },
                    "status": "conflicted",
                    "conflict_reason": "source_version_mismatch",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.submit_current_user_dingtalk_docs_edit_session_result(
        current_user=SimpleNamespace(id="user-8", external_ids={}),
        edit_session_id="docedit-001",
        status="conflicted",
        executor="dingtalk_cool_app",
        result_version="v2",
        conflict_reason="source_version_mismatch",
        error_message="目标文档版本已经从 v1 变化到 v2",
        applied_operations=[
            {
                "op": "replace_block",
                "selector": "方案",
                "content": "- 方案 A",
            }
        ],
    )

    assert payload["data"]["status"] == "conflicted"


@pytest.mark.anyio
async def test_start_current_user_docs_edit_execution_checks_session_ownership_and_posts_payload(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")
    calls: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "data": {
                        "edit_session_id": "docedit-001",
                        "principal_ref": {
                            "soul_user_id": "user-9",
                        },
                        "status": "open",
                    },
                },
            )
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "executor": "desktop_openclaw",
            "execution_mode": "desktop_agent",
            "executor_ref": "run-001",
            "requested_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
            "trace_id": "trace-exec-001",
        }
        return httpx.Response(
            201,
            json={
                "ok": True,
                "data": {
                    "execution_id": "docexec-001",
                    "edit_session_id": "docedit-001",
                    "executor": "desktop_openclaw",
                    "execution_mode": "desktop_agent",
                    "status": "running",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.start_current_user_dingtalk_docs_edit_execution(
        current_user=SimpleNamespace(id="user-9", external_ids={}),
        edit_session_id="docedit-001",
        executor="desktop_openclaw",
        execution_mode="desktop_agent",
        executor_ref="run-001",
        requested_operations=[
            {
                "op": "replace_block",
                "selector": "方案",
                "content": "- 方案 A",
            }
        ],
        trace_id="trace-exec-001",
    )

    assert payload["data"]["execution_id"] == "docexec-001"
    assert calls[0] == ("GET", "http://gateway.test/api/v1/internal/docs/edit-sessions/docedit-001")
    assert calls[1] == ("POST", "http://gateway.test/api/v1/internal/docs/edit-sessions/docedit-001/executions")


@pytest.mark.anyio
async def test_append_current_user_docs_edit_execution_event_posts_payload_after_session_check(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "data": {
                        "edit_session_id": "docedit-001",
                        "principal_ref": {
                            "soul_user_id": "user-10",
                        },
                        "status": "running",
                    },
                },
            )
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "event_type": "snapshot_loaded",
            "level": "info",
            "message": "已载入源文档快照",
            "details": {
                "source_version": "v1",
            },
            "operations": [],
        }
        return httpx.Response(
            201,
            json={
                "ok": True,
                "data": {
                    "execution_id": "docexec-001",
                    "edit_session_id": "docedit-001",
                    "sequence_no": 1,
                    "event_type": "snapshot_loaded",
                    "level": "info",
                    "message": "已载入源文档快照",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.append_current_user_dingtalk_docs_edit_execution_event(
        current_user=SimpleNamespace(id="user-10", external_ids={}),
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        event_type="snapshot_loaded",
        level="info",
        message="已载入源文档快照",
        details={"source_version": "v1"},
    )

    assert payload["data"]["sequence_no"] == 1


@pytest.mark.anyio
async def test_finish_current_user_docs_edit_execution_returns_session_and_execution(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "data": {
                        "edit_session_id": "docedit-001",
                        "principal_ref": {
                            "soul_user_id": "user-11",
                        },
                        "status": "running",
                    },
                },
            )
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "status": "conflicted",
            "result_version": "v2",
            "conflict_reason": "source_version_mismatch",
            "error_message": "目标文档版本已经从 v1 变化到 v2",
            "applied_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
            "result_resource": {
                "resource_id": "doc-draft-001",
                "resource_type": "dingtalk_doc",
                "workspace_id": "workspace-001",
                "title": "需求评审 - OpenClaw 修订稿",
                "url": "https://example.test/doc-draft-001",
            },
        }
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "session": {
                        "edit_session_id": "docedit-001",
                        "principal_ref": {
                            "soul_user_id": "user-11",
                        },
                        "status": "conflicted",
                    },
                    "execution": {
                        "execution_id": "docexec-001",
                        "edit_session_id": "docedit-001",
                        "status": "conflicted",
                    },
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.finish_current_user_dingtalk_docs_edit_execution(
        current_user=SimpleNamespace(id="user-11", external_ids={}),
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        status="conflicted",
        result_version="v2",
        conflict_reason="source_version_mismatch",
        error_message="目标文档版本已经从 v1 变化到 v2",
        applied_operations=[
            {
                "op": "replace_block",
                "selector": "方案",
                "content": "- 方案 A",
            }
        ],
        result_resource={
            "resource_id": "doc-draft-001",
            "resource_type": "dingtalk_doc",
            "workspace_id": "workspace-001",
            "title": "需求评审 - OpenClaw 修订稿",
            "url": "https://example.test/doc-draft-001",
        },
    )

    assert payload["data"]["session"]["status"] == "conflicted"
    assert payload["data"]["execution"]["execution_id"] == "docexec-001"


@pytest.mark.anyio
async def test_get_current_user_docs_edit_timeline_rejects_foreign_session(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ok": True,
                "data": {
                    "session": {
                        "edit_session_id": "docedit-foreign",
                        "principal_ref": {
                            "soul_user_id": "other-user",
                        },
                        "status": "open",
                    },
                    "executions": [],
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    with pytest.raises(HTTPException) as exc_info:
        await svc.get_current_user_dingtalk_docs_edit_timeline(
            current_user=SimpleNamespace(id="user-12", external_ids={}),
            edit_session_id="docedit-foreign",
        )

    assert exc_info.value.status_code == 404


@pytest.mark.anyio
async def test_issue_current_user_docs_edit_execution_handoff_posts_payload_after_session_check(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "http://gateway.test")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "gateway-internal-token")
    calls: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "data": {
                        "edit_session_id": "docedit-001",
                        "principal_ref": {"soul_user_id": "user-12"},
                        "status": "running",
                    },
                },
            )
        payload = json.loads(request.content.decode("utf-8"))
        assert payload == {
            "handoff_mode": "dingtalk_cool_app",
            "ttl_seconds": 900,
        }
        return httpx.Response(
            201,
            json={
                "ok": True,
                "data": {
                    "handoff_id": "dochandoff-001",
                    "edit_session_id": "docedit-001",
                    "execution_id": "docexec-001",
                    "handoff_mode": "dingtalk_cool_app",
                    "token": "handoff-token-001",
                    "launch_token": "launch-token-001",
                    "launch_url": "http://gateway.test/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001",
                },
            },
        )

    _patch_gateway_client(monkeypatch, handler)

    payload = await svc.issue_current_user_dingtalk_docs_edit_execution_handoff(
        current_user=SimpleNamespace(id="user-12", external_ids={}),
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        handoff_mode="dingtalk_cool_app",
        ttl_seconds=900,
    )

    assert payload["data"]["handoff_id"] == "dochandoff-001"
    assert payload["data"]["fetch_url"] == "http://gateway.test/api/v1/dingtalk/docs/executor/executions/docexec-001"
    assert payload["data"]["append_event_url"] == (
        "http://gateway.test/api/v1/dingtalk/docs/executor/executions/docexec-001/events"
    )
    assert payload["data"]["finish_url"] == (
        "http://gateway.test/api/v1/dingtalk/docs/executor/executions/docexec-001/finish"
    )
    assert payload["data"]["manifest_url"] == "http://gateway.test/api/v1/dingtalk/docs/cool-app/manifest.json"
    assert payload["data"]["view_url"] == "http://gateway.test/api/v1/dingtalk/docs/cool-app/view.html"
    assert payload["data"]["script_service_url"] == (
        "http://gateway.test/api/v1/dingtalk/docs/cool-app/script-service.html"
    )
    assert payload["data"]["launch_token"] == "launch-token-001"
    assert payload["data"]["launch_url"] == (
        "http://gateway.test/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001"
    )
    assert payload["data"]["debug_view_url"].startswith(
        "http://gateway.test/api/v1/dingtalk/docs/cool-app/view.html?"
    )
    assert calls[0] == ("GET", "http://gateway.test/api/v1/internal/docs/edit-sessions/docedit-001")
    assert (
        calls[1]
        == (
            "POST",
            "http://gateway.test/api/v1/internal/docs/edit-sessions/docedit-001/executions/docexec-001/handoff",
        )
    )


def test_start_current_user_docs_authorization_requires_gateway_config(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_base_url", "")
    monkeypatch.setattr(svc.settings, "dingtalk_gateway_internal_token", "")

    with pytest.raises(HTTPException) as exc_info:
        svc._ensure_gateway_configured()

    assert exc_info.value.status_code == 501

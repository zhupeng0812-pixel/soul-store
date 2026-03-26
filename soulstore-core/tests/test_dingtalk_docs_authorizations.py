from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

import app.api.auth as auth_api
from app.auth.deps import get_current_user
from app.main import app

BASE = "/api/v1"


@pytest.fixture
def current_user_override():
    async def _override():
        return SimpleNamespace(username="admin", id="admin-user-id", external_ids={})

    app.dependency_overrides[get_current_user] = _override
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.anyio
async def test_start_current_user_dingtalk_docs_authorization(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "auth_request_id": "docauthreq-123",
            "status": "pending",
            "auth_url": "https://login.dingtalk.com/oauth2/auth?state=docauthstate-123",
            "capability_set": ["docs.create_folder", "docs.overwrite", "docs.read_meta"],
        },
    }
    fake_start = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "start_current_user_dingtalk_docs_authorization",
        fake_start,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/authorizations/start",
        json={
            "capability_set": ["docs.read_meta", "docs.create_folder", "docs.overwrite"],
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_start.assert_awaited_once()
    assert fake_start.await_args.kwargs["current_user"].username == "admin"
    assert fake_start.await_args.kwargs["capability_set"] == [
        "docs.read_meta",
        "docs.create_folder",
        "docs.overwrite",
    ]


@pytest.mark.anyio
async def test_get_current_user_dingtalk_docs_authorization_status(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "status": "pending",
            "auth_request_id": "docauthreq-123",
            "capability_set": ["docs.create_folder", "docs.read_meta"],
        },
    }
    fake_get_status = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "get_current_user_dingtalk_docs_authorization_status",
        fake_get_status,
        raising=False,
    )

    response = await client.get(
        f"{BASE}/auth/dingtalk/docs/authorizations/status",
        params={"capability_set": "docs.read_meta,docs.create_folder"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_get_status.assert_awaited_once()
    assert fake_get_status.await_args.kwargs["current_user"].username == "admin"
    assert fake_get_status.await_args.kwargs["capability_set"] == [
        "docs.create_folder",
        "docs.read_meta",
    ]


@pytest.mark.anyio
async def test_get_current_user_dingtalk_docs_authorization_request(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "auth_request_id": "docauthreq-123",
            "status": "pending",
            "auth_url": "https://login.dingtalk.com/oauth2/auth?state=docauthstate-123",
        },
    }
    fake_get_request = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "get_current_user_dingtalk_docs_authorization_request",
        fake_get_request,
        raising=False,
    )

    response = await client.get(
        f"{BASE}/auth/dingtalk/docs/authorizations/docauthreq-123",
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_get_request.assert_awaited_once()
    assert fake_get_request.await_args.kwargs["current_user"].username == "admin"
    assert fake_get_request.await_args.kwargs["auth_request_id"] == "docauthreq-123"


@pytest.mark.anyio
async def test_get_current_user_dingtalk_docs_resource(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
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
    }
    fake_get_resource = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "get_current_user_dingtalk_docs_resource",
        fake_get_resource,
        raising=False,
    )

    response = await client.get(
        f"{BASE}/auth/dingtalk/docs/resources/node-001",
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_get_resource.assert_awaited_once()
    assert fake_get_resource.await_args.kwargs["current_user"].username == "admin"
    assert fake_get_resource.await_args.kwargs["resource_id"] == "node-001"


@pytest.mark.anyio
async def test_create_current_user_dingtalk_docs_folder(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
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
    }
    fake_create_folder = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "create_current_user_dingtalk_docs_folder",
        fake_create_folder,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/folders",
        json={
            "workspace_id": "workspace-001",
            "name": "项目资料",
            "parent_resource_id": "parent-001",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_create_folder.assert_awaited_once()
    assert fake_create_folder.await_args.kwargs["current_user"].username == "admin"
    assert fake_create_folder.await_args.kwargs["workspace_id"] == "workspace-001"
    assert fake_create_folder.await_args.kwargs["name"] == "项目资料"
    assert fake_create_folder.await_args.kwargs["parent_resource_id"] == "parent-001"


@pytest.mark.anyio
async def test_create_current_user_dingtalk_docs_edit_session(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "edit_session_id": "docedit-001",
            "status": "open",
        },
    }
    fake_create_edit_session = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "create_current_user_dingtalk_docs_edit_session",
        fake_create_edit_session,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions",
        json={
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容",
            "change_request": "把方案改成方案 A，并追加结论",
            "proposed_operations": [
                {
                    "op": "append_rows",
                    "sheet": "需求清单",
                    "header": ["任务", "负责人", "状态"],
                    "rows": [
                        ["整理接口文档", "张三", "待开始"],
                    ],
                },
                {
                    "op": "replace_range_values",
                    "sheet": "需求清单",
                    "range": "B2:C3",
                    "expected_values": [
                        ["张三", "待开始"],
                        ["李四", "待确认"],
                    ],
                    "values": [
                        ["张三", "已完成"],
                        ["李四", "进行中"],
                    ],
                },
            ],
            "trace_id": "trace-edit-001",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_create_edit_session.assert_awaited_once()
    assert fake_create_edit_session.await_args.kwargs["current_user"].username == "admin"
    assert fake_create_edit_session.await_args.kwargs["resource_id"] == "doc-001"
    assert fake_create_edit_session.await_args.kwargs["source_content"] == "# 原始内容"
    assert fake_create_edit_session.await_args.kwargs["content_format"] == "dingtalk_workbook"
    assert fake_create_edit_session.await_args.kwargs["proposed_operations"][0]["op"] == "append_rows"
    assert fake_create_edit_session.await_args.kwargs["proposed_operations"][0]["sheet"] == "需求清单"
    assert fake_create_edit_session.await_args.kwargs["proposed_operations"][0]["rows"][0] == [
        "整理接口文档",
        "张三",
        "待开始",
    ]
    assert fake_create_edit_session.await_args.kwargs["proposed_operations"][1]["range"] == "B2:C3"


@pytest.mark.anyio
async def test_get_current_user_dingtalk_docs_edit_session(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "edit_session_id": "docedit-001",
            "status": "open",
        },
    }
    fake_get_edit_session = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "get_current_user_dingtalk_docs_edit_session",
        fake_get_edit_session,
        raising=False,
    )

    response = await client.get(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001",
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_get_edit_session.assert_awaited_once()
    assert fake_get_edit_session.await_args.kwargs["current_user"].username == "admin"
    assert fake_get_edit_session.await_args.kwargs["edit_session_id"] == "docedit-001"


@pytest.mark.anyio
async def test_submit_current_user_dingtalk_docs_edit_session_result(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "edit_session_id": "docedit-001",
            "status": "conflicted",
            "conflict_reason": "source_version_mismatch",
        },
    }
    fake_submit_result = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "submit_current_user_dingtalk_docs_edit_session_result",
        fake_submit_result,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/result",
        json={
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
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_submit_result.assert_awaited_once()
    assert fake_submit_result.await_args.kwargs["current_user"].username == "admin"
    assert fake_submit_result.await_args.kwargs["edit_session_id"] == "docedit-001"
    assert fake_submit_result.await_args.kwargs["status"] == "conflicted"
    assert fake_submit_result.await_args.kwargs["executor"] == "dingtalk_cool_app"


@pytest.mark.anyio
async def test_start_current_user_dingtalk_docs_edit_execution(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "execution_id": "docexec-001",
            "status": "running",
            "executor": "desktop_openclaw",
        },
    }
    fake_start_execution = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "start_current_user_dingtalk_docs_edit_execution",
        fake_start_execution,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/executions",
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "dingtalk_cool_app",
            "executor_ref": "cool-app-run-001",
            "requested_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "需求清单",
                    "range": "B2:C3",
                    "expected_values": [
                        ["张三", "待开始"],
                        ["李四", "待确认"],
                    ],
                    "values": [
                        ["张三", "已完成"],
                        ["李四", "进行中"],
                    ],
                }
            ],
            "trace_id": "trace-exec-001",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_start_execution.assert_awaited_once()
    assert fake_start_execution.await_args.kwargs["current_user"].username == "admin"
    assert fake_start_execution.await_args.kwargs["edit_session_id"] == "docedit-001"
    assert fake_start_execution.await_args.kwargs["executor"] == "dingtalk_cool_app"
    assert fake_start_execution.await_args.kwargs["requested_operations"][0]["sheet"] == "需求清单"
    assert fake_start_execution.await_args.kwargs["requested_operations"][0]["range"] == "B2:C3"


@pytest.mark.anyio
async def test_append_current_user_dingtalk_docs_edit_execution_event(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "execution_id": "docexec-001",
            "sequence_no": 1,
            "event_type": "snapshot_loaded",
        },
    }
    fake_append_event = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "append_current_user_dingtalk_docs_edit_execution_event",
        fake_append_event,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/executions/docexec-001/events",
        json={
            "event_type": "snapshot_loaded",
            "level": "info",
            "message": "已载入源文档快照",
            "details": {
                "source_version": "v1",
            },
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_append_event.assert_awaited_once()
    assert fake_append_event.await_args.kwargs["current_user"].username == "admin"
    assert fake_append_event.await_args.kwargs["edit_session_id"] == "docedit-001"
    assert fake_append_event.await_args.kwargs["execution_id"] == "docexec-001"


@pytest.mark.anyio
async def test_finish_current_user_dingtalk_docs_edit_execution(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "session": {
                "edit_session_id": "docedit-001",
                "status": "conflicted",
            },
            "execution": {
                "execution_id": "docexec-001",
                "status": "conflicted",
            },
        },
    }
    fake_finish_execution = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "finish_current_user_dingtalk_docs_edit_execution",
        fake_finish_execution,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/executions/docexec-001/finish",
        json={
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
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_finish_execution.assert_awaited_once()
    assert fake_finish_execution.await_args.kwargs["current_user"].username == "admin"
    assert fake_finish_execution.await_args.kwargs["edit_session_id"] == "docedit-001"
    assert fake_finish_execution.await_args.kwargs["execution_id"] == "docexec-001"
    assert fake_finish_execution.await_args.kwargs["status"] == "conflicted"


@pytest.mark.anyio
async def test_get_current_user_dingtalk_docs_edit_timeline(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "session": {
                "edit_session_id": "docedit-001",
                "status": "running",
            },
            "executions": [
                {
                    "execution_id": "docexec-001",
                    "status": "running",
                }
            ],
        },
    }
    fake_get_timeline = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "get_current_user_dingtalk_docs_edit_timeline",
        fake_get_timeline,
        raising=False,
    )

    response = await client.get(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/timeline",
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_get_timeline.assert_awaited_once()
    assert fake_get_timeline.await_args.kwargs["current_user"].username == "admin"
    assert fake_get_timeline.await_args.kwargs["edit_session_id"] == "docedit-001"


@pytest.mark.anyio
async def test_issue_current_user_dingtalk_docs_edit_execution_handoff(
    client: AsyncClient,
    current_user_override,
    monkeypatch: pytest.MonkeyPatch,
):
    gateway_payload = {
        "ok": True,
        "data": {
            "handoff_id": "dochandoff-001",
            "edit_session_id": "docedit-001",
            "execution_id": "docexec-001",
            "handoff_mode": "dingtalk_cool_app",
            "token": "handoff-token-001",
        },
    }
    fake_issue_handoff = AsyncMock(return_value=gateway_payload)
    monkeypatch.setattr(
        auth_api,
        "issue_current_user_dingtalk_docs_edit_execution_handoff",
        fake_issue_handoff,
        raising=False,
    )

    response = await client.post(
        f"{BASE}/auth/dingtalk/docs/edit-sessions/docedit-001/executions/docexec-001/handoff",
        json={
            "handoff_mode": "dingtalk_cool_app",
            "ttl_seconds": 900,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == gateway_payload
    fake_issue_handoff.assert_awaited_once()
    assert fake_issue_handoff.await_args.kwargs["current_user"].username == "admin"
    assert fake_issue_handoff.await_args.kwargs["edit_session_id"] == "docedit-001"
    assert fake_issue_handoff.await_args.kwargs["execution_id"] == "docexec-001"
    assert fake_issue_handoff.await_args.kwargs["handoff_mode"] == "dingtalk_cool_app"
    assert fake_issue_handoff.await_args.kwargs["ttl_seconds"] == 900

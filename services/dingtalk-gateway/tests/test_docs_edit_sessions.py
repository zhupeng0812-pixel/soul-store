from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.main import create_app


def _client(extra_overrides: dict | None = None) -> TestClient:
    overrides = {
        "database_path": ":memory:",
        "internal_token": "test-internal-token",
        "callback_signing_secret": "",
        "app_key": "docs-app-key",
        "app_secret": "docs-app-secret",
        "docs_auth_redirect_uri": "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
        "docs_read_meta_scope": "Wiki.Node.Read",
        "docs_create_folder_scope": "Document.WorkspaceDocument.Write",
        "docs_overwrite_scope": "Document.Document.Write",
        "docs_workbook_read_scope": "Document.Workbook.Read",
        "docs_workbook_write_scope": "Document.Workbook.Write",
    }
    if extra_overrides:
        overrides.update(extra_overrides)
    app = create_app(overrides)

    class FakeDingtalkClient:
        def build_user_authorization_url(self, *, redirect_uri: str, state: str, scope_codes: list[str]):
            scope = "%20".join(scope_codes)
            return (
                "https://login.dingtalk.com/oauth2/auth?"
                f"client_id=docs-app-key&redirect_uri={redirect_uri}&state={state}&response_type=code&prompt=consent&scope={scope}"
            )

        def exchange_user_access_token(self, auth_code: str):
            assert auth_code == "docs-auth-code-001"
            return {
                "accessToken": "user-app-token-001",
                "refreshToken": "refresh-token-001",
                "expireIn": 7200,
                "corpId": "dingcorp-001",
            }

    app.state.dingtalk_client = FakeDingtalkClient()
    return TestClient(app)


def _start_docs_authorization(client: TestClient, *, capability_set: list[str]) -> dict:
    response = client.post(
        "/api/v1/internal/docs/authorizations/start",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "capability_set": capability_set,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _grant_docs_authorization(client: TestClient, *, capability_set: list[str]) -> None:
    started = _start_docs_authorization(client, capability_set=capability_set)
    state = parse_qs(urlparse(started["auth_url"]).query)["state"][0]
    callback = client.get(
        "/api/v1/dingtalk/docs/authorizations/callback",
        params={"authCode": "docs-auth-code-001", "state": state},
    )
    assert callback.status_code == 200, callback.text


def test_docs_edit_session_requires_overwrite_authorization():
    client = _client()

    response = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容",
            "change_request": "在结尾追加结论",
            "proposed_operations": [
                {
                    "op": "append",
                    "description": "追加最终结论段落",
                    "content": "## 结论\\n同意按方案 A 推进。",
                }
            ],
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "authorization_required"
    assert response.json()["detail"]["capability"] == "docs.overwrite"


def test_docs_edit_session_create_get_and_complete_flow():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容\\n\\n- 背景\\n- 方案",
            "change_request": "把方案改成方案 A，并追加结论",
            "proposed_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "description": "将方案段落改为方案 A",
                    "content": "- 方案 A",
                },
                {
                    "op": "append",
                    "description": "补充结论",
                    "content": "## 结论\\n同意按方案 A 推进。",
                },
            ],
            "trace_id": "trace-edit-001",
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()["data"]
    assert created_body["status"] == "open"
    assert created_body["edit_session_id"].startswith("docedit-")
    assert created_body["resource_id"] == "doc-001"
    assert created_body["source_version"] == "v1"
    assert created_body["proposed_operations"][0]["op"] == "replace_block"
    assert created_body["proposed_operations"][1]["op"] == "append"

    fetched = client.get(
        f"/api/v1/internal/docs/edit-sessions/{created_body['edit_session_id']}",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert fetched.status_code == 200, fetched.text
    fetched_body = fetched.json()["data"]
    assert fetched_body["edit_session_id"] == created_body["edit_session_id"]
    assert fetched_body["status"] == "open"
    assert fetched_body["resource_name"] == "需求评审"
    assert fetched_body["change_request"] == "把方案改成方案 A，并追加结论"

    completed = client.post(
        f"/api/v1/internal/docs/edit-sessions/{created_body['edit_session_id']}/result",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "status": "conflicted",
            "executor": "dingtalk_cool_app",
            "result_version": "v2",
            "result_content_hash": "sha256:target-002",
            "result_summary": "保存前检测到文档已被他人修改",
            "conflict_reason": "source_version_mismatch",
            "error_message": "目标文档版本已经从 v1 变化到 v2",
            "applied_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "description": "尝试替换方案段落",
                    "content": "- 方案 A",
                }
            ],
        },
    )
    assert completed.status_code == 200, completed.text
    completed_body = completed.json()["data"]
    assert completed_body["status"] == "conflicted"
    assert completed_body["executor"] == "dingtalk_cool_app"
    assert completed_body["conflict_reason"] == "source_version_mismatch"
    assert completed_body["result_version"] == "v2"
    assert completed_body["applied_operations"][0]["op"] == "replace_block"
    assert completed_body["completed_at"] is not None


def test_docs_edit_execution_timeline_flow():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容\\n\\n- 背景\\n- 方案",
            "change_request": "把方案改成方案 A，并追加结论",
            "proposed_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "description": "将方案段落改为方案 A",
                    "content": "- 方案 A",
                },
                {
                    "op": "append",
                    "description": "补充结论",
                    "content": "## 结论\\n同意按方案 A 推进。",
                },
            ],
            "trace_id": "trace-edit-002",
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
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
        },
    )
    assert started.status_code == 201, started.text
    started_body = started.json()["data"]
    assert started_body["status"] == "running"
    assert started_body["executor"] == "desktop_openclaw"
    assert started_body["execution_mode"] == "desktop_agent"
    assert started_body["requested_operations"][0]["op"] == "replace_block"
    execution_id = started_body["execution_id"]

    appended = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "event_type": "snapshot_loaded",
            "level": "info",
            "message": "已载入源文档快照",
            "details": {
                "source_version": "v1",
                "source_content_hash": "sha256:source-001",
            },
        },
    )
    assert appended.status_code == 201, appended.text
    assert appended.json()["data"]["sequence_no"] == 1
    assert appended.json()["data"]["event_type"] == "snapshot_loaded"

    appended_2 = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "event_type": "conflict_detected",
            "level": "warning",
            "message": "保存前检测到文档已被他人修改",
            "details": {
                "observed_version": "v2",
            },
            "operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
        },
    )
    assert appended_2.status_code == 201, appended_2.text
    assert appended_2.json()["data"]["sequence_no"] == 2
    assert appended_2.json()["data"]["level"] == "warning"

    finished = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "status": "conflicted",
            "result_version": "v2",
            "result_content_hash": "sha256:target-002",
            "result_summary": "保存前检测到文档已被他人修改",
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
    assert finished.status_code == 200, finished.text
    finished_body = finished.json()["data"]
    assert finished_body["session"]["status"] == "conflicted"
    assert finished_body["session"]["result_resource"]["resource_id"] == "doc-draft-001"
    assert finished_body["execution"]["status"] == "conflicted"
    assert finished_body["execution"]["result_resource"]["title"] == "需求评审 - OpenClaw 修订稿"
    assert finished_body["execution"]["finished_at"] is not None

    timeline = client.get(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert timeline.status_code == 200, timeline.text
    timeline_body = timeline.json()["data"]
    assert timeline_body["session"]["status"] == "conflicted"
    assert timeline_body["session"]["result_resource"]["resource_id"] == "doc-draft-001"
    assert len(timeline_body["executions"]) == 1
    assert timeline_body["executions"][0]["execution_id"] == execution_id
    assert timeline_body["executions"][0]["events"][0]["event_type"] == "snapshot_loaded"
    assert timeline_body["executions"][0]["events"][1]["event_type"] == "conflict_detected"


def test_docs_edit_execution_handoff_and_public_executor_flow():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容\\n\\n- 背景\\n- 方案",
            "change_request": "把方案改成方案 A，并追加结论",
            "proposed_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "description": "将方案段落改为方案 A",
                    "content": "- 方案 A",
                }
            ],
            "trace_id": "trace-edit-003",
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "cool_app",
            "executor_ref": "cool-app-run-001",
            "requested_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
            "trace_id": "trace-exec-002",
        },
    )
    assert started.status_code == 201, started.text
    execution_id = started.json()["data"]["execution_id"]

    handoff = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "handoff_mode": "dingtalk_cool_app",
            "ttl_seconds": 900,
        },
    )
    assert handoff.status_code == 201, handoff.text
    handoff_body = handoff.json()["data"]
    assert handoff_body["execution_id"] == execution_id
    assert handoff_body["edit_session_id"] == edit_session_id
    assert handoff_body["handoff_mode"] == "dingtalk_cool_app"
    assert handoff_body["token"]
    assert handoff_body["expires_at"] is not None
    assert handoff_body["manifest_url"].endswith("/api/v1/dingtalk/docs/cool-app/manifest.json")
    assert handoff_body["view_url"].startswith("http://testserver/api/v1/dingtalk/docs/cool-app/view.html")
    assert handoff_body["script_service_url"].startswith(
        "http://testserver/api/v1/dingtalk/docs/cool-app/script-service.html"
    )
    assert handoff_body["launch_token"]
    assert "launch_token=" in handoff_body["launch_url"]
    assert handoff_body["debug_view_url"] == handoff_body["launch_url"]

    exchange = client.post(
        "/api/v1/dingtalk/docs/cool-app/launches/exchange",
        json={
            "launch_token": handoff_body["launch_token"],
        },
    )
    assert exchange.status_code == 200, exchange.text
    exchange_body = exchange.json()["data"]
    assert exchange_body["handoff_id"] == handoff_body["handoff_id"]
    assert exchange_body["execution_id"] == execution_id
    assert exchange_body["token"] == handoff_body["token"]
    assert exchange_body["fetch_url"].endswith(f"/api/v1/dingtalk/docs/executor/executions/{execution_id}")
    assert exchange_body["finish_url"].endswith(f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/finish")
    assert exchange_body["run_url"].endswith(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/run-workbook-openapi"
    )

    executor_headers = {"Authorization": f"Bearer {handoff_body['token']}"}

    context = client.get(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}",
        headers=executor_headers,
    )
    assert context.status_code == 200, context.text
    context_body = context.json()["data"]
    assert context_body["session"]["edit_session_id"] == edit_session_id
    assert context_body["execution"]["execution_id"] == execution_id
    assert context_body["execution"]["executor"] == "dingtalk_cool_app"

    event = client.post(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/events",
        headers=executor_headers,
        json={
            "event_type": "apply_operation",
            "level": "info",
            "message": "cool app 正在应用替换操作",
            "details": {"step": 1},
            "operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
        },
    )
    assert event.status_code == 201, event.text
    assert event.json()["data"]["sequence_no"] == 1

    finish = client.post(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/finish",
        headers=executor_headers,
        json={
            "status": "applied",
            "result_version": "v2",
            "result_content_hash": "sha256:target-003",
            "result_summary": "cool app 已完成文档修改",
            "applied_operations": [
                {
                    "op": "replace_block",
                    "selector": "方案",
                    "content": "- 方案 A",
                }
            ],
            "result_resource": {
                "resource_id": "doc-001",
                "resource_type": "dingtalk_doc",
                "workspace_id": "workspace-001",
                "title": "需求评审",
                "url": "https://example.test/doc-001",
            },
        },
    )
    assert finish.status_code == 200, finish.text
    finish_body = finish.json()["data"]
    assert finish_body["session"]["status"] == "applied"
    assert finish_body["execution"]["status"] == "applied"

    timeline = client.get(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert timeline.status_code == 200, timeline.text
    timeline_body = timeline.json()["data"]
    assert timeline_body["executions"][0]["events"][0]["event_type"] == "apply_operation"
    assert timeline_body["executions"][0]["status"] == "applied"


def test_docs_edit_session_preserves_workbook_operation_fields():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求清单",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-001",
            "source_content": '{"sheets":["需求清单"]}',
            "change_request": "追加两行并更新状态",
            "proposed_operations": [
                {
                    "op": "append_rows",
                    "sheet": "需求清单",
                    "header": ["任务", "负责人", "状态"],
                    "rows": [
                        ["整理接口文档", "张三", "待开始"],
                        ["补充测试用例", "李四", "进行中"],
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
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()["data"]
    assert created_body["content_format"] == "dingtalk_workbook"
    assert created_body["proposed_operations"][0]["sheet"] == "需求清单"
    assert created_body["proposed_operations"][0]["rows"][0] == ["整理接口文档", "张三", "待开始"]
    assert created_body["proposed_operations"][1]["range"] == "B2:C3"
    assert created_body["proposed_operations"][1]["expected_values"][1] == ["李四", "待确认"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{created_body['edit_session_id']}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "dingtalk_cool_app",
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
        },
    )
    assert started.status_code == 201, started.text
    started_body = started.json()["data"]
    assert started_body["requested_operations"][0]["sheet"] == "需求清单"
    assert started_body["requested_operations"][0]["range"] == "B2:C3"


def test_docs_edit_execution_workbook_openapi_applies_operations_server_side():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    class FakeWorkbookDingtalkClient:
        def __init__(self):
            self.calls: list[tuple] = []

        def get_app_access_token(self):
            self.calls.append(("get_app_access_token",))
            return "app-token-001"

        def list_workbook_sheets(self, *, workbook_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("list_workbook_sheets", workbook_id, operator_id, app_access_token))
            return {"value": [{"id": "sheet-001", "name": "需求清单"}]}

        def get_workbook_sheet(self, *, workbook_id: str, sheet_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("get_workbook_sheet", workbook_id, sheet_id, operator_id, app_access_token))
            return {
                "id": "sheet-001",
                "name": "需求清单",
                "lastNonEmptyRow": 3,
                "lastNonEmptyColumn": 3,
                "rowCount": 100,
                "columnCount": 10,
            }

        def get_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            select: list[str] | None = None,
        ):
            self.calls.append(("get_workbook_range", workbook_id, sheet_id, range_address, tuple(select or ())))
            if range_address == "A1:C1":
                return {"values": [["任务", "负责人", "状态"]]}
            if range_address == "B2:C3":
                return {"values": [["张三", "待开始"], ["李四", "待确认"]]}
            raise AssertionError(f"unexpected range: {range_address}")

        def insert_workbook_rows(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            operator_id: str,
            app_access_token: str,
            row: int,
            row_count: int,
        ):
            self.calls.append(("insert_workbook_rows", workbook_id, sheet_id, row, row_count))
            return {}

        def update_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            values: list[list[str]],
        ):
            self.calls.append(("update_workbook_range", workbook_id, sheet_id, range_address, values))
            return {}

    workbook_client = FakeWorkbookDingtalkClient()
    client.app.state.dingtalk_client = workbook_client

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求清单",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-002",
            "source_content": '{"sheets":["需求清单"]}',
            "change_request": "追加两行并更新状态",
            "proposed_operations": [
                {
                    "op": "append_rows",
                    "sheet": "需求清单",
                    "header": ["任务", "负责人", "状态"],
                    "rows": [
                        ["整理接口文档", "张三", "待开始"],
                        ["补充测试用例", "李四", "进行中"],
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
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_gateway",
            "execution_mode": "dingtalk_workbook_openapi",
            "requested_operations": [
                {
                    "op": "append_rows",
                    "sheet": "需求清单",
                    "header": ["任务", "负责人", "状态"],
                    "rows": [
                        ["整理接口文档", "张三", "待开始"],
                        ["补充测试用例", "李四", "进行中"],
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
            "trace_id": "trace-workbook-openapi-001",
        },
    )
    assert started.status_code == 201, started.text
    started_body = started.json()["data"]
    assert started_body["status"] == "applied"
    assert started_body["execution_mode"] == "dingtalk_workbook_openapi"
    assert started_body["applied_operations"][0]["op"] == "append_rows"
    assert started_body["applied_operations"][1]["op"] == "replace_range_values"
    assert ("insert_workbook_rows", "workbook-001", "sheet-001", 4, 2) in workbook_client.calls
    assert (
        "update_workbook_range",
        "workbook-001",
        "sheet-001",
        "A4:C5",
        [["整理接口文档", "张三", "待开始"], ["补充测试用例", "李四", "进行中"]],
    ) in workbook_client.calls
    assert (
        "update_workbook_range",
        "workbook-001",
        "sheet-001",
        "B2:C3",
        [["张三", "已完成"], ["李四", "进行中"]],
    ) in workbook_client.calls

    timeline = client.get(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert timeline.status_code == 200, timeline.text
    timeline_body = timeline.json()["data"]
    assert timeline_body["session"]["status"] == "applied"
    assert timeline_body["executions"][0]["status"] == "applied"
    assert timeline_body["executions"][0]["events"][0]["event_type"] == "execution_context_loaded"
    assert timeline_body["executions"][0]["events"][-1]["event_type"] == "operation_applied"


def test_docs_edit_execution_workbook_openapi_marks_conflict_when_range_is_stale():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    class FakeWorkbookDingtalkClient:
        def __init__(self):
            self.calls: list[tuple] = []

        def get_app_access_token(self):
            self.calls.append(("get_app_access_token",))
            return "app-token-001"

        def list_workbook_sheets(self, *, workbook_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("list_workbook_sheets", workbook_id))
            return {"value": [{"id": "sheet-001", "name": "需求清单"}]}

        def get_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            select: list[str] | None = None,
        ):
            self.calls.append(("get_workbook_range", range_address))
            if range_address == "B2:C3":
                return {"values": [["张三", "进行中"], ["李四", "待确认"]]}
            raise AssertionError(f"unexpected range: {range_address}")

        def update_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            values: list[list[str]],
        ):
            self.calls.append(("update_workbook_range", range_address, values))
            return {}

    workbook_client = FakeWorkbookDingtalkClient()
    client.app.state.dingtalk_client = workbook_client

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求清单",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-003",
            "source_content": '{"sheets":["需求清单"]}',
            "change_request": "更新状态范围",
            "proposed_operations": [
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
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_gateway",
            "execution_mode": "dingtalk_workbook_openapi",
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
            "trace_id": "trace-workbook-openapi-002",
        },
    )
    assert started.status_code == 201, started.text
    started_body = started.json()["data"]
    assert started_body["status"] == "conflicted"
    assert started_body["conflict_reason"] == "stale_values"
    assert not any(call[0] == "update_workbook_range" for call in workbook_client.calls)

    timeline = client.get(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert timeline.status_code == 200, timeline.text
    timeline_body = timeline.json()["data"]
    assert timeline_body["session"]["status"] == "conflicted"
    assert timeline_body["executions"][0]["events"][-1]["event_type"] == "conflict_detected"


def test_docs_cool_app_manifest_and_assets_routes(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True, exist_ok=True)
    (dist_path / "view.html").write_text(
        "<html><body><script type=\"module\" src=\"/api/v1/dingtalk/docs/cool-app/assets/view.js\"></script></body></html>",
        encoding="utf-8",
    )
    (dist_path / "script-service.html").write_text(
        (
            "<html><head><script>"
            "window.__OPENCLAW_SCRIPT_FUNCTIONS_URL__ = '__OPENCLAW_SCRIPT_FUNCTIONS_ASSET__'"
            "</script></head><body><script type=\"module\" src=\"/api/v1/dingtalk/docs/cool-app/assets/script.js\"></script></body></html>"
        ),
        encoding="utf-8",
    )
    (assets_path / "view.js").write_text("console.log('view')\n", encoding="utf-8")
    (assets_path / "openclaw-script-functions-classic.js").write_text(
        "console.log('functions')\n",
        encoding="utf-8",
    )
    client = _client({"docs_cool_app_dist_path": str(dist_path)})

    manifest = client.get("/api/v1/dingtalk/docs/cool-app/manifest.json")
    assert manifest.status_code == 200, manifest.text
    assert manifest.headers["cache-control"] == "no-store"
    manifest_body = manifest.json()
    assert (
        manifest_body["workbook"]["scriptService"]["url"]
        == "http://testserver/api/v1/dingtalk/docs/cool-app/script-service.html"
    )
    assert manifest_body["workbook"]["menus"][0]["name"] == "启动"
    assert manifest_body["workbook"]["menus"][0]["action"]["type"] == "open-side-bar"
    assert (
        manifest_body["workbook"]["menus"][0]["action"]["url"]
        == "http://testserver/api/v1/dingtalk/docs/cool-app/view.html"
    )

    view = client.get("/api/v1/dingtalk/docs/cool-app/view.html")
    assert view.status_code == 200, view.text
    assert view.headers["cache-control"] == "no-store"
    assert "/api/v1/dingtalk/docs/cool-app/assets/view.js" in view.text

    script_service = client.get("/api/v1/dingtalk/docs/cool-app/script-service.html")
    assert script_service.status_code == 200, script_service.text
    assert script_service.headers["cache-control"] == "no-store"
    assert "__OPENCLAW_SCRIPT_FUNCTIONS_ASSET__" not in script_service.text
    assert (
        "http://testserver/api/v1/dingtalk/docs/cool-app/assets/openclaw-script-functions-classic.js"
        in script_service.text
    )

    asset = client.get("/api/v1/dingtalk/docs/cool-app/assets/view.js")
    assert asset.status_code == 200, asset.text
    assert asset.headers["cache-control"] == "no-store"
    assert "console.log('view')" in asset.text


def test_docs_cool_app_manifest_prefers_configured_public_base_url(tmp_path: Path):
    dist_path = tmp_path / "dist"
    assets_path = dist_path / "assets"
    assets_path.mkdir(parents=True, exist_ok=True)
    (dist_path / "view.html").write_text("<html><body>view</body></html>", encoding="utf-8")
    (dist_path / "script-service.html").write_text("<html><body>script</body></html>", encoding="utf-8")
    client = _client(
        {
            "docs_cool_app_dist_path": str(dist_path),
            "base_url": "https://soulstore.ciqtek.com",
        }
    )

    manifest = client.get("/api/v1/dingtalk/docs/cool-app/manifest.json")
    assert manifest.status_code == 200, manifest.text
    manifest_body = manifest.json()

    assert (
        manifest_body["workbook"]["scriptService"]["url"]
        == "https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/script-service.html"
    )
    assert (
        manifest_body["workbook"]["menus"][0]["action"]["url"]
        == "https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html"
    )


def test_docs_cool_app_diagnostics_route_writes_audit_log():
    client = _client()

    response = client.post(
        "/api/v1/dingtalk/docs/cool-app/diagnostics",
        json={
            "stage": "script_service_entry_loaded",
            "window_name": "workbook|app|sidebar|0|1.8.1",
            "details": {
                "script_url": "https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/assets/openclaw-script-functions-classic.js",
            },
        },
    )

    assert response.status_code == 202, response.text
    audit_row = client.app.state.store._conn.execute(
        """
        SELECT action, details_json
        FROM audit_logs
        WHERE action = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        ("docs_cool_app_runtime_diagnostic",),
    ).fetchone()
    assert audit_row is not None
    assert audit_row["action"] == "docs_cool_app_runtime_diagnostic"
    assert "script_service_entry_loaded" in str(audit_row["details_json"])


def test_docs_execution_handoff_prefers_configured_public_base_url():
    client = _client({"base_url": "https://soulstore.ciqtek.com"})
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "doc-001",
            "workspace_id": "workspace-001",
            "resource_name": "需求评审",
            "source_version": "v1",
            "source_content_hash": "sha256:source-001",
            "source_content": "# 原始内容",
            "change_request": "零操作 smoke",
            "proposed_operations": [],
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "cool_app",
            "requested_operations": [],
            "trace_id": "trace-public-base-url-001",
        },
    )
    assert started.status_code == 201, started.text
    execution_id = started.json()["data"]["execution_id"]

    handoff = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        headers={"Authorization": "Bearer test-internal-token"},
        json={"requested_by": "test"},
    )
    assert handoff.status_code == 201, handoff.text
    handoff_body = handoff.json()["data"]

    assert handoff_body["manifest_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["view_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["script_service_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["fetch_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["append_event_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["finish_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["run_url"].startswith("https://soulstore.ciqtek.com/")
    assert handoff_body["launch_url"].startswith("https://soulstore.ciqtek.com/")


def test_docs_edit_execution_handoff_can_run_workbook_openapi_server_side():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    class FakeWorkbookDingtalkClient:
        def __init__(self):
            self.calls: list[tuple] = []

        def get_app_access_token(self):
            self.calls.append(("get_app_access_token",))
            return "app-token-001"

        def list_workbook_sheets(self, *, workbook_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("list_workbook_sheets", workbook_id, operator_id, app_access_token))
            return {"value": [{"id": "sheet-001", "name": "Sheet1"}]}

        def get_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            select: list[str] | None = None,
        ):
            self.calls.append(("get_workbook_range", workbook_id, sheet_id, range_address, tuple(select or ())))
            if range_address == "A1:C2":
                return {"values": [["", "", ""], ["", "", ""]]}
            raise AssertionError(f"unexpected range: {range_address}")

        def update_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            values: list[list[str]],
        ):
            self.calls.append(("update_workbook_range", workbook_id, sheet_id, range_address, values))
            return {}

    workbook_client = FakeWorkbookDingtalkClient()
    client.app.state.dingtalk_client = workbook_client

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-001",
            "workspace_id": "workspace-001",
            "resource_name": "无标题表格(1)",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-004",
            "source_content": '{"sheets":["Sheet1"]}',
            "change_request": "write a minimal workbook smoke payload into A1:C2",
            "proposed_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "dingtalk_cool_app",
            "executor_ref": "cool-app-run-workbook-openapi-001",
            "requested_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
            "trace_id": "trace-exec-cool-app-openapi-001",
        },
    )
    assert started.status_code == 201, started.text
    execution_id = started.json()["data"]["execution_id"]

    handoff = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        headers={"Authorization": "Bearer test-internal-token"},
        json={"handoff_mode": "dingtalk_cool_app", "ttl_seconds": 900},
    )
    assert handoff.status_code == 201, handoff.text
    handoff_body = handoff.json()["data"]

    run_response = client.post(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/run-workbook-openapi",
        headers={"Authorization": f"Bearer {handoff_body['token']}"},
    )
    assert run_response.status_code == 200, run_response.text
    run_body = run_response.json()["data"]
    assert run_body["execution_id"] == execution_id
    assert run_body["status"] == "applied"
    assert run_body["execution_mode"] == "dingtalk_cool_app"
    assert run_body["applied_operations"][0]["range"] == "A1:C2"
    assert (
        "update_workbook_range",
        "workbook-001",
        "sheet-001",
        "A1:C2",
        [["字段", "值", "说明"], ["smoke", "ok", "OpenClaw sidebar write test"]],
    ) in workbook_client.calls


def test_docs_edit_execution_handoff_uses_app_token_and_staff_id_for_workbook_openapi():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    class FakeWorkbookDingtalkClient:
        def __init__(self):
            self.calls: list[tuple] = []

        def get_app_access_token(self):
            self.calls.append(("get_app_access_token",))
            return "app-token-001"

        def list_workbook_sheets(self, *, workbook_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("list_workbook_sheets", workbook_id, operator_id, app_access_token))
            return {"value": [{"id": "sheet-001", "name": "Sheet1"}]}

        def get_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            select: list[str] | None = None,
        ):
            self.calls.append(
                ("get_workbook_range", workbook_id, sheet_id, range_address, operator_id, app_access_token, tuple(select or ()))
            )
            return {"values": [["", "", ""], ["", "", ""]]}

        def update_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            values: list[list[str]],
        ):
            self.calls.append(
                ("update_workbook_range", workbook_id, sheet_id, range_address, operator_id, app_access_token, values)
            )
            return {}

    workbook_client = FakeWorkbookDingtalkClient()
    client.app.state.dingtalk_client = workbook_client

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "dt-user-001",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-001",
            "workspace_id": "workspace-001",
            "resource_name": "无标题表格(1)",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-005",
            "source_content": '{"sheets":["Sheet1"]}',
            "change_request": "write a minimal workbook smoke payload into A1:C2",
            "proposed_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "dingtalk_cool_app",
            "executor_ref": "cool-app-run-workbook-openapi-002",
            "requested_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
            "trace_id": "trace-exec-cool-app-openapi-002",
        },
    )
    assert started.status_code == 201, started.text
    execution_id = started.json()["data"]["execution_id"]

    handoff = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        headers={"Authorization": "Bearer test-internal-token"},
        json={"handoff_mode": "dingtalk_cool_app", "ttl_seconds": 900},
    )
    assert handoff.status_code == 201, handoff.text
    handoff_body = handoff.json()["data"]

    run_response = client.post(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/run-workbook-openapi",
        headers={"Authorization": f"Bearer {handoff_body['token']}"},
    )
    assert run_response.status_code == 200, run_response.text
    run_body = run_response.json()["data"]
    assert run_body["status"] == "applied"
    assert ("get_app_access_token",) in workbook_client.calls
    assert (
        "list_workbook_sheets",
        "workbook-001",
        "dt-user-001",
        "app-token-001",
    ) in workbook_client.calls


def test_docs_edit_execution_handoff_falls_back_to_unionid_resolution_for_workbook_openapi():
    client = _client()
    _grant_docs_authorization(client, capability_set=["docs.overwrite"])

    class FakeWorkbookDingtalkClient:
        def __init__(self):
            self.calls: list[tuple] = []

        def get_app_access_token(self):
            self.calls.append(("get_app_access_token",))
            return "app-token-001"

        def get_userid_by_unionid(self, *, access_token: str, union_id: str):
            self.calls.append(("get_userid_by_unionid", access_token, union_id))
            return "dt-user-002"

        def list_workbook_sheets(self, *, workbook_id: str, operator_id: str, app_access_token: str):
            self.calls.append(("list_workbook_sheets", workbook_id, operator_id, app_access_token))
            return {"value": [{"id": "sheet-001", "name": "Sheet1"}]}

        def get_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            select: list[str] | None = None,
        ):
            self.calls.append(
                ("get_workbook_range", workbook_id, sheet_id, range_address, operator_id, app_access_token, tuple(select or ()))
            )
            return {"values": [["", "", ""], ["", "", ""]]}

        def update_workbook_range(
            self,
            *,
            workbook_id: str,
            sheet_id: str,
            range_address: str,
            operator_id: str,
            app_access_token: str,
            values: list[list[str]],
        ):
            self.calls.append(
                ("update_workbook_range", workbook_id, sheet_id, range_address, operator_id, app_access_token, values)
            )
            return {}

    workbook_client = FakeWorkbookDingtalkClient()
    client.app.state.dingtalk_client = workbook_client

    created = client.post(
        "/api/v1/internal/docs/edit-sessions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-002",
                "corp_id": "dingcorp-001",
            },
            "resource_id": "workbook-002",
            "workspace_id": "workspace-001",
            "resource_name": "无标题表格(2)",
            "content_format": "dingtalk_workbook",
            "source_version": "v1",
            "source_content_hash": "sha256:workbook-source-006",
            "source_content": '{"sheets":["Sheet1"]}',
            "change_request": "write a minimal workbook smoke payload into A1:C2",
            "proposed_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    edit_session_id = created.json()["data"]["edit_session_id"]

    started = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "executor": "dingtalk_cool_app",
            "execution_mode": "dingtalk_cool_app",
            "executor_ref": "cool-app-run-workbook-openapi-003",
            "requested_operations": [
                {
                    "op": "replace_range_values",
                    "sheet": "Sheet1",
                    "range": "A1:C2",
                    "expected_values": [["", "", ""], ["", "", ""]],
                    "values": [
                        ["字段", "值", "说明"],
                        ["smoke", "ok", "OpenClaw sidebar write test"],
                    ],
                }
            ],
            "trace_id": "trace-exec-cool-app-openapi-003",
        },
    )
    assert started.status_code == 201, started.text
    execution_id = started.json()["data"]["execution_id"]

    handoff = client.post(
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        headers={"Authorization": "Bearer test-internal-token"},
        json={"handoff_mode": "dingtalk_cool_app", "ttl_seconds": 900},
    )
    assert handoff.status_code == 201, handoff.text
    handoff_body = handoff.json()["data"]

    run_response = client.post(
        f"/api/v1/dingtalk/docs/executor/executions/{execution_id}/run-workbook-openapi",
        headers={"Authorization": f"Bearer {handoff_body['token']}"},
    )
    assert run_response.status_code == 200, run_response.text
    run_body = run_response.json()["data"]
    assert run_body["status"] == "applied"
    assert ("get_userid_by_unionid", "app-token-001", "union-002") in workbook_client.calls
    assert (
        "list_workbook_sheets",
        "workbook-002",
        "dt-user-002",
        "app-token-001",
    ) in workbook_client.calls

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


class FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")


def _load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _patch_gateway_env_paths(module, tmp_path: Path) -> None:
    module.REPO_ROOT = tmp_path / "repo"
    module.SERVICE_ROOT = module.REPO_ROOT / "services" / "dingtalk-gateway"
    module.REPO_ROOT.mkdir(parents=True, exist_ok=True)
    module.SERVICE_ROOT.mkdir(parents=True, exist_ok=True)


def test_dingtalk_gateway_client_builds_send_message_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk/tools/gateway_client.py", "dingtalk_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"message_id": "out-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.send_message(chat_id="chat-001", text="hello", trace_id="trace-001")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/messages/send"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["conversation_ref"]["chat_id"] == "chat-001"
    assert captured["body"]["text"] == "hello"
    assert captured["body"]["trace_id"] == "trace-001"


def test_dingtalk_gateway_client_builds_send_message_request_with_staff_id():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk/tools/gateway_client.py", "dingtalk_gateway_client_staff_id")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"message_id": "out-002"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.send_message(staff_id="staff-001", text="hello staff", trace_id="trace-002")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/messages/send"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["user_ref"]["staff_id"] == "staff-001"
    assert "conversation_ref" not in captured["body"] or captured["body"]["conversation_ref"] == {}
    assert captured["body"]["text"] == "hello staff"
    assert captured["body"]["trace_id"] == "trace-002"


def test_dingtalk_ops_gateway_client_builds_ack_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py", "dingtalk_ops_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"status": "acknowledged"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.ack_event("evt-001")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/events/evt-001/ack"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_ops_gateway_client_builds_verify_config_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py", "dingtalk_ops_gateway_client_verify")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"token_probe_ok": True}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.verify_config()

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/dingtalk/verify-config"
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_docs_gateway_client_builds_start_auth_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"auth_request_id": "docauthreq-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.start_authorization(
        soul_user_id="user-001",
        capability_set=["docs.read_meta", "docs.overwrite"],
        union_id="union-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/authorizations/start"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["principal_ref"]["soul_user_id"] == "user-001"
    assert captured["body"]["principal_ref"]["union_id"] == "union-001"
    assert captured["body"]["capability_set"] == ["docs.read_meta", "docs.overwrite"]


def test_dingtalk_docs_gateway_client_builds_get_resource_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_resource")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"resource_id": "doc-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.get_resource(
        resource_id="doc-001",
        soul_user_id="user-001",
        staff_id="staff-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/resources/doc-001?soul_user_id=user-001&staff_id=staff-001"
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_ops_gateway_client_reads_gateway_env_aliases_and_files(monkeypatch, tmp_path: Path):
    module = _load_module(REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py", "dingtalk_ops_gateway_client_env")
    _patch_gateway_env_paths(module, tmp_path)
    (module.REPO_ROOT / ".env").write_text(
        "SOULSTORE_DINGTALK_GATEWAY_BASE_URL=http://root.gateway\n"
        "SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN=root-token\n",
        encoding="utf-8",
    )
    (module.SERVICE_ROOT / ".env").write_text(
        "DINGTALK_GATEWAY_INTERNAL_TOKEN=service-token\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://root.gateway"
    assert client.token == "service-token"


def test_dingtalk_ops_gateway_client_prefers_internal_base_url_aliases(monkeypatch, tmp_path: Path):
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py",
        "dingtalk_ops_gateway_client_internal_base_url",
    )
    _patch_gateway_env_paths(module, tmp_path)
    (module.REPO_ROOT / ".env").write_text(
        "SOULSTORE_DINGTALK_GATEWAY_BASE_URL=https://public.gateway\n"
        "SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL=http://internal.gateway\n"
        "SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN=root-token\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://internal.gateway"
    assert client.token == "root-token"


def test_dingtalk_docs_gateway_client_builds_create_folder_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_folder")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"folder": {"resource_id": "folder-001"}}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.create_folder(
        soul_user_id="user-001",
        workspace_id="workspace-001",
        name="周会纪要",
        parent_resource_id="parent-001",
        union_id="union-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/folders"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] == {
        "principal_ref": {
            "soul_user_id": "user-001",
            "union_id": "union-001",
        },
        "workspace_id": "workspace-001",
        "name": "周会纪要",
        "parent_resource_id": "parent-001",
    }


def test_dingtalk_docs_gateway_client_builds_create_edit_session_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_edit_session")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"edit_session_id": "docedit-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.create_edit_session(
        soul_user_id="user-001",
        resource_id="doc-001",
        source_content="# 原始内容",
        workspace_id="workspace-001",
        resource_name="需求评审",
        content_format="dingtalk_workbook",
        source_version="v1",
        source_content_hash="sha256:source-001",
        change_request="把方案改成方案 A，并追加结论",
        union_id="union-001",
        proposed_operations=[
            {
                "op": "append_rows",
                "sheet": "需求清单",
                "header": ["任务", "负责人", "状态"],
                "rows": [["整理接口文档", "张三", "待开始"]],
            },
            {
                "op": "replace_range_values",
                "sheet": "需求清单",
                "range": "B2:C3",
                "expected_values": [["张三", "待开始"], ["李四", "待确认"]],
                "values": [["张三", "已完成"], ["李四", "进行中"]],
            },
        ],
        trace_id="trace-edit-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/edit-sessions"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["principal_ref"]["soul_user_id"] == "user-001"
    assert captured["body"]["resource_id"] == "doc-001"
    assert captured["body"]["workspace_id"] == "workspace-001"
    assert captured["body"]["resource_name"] == "需求评审"
    assert captured["body"]["content_format"] == "dingtalk_workbook"
    assert captured["body"]["source_version"] == "v1"
    assert captured["body"]["proposed_operations"][0]["op"] == "append_rows"
    assert captured["body"]["proposed_operations"][0]["sheet"] == "需求清单"
    assert captured["body"]["proposed_operations"][1]["op"] == "replace_range_values"
    assert captured["body"]["proposed_operations"][1]["range"] == "B2:C3"


def test_dingtalk_docs_gateway_client_builds_get_edit_session_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_get_edit_session")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"edit_session_id": "docedit-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.get_edit_session("docedit-001")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001"
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_docs_gateway_client_builds_submit_edit_result_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_submit_edit_result")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"status": "conflicted"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.submit_edit_result(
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

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/result"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["status"] == "conflicted"
    assert captured["body"]["executor"] == "dingtalk_cool_app"
    assert captured["body"]["result_version"] == "v2"
    assert captured["body"]["conflict_reason"] == "source_version_mismatch"
    assert captured["body"]["applied_operations"][0]["op"] == "replace_block"


def test_dingtalk_docs_gateway_client_builds_start_edit_execution_request():
    captured: dict = {}
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py",
        "dingtalk_docs_gateway_client_start_execution",
    )

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"execution_id": "docexec-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.start_edit_execution(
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

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/executions"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["executor"] == "desktop_openclaw"
    assert captured["body"]["execution_mode"] == "desktop_agent"
    assert captured["body"]["executor_ref"] == "run-001"
    assert captured["body"]["requested_operations"][0]["op"] == "replace_block"
    assert captured["body"]["trace_id"] == "trace-exec-001"


def test_dingtalk_docs_gateway_client_builds_append_execution_event_request():
    captured: dict = {}
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py",
        "dingtalk_docs_gateway_client_append_execution_event",
    )

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"event_id": "docexecevt-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.append_edit_execution_event(
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        event_type="apply_operation",
        level="info",
        message="开始替换方案段落",
        details={"step": 1},
        operations=[
            {
                "op": "replace_block",
                "selector": "方案",
                "content": "- 方案 A",
            }
        ],
    )

    assert response["ok"] is True
    assert (
        captured["url"]
        == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/executions/docexec-001/events"
    )
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["event_type"] == "apply_operation"
    assert captured["body"]["level"] == "info"
    assert captured["body"]["message"] == "开始替换方案段落"
    assert captured["body"]["details"] == {"step": 1}
    assert captured["body"]["operations"][0]["op"] == "replace_block"


def test_dingtalk_docs_gateway_client_builds_issue_execution_handoff_request():
    captured: dict = {}
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py",
        "dingtalk_docs_gateway_client_issue_execution_handoff",
    )

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"handoff_id": "dochandoff-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.issue_edit_execution_handoff(
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        handoff_mode="dingtalk_cool_app",
        ttl_seconds=900,
    )

    assert response["ok"] is True
    assert (
        captured["url"]
        == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/executions/docexec-001/handoff"
    )
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] == {
        "handoff_mode": "dingtalk_cool_app",
        "ttl_seconds": 900,
    }


def test_dingtalk_docs_gateway_client_builds_finish_edit_execution_and_timeline_requests():
    captured: list[dict[str, object]] = {}
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py",
        "dingtalk_docs_gateway_client_finish_execution",
    )

    requests_seen: list[dict[str, object]] = []

    def opener(req):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        requests_seen.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url.endswith("/finish"):
            return FakeResponse({"ok": True, "data": {"status": "applied"}})
        return FakeResponse({"ok": True, "data": {"executions": []}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    finish_response = client.finish_edit_execution(
        edit_session_id="docedit-001",
        execution_id="docexec-001",
        status="applied",
        result_version="v2",
        result_summary="已完成文档替换",
        result_resource={
            "resource_id": "doc-002",
            "resource_type": "document",
            "workspace_id": "workspace-001",
            "title": "需求评审（更新版）",
            "url": "https://example.com/doc-002",
        },
    )
    timeline_response = client.get_edit_timeline("docedit-001")

    assert finish_response["ok"] is True
    assert timeline_response["ok"] is True
    assert requests_seen[0]["url"] == (
        "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/executions/docexec-001/finish"
    )
    assert requests_seen[0]["method"] == "POST"
    assert requests_seen[0]["headers"]["Authorization"] == "Bearer internal-token"
    assert requests_seen[0]["body"]["status"] == "applied"
    assert requests_seen[0]["body"]["result_version"] == "v2"
    assert requests_seen[0]["body"]["result_summary"] == "已完成文档替换"
    assert requests_seen[0]["body"]["result_resource"]["resource_id"] == "doc-002"
    assert requests_seen[1]["url"] == "http://gateway.local/api/v1/internal/docs/edit-sessions/docedit-001/timeline"
    assert requests_seen[1]["method"] == "GET"
    assert requests_seen[1]["headers"]["Authorization"] == "Bearer internal-token"
    assert requests_seen[1]["body"] is None


def test_dingtalk_docs_gateway_client_reads_gateway_env_aliases(monkeypatch, tmp_path: Path):
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_env")
    _patch_gateway_env_paths(module, tmp_path)
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", "http://docs.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", "docs-token")
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://docs.gateway"
    assert client.token == "docs-token"


def test_dingtalk_docs_gateway_client_prefers_internal_base_url_aliases(monkeypatch):
    module = _load_module(
        REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py",
        "dingtalk_docs_gateway_client_internal_base_url",
    )
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", "https://public.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL", "http://internal.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", "docs-token")
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://internal.gateway"
    assert client.token == "docs-token"


def test_dingtalk_gateway_client_reads_gateway_env_aliases(monkeypatch, tmp_path: Path):
    module = _load_module(REPO_ROOT / "skills/dingtalk/tools/gateway_client.py", "dingtalk_gateway_client_env")
    _patch_gateway_env_paths(module, tmp_path)
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", "http://skill.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", "skill-token")
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://skill.gateway"
    assert client.token == "skill-token"


def test_dingtalk_gateway_client_prefers_internal_base_url_aliases(monkeypatch):
    module = _load_module(
        REPO_ROOT / "skills/dingtalk/tools/gateway_client.py",
        "dingtalk_gateway_client_internal_base_url",
    )
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_BASE_URL", "https://public.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL", "http://internal.gateway")
    monkeypatch.setenv("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN", "skill-token")
    monkeypatch.delenv("DINGTALK_GATEWAY_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_BASE_URL", raising=False)
    monkeypatch.delenv("DINGTALK_GATEWAY_INTERNAL_TOKEN", raising=False)

    client = module.GatewayClient(opener=lambda req: FakeResponse({"ok": True}))

    assert client.base_url == "http://internal.gateway"
    assert client.token == "skill-token"

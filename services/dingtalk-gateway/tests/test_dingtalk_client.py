from __future__ import annotations

import io
import json
from urllib.error import HTTPError

from fastapi.testclient import TestClient

from app.main import create_app
from app.config import GatewaySettings
from app.dingtalk_client import DingtalkClient


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def build_http_error(url: str, payload: dict, *, status: int = 400) -> HTTPError:
    return HTTPError(
        url=url,
        code=status,
        msg="Bad Request",
        hdrs=None,
        fp=io.BytesIO(json.dumps(payload).encode("utf-8")),
    )


def test_reply_via_session_webhook_fetches_access_token_and_posts_message():
    captured: list[dict] = []

    def opener(req):
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": json.loads(req.data.decode("utf-8")) if req.data else None,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v1.0/oauth2/accessToken":
            return FakeResponse({"accessToken": "app-token-001"})
        if req.full_url == "https://example.com/session-webhook":
            return FakeResponse({"errcode": 0, "errmsg": "ok"})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.reply_via_session_webhook(
        session_webhook="https://example.com/session-webhook",
        text="pong",
    )

    assert result["errcode"] == 0
    assert result["errmsg"] == "ok"
    assert captured[0]["url"] == "https://api.dingtalk.com/v1.0/oauth2/accessToken"
    assert captured[0]["body"] == {"appKey": "app-key-001", "appSecret": "app-secret-001"}
    assert captured[1]["url"] == "https://example.com/session-webhook"
    lowered_headers = {key.lower(): value for key, value in captured[1]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "app-token-001"
    assert captured[1]["body"]["msgtype"] == "text"
    assert captured[1]["body"]["text"]["content"] == "pong"


def test_reply_via_session_webhook_raises_when_dingtalk_returns_business_error():
    def opener(req):
        if req.full_url == "https://api.dingtalk.com/v1.0/oauth2/accessToken":
            return FakeResponse({"accessToken": "app-token-001"})
        if req.full_url == "https://example.com/session-webhook":
            return FakeResponse({"errcode": 300001, "errmsg": "session 已过期"})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    try:
        client.reply_via_session_webhook(
            session_webhook="https://example.com/session-webhook",
            text="pong",
        )
    except ValueError as exc:
        assert "300001" in str(exc)
        assert "session 已过期" in str(exc)
    else:  # pragma: no cover - defensive fail branch
        raise AssertionError("expected ValueError when session webhook reply returns non-zero errcode")


def test_send_work_notice_fetches_legacy_token_and_posts_asyncsend_v2():
    captured: list[dict] = []

    def opener(req):
        body = None
        if req.data:
            body = json.loads(req.data.decode("utf-8"))
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url == "https://oapi.dingtalk.com/gettoken?appkey=app-key-001&appsecret=app-secret-001":
            return FakeResponse({"access_token": "legacy-token-001"})
        if req.full_url == "https://oapi.dingtalk.com/topapi/message/corpconversation/asyncsend_v2?access_token=legacy-token-001":
            return FakeResponse({"errcode": 0, "task_id": 1001, "request_id": "req-001"})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            agent_id="123456",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.send_work_notice(user_ids=["staff-001"], text="hello work notice")

    assert result["errcode"] == 0
    assert captured[0]["method"] == "GET"
    assert captured[1]["method"] == "POST"
    assert captured[1]["body"]["agent_id"] == 123456
    assert captured[1]["body"]["userid_list"] == "staff-001"
    assert captured[1]["body"]["to_all_user"] is False
    assert captured[1]["body"]["msg"]["msgtype"] == "text"
    assert captured[1]["body"]["msg"]["text"]["content"] == "hello work notice"


def test_send_work_notice_raises_when_dingtalk_returns_business_error():
    def opener(req):
        if req.full_url == "https://oapi.dingtalk.com/gettoken?appkey=app-key-001&appsecret=app-secret-001":
            return FakeResponse({"access_token": "legacy-token-001"})
        if req.full_url == "https://oapi.dingtalk.com/topapi/message/corpconversation/asyncsend_v2?access_token=legacy-token-001":
            return FakeResponse({"errcode": 33012, "errmsg": "user not found"})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            agent_id="123456",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    try:
        client.send_work_notice(user_ids=["missing-user"], text="hello work notice")
    except ValueError as exc:
        assert "33012" in str(exc)
        assert "user not found" in str(exc)
    else:  # pragma: no cover - defensive fail branch
        raise AssertionError("expected ValueError when DingTalk returns non-zero errcode")


def test_get_wiki_node_uses_user_access_token_and_operator_id():
    captured: list[dict] = []

    def opener(req):
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": req.data,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v2.0/wiki/nodes/node-001?operatorId=union-001":
            return FakeResponse({"node": {"nodeId": "node-001", "workspaceId": "workspace-001"}})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.get_wiki_node(
        node_id="node-001",
        operator_id="union-001",
        user_access_token="user-token-001",
    )

    assert result["node"]["nodeId"] == "node-001"
    assert captured[0]["method"] == "GET"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "user-token-001"
    assert captured[0]["body"] is None


def test_create_knowledge_doc_posts_folder_payload_with_user_access_token():
    captured: list[dict] = []

    def opener(req):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v1.0/doc/workspaces/workspace-001/docs":
            return FakeResponse({"workspaceId": "workspace-001", "nodeId": "folder-001", "docKey": "", "url": "https://alidocs.dingtalk.com/i/spaces/workspace-001/nodes/folder-001"})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.create_knowledge_doc(
        workspace_id="workspace-001",
        operator_id="union-001",
        name="周会纪要",
        doc_type="folder",
        parent_node_id="parent-001",
        user_access_token="user-token-001",
    )

    assert result["nodeId"] == "folder-001"
    assert captured[0]["method"] == "POST"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "user-token-001"
    assert captured[0]["body"] == {
        "name": "周会纪要",
        "docType": "folder",
        "operatorId": "union-001",
        "parentNodeId": "parent-001",
    }


def test_list_workbook_sheets_uses_app_access_token_and_operator_id():
    captured: list[dict] = []

    def opener(req):
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": req.data,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v1.0/doc/workbooks/workbook-001/sheets?operatorId=union-001":
            return FakeResponse({"value": [{"id": "sheet-001", "name": "需求清单"}]})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.list_workbook_sheets(
        workbook_id="workbook-001",
        operator_id="union-001",
        app_access_token="app-token-001",
    )

    assert result["value"][0]["id"] == "sheet-001"
    assert captured[0]["method"] == "GET"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "app-token-001"
    assert captured[0]["body"] is None


def test_list_workbook_sheets_surfaces_dingtalk_error_payload():
    def opener(req):
        raise build_http_error(
            req.full_url,
            {
                "code": "invalidRequest.resource.notWorkbook",
                "message": "不支持的文档类型，请检查workbookId。",
            },
        )

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    try:
        client.list_workbook_sheets(
            workbook_id="node-001",
            operator_id="union-001",
            app_access_token="app-token-001",
        )
    except ValueError as exc:
        message = str(exc)
        assert "http_status=400" in message
        assert "invalidRequest.resource.notWorkbook" in message
        assert "不支持的文档类型" in message
    else:  # pragma: no cover - defensive fail branch
        raise AssertionError("expected workbook API errors to surface DingTalk response details")


def test_get_workbook_range_uses_select_query_and_app_access_token():
    captured: list[dict] = []

    def opener(req):
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": req.data,
            }
        )
        if (
            req.full_url
            == "https://api.dingtalk.com/v1.0/doc/workbooks/workbook-001/sheets/sheet-001/ranges/B2%3AC3?select=values&operatorId=union-001"
        ):
            return FakeResponse({"values": [["张三", "待开始"], ["李四", "待确认"]]})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.get_workbook_range(
        workbook_id="workbook-001",
        sheet_id="sheet-001",
        range_address="B2:C3",
        operator_id="union-001",
        app_access_token="app-token-001",
        select=["values"],
    )

    assert result["values"][1] == ["李四", "待确认"]
    assert captured[0]["method"] == "GET"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "app-token-001"


def test_update_workbook_range_puts_values_payload_with_app_access_token():
    captured: list[dict] = []

    def opener(req):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v1.0/doc/workbooks/workbook-001/sheets/sheet-001/ranges/B2%3AC3?operatorId=union-001":
            return FakeResponse({})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.update_workbook_range(
        workbook_id="workbook-001",
        sheet_id="sheet-001",
        range_address="B2:C3",
        operator_id="union-001",
        app_access_token="app-token-001",
        values=[["张三", "已完成"], ["李四", "进行中"]],
    )

    assert result == {}
    assert captured[0]["method"] == "PUT"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "app-token-001"
    assert captured[0]["body"] == {
        "values": [["张三", "已完成"], ["李四", "进行中"]],
    }


def test_insert_workbook_rows_posts_row_and_row_count_with_app_access_token():
    captured: list[dict] = []

    def opener(req):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url == "https://api.dingtalk.com/v1.0/doc/workbooks/workbook-001/sheets/sheet-001/insertRowsBefore?operatorId=union-001":
            return FakeResponse({})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.insert_workbook_rows(
        workbook_id="workbook-001",
        sheet_id="sheet-001",
        operator_id="union-001",
        app_access_token="app-token-001",
        row=4,
        row_count=2,
    )

    assert result == {}
    assert captured[0]["method"] == "POST"
    lowered_headers = {key.lower(): value for key, value in captured[0]["headers"].items()}
    assert lowered_headers["x-acs-dingtalk-access-token"] == "app-token-001"
    assert captured[0]["body"] == {"row": 4, "rowCount": 2}


def test_get_userid_by_unionid_uses_legacy_oapi_with_app_access_token():
    captured: list[dict] = []

    def opener(req):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": dict(req.header_items()),
                "body": body,
            }
        )
        if req.full_url == "https://oapi.dingtalk.com/topapi/user/getbyunionid?access_token=app-token-001":
            return FakeResponse({"errcode": 0, "result": {"userid": "dt-user-001"}})
        raise AssertionError(f"unexpected URL: {req.full_url}")

    client = DingtalkClient(
        GatewaySettings.model_construct(
            app_key="app-key-001",
            app_secret="app-secret-001",
            service_name="dingtalk-gateway",
            version="0.1.0",
            database_path=":memory:",
            internal_token="test",
            callback_signing_secret="",
            callback_signing_header="X-Dingtalk-Signature",
        ),
        opener=opener,
    )

    result = client.get_userid_by_unionid(
        access_token="app-token-001",
        union_id="union-001",
    )

    assert result == "dt-user-001"
    assert captured[0]["method"] == "POST"
    assert captured[0]["body"] == {"unionid": "union-001"}


def test_internal_verify_config_reports_token_probe_success(tmp_path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "real-app-key",
            "app_secret": "real-app-secret",
            "agent_id": "",
            "docs_auth_redirect_uri": "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
            "docs_read_meta_scope": "Wiki.Node.Read",
            "docs_create_folder_scope": "Document.WorkspaceDocument.Write",
            "docs_overwrite_scope": "Document.Document.Write",
            "docs_workbook_read_scope": "Document.Workbook.Read",
            "docs_workbook_write_scope": "Document.Workbook.Write",
        }
    )

    class FakeDingtalkClient:
        def get_app_access_token(self):
            return "app-token-verified"

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    response = client.get(
        "/api/v1/internal/dingtalk/verify-config",
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["app_key_present"] is True
    assert body["app_secret_present"] is True
    assert body["agent_id_present"] is False
    assert body["token_probe_ok"] is True
    assert body["work_notice_ready"] is False
    assert body["docs_auth_redirect_uri_present"] is True
    assert body["docs_read_meta_scope_present"] is True
    assert body["docs_create_folder_scope_present"] is True
    assert body["docs_overwrite_scope_present"] is True
    assert body["docs_workbook_read_scope_present"] is True
    assert body["docs_workbook_write_scope_present"] is True
    assert body["docs_auth_ready"] is True


def test_internal_verify_config_reports_missing_credentials(tmp_path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "",
            "app_secret": "",
            "agent_id": "",
        }
    )
    client = TestClient(app)

    response = client.get(
        "/api/v1/internal/dingtalk/verify-config",
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["app_key_present"] is False
    assert body["app_secret_present"] is False
    assert body["agent_id_present"] is False
    assert body["token_probe_ok"] is False
    assert body["work_notice_ready"] is False
    assert body["docs_auth_redirect_uri_present"] is False
    assert body["docs_read_meta_scope_present"] is False
    assert body["docs_create_folder_scope_present"] is False
    assert body["docs_overwrite_scope_present"] is False
    assert body["docs_workbook_read_scope_present"] is False
    assert body["docs_workbook_write_scope_present"] is False
    assert body["docs_auth_ready"] is False

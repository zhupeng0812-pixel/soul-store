from __future__ import annotations

import io
import json
from urllib.error import HTTPError

from fastapi.testclient import TestClient

from app.config import GatewaySettings
from app.dingtalk_client import DingtalkClient
from app.main import create_app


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
    else:  # pragma: no cover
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
    else:  # pragma: no cover
        raise AssertionError("expected ValueError when DingTalk returns non-zero errcode")


def test_internal_verify_config_reports_token_probe_success(tmp_path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "real-app-key",
            "app_secret": "real-app-secret",
            "agent_id": "",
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

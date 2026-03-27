import hashlib
import hmac
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path: Path) -> TestClient:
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
    return TestClient(app)


def test_healthz_reports_service_ready(tmp_path: Path):
    client = _client(tmp_path)

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["service"] == "dingtalk-gateway"
    assert response.json()["storage"] == "ready"
    assert response.json()["dingtalk"]["credentials_present"] is False
    assert response.json()["dingtalk"]["agent_id_present"] is False
    assert response.json()["dingtalk"]["token_probe_ok"] is False
    assert response.json()["dingtalk"]["work_notice_ready"] is False
    assert response.json()["dingtalk"]["docs_auth_redirect_uri_present"] is False
    assert response.json()["dingtalk"]["docs_read_meta_scope_present"] is False
    assert response.json()["dingtalk"]["docs_create_folder_scope_present"] is False
    assert response.json()["dingtalk"]["docs_overwrite_scope_present"] is False
    assert response.json()["dingtalk"]["docs_workbook_read_scope_present"] is False
    assert response.json()["dingtalk"]["docs_workbook_write_scope_present"] is False
    assert response.json()["dingtalk"]["docs_auth_ready"] is False


def test_healthz_reports_dingtalk_readiness_when_client_is_available(tmp_path: Path):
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

    response = client.get("/healthz")

    assert response.status_code == 200
    body = response.json()
    assert body["dingtalk"]["credentials_present"] is True
    assert body["dingtalk"]["agent_id_present"] is False
    assert body["dingtalk"]["token_probe_ok"] is True
    assert body["dingtalk"]["work_notice_ready"] is False
    assert body["dingtalk"]["docs_auth_redirect_uri_present"] is True
    assert body["dingtalk"]["docs_read_meta_scope_present"] is True
    assert body["dingtalk"]["docs_create_folder_scope_present"] is True
    assert body["dingtalk"]["docs_overwrite_scope_present"] is True
    assert body["dingtalk"]["docs_workbook_read_scope_present"] is True
    assert body["dingtalk"]["docs_workbook_write_scope_present"] is True
    assert body["dingtalk"]["docs_auth_ready"] is True
    assert body["dingtalk"]["error_message"] is None


def test_message_callback_is_normalized_and_persisted(tmp_path: Path):
    client = _client(tmp_path)

    response = client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "msg-001",
            "chatId": "chat-001",
            "senderStaffId": "staff-001",
            "senderId": "union-001",
            "senderNick": "Alice",
            "text": {"content": "hello"},
            "createAt": 1760000000000,
        },
    )

    assert response.status_code == 202
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["duplicate"] is False
    assert body["data"]["event"]["source"] == "message"
    assert body["data"]["event"]["event_type"] == "message.received"
    assert body["data"]["event"]["dedupe_key"] == "message:msg-001"

    inbox = client.get(
        "/api/v1/internal/events",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert inbox.status_code == 200
    data = inbox.json()["data"]["items"]
    assert len(data) == 1
    assert data[0]["conversation_ref"]["chat_id"] == "chat-001"
    assert data[0]["user_ref"]["staff_id"] == "staff-001"


def test_message_callback_is_idempotent_by_dedupe_key(tmp_path: Path):
    client = _client(tmp_path)
    payload = {
        "msgId": "msg-dup-001",
        "chatId": "chat-dup-001",
        "senderStaffId": "staff-dup-001",
        "text": {"content": "hello twice"},
    }

    first = client.post("/api/v1/dingtalk/callbacks/messages", json=payload)
    second = client.post("/api/v1/dingtalk/callbacks/messages", json=payload)

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["data"]["event"]["event_id"] == second.json()["data"]["event"]["event_id"]
    assert second.json()["data"]["duplicate"] is True


def test_event_ack_and_replay_change_status(tmp_path: Path):
    client = _client(tmp_path)

    created = client.post(
        "/api/v1/dingtalk/callbacks/events",
        json={
            "eventType": "calendar.updated",
            "eventId": "evt-cal-001",
            "userId": "staff-100",
            "calendarId": "calendar-001",
            "bizData": {"summary": "sync"},
        },
    )
    event_id = created.json()["data"]["event"]["event_id"]

    ack = client.post(
        f"/api/v1/internal/events/{event_id}/ack",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert ack.status_code == 200
    assert ack.json()["data"]["status"] == "acknowledged"

    replay = client.post(
        f"/api/v1/internal/events/{event_id}/replay",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["status"] == "received"


def test_internal_event_endpoints_require_internal_token(tmp_path: Path):
    client = _client(tmp_path)

    response = client.get("/api/v1/internal/events")

    assert response.status_code == 401


def test_callback_signature_is_enforced_when_secret_is_configured(tmp_path: Path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "signing-secret",
            "app_key": "",
            "app_secret": "",
            "agent_id": "",
        }
    )
    client = TestClient(app)
    payload = {
        "msgId": "signed-msg-001",
        "chatId": "signed-chat-001",
        "text": {"content": "signed"},
    }
    raw = json.dumps(payload).encode("utf-8")
    signature = hmac.new(b"signing-secret", raw, hashlib.sha256).hexdigest()

    accepted = client.post(
        "/api/v1/dingtalk/callbacks/messages",
        content=raw,
        headers={"X-Dingtalk-Signature": signature, "Content-Type": "application/json"},
    )
    assert accepted.status_code == 202

    rejected = client.post(
        "/api/v1/dingtalk/callbacks/messages",
        content=raw,
        headers={"X-Dingtalk-Signature": "bad-signature", "Content-Type": "application/json"},
    )
    assert rejected.status_code == 401

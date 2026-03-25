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


def test_message_context_can_be_loaded_after_inbound_callback(tmp_path: Path):
    client = _client(tmp_path)

    ingest = client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "ctx-msg-001",
            "chatId": "chat-ctx-001",
            "senderStaffId": "staff-ctx-001",
            "text": {"content": "context me"},
        },
    )
    assert ingest.status_code == 202

    context = client.get(
        "/api/v1/internal/messages/ctx-msg-001/context",
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert context.status_code == 200
    body = context.json()["data"]
    assert body["message_id"] == "ctx-msg-001"
    assert body["conversation_ref"]["chat_id"] == "chat-ctx-001"
    assert body["direction"] == "inbound"


def test_internal_send_creates_outbound_message_record(tmp_path: Path):
    client = _client(tmp_path)

    response = client.post(
        "/api/v1/internal/messages/send",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "conversation_ref": {"chat_id": "chat-send-001"},
            "text": "hello from skill",
            "trace_id": "trace-send-001",
        },
    )

    assert response.status_code == 201
    body = response.json()["data"]
    assert body["direction"] == "outbound"
    assert body["conversation_ref"]["chat_id"] == "chat-send-001"

    context = client.get(
        f"/api/v1/internal/messages/{body['message_id']}/context",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert context.status_code == 200
    assert context.json()["data"]["body"]["text"] == "hello from skill"


def test_internal_send_uses_work_notice_delivery_when_staff_id_and_agent_id_are_available(tmp_path: Path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "real-app-key",
            "app_secret": "real-app-secret",
            "agent_id": "123456",
        }
    )
    captured: dict = {}

    class FakeDingtalkClient:
        def send_work_notice(self, *, user_ids: list[str], text: str):
            captured["user_ids"] = user_ids
            captured["text"] = text
            return {"errcode": 0, "task_id": 1001}

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    response = client.post(
        "/api/v1/internal/messages/send",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "conversation_ref": {"chat_id": "chat-send-001"},
            "user_ref": {"staff_id": "staff-send-001"},
            "text": "hello from skill",
            "trace_id": "trace-send-001",
        },
    )

    assert response.status_code == 201
    body = response.json()["data"]
    assert body["delivery"]["mode"] == "work_notice"
    assert captured["user_ids"] == ["staff-send-001"]
    assert captured["text"] == "hello from skill"


def test_internal_reply_links_back_to_original_message(tmp_path: Path):
    client = _client(tmp_path)

    client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "parent-msg-001",
            "chatId": "chat-parent-001",
            "senderStaffId": "staff-parent-001",
            "text": {"content": "ping"},
        },
    )

    reply = client.post(
        "/api/v1/internal/messages/reply",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "in_reply_to": "parent-msg-001",
            "text": "pong",
        },
    )

    assert reply.status_code == 201
    body = reply.json()["data"]
    assert body["direction"] == "outbound"
    assert body["in_reply_to"] == "parent-msg-001"
    assert body["conversation_ref"]["chat_id"] == "chat-parent-001"


def test_internal_reply_uses_session_webhook_delivery_when_available(tmp_path: Path):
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
    captured: dict = {}

    class FakeDingtalkClient:
        def reply_via_session_webhook(self, *, session_webhook: str, text: str, staff_id: str | None = None):
            captured["session_webhook"] = session_webhook
            captured["text"] = text
            captured["staff_id"] = staff_id
            return {"ok": True, "delivered_via": "session_webhook"}

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "parent-msg-webhook-001",
            "chatId": "chat-parent-001",
            "senderStaffId": "staff-parent-001",
            "sessionWebhook": "https://example.com/session-webhook",
            "text": {"content": "ping"},
        },
    )

    reply = client.post(
        "/api/v1/internal/messages/reply",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "in_reply_to": "parent-msg-webhook-001",
            "text": "pong",
        },
    )

    assert reply.status_code == 201
    body = reply.json()["data"]
    assert body["delivery"]["mode"] == "session_webhook"
    assert captured["session_webhook"] == "https://example.com/session-webhook"
    assert captured["text"] == "pong"
    assert captured["staff_id"] == "staff-parent-001"


def test_internal_reply_falls_back_to_work_notice_when_session_webhook_is_expired(tmp_path: Path):
    app = create_app(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "real-app-key",
            "app_secret": "real-app-secret",
            "agent_id": "123456",
        }
    )
    captured: dict = {}

    class FakeDingtalkClient:
        def reply_via_session_webhook(self, *, session_webhook: str, text: str, staff_id: str | None = None):
            captured["session_webhook"] = session_webhook
            captured["reply_text"] = text
            captured["reply_staff_id"] = staff_id
            raise ValueError("DingTalk session webhook reply failed: errcode=300001, errmsg=session 已过期")

        def send_work_notice(self, *, user_ids: list[str], text: str):
            captured["work_notice_user_ids"] = user_ids
            captured["work_notice_text"] = text
            return {"errcode": 0, "task_id": 1002}

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "parent-msg-expired-001",
            "chatId": "chat-parent-expired-001",
            "senderStaffId": "staff-parent-001",
            "sessionWebhook": "https://example.com/session-webhook",
            "text": {"content": "ping"},
        },
    )

    reply = client.post(
        "/api/v1/internal/messages/reply",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "in_reply_to": "parent-msg-expired-001",
            "text": "pong fallback",
        },
    )

    assert reply.status_code == 201
    body = reply.json()["data"]
    assert body["delivery"]["mode"] == "work_notice_fallback"
    assert body["delivery"]["fallback_from"] == "session_webhook"
    assert "300001" in body["delivery"]["fallback_reason"]
    assert captured["session_webhook"] == "https://example.com/session-webhook"
    assert captured["work_notice_user_ids"] == ["staff-parent-001"]
    assert captured["work_notice_text"] == "pong fallback"

from __future__ import annotations

import json
from pathlib import Path

from app.config import GatewaySettings
from app.store import GatewayStore


def _settings(tmp_path: Path) -> GatewaySettings:
    return GatewaySettings.from_overrides(
        {
            "database_path": str(tmp_path / "gateway.sqlite3"),
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "stream-app-key",
            "app_secret": "stream-app-secret",
            "agent_id": "123456",
        }
    )


def test_build_open_connection_payload_contains_required_subscriptions(tmp_path: Path):
    from app.stream_worker import build_open_connection_payload

    payload = build_open_connection_payload(_settings(tmp_path), local_ip="10.0.0.8")

    assert payload["clientId"] == "stream-app-key"
    assert payload["clientSecret"] == "stream-app-secret"
    assert payload["localIp"] == "10.0.0.8"
    assert {"topic": "*", "type": "EVENT"} in payload["subscriptions"]
    assert {"topic": "/v1.0/im/bot/messages/get", "type": "CALLBACK"} in payload["subscriptions"]


def test_handle_stream_ping_frame_returns_opaque_ack(tmp_path: Path):
    from app.stream_worker import handle_stream_frame

    store = GatewayStore(str(tmp_path / "gateway.sqlite3"))
    frame = {
        "type": "SYSTEM",
        "headers": {
            "topic": "ping",
            "messageId": "ping-msg-001",
            "contentType": "application/json",
        },
        "data": "{\"opaque\":\"opaque-001\"}",
    }

    result = handle_stream_frame(frame, store)

    assert result.action == "ack"
    assert result.ack["code"] == 200
    assert result.ack["headers"]["messageId"] == "ping-msg-001"
    assert json.loads(result.ack["data"]) == {"opaque": "opaque-001"}


def test_handle_stream_callback_frame_ingests_bot_message_and_returns_callback_ack(tmp_path: Path):
    from app.stream_worker import handle_stream_frame

    store = GatewayStore(str(tmp_path / "gateway.sqlite3"))
    frame = {
        "specVersion": "1.0",
        "type": "CALLBACK",
        "headers": {
            "topic": "/v1.0/im/bot/messages/get",
            "messageId": "callback-msg-001",
            "contentType": "application/json",
        },
        "data": json.dumps(
            {
                "conversationId": "cid-stream-001",
                "msgId": "msg-stream-001",
                "senderStaffId": "staff-stream-001",
                "senderId": "union-stream-001",
                "senderNick": "Alice",
                "threadKey": 1774450019935,
                "sessionWebhook": "https://example.com/session",
                "text": {"content": "hello stream"},
                "msgtype": "text",
            },
            ensure_ascii=False,
        ),
    }

    result = handle_stream_frame(frame, store)
    message = store.get_message_context("msg-stream-001")

    assert result.action == "ack"
    assert result.ack["code"] == 200
    assert json.loads(result.ack["data"]) == {"response": None}
    assert message is not None
    assert message.user_ref.staff_id == "staff-stream-001"
    assert message.conversation_ref.chat_id == "cid-stream-001"
    assert message.conversation_ref.thread_key == "1774450019935"
    assert message.body["text"] == "hello stream"


def test_handle_stream_event_frame_ingests_event_and_returns_event_ack(tmp_path: Path):
    from app.stream_worker import handle_stream_frame

    store = GatewayStore(str(tmp_path / "gateway.sqlite3"))
    frame = {
        "specVersion": "1.0",
        "type": "EVENT",
        "headers": {
            "topic": "*",
            "messageId": "event-msg-001",
            "contentType": "application/json",
            "eventType": "calendar.updated",
            "eventId": "evt-stream-001",
            "eventCorpId": "ding-corp-001",
            "eventBornTime": "1760000000000",
        },
        "data": json.dumps(
            {
                "calendarId": "calendar-stream-001",
                "userId": "staff-stream-001",
                "summary": "sync stream event",
            },
            ensure_ascii=False,
        ),
    }

    result = handle_stream_frame(frame, store)
    event = store.get_event("evt-stream-001")

    assert result.action == "ack"
    assert result.ack["code"] == 200
    assert json.loads(result.ack["data"]) == {"status": "SUCCESS", "message": "success"}
    assert event is not None
    assert event.event_type == "calendar.updated"
    assert event.user_ref.staff_id == "staff-stream-001"
    assert event.resource_ref.resource_id == "calendar-stream-001"

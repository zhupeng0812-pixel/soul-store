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


def test_phase1_message_flow_callback_inbox_ack_replay(tmp_path: Path):
    client = _client(tmp_path)

    created = client.post(
        "/api/v1/dingtalk/callbacks/messages",
        json={
            "msgId": "phase1-msg-001",
            "chatId": "phase1-chat-001",
            "senderStaffId": "phase1-staff-001",
            "text": {"content": "phase1"},
        },
    )
    assert created.status_code == 202
    event_id = created.json()["data"]["event"]["event_id"]

    inbox = client.get(
        "/api/v1/internal/events",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert inbox.status_code == 200
    assert inbox.json()["data"]["items"][0]["event_id"] == event_id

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

    detail = client.get(
        f"/api/v1/internal/events/{event_id}",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert detail.status_code == 200
    audit_actions = [item["action"] for item in detail.json()["data"]["audit_logs"]]
    assert "event_received" in audit_actions
    assert "event_acknowledged" in audit_actions
    assert "event_replayed" in audit_actions

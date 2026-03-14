import pytest

from app.services import bridge_event_handler as handler


def test_extract_assistant_text_reads_text_parts():
    payload = {
        "message": {
            "role": "assistant",
            "content": [
                {"type": "thinking", "thinking": "draft"},
                {"type": "text", "text": "OK"},
            ],
        }
    }

    assert handler._extract_assistant_text(payload) == "OK"


def test_extract_assistant_text_falls_back_to_error_message():
    payload = {
        "message": {
            "role": "assistant",
            "content": [],
            "errorMessage": "Request was aborted.",
        }
    }

    assert (
        handler._extract_assistant_text(payload)
        == "⚠️ Agent failed before reply: Request was aborted."
    )


@pytest.mark.asyncio
async def test_handle_chat_final_persists_error_only_assistant_message(monkeypatch):
    captured: dict[str, object] = {}

    async def fake_persist(instance_id, session_key, content, run_id):
        captured["persist"] = {
            "instance_id": instance_id,
            "session_key": session_key,
            "content": content,
            "run_id": run_id,
        }

    async def fake_publish(instance_id, session_key, event_name, payload):
        captured["publish"] = {
            "instance_id": instance_id,
            "session_key": session_key,
            "event_name": event_name,
            "payload": payload,
        }

    monkeypatch.setattr(handler, "_persist_assistant_message", fake_persist)
    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)

    await handler._handle_chat_final(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "sessionKey": "agent:main:diagnostic-gemini-1773128124",
            "runId": "chat-aborted123",
            "message": {
                "role": "assistant",
                "content": [],
                "errorMessage": "Request was aborted.",
                "stopReason": "aborted",
            },
        },
    )

    assert captured["persist"] == {
        "instance_id": "3a077d99-bc61-4896-ab90-722146f21852",
        "session_key": "diagnostic-gemini-1773128124",
        "content": "⚠️ Agent failed before reply: Request was aborted.",
        "run_id": "chat-aborted123",
    }
    assert captured["publish"] == {
        "instance_id": "3a077d99-bc61-4896-ab90-722146f21852",
        "session_key": "diagnostic-gemini-1773128124",
        "event_name": "chat.message",
        "payload": {
            "content": "⚠️ Agent failed before reply: Request was aborted.",
            "role": "assistant",
            "sessionKey": "diagnostic-gemini-1773128124",
            "runId": "chat-aborted123",
        },
    }

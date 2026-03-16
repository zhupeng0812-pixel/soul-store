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


@pytest.mark.asyncio
async def test_handle_event_publishes_chat_status_for_lifecycle_start(monkeypatch):
    published: list[tuple[str, str, str, dict]] = []

    async def fake_publish(instance_id, session_key, event_name, payload):
        published.append((instance_id, session_key, event_name, payload))

    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)

    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "agent:main:session-observe",
                "runId": "run-status-1",
                "seq": 1,
                "ts": 1700000000000,
                "stream": "lifecycle",
                "data": {"phase": "start"},
            },
        },
    )

    assert published == [
        (
            "3a077d99-bc61-4896-ab90-722146f21852",
            "session-observe",
            "chat.status",
            {
                "instanceId": "3a077d99-bc61-4896-ab90-722146f21852",
                "sessionKey": "session-observe",
                "runId": "run-status-1",
                "phase": "start",
                "source": "lifecycle",
                "rawPhase": "start",
                "isError": False,
                "seq": 1,
                "ts": 1700000000000,
            },
        )
    ]


@pytest.mark.asyncio
async def test_handle_event_publishes_chat_tool_and_status(monkeypatch):
    published: list[tuple[str, str, str, dict]] = []

    async def fake_publish(instance_id, session_key, event_name, payload):
        published.append((instance_id, session_key, event_name, payload))

    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)

    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "session-observe",
                "runId": "run-tool-1",
                "seq": 2,
                "ts": 1700000000010,
                "stream": "tool",
                "data": {
                    "phase": "result",
                    "name": "read",
                    "toolCallId": "tool-123",
                    "args": {"path": "MEMORY.md", "apiKey": "secret"},
                    "result": {"content": [{"type": "text", "text": "done"}]},
                },
            },
        },
    )

    assert len(published) == 2
    tool_event = published[0]
    status_event = published[1]

    assert tool_event[2] == "chat.tool"
    assert tool_event[3]["toolCallId"] == "tool-123"
    assert tool_event[3]["toolName"] == "read"
    assert tool_event[3]["args"] == {"path": "MEMORY.md", "apiKey": "<redacted>"}
    assert tool_event[3]["resultSummary"] == "done"

    assert status_event == (
        "3a077d99-bc61-4896-ab90-722146f21852",
        "session-observe",
        "chat.status",
        {
            "instanceId": "3a077d99-bc61-4896-ab90-722146f21852",
            "sessionKey": "session-observe",
            "runId": "run-tool-1",
            "phase": "tool",
            "source": "tool",
            "rawPhase": "result",
            "toolName": "read",
            "isError": False,
            "seq": 2,
            "ts": 1700000000010,
        },
    )


@pytest.mark.asyncio
async def test_handle_chat_delta_publishes_reasoning_when_exposed(monkeypatch):
    published: list[tuple[str, str, str, dict]] = []

    async def fake_publish(instance_id, session_key, event_name, payload):
        published.append((instance_id, session_key, event_name, payload))

    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)

    await handler._handle_chat_delta(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "sessionKey": "session-observe",
            "runId": "run-reasoning-1",
            "seq": 3,
            "ts": 1700000000020,
            "delta": "最终答案",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": "先整理上下文"},
                    {"type": "text", "text": "最终答案"},
                ],
            },
        },
    )

    event_names = [item[2] for item in published]
    assert event_names == ["chat.token", "chat.status", "chat.reasoning"]
    assert published[2][3]["text"] == "先整理上下文"

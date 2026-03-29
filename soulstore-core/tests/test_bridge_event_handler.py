import asyncio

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
async def test_persist_assistant_message_skips_internal_heartbeat_chatter(monkeypatch):
    class ForbiddenAsyncSession:
        async def __aenter__(self):
            raise AssertionError("internal heartbeat chatter should not open a database session")

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(handler, "async_session", lambda: ForbiddenAsyncSession())

    await handler._persist_assistant_message(
        "3a077d99-bc61-4896-ab90-722146f21852",
        "session-heartbeat",
        (
            "我需要先处理heartbeat检查。read工具被全局断路器阻止了，因为之前有30次相同的无进展结果。"
            "根据之前的记录，我知道HEARTBEAT.md文件只包含注释，没有需要处理的任务。"
            "根据指令，当文件只包含注释时，我应该回复HEARTBEAT_OK。"
        ),
        "run-heartbeat",
    )


@pytest.mark.asyncio
async def test_persist_assistant_message_skips_english_internal_heartbeat_chatter(monkeypatch):
    class ForbiddenAsyncSession:
        async def __aenter__(self):
            raise AssertionError("english internal heartbeat chatter should not open a database session")

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(handler, "async_session", lambda: ForbiddenAsyncSession())

    await handler._persist_assistant_message(
        "3a077d99-bc61-4896-ab90-722146f21852",
        "session-heartbeat-en",
        (
            "I'll read the HEARTBEAT.md file to see if there are any tasks that need attention. "
            "The HEARTBEAT.md file is essentially empty - it only contains the template with instructions "
            "to keep it empty to skip heartbeat API calls. There are no actual tasks listed that need attention. "
            "HEARTBEAT_OK"
        ),
        "run-heartbeat-en",
    )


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


@pytest.mark.asyncio
async def test_handle_agent_end_persists_buffered_reply_when_chat_final_missing(monkeypatch):
    persisted: list[dict[str, object]] = []
    published: list[tuple[str, str, str, dict]] = []
    finalized: list[dict[str, object]] = []

    async def fake_persist(instance_id, session_key, content, run_id):
        persisted.append({
            "instance_id": instance_id,
            "session_key": session_key,
            "content": content,
            "run_id": run_id,
        })

    async def fake_publish(instance_id, session_key, event_name, payload):
        published.append((instance_id, session_key, event_name, payload))

    async def fake_finalize(instance_id, payload, *, success, reason):
        finalized.append({
            "instance_id": instance_id,
            "payload": payload,
            "success": success,
            "reason": reason,
        })

    monkeypatch.setattr(handler, "_persist_assistant_message", fake_persist)
    monkeypatch.setattr(handler, "_finalize_agent_run", fake_finalize)
    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)
    monkeypatch.setattr(handler, "MISSING_FINAL_FALLBACK_DELAY_SECONDS", 0)

    for attr_name in (
        "_RUN_CHAT_DELTA_BUFFER",
        "_RUN_ASSISTANT_TEXT_BUFFER",
        "_PENDING_FINAL_MESSAGE_FALLBACKS",
    ):
        value = getattr(handler, attr_name, None)
        if isinstance(value, dict):
            value.clear()

    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "agent:main:session-missing-final",
                "runId": "run-missing-final-1",
                "seq": 7,
                "ts": 1700000000030,
                "stream": "assistant",
                "data": {"text": "这是补偿回复"},
            },
        },
    )
    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "agent:main:session-missing-final",
                "runId": "run-missing-final-1",
                "seq": 8,
                "ts": 1700000000040,
                "stream": "lifecycle",
                "data": {"phase": "end"},
            },
        },
    )
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    assert finalized == [{
        "instance_id": "3a077d99-bc61-4896-ab90-722146f21852",
        "payload": {
            "sessionKey": "agent:main:session-missing-final",
            "runId": "run-missing-final-1",
            "seq": 8,
            "ts": 1700000000040,
            "stream": "lifecycle",
            "data": {"phase": "end"},
        },
        "success": True,
        "reason": "bridge_end_without_usage",
    }]
    assert persisted == [{
        "instance_id": "3a077d99-bc61-4896-ab90-722146f21852",
        "session_key": "session-missing-final",
        "content": "这是补偿回复",
        "run_id": "run-missing-final-1",
    }]
    fallback_events = [item for item in published if item[2] == "chat.message"]
    assert fallback_events == [
        (
            "3a077d99-bc61-4896-ab90-722146f21852",
            "session-missing-final",
            "chat.message",
            {
                "content": "这是补偿回复",
                "role": "assistant",
                "sessionKey": "session-missing-final",
                "runId": "run-missing-final-1",
            },
        )
    ]


@pytest.mark.asyncio
async def test_handle_chat_final_cancels_missing_final_fallback(monkeypatch):
    persisted: list[dict[str, object]] = []
    published: list[tuple[str, str, str, dict]] = []

    async def fake_persist(instance_id, session_key, content, run_id):
        persisted.append({
            "instance_id": instance_id,
            "session_key": session_key,
            "content": content,
            "run_id": run_id,
        })

    async def fake_publish(instance_id, session_key, event_name, payload):
        published.append((instance_id, session_key, event_name, payload))

    async def fake_finalize(*args, **kwargs):
        return None

    monkeypatch.setattr(handler, "_persist_assistant_message", fake_persist)
    monkeypatch.setattr(handler, "_finalize_agent_run", fake_finalize)
    monkeypatch.setattr(handler.sse_manager, "publish", fake_publish)
    monkeypatch.setattr(handler, "MISSING_FINAL_FALLBACK_DELAY_SECONDS", 0.02)

    for attr_name in (
        "_RUN_CHAT_DELTA_BUFFER",
        "_RUN_ASSISTANT_TEXT_BUFFER",
        "_PENDING_FINAL_MESSAGE_FALLBACKS",
    ):
        value = getattr(handler, attr_name, None)
        if isinstance(value, dict):
            value.clear()

    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "session-final-arrives",
                "runId": "run-final-arrives-1",
                "seq": 7,
                "ts": 1700000000030,
                "stream": "assistant",
                "data": {"text": "旧的缓冲内容"},
            },
        },
    )
    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "agent",
            "payload": {
                "sessionKey": "session-final-arrives",
                "runId": "run-final-arrives-1",
                "seq": 8,
                "ts": 1700000000040,
                "stream": "lifecycle",
                "data": {"phase": "end"},
            },
        },
    )
    await handler._handle_event(
        "3a077d99-bc61-4896-ab90-722146f21852",
        {
            "event": "chat",
            "payload": {
                "sessionKey": "session-final-arrives",
                "runId": "run-final-arrives-1",
                "state": "final",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "最终完整回复"}],
                },
            },
        },
    )
    await asyncio.sleep(0.05)

    assert persisted == [{
        "instance_id": "3a077d99-bc61-4896-ab90-722146f21852",
        "session_key": "session-final-arrives",
        "content": "最终完整回复",
        "run_id": "run-final-arrives-1",
    }]
    final_events = [item for item in published if item[2] == "chat.message"]
    assert final_events == [
        (
            "3a077d99-bc61-4896-ab90-722146f21852",
            "session-final-arrives",
            "chat.message",
            {
                "content": "最终完整回复",
                "role": "assistant",
                "sessionKey": "session-final-arrives",
                "runId": "run-final-arrives-1",
            },
        )
    ]

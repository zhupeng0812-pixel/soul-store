"""Bridge 事件处理器 —— 接收 Gateway 返回的帧并持久化。

注册到 BridgeConnectionPool 的 frame_handler，当收到 res/event 帧时
将 assistant 消息写入 ChatMessage 表。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid

from app.db.database import async_session
from app.services import chat_service
from app.services import sse_manager
from app.services import token_governance_service as quota_svc

logger = logging.getLogger(__name__)

AGENT_SESSION_PREFIX = "agent:main:"
TOOL_SUMMARY_CHAR_LIMIT = 600
TOOL_STRING_CHAR_LIMIT = 240
TOOL_COLLECTION_LIMIT = 8
TOOL_MAX_DEPTH = 3
MISSING_FINAL_FALLBACK_DELAY_SECONDS = 2.0
SENSITIVE_TOOL_FIELD_RE = re.compile(
    r"(token|secret|password|authorization|cookie|api[_-]?key|private[_-]?key|access[_-]?key)",
    re.IGNORECASE,
)
_RUN_CHAT_DELTA_BUFFER: dict[tuple[str, str, str], str] = {}
_RUN_ASSISTANT_TEXT_BUFFER: dict[tuple[str, str, str], str] = {}
_PENDING_FINAL_MESSAGE_FALLBACKS: dict[tuple[str, str, str], asyncio.Task[None]] = {}


def _normalize_session_key(key: str) -> str:
    """Strip OpenClaw's agent:main: prefix so session keys match Core's format."""
    if key.startswith(AGENT_SESSION_PREFIX):
        return key[len(AGENT_SESSION_PREFIX):]
    return key


def _extract_error_message(payload: dict) -> str | None:
    """Best-effort extraction of Gateway error text from chat / agent payloads."""
    data = payload.get("data") or {}
    for candidate in (
        payload.get("errorMessage"),
        payload.get("error"),
        data.get("errorMessage"),
        data.get("error"),
        data.get("message"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def _run_buffer_key(instance_id: str, session_key: str, run_id: str | None) -> tuple[str, str, str]:
    return (instance_id, session_key, run_id or "")


def _merge_stream_text(existing: str, incoming: str) -> str:
    if not incoming.strip():
        return existing
    if not existing:
        return incoming
    if incoming.startswith(existing):
        return incoming
    if existing.endswith(incoming):
        return existing

    max_overlap = min(len(existing), len(incoming))
    for overlap in range(max_overlap, 0, -1):
        if existing.endswith(incoming[:overlap]):
            return existing + incoming[overlap:]
    return existing + incoming


def _buffer_chat_delta(instance_id: str, session_key: str, run_id: str | None, delta: str) -> None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    _RUN_CHAT_DELTA_BUFFER[key] = f"{_RUN_CHAT_DELTA_BUFFER.get(key, '')}{delta}"


def _buffer_assistant_text(instance_id: str, session_key: str, run_id: str | None, text: str) -> None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    _RUN_ASSISTANT_TEXT_BUFFER[key] = _merge_stream_text(
        _RUN_ASSISTANT_TEXT_BUFFER.get(key, ""),
        text,
    )


def _get_buffered_fallback_text(
    instance_id: str,
    session_key: str,
    run_id: str | None,
) -> str | None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    candidates = [
        text
        for text in (
            _RUN_CHAT_DELTA_BUFFER.get(key, ""),
            _RUN_ASSISTANT_TEXT_BUFFER.get(key, ""),
        )
        if text
    ]
    if not candidates:
        return None
    return max(candidates, key=len)


def _clear_buffered_fallback_text(instance_id: str, session_key: str, run_id: str | None) -> None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    _RUN_CHAT_DELTA_BUFFER.pop(key, None)
    _RUN_ASSISTANT_TEXT_BUFFER.pop(key, None)


def _cancel_missing_final_fallback(instance_id: str, session_key: str, run_id: str | None) -> None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    task = _PENDING_FINAL_MESSAGE_FALLBACKS.pop(key, None)
    if task:
        task.cancel()


def _schedule_missing_final_fallback(instance_id: str, session_key: str, run_id: str | None) -> None:
    if not _get_buffered_fallback_text(instance_id, session_key, run_id):
        return

    key = _run_buffer_key(instance_id, session_key, run_id)
    _cancel_missing_final_fallback(instance_id, session_key, run_id)
    _PENDING_FINAL_MESSAGE_FALLBACKS[key] = asyncio.create_task(
        _publish_missing_final_fallback(instance_id, session_key, run_id)
    )


async def _publish_missing_final_fallback(
    instance_id: str,
    session_key: str,
    run_id: str | None,
) -> None:
    key = _run_buffer_key(instance_id, session_key, run_id)
    try:
        await asyncio.sleep(MISSING_FINAL_FALLBACK_DELAY_SECONDS)
        text = _get_buffered_fallback_text(instance_id, session_key, run_id)
        if not text:
            return

        logger.warning(
            "[event-handler] chat.final missing after lifecycle end, "
            "publishing buffered reply for instance=%s run=%s len=%s",
            instance_id,
            run_id,
            len(text),
        )
        _clear_buffered_fallback_text(instance_id, session_key, run_id)
        await _persist_assistant_message(instance_id, session_key, text, run_id)
        await sse_manager.publish(instance_id, session_key, "chat.message", {
            "content": text,
            "role": "assistant",
            "sessionKey": session_key,
            "runId": run_id,
        })
    except asyncio.CancelledError:
        return
    finally:
        _PENDING_FINAL_MESSAGE_FALLBACKS.pop(key, None)


def _truncate_text(text: str, limit: int) -> str:
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    return f"{stripped[:limit]}... ({len(stripped)} chars)"


def _iter_message_content(payload: dict):
    message = payload.get("message", {}) or {}
    content = message.get("content", [])
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict):
                yield part


def _extract_assistant_text(payload: dict) -> str:
    """Extract assistant-facing text from chat.final payloads, including error finals."""
    message = payload.get("message", {}) or {}
    content = message.get("content", [])
    text_parts: list[str] = []

    if isinstance(content, str):
        stripped = content.strip()
        if stripped:
            text_parts.append(stripped)
    elif isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            text = str(part.get("text") or "").strip()
            if not text:
                continue
            part_type = str(part.get("type") or "").strip().lower()
            if part_type in ("", "text", "output_text"):
                text_parts.append(text)

    if text_parts:
        return "\n".join(text_parts)

    error_message = str(message.get("errorMessage") or payload.get("errorMessage") or "").strip()
    if error_message:
        return f"⚠️ Agent failed before reply: {error_message}"

    stop_reason = str(message.get("stopReason") or payload.get("stopReason") or "").strip()
    if stop_reason and stop_reason.lower() not in ("", "stop"):
        return f"⚠️ Agent stopped before reply: {stop_reason}"

    return ""


def _extract_reasoning_text(payload: dict) -> str:
    """Extract explicit reasoning/thinking text when the runtime exposes it."""
    message = payload.get("message", {}) or {}
    chunks: list[str] = []

    for candidate in (message.get("thinking"), message.get("reasoning")):
        if isinstance(candidate, str) and candidate.strip():
            chunks.append(candidate.strip())

    for part in _iter_message_content(payload):
        part_type = str(part.get("type") or "").strip().lower()
        if part_type not in {"thinking", "reasoning", "output_reasoning"}:
            continue
        text = (
            part.get("thinking")
            or part.get("reasoning")
            or part.get("text")
            or part.get("content")
            or ""
        )
        if isinstance(text, str) and text.strip():
            chunks.append(text.strip())

    return "\n".join(chunks)


def _sanitize_tool_value(value: object, depth: int = 0):
    if value is None or isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        return _truncate_text(value, TOOL_STRING_CHAR_LIMIT)

    if depth >= TOOL_MAX_DEPTH:
        return "<truncated>"

    if isinstance(value, dict):
        sanitized: dict[str, object] = {}
        items = list(value.items())
        for key, child in items[:TOOL_COLLECTION_LIMIT]:
            key_str = str(key)
            if SENSITIVE_TOOL_FIELD_RE.search(key_str):
                sanitized[key_str] = "<redacted>"
            else:
                sanitized[key_str] = _sanitize_tool_value(child, depth + 1)
        if len(items) > TOOL_COLLECTION_LIMIT:
            sanitized["..."] = f"{len(items) - TOOL_COLLECTION_LIMIT} more keys"
        return sanitized

    if isinstance(value, list):
        sanitized_items = [
            _sanitize_tool_value(child, depth + 1)
            for child in value[:TOOL_COLLECTION_LIMIT]
        ]
        if len(value) > TOOL_COLLECTION_LIMIT:
            sanitized_items.append(f"... {len(value) - TOOL_COLLECTION_LIMIT} more items")
        return sanitized_items

    return _truncate_text(str(value), TOOL_STRING_CHAR_LIMIT)


def _extract_tool_text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return _truncate_text(value, TOOL_SUMMARY_CHAR_LIMIT)

    if not isinstance(value, dict):
        return None

    direct_text = value.get("text")
    if isinstance(direct_text, str) and direct_text.strip():
        return _truncate_text(direct_text, TOOL_SUMMARY_CHAR_LIMIT)

    content = value.get("content")
    if not isinstance(content, list):
        return None

    parts: list[str] = []
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "text":
            continue
        text = item.get("text")
        if isinstance(text, str) and text.strip():
            parts.append(text.strip())

    if not parts:
        return None

    return _truncate_text("\n".join(parts), TOOL_SUMMARY_CHAR_LIMIT)


def _summarize_tool_value(value: object) -> str | None:
    extracted_text = _extract_tool_text(value)
    if extracted_text:
        return extracted_text

    sanitized = _sanitize_tool_value(value)
    if sanitized in (None, "", [], {}):
        return None

    try:
        serialized = json.dumps(sanitized, ensure_ascii=False)
    except TypeError:
        serialized = str(sanitized)
    return _truncate_text(serialized, TOOL_SUMMARY_CHAR_LIMIT)


async def _publish_status(
    instance_id: str,
    session_key: str,
    *,
    run_id: str | None,
    phase: str,
    source: str,
    raw_phase: str | None = None,
    message: str | None = None,
    tool_name: str | None = None,
    is_error: bool | None = None,
    seq: int | None = None,
    ts: int | None = None,
) -> None:
    payload: dict[str, object] = {
        "instanceId": instance_id,
        "sessionKey": session_key,
        "runId": run_id,
        "phase": phase,
        "source": source,
    }
    if raw_phase:
        payload["rawPhase"] = raw_phase
    if message:
        payload["message"] = message
    if tool_name:
        payload["toolName"] = tool_name
    if is_error is not None:
        payload["isError"] = is_error
    if seq is not None:
        payload["seq"] = seq
    if ts is not None:
        payload["ts"] = ts
    await sse_manager.publish(instance_id, session_key, "chat.status", payload)


async def _publish_reasoning(
    instance_id: str,
    session_key: str,
    *,
    run_id: str | None,
    phase: str,
    text: str | None = None,
    delta: str | None = None,
    seq: int | None = None,
    ts: int | None = None,
) -> None:
    payload: dict[str, object] = {
        "instanceId": instance_id,
        "sessionKey": session_key,
        "runId": run_id,
        "phase": phase,
    }
    if text:
        payload["text"] = text
    if delta:
        payload["delta"] = delta
    if seq is not None:
        payload["seq"] = seq
    if ts is not None:
        payload["ts"] = ts
    await sse_manager.publish(instance_id, session_key, "chat.reasoning", payload)


def _extract_assistant_reasoning_event(data: dict) -> tuple[str, str | None, str | None] | None:
    evt_type = str(data.get("evtType") or data.get("type") or "").strip().lower()
    if evt_type in {"thinking_start", "thinking_delta", "thinking_end"}:
        phase = evt_type.removeprefix("thinking_")
        text = data.get("content")
        delta = data.get("delta")
        return (
            phase,
            text if isinstance(text, str) and text.strip() else None,
            delta if isinstance(delta, str) and delta.strip() else None,
        )

    for key in ("thinking", "reasoning"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return ("delta", value.strip(), value.strip())

    return None


async def handle_bridge_frame(instance_id: str, frame: dict) -> None:
    """处理从 bridge-plugin 收到的每一帧。"""
    frame_type = frame.get("type")

    if frame_type == "res":
        await _handle_response(instance_id, frame)
    elif frame_type == "event":
        await _handle_event(instance_id, frame)


async def _handle_response(instance_id: str, frame: dict) -> None:
    """处理 req 的响应帧。

    注意：res 帧只做日志记录和错误处理，不持久化 assistant 消息。
    消息持久化统一由 event 帧 (agent.run.complete / agent.message) 负责，
    避免 event + res 双写导致重复消息。
    """
    request_id = frame.get("id", "")
    ok = frame.get("ok", False)

    if not ok:
        error = frame.get("error", {})
        logger.warning(
            f"[event-handler] error response for {instance_id} "
            f"req={request_id}: {error.get('code')} {error.get('message')}"
        )
        return

    logger.debug(f"[event-handler] ok response for {instance_id} req={request_id}")


async def _handle_event(instance_id: str, frame: dict) -> None:
    """处理 Gateway 推送的 event 帧。

    OpenClaw event 格式:
      event="agent", payload.stream="lifecycle|assistant"
      event="chat",  payload.state="delta|final"
    """
    event_name = frame.get("event", "")
    payload = frame.get("payload") or frame.get("data") or {}

    # SEC-008: token usage reported by soul-bridge llm_output hook
    if event_name == "token.usage":
        await _handle_token_usage(instance_id, payload)

    elif event_name == "chat" and payload.get("state") == "final":
        await _handle_chat_final(instance_id, payload)

    elif event_name == "chat" and payload.get("state") == "delta":
        await _handle_chat_delta(instance_id, payload)

    elif event_name == "chat" and payload.get("state") == "error":
        await _handle_chat_error(instance_id, payload)

    elif event_name == "agent":
        stream = payload.get("stream", "")
        if stream == "lifecycle":
            await _handle_agent_lifecycle(instance_id, payload)
        elif stream == "tool":
            await _handle_agent_tool(instance_id, payload)
        elif stream == "assistant":
            await _handle_agent_assistant(instance_id, payload)

    # Legacy event names for backward compatibility
    elif event_name == "agent.message":
        data = payload
        text = data.get("text") or data.get("content")
        session_key = data.get("sessionKey", "default")
        run_id = data.get("runId")
        if text:
            await _persist_assistant_message(instance_id, session_key, text, run_id)

    elif event_name == "agent.run.complete":
        data = payload
        session_key = data.get("sessionKey", "default")
        run_id = data.get("runId")
        assistant_text = data.get("text") or data.get("result", {}).get("text")
        if assistant_text:
            await _persist_assistant_message(instance_id, session_key, assistant_text, run_id)


async def _handle_chat_final(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw chat event with state=final — persist assistant message."""
    message = payload.get("message", {})
    role = message.get("role", "")
    if role != "assistant":
        return

    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    _cancel_missing_final_fallback(instance_id, session_key, run_id)
    _clear_buffered_fallback_text(instance_id, session_key, run_id)

    text = _extract_assistant_text(payload)
    if not text:
        return

    reasoning_text = _extract_reasoning_text(payload)

    logger.info(
        f"[event-handler] chat.final for {instance_id} "
        f"run={run_id} len={len(text)}"
    )
    if reasoning_text:
        await _publish_reasoning(
            instance_id,
            session_key,
            run_id=run_id,
            phase="final",
            text=reasoning_text,
            seq=payload.get("seq"),
            ts=payload.get("ts"),
        )
    await _persist_assistant_message(instance_id, session_key, text, run_id)
    # 推送完整消息到 SSE
    await sse_manager.publish(instance_id, session_key, "chat.message", {
        "content": text,
        "role": "assistant",
        "sessionKey": session_key,
        "runId": run_id,
    })


async def _handle_chat_delta(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw chat event with state=delta."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    delta = payload.get("delta", "")
    run_id = payload.get("runId")
    seq = payload.get("seq")
    ts = payload.get("ts")

    if delta:
        _buffer_chat_delta(instance_id, session_key, run_id, delta)
        await sse_manager.publish(instance_id, session_key, "chat.token", {
            "delta": delta,
            "sessionKey": session_key,
            "runId": run_id,
            "seq": seq,
            "ts": ts,
        })
        await _publish_status(
            instance_id,
            session_key,
            run_id=run_id,
            phase="answering",
            source="chat",
            raw_phase="delta",
            seq=seq,
            ts=ts,
        )

    reasoning_text = _extract_reasoning_text(payload)
    if reasoning_text:
        await _publish_reasoning(
            instance_id,
            session_key,
            run_id=run_id,
            phase="delta",
            text=reasoning_text,
            delta=reasoning_text,
            seq=seq,
            ts=ts,
        )


async def _handle_chat_error(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw chat event with state=error."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    error_message = _extract_error_message(payload) or "OpenClaw run failed"
    run_id = payload.get("runId")
    seq = payload.get("seq")
    ts = payload.get("ts")
    _cancel_missing_final_fallback(instance_id, session_key, run_id)
    _clear_buffered_fallback_text(instance_id, session_key, run_id)

    logger.warning(
        f"[event-handler] chat.error for {instance_id} run={run_id}: {error_message}"
    )
    await sse_manager.publish(instance_id, session_key, "chat.error", {
        "message": error_message,
        "sessionKey": session_key,
        "runId": run_id,
        "seq": seq,
        "ts": ts,
    })
    await _publish_status(
        instance_id,
        session_key,
        run_id=run_id,
        phase="error",
        source="chat",
        raw_phase="error",
        message=error_message,
        is_error=True,
        seq=seq,
        ts=ts,
    )


async def _handle_agent_lifecycle(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent lifecycle events."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    data = payload.get("data") or {}
    raw_phase = str(data.get("phase") or "").strip()
    seq = payload.get("seq")
    ts = payload.get("ts")

    if raw_phase:
        await _publish_status(
            instance_id,
            session_key,
            run_id=run_id,
            phase=raw_phase,
            source="lifecycle",
            raw_phase=raw_phase,
            message=_extract_error_message({"data": data}) if raw_phase == "error" else None,
            is_error=(raw_phase == "error"),
            seq=seq,
            ts=ts,
        )

    if raw_phase == "end":
        await _handle_agent_run_end(instance_id, payload)
    elif raw_phase == "error":
        await _handle_agent_run_error(instance_id, payload)


async def _handle_agent_tool(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent tool events."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    data = payload.get("data") or {}
    phase = str(data.get("phase") or "").strip() or "update"
    tool_call_id = str(data.get("toolCallId") or "").strip()
    if not tool_call_id:
        return

    tool_name = str(data.get("name") or "tool").strip() or "tool"
    is_error = bool(data.get("isError"))
    args_value = data.get("args")
    result_value = data.get("result")
    partial_result_value = data.get("partialResult")
    meta_value = data.get("meta")
    seq = payload.get("seq")
    ts = payload.get("ts")

    await sse_manager.publish(instance_id, session_key, "chat.tool", {
        "instanceId": instance_id,
        "sessionKey": session_key,
        "runId": run_id,
        "toolCallId": tool_call_id,
        "toolName": tool_name,
        "phase": phase,
        "isError": is_error,
        "args": _sanitize_tool_value(args_value),
        "argsSummary": _summarize_tool_value(args_value),
        "result": _sanitize_tool_value(result_value),
        "partialResult": _sanitize_tool_value(partial_result_value),
        "resultSummary": _summarize_tool_value(result_value or partial_result_value),
        "meta": _sanitize_tool_value(meta_value),
        "seq": seq,
        "ts": ts,
    })
    await _publish_status(
        instance_id,
        session_key,
        run_id=run_id,
        phase="tool",
        source="tool",
        raw_phase=phase,
        tool_name=tool_name,
        is_error=is_error,
        seq=seq,
        ts=ts,
    )


async def _handle_agent_assistant(instance_id: str, payload: dict) -> None:
    """Handle assistant-side agent events for status / explicit reasoning only."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    data = payload.get("data") or {}
    seq = payload.get("seq")
    ts = payload.get("ts")

    if isinstance(data.get("text"), str) and data["text"].strip():
        _buffer_assistant_text(instance_id, session_key, run_id, data["text"])
        await _publish_status(
            instance_id,
            session_key,
            run_id=run_id,
            phase="answering",
            source="assistant",
            raw_phase="assistant",
            seq=seq,
            ts=ts,
        )

    reasoning_event = _extract_assistant_reasoning_event(data)
    if not reasoning_event:
        return

    phase, text, delta = reasoning_event
    await _publish_reasoning(
        instance_id,
        session_key,
        run_id=run_id,
        phase=phase,
        text=text,
        delta=delta,
        seq=seq,
        ts=ts,
    )


async def _handle_token_usage(instance_id: str, payload: dict) -> None:
    """Legacy SEC-008 token hook is disabled; official usage now comes from llm gateway."""
    logger.info(
        "[event-handler] legacy token.usage ignored instance=%s run=%s",
        instance_id,
        payload.get("runId"),
    )


async def _handle_agent_run_end(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent lifecycle phase=end — save agent run record."""
    await _finalize_agent_run(instance_id, payload, success=True, reason="bridge_end_without_usage")
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    _schedule_missing_final_fallback(instance_id, session_key, payload.get("runId"))


async def _handle_agent_run_error(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent lifecycle phase=error — release reservation and record failure."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    _cancel_missing_final_fallback(instance_id, session_key, payload.get("runId"))
    _clear_buffered_fallback_text(instance_id, session_key, payload.get("runId"))
    await _finalize_agent_run(instance_id, payload, success=False, reason="bridge_error_without_usage")


async def _finalize_agent_run(
    instance_id: str,
    payload: dict,
    *,
    success: bool,
    reason: str,
) -> None:
    """Persist agent run completion/error and settle quota reservations."""
    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    data = payload.get("data") or {}
    phase = data.get("phase")

    logger.info(
        f"[event-handler] agent.run.{phase or ('end' if success else 'error')} "
        f"for {instance_id} run={run_id}"
    )

    async with async_session() as db:
        owner_id, _ = await quota_svc.resolve_chat_owner(
            db,
            instance_id=uuid.UUID(instance_id),
            session_key=session_key,
            run_id=run_id,
        )
        await chat_service.save_agent_run(
            db,
            instance_id=uuid.UUID(instance_id),
            session_key=session_key,
            run_id=run_id,
            model=data.get("model"),
            provider=data.get("provider"),
            assistant_text=None,
            success=success and not data.get("isError", False),
            stop_reason=data.get("stopReason") or ("error" if not success else None),
            duration_ms=data.get("durationMs"),
            usage_json=data.get("usage"),
        )
        await quota_svc.release_oldest_matching_reservation(
            db,
            user_id=owner_id,
            source_type="bridge_llm_hook",
            instance_id=uuid.UUID(instance_id),
            session_key=session_key,
            run_id=run_id,
            reason=reason,
        )
        await db.commit()


async def _persist_assistant_message(
    instance_id: str,
    session_key: str,
    content: str,
    run_id: str | None = None,
) -> None:
    if chat_service.is_internal_heartbeat_chatter(content):
        logger.info(
            "[event-handler] skip persisting internal heartbeat chatter "
            "instance=%s session=%s run=%s",
            instance_id,
            session_key,
            run_id,
        )
        return
    try:
        async with async_session() as db:
            owner_id, _ = await quota_svc.resolve_chat_owner(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                run_id=run_id,
            )
            await chat_service.ensure_session(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                owner_id=owner_id,
            )
            await chat_service.create_or_update_message(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                role="assistant",
                content=content,
                run_id=run_id,
            )
            await db.commit()
    except Exception as e:
        logger.error(f"[event-handler] persist failed: {e}")

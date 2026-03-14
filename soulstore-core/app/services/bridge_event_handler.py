"""Bridge 事件处理器 —— 接收 Gateway 返回的帧并持久化。

注册到 BridgeConnectionPool 的 frame_handler，当收到 res/event 帧时
将 assistant 消息写入 ChatMessage 表。
"""
from __future__ import annotations

import logging
import uuid

from app.db.database import async_session
from app.services import chat_service
from app.services import session_registry
from app.services import sse_manager
from app.services import token_governance_service as quota_svc
from app.api.token_usage import record_token_usage

logger = logging.getLogger(__name__)

AGENT_SESSION_PREFIX = "agent:main:"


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
        if request_id:
            async with async_session() as db:
                await quota_svc.release_reservation_by_request_id(
                    db,
                    source_request_id=request_id,
                    reason="bridge_error_response",
                )
                await db.commit()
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
        # 流式 token — 推送到 SSE
        session_key = _normalize_session_key(payload.get("sessionKey", "default"))
        delta = payload.get("delta", "")
        if delta:
            await sse_manager.publish(instance_id, session_key, "chat.token", {
                "delta": delta,
                "sessionKey": session_key,
            })

    elif event_name == "chat" and payload.get("state") == "error":
        session_key = _normalize_session_key(payload.get("sessionKey", "default"))
        error_message = _extract_error_message(payload) or "OpenClaw run failed"
        run_id = payload.get("runId")
        logger.warning(
            f"[event-handler] chat.error for {instance_id} run={run_id}: {error_message}"
        )
        await sse_manager.publish(instance_id, session_key, "chat.error", {
            "message": error_message,
            "sessionKey": session_key,
            "runId": run_id,
        })

    elif event_name == "agent":
        stream = payload.get("stream", "")
        if stream == "lifecycle":
            phase = (payload.get("data") or {}).get("phase")
            if phase == "end":
                await _handle_agent_run_end(instance_id, payload)
            elif phase == "error":
                await _handle_agent_run_error(instance_id, payload)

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

    text = _extract_assistant_text(payload)
    if not text:
        return

    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")

    logger.info(
        f"[event-handler] chat.final for {instance_id} "
        f"run={run_id} len={len(text)}"
    )
    await _persist_assistant_message(instance_id, session_key, text, run_id)
    # 推送完整消息到 SSE
    await sse_manager.publish(instance_id, session_key, "chat.message", {
        "content": text,
        "role": "assistant",
        "sessionKey": session_key,
        "runId": run_id,
    })


async def _handle_token_usage(instance_id: str, payload: dict) -> None:
    """Handle token.usage event from soul-bridge llm_output hook (SEC-008)."""
    usage = payload.get("usage") or {}
    prompt = int(usage.get("inputTokens") or 0)
    completion = int(usage.get("outputTokens") or 0)
    if prompt == 0 and completion == 0:
        return

    session_key = _normalize_session_key(payload.get("sessionKey", "default"))
    run_id = payload.get("runId")
    provider = payload.get("provider")
    model = payload.get("model") or "unknown"

    logger.info(
        f"[event-handler] token.usage for {instance_id} "
        f"model={provider}/{model} in={prompt} out={completion}"
    )

    async with async_session() as db:
        user_id, org_id = await quota_svc.resolve_chat_owner(
            db,
            instance_id=uuid.UUID(instance_id),
            session_key=session_key,
            run_id=run_id,
        )
        try:
            source_event_id = f"llm-hook:{instance_id}:{run_id}" if run_id else None
            await record_token_usage(
                db,
                org_id=org_id,
                instance_id=uuid.UUID(instance_id),
                user_id=user_id,
                run_id=run_id,
                source_event_id=source_event_id,
                provider=provider,
                model=model,
                session_key=session_key,
                source_type="bridge_llm_hook",
                record_status="recorded",
                prompt_tokens=prompt,
                completion_tokens=completion,
                usage_payload_raw=usage,
            )
        except Exception as e:
            logger.warning(f"[event-handler] token.usage record failed: {e}")
        await db.commit()


async def _handle_agent_run_end(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent lifecycle phase=end — save agent run record."""
    await _finalize_agent_run(instance_id, payload, success=True, reason="bridge_end_without_usage")


async def _handle_agent_run_error(instance_id: str, payload: dict) -> None:
    """Handle OpenClaw agent lifecycle phase=error — release reservation and record failure."""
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
        # 写入 Token 用量记录（F7-15集成）
        usage = data.get("usage") or {}
        if isinstance(usage, dict) and (usage.get("inputTokens") or usage.get("promptTokens")):
            prompt = usage.get("inputTokens") or usage.get("promptTokens") or 0
            completion = usage.get("outputTokens") or usage.get("completionTokens") or 0
            user_id, org_id = await quota_svc.resolve_chat_owner(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                run_id=run_id,
            )
            try:
                await record_token_usage(
                    db,
                    org_id=org_id,
                    instance_id=uuid.UUID(instance_id),
                    user_id=user_id,
                    run_id=run_id,
                    source_event_id=f"legacy-bridge:{instance_id}:{run_id}" if run_id else None,
                    provider=data.get("provider"),
                    model=data.get("model") or "unknown",
                    session_key=session_key,
                    source_type="legacy_bridge",
                    record_status="recorded",
                    prompt_tokens=int(prompt),
                    completion_tokens=int(completion),
                    usage_payload_raw=usage,
                )
            except Exception as e:
                logger.warning(f"[event-handler] record_token_usage failed: {e}")
        else:
            user_id, _ = await quota_svc.resolve_chat_owner(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                run_id=run_id,
            )
            await quota_svc.release_oldest_matching_reservation(
                db,
                user_id=user_id,
                source_type="legacy_bridge",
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
            await chat_service.create_message(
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

"""Bridge 事件处理器 —— 接收 Gateway 返回的帧并持久化。

注册到 BridgeConnectionPool 的 frame_handler，当收到 res/event 帧时
将 assistant 消息写入 ChatMessage 表。
"""
from __future__ import annotations

import logging
import uuid

from app.db.database import async_session
from app.services import chat_service

logger = logging.getLogger(__name__)


async def handle_bridge_frame(instance_id: str, frame: dict) -> None:
    """处理从 bridge-plugin 收到的每一帧。"""
    frame_type = frame.get("type")

    if frame_type == "res":
        await _handle_response(instance_id, frame)
    elif frame_type == "event":
        await _handle_event(instance_id, frame)


async def _handle_response(instance_id: str, frame: dict) -> None:
    """处理 req 的响应帧。"""
    request_id = frame.get("id", "")
    ok = frame.get("ok", False)

    if not ok:
        error = frame.get("error", {})
        logger.warning(
            f"[event-handler] error response for {instance_id} "
            f"req={request_id}: {error.get('code')} {error.get('message')}"
        )
        return

    payload = frame.get("payload", {})
    result = payload.get("result", {})
    assistant_text = result.get("text") or result.get("content")

    if assistant_text:
        session_key = result.get("sessionKey") or payload.get("sessionKey") or request_id
        await _persist_assistant_message(instance_id, session_key, assistant_text, request_id)


async def _handle_event(instance_id: str, frame: dict) -> None:
    """处理 Gateway 推送的 event 帧。"""
    event_name = frame.get("event", "")
    data = frame.get("data", {})

    if event_name == "agent.message":
        text = data.get("text") or data.get("content")
        session_key = data.get("sessionKey", "default")
        run_id = data.get("runId")
        if text:
            await _persist_assistant_message(instance_id, session_key, text, run_id)

    elif event_name == "agent.run.complete":
        session_key = data.get("sessionKey", "default")
        run_id = data.get("runId")
        assistant_text = data.get("text") or data.get("result", {}).get("text")
        if assistant_text:
            await _persist_assistant_message(instance_id, session_key, assistant_text, run_id)

        async with async_session() as db:
            await chat_service.save_agent_run(
                db,
                instance_id=uuid.UUID(instance_id),
                session_key=session_key,
                run_id=run_id,
                model=data.get("model"),
                provider=data.get("provider"),
                assistant_text=assistant_text,
                success=data.get("success"),
                stop_reason=data.get("stopReason"),
                duration_ms=data.get("durationMs"),
                usage_json=data.get("usage"),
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

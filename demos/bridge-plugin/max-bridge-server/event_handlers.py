"""
事件处理器

处理来自 claw-bridge 插件的各类事件：
  - 落库持久化
  - 安审（llm_output）
  - SSE 广播给前端
  - 重新生成触发（blocked 时）
"""
from __future__ import annotations

import json
import logging
import time
from typing import Optional, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import AsyncSessionLocal, MessageEvent, AgentRun, AgentEventChunk
from moderation import moderate, ModerationResult
from sse import broadcaster

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════
# 通用：持久化 MessageEvent
# ════════════════════════════════════════════════════════════════════

async def _save_message_event(
    event_type: str,
    session_id: str = "",
    session_key: str = "",
    run_id: Optional[str] = None,
    channel: Optional[str] = None,
    account_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    payload: Optional[dict] = None,
) -> None:
    async with AsyncSessionLocal() as db:
        evt = MessageEvent(
            event_type=event_type,
            session_id=session_id or None,
            session_key=session_key or None,
            run_id=run_id,
            channel=channel,
            account_id=account_id,
            conversation_id=conversation_id,
        )
        if payload:
            evt.set_payload(payload)
        db.add(evt)
        await db.commit()


# ════════════════════════════════════════════════════════════════════
# message_received
# ════════════════════════════════════════════════════════════════════

async def handle_message_received(event: dict) -> None:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")

    await _save_message_event(
        event_type="message_received",
        session_id=session_id,
        session_key=session_key,
        channel=event.get("channel"),
        account_id=event.get("account_id"),
        conversation_id=event.get("conversation_id"),
        payload=event,
    )

    # 广播给前端
    await broadcaster.broadcast({
        "type": "message_received",
        "session_id": session_id,
        "session_key": session_key,
        "from": event.get("from"),
        "content": event.get("content"),
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })

    logger.info(f"[handler] message_received: session_key={session_key!r}")


# ════════════════════════════════════════════════════════════════════
# llm_output（核心：安审 + 落库 + 广播）
# ════════════════════════════════════════════════════════════════════

async def handle_llm_output(event: dict) -> ModerationResult:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")
    run_id = event.get("run_id")
    agent_id = event.get("agent_id")
    provider = event.get("provider")
    model = event.get("model")
    assistant_texts: list[str] = event.get("assistant_texts") or []
    usage = event.get("usage")

    # 1. 安审
    result = await moderate(assistant_texts)

    # 2. 落库 AgentRun
    async with AsyncSessionLocal() as db:
        # 查是否已有同 run_id 记录（agent_event 可能先创建）
        existing = None
        if run_id:
            stmt = select(AgentRun).where(AgentRun.run_id == run_id)
            row = await db.execute(stmt)
            existing = row.scalar_one_or_none()

        if existing:
            existing.session_id = session_id or existing.session_id
            existing.session_key = session_key or existing.session_key
            existing.agent_id = agent_id
            existing.provider = provider
            existing.model = model
            existing.assistant_text = "\n".join(assistant_texts)
            existing.usage = json.dumps(usage, default=str) if usage else None
            existing.blocked = result.blocked
        else:
            run = AgentRun(
                run_id=run_id,
                session_id=session_id or None,
                session_key=session_key or None,
                agent_id=agent_id,
                provider=provider,
                model=model,
                assistant_text="\n".join(assistant_texts),
                usage=json.dumps(usage, default=str) if usage else None,
                blocked=result.blocked,
            )
            db.add(run)
        await db.commit()

    # 3. 落库 MessageEvent
    await _save_message_event(
        event_type="llm_output",
        session_id=session_id,
        session_key=session_key,
        run_id=run_id,
        payload=event,
    )

    # 4. 广播给前端（含安审结果）
    await broadcaster.broadcast({
        "type": "llm_output",
        "session_id": session_id,
        "session_key": session_key,
        "run_id": run_id,
        "model": model,
        "assistant_texts": assistant_texts,
        "blocked": result.blocked,
        "blocked_reason": result.reason,
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })

    # 5. 被拦截时触发重新生成 + 前端撤回
    if result.blocked:
        logger.warning(
            f"[handler] llm_output BLOCKED: session_key={session_key!r} "
            f"run_id={run_id!r} reason={result.reason!r}"
        )
        await _trigger_regeneration_after_block(
            session_id=session_id,
            session_key=session_key,
            run_id=run_id,
            reason=result.reason,
        )

    return result


async def _trigger_regeneration_after_block(
    session_id: str,
    session_key: str,
    run_id: Optional[str],
    reason: Optional[str],
) -> None:
    """
    内容被拦截后：
    1. 通知前端撤回已展示的内容
    2. （可扩展）向 OpenClaw 发送重新生成指令

    当前实现：仅广播撤回事件给前端。
    如需调用 OpenClaw API 触发重新生成，在此处添加 HTTP 调用。
    """
    await broadcaster.broadcast({
        "type": "message_retract",
        "session_id": session_id,
        "session_key": session_key,
        "run_id": run_id,
        "reason": reason or "content_blocked",
        "timestamp": int(time.time() * 1000),
    })
    logger.info(f"[handler] retract broadcast sent for run_id={run_id!r}")


# ════════════════════════════════════════════════════════════════════
# message_sent
# ════════════════════════════════════════════════════════════════════

async def handle_message_sent(event: dict) -> None:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")

    await _save_message_event(
        event_type="message_sent",
        session_id=session_id,
        session_key=session_key,
        channel=event.get("channel"),
        account_id=event.get("account_id"),
        conversation_id=event.get("conversation_id"),
        payload=event,
    )

    await broadcaster.broadcast({
        "type": "message_sent",
        "session_id": session_id,
        "session_key": session_key,
        "to": event.get("to"),
        "success": event.get("success"),
        "error": event.get("error"),
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })


# ════════════════════════════════════════════════════════════════════
# agent_end
# ════════════════════════════════════════════════════════════════════

async def handle_agent_end(event: dict) -> None:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")
    run_id = event.get("run_id")

    # 更新 AgentRun
    async with AsyncSessionLocal() as db:
        existing = None
        if run_id:
            stmt = select(AgentRun).where(AgentRun.run_id == run_id)
            row = await db.execute(stmt)
            existing = row.scalar_one_or_none()

        if existing:
            existing.success = event.get("success")
            existing.stop_reason = event.get("stop_reason")
            existing.duration_ms = event.get("duration_ms")
            existing.message_count = event.get("message_count")
            await db.commit()

    await _save_message_event(
        event_type="agent_end",
        session_id=session_id,
        session_key=session_key,
        run_id=run_id,
        payload=event,
    )

    await broadcaster.broadcast({
        "type": "agent_end",
        "session_id": session_id,
        "session_key": session_key,
        "run_id": run_id,
        "success": event.get("success"),
        "stop_reason": event.get("stop_reason"),
        "duration_ms": event.get("duration_ms"),
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })

    logger.info(
        f"[handler] agent_end: run_id={run_id!r} "
        f"success={event.get('success')} duration={event.get('duration_ms')}ms"
    )


# ════════════════════════════════════════════════════════════════════
# before_tool_call / after_tool_call
# ════════════════════════════════════════════════════════════════════

async def handle_before_tool_call(event: dict) -> None:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")

    await _save_message_event(
        event_type="before_tool_call",
        session_id=session_id,
        session_key=session_key,
        payload=event,
    )
    await broadcaster.broadcast({
        "type": "before_tool_call",
        "session_id": session_id,
        "session_key": session_key,
        "tool_name": event.get("tool_name"),
        "params": event.get("params"),
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })


async def handle_after_tool_call(event: dict) -> None:
    session_id = event.get("session_id", "")
    session_key = event.get("session_key", "")

    await _save_message_event(
        event_type="after_tool_call",
        session_id=session_id,
        session_key=session_key,
        payload=event,
    )
    await broadcaster.broadcast({
        "type": "after_tool_call",
        "session_id": session_id,
        "session_key": session_key,
        "tool_name": event.get("tool_name"),
        "duration_ms": event.get("duration_ms"),
        "error": event.get("error"),
        "timestamp": event.get("timestamp", int(time.time() * 1000)),
    })


# ════════════════════════════════════════════════════════════════════
# agent_event（来自 gateway WS，已由 gateway_ws.py 调用）
# ════════════════════════════════════════════════════════════════════

async def save_agent_event_chunk(
    run_id: Optional[str],
    session_id: str,
    session_key: str,
    stream: Optional[str],
    seq: Optional[int],
    data: Any,
    ts: Optional[int],
) -> None:
    async with AsyncSessionLocal() as db:
        chunk = AgentEventChunk(
            run_id=run_id,
            session_id=session_id or None,
            session_key=session_key or None,
            stream=stream,
            seq=seq,
            data=json.dumps(data, ensure_ascii=False, default=str) if data is not None else None,
            ts=ts,
        )
        db.add(chunk)
        await db.commit()


# ════════════════════════════════════════════════════════════════════
# hot_reload_complete
# ════════════════════════════════════════════════════════════════════

async def handle_hot_reload_complete(event: dict) -> None:
    logger.info("[handler] hot_reload_complete received")
    await broadcaster.broadcast({"type": "hot_reload_complete"})

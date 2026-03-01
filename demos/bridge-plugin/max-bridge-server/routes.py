"""
FastAPI 路由定义

路由：
  POST /openclaw/event          — claw-bridge 插件事件上报（主入口）
  GET  /sse/events              — 前端 SSE 流式订阅
  WS   /ws/events               — 前端 WebSocket 订阅（可选）
  GET  /api/sessions            — 会话列表
  GET  /api/sessions/{key}/runs — 某会话的 Agent Run 列表
  GET  /api/runs/{run_id}/chunks — 某 Run 的流式 chunk 列表
  GET  /health                  — 健康检查
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db, MessageEvent, AgentRun, AgentEventChunk
from event_handlers import (
    handle_message_received,
    handle_llm_output,
    handle_message_sent,
    handle_agent_end,
    handle_before_tool_call,
    handle_after_tool_call,
    handle_hot_reload_complete,
)
from sse import broadcaster

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()


# ════════════════════════════════════════════════════════════════════
# Pydantic 模型
# ════════════════════════════════════════════════════════════════════

class OpenClawEvent(BaseModel):
    """通用事件包（claw-bridge 上报）"""
    type: str
    model_config = {"extra": "allow"}

    def extra_fields(self) -> dict:
        return self.model_dump()


class LlmOutputResponse(BaseModel):
    blocked: bool
    replacement: Optional[str] = None


# ════════════════════════════════════════════════════════════════════
# POST /openclaw/event  — 主事件入口
# ════════════════════════════════════════════════════════════════════

@router.post("/openclaw/event")
async def receive_event(request: Request) -> dict:
    """
    接收来自 claw-bridge 插件的所有事件。

    对于 llm_output 事件，返回安审结果：
      { "blocked": false }
      { "blocked": true, "replacement": "..." }

    其他事件返回 { "ok": true }。
    """
    try:
        event: dict = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="invalid JSON")

    event_type = event.get("type", "")

    # 验证泳道（如果配置了 lane）
    if settings.lane:
        req_lane = request.headers.get("lane", "")
        if req_lane and req_lane != settings.lane:
            logger.debug(f"[route] event from different lane={req_lane!r}, ignoring")
            return {"ok": True}

    logger.debug(f"[route] event received: type={event_type!r}")

    match event_type:
        case "message_received":
            await handle_message_received(event)
            return {"ok": True}

        case "llm_output":
            result = await handle_llm_output(event)
            resp: dict = {"blocked": result.blocked}
            if result.replacement:
                resp["replacement"] = result.replacement
            return resp

        case "message_sent":
            await handle_message_sent(event)
            return {"ok": True}

        case "agent_end":
            await handle_agent_end(event)
            return {"ok": True}

        case "before_tool_call":
            await handle_before_tool_call(event)
            return {"ok": True}

        case "after_tool_call":
            await handle_after_tool_call(event)
            return {"ok": True}

        case "agent_event":
            # gateway_ws.py 主动监听时已处理；插件侧若也上报则在此落库+广播
            from event_handlers import save_agent_event_chunk
            await save_agent_event_chunk(
                run_id=event.get("run_id"),
                session_id=event.get("session_id", ""),
                session_key=event.get("session_key", ""),
                stream=event.get("stream"),
                seq=event.get("seq"),
                data=event.get("data"),
                ts=event.get("timestamp"),
            )
            await broadcaster.broadcast(event)
            return {"ok": True}

        case "heartbeat":
            # 纯心跳，记录即可
            logger.debug(f"[route] heartbeat: session_key={event.get('session_key')!r}")
            return {"ok": True}

        case "hot_reload_complete":
            await handle_hot_reload_complete(event)
            return {"ok": True}

        case _:
            # 未知事件类型，透传广播 + 忽略
            logger.info(f"[route] unknown event type={event_type!r}, broadcasting as-is")
            await broadcaster.broadcast(event)
            return {"ok": True}


# ════════════════════════════════════════════════════════════════════
# GET /sse/events  — 前端 SSE 订阅
# ════════════════════════════════════════════════════════════════════

@router.get("/sse/events")
async def sse_events(request: Request):
    """
    前端通过 SSE 订阅所有实时事件。

    Example (JS):
      const es = new EventSource('/sse/events');
      es.onmessage = (e) => console.log(JSON.parse(e.data));
    """
    if not settings.sse_enabled:
        raise HTTPException(status_code=404, detail="SSE disabled")

    client_id = str(uuid.uuid4())

    async def event_generator():
        async for chunk in broadcaster.stream(client_id):
            if await request.is_disconnected():
                break
            yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ════════════════════════════════════════════════════════════════════
# WS /ws/events  — 前端 WebSocket 订阅（可选，与 SSE 功能等价）
# ════════════════════════════════════════════════════════════════════

@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    """
    前端通过 WebSocket 订阅所有实时事件。

    Example (JS):
      const ws = new WebSocket('ws://localhost:8080/ws/events');
      ws.onmessage = (e) => console.log(JSON.parse(e.data));
    """
    await websocket.accept()
    client_id = str(uuid.uuid4())
    q = broadcaster.add_client(client_id)
    logger.info(f"[ws] client connected: {client_id}")
    try:
        while True:
            try:
                payload = await asyncio.wait_for(q.get(), timeout=30.0)
                await websocket.send_text(payload)
            except asyncio.TimeoutError:
                # 心跳 ping
                await websocket.send_text('{"type":"ping"}')
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        broadcaster.remove_client(client_id)
        logger.info(f"[ws] client disconnected: {client_id}")


# ════════════════════════════════════════════════════════════════════
# API — 查询接口
# ════════════════════════════════════════════════════════════════════

@router.get("/api/sessions")
async def list_sessions(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取最近活跃的会话列表（按 session_key 去重）"""
    stmt = (
        select(
            AgentRun.session_key,
            AgentRun.session_id,
        )
        .where(AgentRun.session_key.isnot(None))
        .group_by(AgentRun.session_key)
        .order_by(desc(AgentRun.created_at))
        .offset(offset)
        .limit(limit)
    )
    rows = await db.execute(stmt)
    sessions = [{"session_key": r.session_key, "session_id": r.session_id} for r in rows]
    return {"sessions": sessions, "offset": offset, "limit": limit}


@router.get("/api/sessions/{session_key}/runs")
async def list_runs(
    session_key: str,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取某会话下的 Agent Run 列表"""
    stmt = (
        select(AgentRun)
        .where(AgentRun.session_key == session_key)
        .order_by(desc(AgentRun.created_at))
        .offset(offset)
        .limit(limit)
    )
    rows = await db.execute(stmt)
    runs = rows.scalars().all()
    return {
        "session_key": session_key,
        "runs": [
            {
                "id": r.id,
                "run_id": r.run_id,
                "model": r.model,
                "provider": r.provider,
                "assistant_text": r.assistant_text,
                "blocked": r.blocked,
                "success": r.success,
                "stop_reason": r.stop_reason,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ],
        "offset": offset,
        "limit": limit,
    }


@router.get("/api/runs/{run_id}/chunks")
async def list_chunks(
    run_id: str,
    limit: int = 200,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取某 Run 的流式 agent_event chunk 列表（按 seq 排序）"""
    stmt = (
        select(AgentEventChunk)
        .where(AgentEventChunk.run_id == run_id)
        .order_by(AgentEventChunk.seq)
        .limit(limit)
    )
    rows = await db.execute(stmt)
    chunks = rows.scalars().all()
    return {
        "run_id": run_id,
        "chunks": [
            {
                "id": c.id,
                "stream": c.stream,
                "seq": c.seq,
                "data": c.data,
                "ts": c.ts,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in chunks
        ],
    }


@router.get("/api/events")
async def list_events(
    session_key: Optional[str] = None,
    event_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取原始事件列表，支持按 session_key / event_type 过滤"""
    stmt = select(MessageEvent).order_by(desc(MessageEvent.created_at))
    if session_key:
        stmt = stmt.where(MessageEvent.session_key == session_key)
    if event_type:
        stmt = stmt.where(MessageEvent.event_type == event_type)
    stmt = stmt.offset(offset).limit(limit)

    rows = await db.execute(stmt)
    events = rows.scalars().all()
    return {
        "events": [
            {
                "id": e.id,
                "type": e.event_type,
                "session_id": e.session_id,
                "session_key": e.session_key,
                "run_id": e.run_id,
                "channel": e.channel,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
        "offset": offset,
        "limit": limit,
    }


# ════════════════════════════════════════════════════════════════════
# GET /health
# ════════════════════════════════════════════════════════════════════

@router.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "timestamp": int(time.time() * 1000),
        "sse_clients": len(broadcaster._clients),
    }

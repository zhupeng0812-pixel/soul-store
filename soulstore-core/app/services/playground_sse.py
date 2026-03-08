"""Playground SSE 推送管理器 —— per-session queue for streaming tokens to the browser.

架构：
- POST /playground/sessions/{id}/send 保存用户消息，启动后台 LLM 调用
- 后台任务将 token 增量通过 publish() 放入队列
- GET /playground/sessions/{id}/stream 订阅 SSE 事件流
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import AsyncIterator

logger = logging.getLogger(__name__)

# key = session_id (str), value = list of subscriber queues
_subscribers: dict[str, list[asyncio.Queue]] = {}


async def subscribe(session_id: str) -> AsyncIterator[str]:
    """Subscribe to SSE events for a playground session."""
    # In test mode, return a single keepalive and close immediately
    if os.environ.get("SOULSTORE_TEST"):
        yield ": keepalive\n\n"
        return

    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    _subscribers.setdefault(session_id, []).append(q)
    logger.debug(f"[playground-sse] subscribed {session_id}")
    try:
        while True:
            try:
                data = await asyncio.wait_for(q.get(), timeout=25)
                if data is None:
                    # End signal
                    break
                yield data
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    finally:
        queues = _subscribers.get(session_id, [])
        if q in queues:
            queues.remove(q)
        if not queues:
            _subscribers.pop(session_id, None)
        logger.debug(f"[playground-sse] unsubscribed {session_id}")


async def publish(session_id: str, event: str, data: dict) -> None:
    """Push an SSE event to all subscribers of a session.

    For critical events (error, done) that carry final state, waits up to 2s
    for a subscriber to appear before giving up, so they are not silently
    dropped if the SSE connection is slightly delayed.
    """
    queues = _subscribers.get(session_id, [])
    if not queues and event in ("error", "done"):
        # Wait up to 2s for the SSE subscriber to connect
        for _ in range(20):
            await asyncio.sleep(0.1)
            queues = _subscribers.get(session_id, [])
            if queues:
                break
    if not queues:
        return
    payload = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
    dead: list[asyncio.Queue] = []
    for q in queues:
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            dead.append(q)
    for q in dead:
        queues.remove(q)


async def close(session_id: str) -> None:
    """Send close signal to all subscribers of a session."""
    queues = _subscribers.get(session_id, [])
    for q in queues:
        try:
            q.put_nowait(None)
        except asyncio.QueueFull:
            pass

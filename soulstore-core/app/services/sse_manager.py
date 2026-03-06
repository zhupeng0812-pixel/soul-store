"""SSE 推送管理器 —— 将 Bridge 收到的消息实时推送给订阅该会话的浏览器客户端。

架构：
- 前端订阅 GET /chat/stream?instance_id=X&session_key=Y，建立 SSE 连接
- Bridge 收到 chat.response / chat.stream 帧后，调用 sse_manager.publish() 推送
- 客户端收到事件后可立即渲染，无需轮询
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncIterator

logger = logging.getLogger(__name__)

# 每个订阅 key = (instance_id, session_key)，值为队列列表
_subscribers: dict[tuple[str, str], list[asyncio.Queue]] = {}


def _key(instance_id: str, session_key: str) -> tuple[str, str]:
    return (instance_id, session_key)


def register(instance_id: str, session_key: str) -> asyncio.Queue:
    """注册 SSE 订阅者并返回该订阅的队列。"""
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    k = _key(instance_id, session_key)
    _subscribers.setdefault(k, []).append(q)
    logger.debug(f"[sse] subscribed {k}")
    return q


def unregister(instance_id: str, session_key: str, q: asyncio.Queue) -> None:
    """注销 SSE 订阅者。"""
    k = _key(instance_id, session_key)
    queues = _subscribers.get(k, [])
    if q in queues:
        queues.remove(q)
    if not queues:
        _subscribers.pop(k, None)
    logger.debug(f"[sse] unsubscribed {k}")


async def stream_queue(instance_id: str, session_key: str, q: asyncio.Queue) -> AsyncIterator[str]:
    """消费指定队列中的 SSE 事件。"""
    try:
        while True:
            try:
                data = await asyncio.wait_for(q.get(), timeout=25)
                if data is None:
                    break
                yield data
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    finally:
        unregister(instance_id, session_key, q)


async def subscribe(instance_id: str, session_key: str) -> AsyncIterator[str]:
    """订阅 SSE 事件流。生成器返回 SSE 格式字符串。"""
    q = register(instance_id, session_key)
    async for chunk in stream_queue(instance_id, session_key, q):
        yield chunk


async def publish(instance_id: str, session_key: str, event: str, data: dict) -> None:
    """向指定会话的所有 SSE 订阅者推送事件。"""
    k = _key(instance_id, session_key)
    queues = _subscribers.get(k, [])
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

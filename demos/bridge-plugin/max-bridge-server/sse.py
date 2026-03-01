"""
SSE（Server-Sent Events）广播器

职责：
  - 维护所有前端 SSE 连接
  - 将事件广播给所有连接的前端客户端
  - 支持按 session_key 过滤（可选）
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import AsyncGenerator, Optional

logger = logging.getLogger(__name__)


class SSEBroadcaster:
    def __init__(self) -> None:
        # client_id → asyncio.Queue
        self._clients: dict[str, asyncio.Queue] = {}

    def add_client(self, client_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=256)
        self._clients[client_id] = q
        logger.info(f"[sse] client connected: {client_id} (total={len(self._clients)})")
        return q

    def remove_client(self, client_id: str) -> None:
        self._clients.pop(client_id, None)
        logger.info(f"[sse] client disconnected: {client_id} (total={len(self._clients)})")

    async def broadcast(self, data: dict, session_key: Optional[str] = None) -> None:
        """
        广播事件给所有连接的前端。
        如果指定 session_key，只发给持有该 session_key 的客户端
        （当前实现广播给全部，session 过滤可由前端自行处理）。
        """
        if not self._clients:
            return
        payload = json.dumps(data, ensure_ascii=False, default=str)
        dead: list[str] = []
        for cid, q in list(self._clients.items()):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                logger.warning(f"[sse] queue full for client {cid}, dropping event")
            except Exception as e:
                logger.warning(f"[sse] error for client {cid}: {e}")
                dead.append(cid)
        for cid in dead:
            self.remove_client(cid)

    async def stream(self, client_id: str) -> AsyncGenerator[str, None]:
        """生成 SSE 数据流（用于 FastAPI StreamingResponse）"""
        q = self.add_client(client_id)
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=30.0)
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    # 心跳保活，防止连接超时断开
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            self.remove_client(client_id)


# 全局单例
broadcaster = SSEBroadcaster()

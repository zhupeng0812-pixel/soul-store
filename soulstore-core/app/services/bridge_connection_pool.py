"""Bridge 连接池 —— 管理所有 bridge-plugin 的 WebSocket 连接。

每个 OpenClaw 实例的 bridge-plugin 通过 WS 连接到 Core，
连接池按 instance_id (= shell_id) 索引，提供发送和事件回调。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Awaitable

from fastapi import WebSocket

logger = logging.getLogger(__name__)

FrameHandler = Callable[[str, dict], Awaitable[None]]


class BridgeConnectionPool:
    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}
        self._frame_handlers: list[FrameHandler] = []
        self._pending_responses: dict[str, asyncio.Future[dict]] = {}

    # ── Connection lifecycle ─────────────────────────────────────

    async def register(self, instance_id: str, ws: WebSocket) -> None:
        old = self._connections.get(instance_id)
        if old:
            logger.warning(f"[pool] replacing existing connection for {instance_id}")
            try:
                await old.close(code=1008, reason="replaced by new connection")
            except Exception:
                pass
        self._connections[instance_id] = ws
        logger.info(f"[pool] registered {instance_id} (total={len(self._connections)})")

    async def unregister(self, instance_id: str, ws: WebSocket | None = None) -> None:
        current = self._connections.get(instance_id)
        if ws is not None and current is not ws:
            return
        self._connections.pop(instance_id, None)
        logger.info(f"[pool] unregistered {instance_id} (total={len(self._connections)})")

    async def close_all(self, reason: str = "service restart") -> None:
        connections = list(self._connections.items())
        self._connections.clear()

        for future in self._pending_responses.values():
            if not future.done():
                future.cancel()
        self._pending_responses.clear()

        if not connections:
            return

        logger.info(f"[pool] closing {len(connections)} bridge connection(s): {reason}")

        async def _close(instance_id: str, ws: WebSocket) -> None:
            try:
                await ws.close(code=1012, reason=reason[:123])
            except Exception as exc:
                logger.debug(f"[pool] close {instance_id} during shutdown failed: {exc}")

        await asyncio.gather(*(_close(instance_id, ws) for instance_id, ws in connections))

    # ── Queries ──────────────────────────────────────────────────

    def is_connected(self, instance_id: str) -> bool:
        return instance_id in self._connections

    def list_connected(self) -> list[str]:
        return list(self._connections.keys())

    # ── Send to instance ─────────────────────────────────────────

    async def send_to_instance(self, instance_id: str, frame: dict) -> bool:
        ws = self._connections.get(instance_id)
        if not ws:
            return False
        try:
            await ws.send_json(frame)
            return True
        except Exception as e:
            logger.warning(f"[pool] send to {instance_id} failed: {e}")
            return False

    async def send_and_wait(
        self,
        instance_id: str,
        frame: dict,
        timeout: float = 60.0,
    ) -> dict | None:
        """Send a req frame and wait for the matching res frame (by id)."""
        request_id = frame.get("id")
        if not request_id:
            return None

        future: asyncio.Future[dict] = asyncio.get_event_loop().create_future()
        self._pending_responses[request_id] = future

        sent = await self.send_to_instance(instance_id, frame)
        if not sent:
            self._pending_responses.pop(request_id, None)
            return None

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"[pool] response timeout for {request_id}")
            return None
        finally:
            self._pending_responses.pop(request_id, None)

    # ── Incoming frame dispatch ──────────────────────────────────

    async def on_frame_received(self, instance_id: str, frame: dict) -> None:
        frame_type = frame.get("type")

        # Resolve pending send_and_wait futures
        if frame_type == "res":
            frame_id = frame.get("id")
            future = self._pending_responses.get(frame_id)  # type: ignore[arg-type]
            if future and not future.done():
                future.set_result(frame)

        for handler in self._frame_handlers:
            try:
                await handler(instance_id, frame)
            except Exception as e:
                logger.error(f"[pool] frame handler error: {e}")

    def add_frame_handler(self, handler: FrameHandler) -> None:
        if handler not in self._frame_handlers:
            self._frame_handlers.append(handler)


# Singleton
bridge_pool = BridgeConnectionPool()

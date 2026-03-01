"""
OpenClaw Gateway WebSocket 客户端

主动连接 OpenClaw Gateway，订阅所有 agent 事件，
将流式数据实时转发给 SSE 广播器和数据库。

连接协议参考：/app/openclaw/docs/gateway/protocol.md
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Optional

import websockets
from websockets.exceptions import ConnectionClosed

from config import get_settings
from sse import broadcaster

logger = logging.getLogger(__name__)
settings = get_settings()

# 导入延迟（避免循环导入）
_db_save_agent_event = None


def _get_db_save():
    global _db_save_agent_event
    if _db_save_agent_event is None:
        from event_handlers import save_agent_event_chunk
        _db_save_agent_event = save_agent_event_chunk
    return _db_save_agent_event


class GatewayWSClient:
    """
    连接到 OpenClaw Gateway 的 WebSocket 客户端。

    角色: operator（operator.admin scopes）
    目的: 监听所有 agent 事件（流式 chunk、工具调用、生命周期）
    """

    def __init__(self) -> None:
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._msg_count = 0
        self._agent_event_count = 0

    async def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("[gateway-ws] client started")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._ws:
            await self._ws.close()
        logger.info("[gateway-ws] client stopped")

    async def _run_loop(self) -> None:
        """断线自动重连循环"""
        while self._running:
            try:
                await self._connect_and_listen()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.warning(f"[gateway-ws] disconnected: {e}, retrying in 5s")
            if self._running:
                await asyncio.sleep(5)

    async def _connect_and_listen(self) -> None:
        url = settings.openclaw_gateway_url
        token = settings.openclaw_gateway_token
        logger.info(f"[gateway-ws] connecting to {url} (token={'yes' if token else 'no'})")

        async with websockets.connect(
            url,
            ping_interval=20,
            ping_timeout=10,
            close_timeout=5,
        ) as ws:
            self._ws = ws
            self._msg_count = 0
            self._agent_event_count = 0
            logger.info(f"[gateway-ws] connected to {url}")

            # 等待服务端 connect.challenge
            challenge_frame = json.loads(await ws.recv())
            if (
                challenge_frame.get("type") == "event"
                and challenge_frame.get("event") == "connect.challenge"
            ):
                logger.info(f"[gateway-ws] received challenge: nonce={challenge_frame.get('payload', {}).get('nonce', '')[:8]}...")

            # 发送 connect 握手
            connect_id = f"bridge-server-{uuid.uuid4().hex[:8]}"
            handshake = {
                "type": "req",
                "id": connect_id,
                "method": "connect",
                "params": {
                    "minProtocol": 3,
                    "maxProtocol": 3,
                    "client": {
                        "id": "bridge-server",
                        "displayName": "Bridge Server",
                        "version": "0.0.1",
                        "platform": "python",
                        "mode": "backend",
                    },
                    "role": "operator",
                    "scopes": ["operator.admin"],
                    "auth": {"token": token} if token else None,
                    "device": {
                        "id": f"bridge-server-{uuid.uuid4().hex}",
                    },
                },
            }
            await ws.send(json.dumps(handshake))
            logger.info(f"[gateway-ws] sent handshake id={connect_id}")

            # 处理消息
            async for raw in ws:
                self._msg_count += 1
                try:
                    frame = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                frame_type = frame.get("type")

                # 握手响应
                if frame_type == "res":
                    ok = frame.get("ok", False)
                    fid = frame.get("id", "")
                    logger.info(f"[gateway-ws] handshake response ok={ok} id={fid}")
                    if not ok:
                        logger.error(f"[gateway-ws] handshake failed: {frame.get('error')}")
                        return

                # agent 事件（流式 chunk、工具调用、生命周期等）
                elif frame_type == "event" and frame.get("event") == "agent":
                    await self._handle_agent_event(frame)

    async def _handle_agent_event(self, frame: dict) -> None:
        self._agent_event_count += 1
        payload = frame.get("payload", {})

        run_id = payload.get("runId")
        session_id = payload.get("sessionId", "")
        session_key = payload.get("sessionKey", "")
        stream = payload.get("stream")
        seq = payload.get("seq")
        data = payload.get("data")
        ts = payload.get("ts")

        if self._agent_event_count <= 3 or self._agent_event_count % 20 == 0:
            logger.info(
                f"[gateway-ws] agent_event #{self._agent_event_count} "
                f"stream={stream} seq={seq} run_id={run_id}"
            )

        event_data = {
            "type": "agent_event",
            "run_id": run_id,
            "session_id": session_id,
            "session_key": session_key,
            "stream": stream,
            "seq": seq,
            "data": data,
            "timestamp": ts or int(time.time() * 1000),
        }

        # 1. 广播给 SSE 前端
        await broadcaster.broadcast(event_data, session_key=session_key)

        # 2. 落库
        try:
            save_fn = _get_db_save()
            await save_fn(
                run_id=run_id,
                session_id=session_id,
                session_key=session_key,
                stream=stream,
                seq=seq,
                data=data,
                ts=ts,
            )
        except Exception as e:
            logger.warning(f"[gateway-ws] db save agent_event failed: {e}")


# 全局单例
gateway_ws_client = GatewayWSClient()

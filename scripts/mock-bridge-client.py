#!/usr/bin/env python3
"""Mock Bridge Client — 模拟 soul-bridge-plugin 的双 WS 行为，用于本地验证。

不需要真实的 OpenClaw 容器即可测试完整的 Core Bridge WS + Chat API 流程。

Usage:
    python scripts/mock-bridge-client.py <bridge_token> [--core-ws ws://localhost:8000/api/v1/bridge/ws]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
import sys
import time
import uuid

try:
    import websockets
except ImportError:
    print("需要 websockets 库: pip install websockets 或 uv pip install websockets")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("mock-bridge")


class MockBridgeClient:
    """模拟 soul-bridge-plugin，连接到 Core Bridge WS，接收 req 帧并返回模拟 AI 回复。"""

    def __init__(self, core_ws_url: str, bridge_token: str, response_delay: float = 1.0):
        self.core_ws_url = core_ws_url
        self.bridge_token = bridge_token
        self.response_delay = response_delay
        self._ws = None
        self._running = False

    async def start(self):
        self._running = True
        while self._running:
            try:
                await self._connect_and_run()
            except websockets.exceptions.ConnectionClosed as e:
                log.warning(f"连接断开: {e}, 3 秒后重连...")
                await asyncio.sleep(3)
            except ConnectionRefusedError:
                log.error("连接被拒绝，Core 是否在运行？5 秒后重试...")
                await asyncio.sleep(5)
            except Exception as e:
                log.error(f"未知错误: {e}, 5 秒后重连...")
                await asyncio.sleep(5)

    async def stop(self):
        self._running = False
        if self._ws:
            await self._ws.close()

    async def _connect_and_run(self):
        log.info(f"正在连接 Core Bridge WS: {self.core_ws_url}")
        async with websockets.connect(self.core_ws_url) as ws:
            self._ws = ws

            ok = await self._authenticate(ws)
            if not ok:
                log.error("认证失败，请检查 bridge_token 是否正确")
                self._running = False
                return

            log.info("✓ Bridge 认证成功，开始监听请求...")

            ping_task = asyncio.create_task(self._ping_loop(ws))
            try:
                await self._listen_loop(ws)
            finally:
                ping_task.cancel()

    async def _authenticate(self, ws) -> bool:
        connect_frame = {
            "type": "req",
            "id": "connect",
            "method": "connect",
            "params": {
                "minProtocol": 1,
                "maxProtocol": 1,
                "client": {
                    "id": f"mock-bridge-{uuid.uuid4().hex[:8]}",
                    "version": "1.0.0-mock",
                    "platform": sys.platform,
                    "mode": "backend",
                },
                "role": "operator",
                "scopes": ["operator.read", "operator.write"],
                "locale": "zh-CN",
                "userAgent": "mock-bridge-client",
                "auth": {"token": self.bridge_token},
            },
        }

        await ws.send(json.dumps(connect_frame))
        log.info("已发送认证帧，等待响应...")

        raw = await ws.recv()
        resp = json.loads(raw)
        log.info(f"认证响应: {json.dumps(resp, ensure_ascii=False)}")

        return resp.get("ok", False)

    async def _ping_loop(self, ws):
        """定期发送 ping 保持连接活跃。"""
        while True:
            await asyncio.sleep(25)
            try:
                await ws.send(json.dumps({"type": "ping"}))
            except Exception:
                break

    async def _listen_loop(self, ws):
        """监听来自 Core 的 req 帧并生成模拟回复。"""
        async for raw in ws:
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                continue

            frame_type = frame.get("type")

            if frame_type == "pong":
                continue

            if frame_type == "req":
                log.info(f"← 收到请求: method={frame.get('method')}, id={frame.get('id')}")
                asyncio.create_task(self._handle_request(ws, frame))
            else:
                log.debug(f"← 收到帧: type={frame_type}")

    async def _handle_request(self, ws, frame: dict):
        """处理来自 Core 的 req 帧，模拟 AI 回复。"""
        method = frame.get("method", "")
        request_id = frame.get("id", "")
        params = frame.get("params", {})

        if method == "message.send":
            await self._handle_chat_message(ws, request_id, params)
        else:
            log.info(f"未知方法: {method}, 返回成功响应")
            await ws.send(json.dumps({
                "type": "res",
                "id": request_id,
                "ok": True,
                "payload": {"result": {"status": "ok"}},
            }))

    async def _handle_chat_message(self, ws, request_id: str, params: dict):
        """模拟 AI 对聊天消息的回复。"""
        user_message = params.get("message", "")
        session_key = params.get("sessionKey", "default")
        run_id = f"run-{uuid.uuid4().hex[:8]}"

        log.info(f"  用户消息: {user_message}")
        log.info(f"  会话: {session_key}")

        await asyncio.sleep(self.response_delay)

        # AI 回复内容
        ai_reply = self._generate_reply(user_message)
        log.info(f"  AI 回复: {ai_reply[:80]}...")

        # 发送 agent.run.complete 事件帧（包含完整回复）
        event_frame = {
            "type": "event",
            "event": "agent.run.complete",
            "data": {
                "sessionKey": session_key,
                "runId": run_id,
                "text": ai_reply,
                "model": "mock-model/echo-v1",
                "provider": "mock",
                "success": True,
                "stopReason": "end_turn",
                "durationMs": int(self.response_delay * 1000),
                "usage": {
                    "inputTokens": len(user_message.split()),
                    "outputTokens": len(ai_reply.split()),
                },
            },
        }
        await ws.send(json.dumps(event_frame, ensure_ascii=False))
        log.info(f"  → 已发送 agent.run.complete 事件")

        # 发送 res 帧（表明处理完成）
        res_frame = {
            "type": "res",
            "id": request_id,
            "ok": True,
            "payload": {
                "result": {
                    "text": ai_reply,
                    "sessionKey": session_key,
                    "runId": run_id,
                },
            },
        }
        await ws.send(json.dumps(res_frame, ensure_ascii=False))
        log.info(f"  → 已发送 res 帧 (id={request_id})")

    @staticmethod
    def _generate_reply(user_message: str) -> str:
        """生成模拟的 AI 回复。"""
        greetings = {"你好", "hi", "hello", "嗨", "hey"}
        lower = user_message.lower().strip()

        if lower in greetings:
            return (
                "你好！我是 SoulStore 的 Mock AI 助手。\n\n"
                "这是一个模拟回复，用于验证 Bridge 通信链路是否正常工作。\n"
                "当你看到这条消息时，说明以下链路已跑通：\n\n"
                "1. **前端** → Core Chat API (REST)\n"
                "2. **Core** → Bridge WS → 插件 (req 帧)\n"
                "3. **插件** → Bridge WS → Core (event + res 帧)\n"
                "4. **Core** 持久化消息 → 前端轮询获取"
            )

        return (
            f"[Mock AI 回复]\n\n"
            f"收到你的消息: \"{user_message}\"\n\n"
            f"这是 mock-bridge-client 生成的模拟回复。\n"
            f"在真实环境中，这条消息会由 OpenClaw Gateway 中的 AI Agent 生成。\n\n"
            f"---\n"
            f"*回复时间: {time.strftime('%Y-%m-%d %H:%M:%S')}*"
        )


DEV_BRIDGE_TOKEN = "localdev-bridge-00000000000000000000000000000000"


async def main():
    parser = argparse.ArgumentParser(description="Mock Bridge Client for local E2E testing")
    parser.add_argument(
        "bridge_token",
        nargs="?",
        default=DEV_BRIDGE_TOKEN,
        help=f"OpenClaw 实例的 bridge_token (default: seed 默认 token)",
    )
    parser.add_argument(
        "--core-ws",
        default="ws://localhost:8000/api/v1/bridge/ws",
        help="Core Bridge WebSocket URL (default: ws://localhost:8000/api/v1/bridge/ws)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="模拟 AI 回复延迟秒数 (default: 1.0)",
    )
    args = parser.parse_args()

    client = MockBridgeClient(
        core_ws_url=args.core_ws,
        bridge_token=args.bridge_token,
        response_delay=args.delay,
    )

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(client.stop()))

    await client.start()


if __name__ == "__main__":
    asyncio.run(main())

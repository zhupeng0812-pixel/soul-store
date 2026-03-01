"""
bridge-server — FastAPI 主入口

启动流程：
  1. 初始化数据库（建表）
  2. 启动 Gateway WebSocket 客户端（主动订阅 agent 事件）
  3. 注册路由
  4. 启动 uvicorn HTTP 服务
"""
from __future__ import annotations

import logging
import os
import sys

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database import init_db
from gateway_ws import gateway_ws_client
from routes import router

settings = get_settings()

# ── 日志 ──────────────────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ── FastAPI App ───────────────────────────────────────────────────

app = FastAPI(
    title="Bridge Server",
    description=(
        "OpenClaw 事件桥接服务：接收 claw-bridge 插件上报的所有事件，"
        "执行内容安审，持久化落库，并通过 SSE/WebSocket 推送给前端。"
    ),
    version="0.0.1",
)

# CORS（开发模式全放行，生产按需收紧）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


# ── 生命周期 ──────────────────────────────────────────────────────

@app.on_event("startup")
async def on_startup() -> None:
    logger.info("=== bridge-server starting ===")

    # 1. 初始化数据库
    await init_db()
    logger.info("[startup] database initialized")

    # 2. 启动 Gateway WS 客户端
    await gateway_ws_client.start()
    logger.info(
        f"[startup] gateway WS client started -> {settings.openclaw_gateway_url}"
    )

    logger.info(f"[startup] listening on http://{settings.host}:{settings.port}")
    logger.info(f"[startup] SSE endpoint: http://{settings.host}:{settings.port}/sse/events")
    logger.info(f"[startup] WS  endpoint: ws://{settings.host}:{settings.port}/ws/events")
    logger.info(f"[startup] moderation: {'enabled' if settings.moderation_enabled else 'disabled'}")
    logger.info("=== bridge-server ready ===")


@app.on_event("shutdown")
async def on_shutdown() -> None:
    logger.info("[shutdown] stopping gateway WS client")
    await gateway_ws_client.stop()
    logger.info("[shutdown] bye")


# ── 入口 ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        reload=False,
    )

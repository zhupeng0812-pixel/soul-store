"""Bridge WebSocket endpoint — accepts connections from soul-bridge-plugin instances.

Each plugin authenticates with its bridge_token, then bidirectional frames are
relayed between the plugin and the Core connection pool.
"""
from __future__ import annotations

import json
import logging
import uuid

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import async_session, get_db
from app.models.openclaw_instance import OpenClawInstance
from app.models.user import User
from app.services.bridge_connection_pool import bridge_pool

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/bridge", tags=["bridge"])


async def _authenticate_plugin(ws: WebSocket) -> str | None:
    """Wait for the connect frame and validate the bridge_token.

    Returns the instance_id (= shell_id) on success, None on failure.
    """
    try:
        raw = await ws.receive_text()
        frame = json.loads(raw)
    except Exception:
        return None

    if frame.get("type") != "req" or frame.get("method") != "connect":
        return None

    params = frame.get("params", {})
    auth = params.get("auth", {})
    token = auth.get("token", "")
    if not token:
        return None

    async with async_session() as db:
        result = await db.execute(
            select(OpenClawInstance).where(OpenClawInstance.bridge_token == token)
        )
        instance = result.scalar_one_or_none()

    if not instance:
        await ws.send_json({
            "type": "res", "id": frame.get("id", ""), "ok": False,
            "error": {"code": "AUTH_FAILED", "message": "invalid bridge token"},
        })
        return None

    instance_id = str(instance.id)

    async with async_session() as db:
        inst = await db.get(OpenClawInstance, instance.id)
        if inst:
            inst.bridge_connected = True
            if inst.deploy_status in ("deployed", "connecting"):
                inst.deploy_status = "online"
            await db.commit()

    await ws.send_json({
        "type": "res", "id": frame.get("id", ""),
        "ok": True, "payload": {"status": "connected", "protocol": 1},
    })
    return instance_id


@router.websocket("/ws")
async def bridge_ws(ws: WebSocket):
    """WS endpoint for soul-bridge-plugin connections."""
    await ws.accept()

    instance_id = await _authenticate_plugin(ws)
    if not instance_id:
        await ws.close(code=4001, reason="authentication failed")
        return

    logger.info(f"[bridge-ws] plugin connected: {instance_id}")
    await bridge_pool.register(instance_id, ws)

    try:
        while True:
            raw = await ws.receive_text()
            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                continue

            # Ping/pong keep-alive
            if frame.get("type") == "ping":
                await ws.send_json({"type": "pong"})
                continue

            await bridge_pool.on_frame_received(instance_id, frame)

    except WebSocketDisconnect:
        logger.info(f"[bridge-ws] plugin disconnected: {instance_id}")
    except Exception as e:
        logger.error(f"[bridge-ws] error for {instance_id}: {e}")
    finally:
        await bridge_pool.unregister(instance_id, ws)
        try:
            async with async_session() as db:
                inst = await db.get(OpenClawInstance, uuid.UUID(instance_id))
                if inst:
                    inst.bridge_connected = False
                    if inst.deploy_status == "online":
                        inst.deploy_status = "deployed"
                    await db.commit()
        except Exception:
            pass


@router.get("/connections")
async def list_bridge_connections(
    current_user: User = Depends(get_current_user),
):
    """查看当前所有 bridge 连接。"""
    return {"connected": bridge_pool.list_connected()}


@router.get("/connections/{instance_id}")
async def get_bridge_connection_status(
    instance_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
):
    """查看指定实例的 bridge 连接状态。"""
    return {
        "instance_id": str(instance_id),
        "connected": bridge_pool.is_connected(str(instance_id)),
    }

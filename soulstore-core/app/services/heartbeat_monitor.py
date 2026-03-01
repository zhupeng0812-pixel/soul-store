"""实例心跳监控 —— 定期检查 bridge 连接池状态并更新数据库。"""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select, update

from app.db.database import async_session
from app.models.openclaw_instance import OpenClawInstance
from app.services.bridge_connection_pool import bridge_pool

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_SECONDS = 30


async def heartbeat_loop() -> None:
    """持续运行的心跳检查循环。"""
    while True:
        try:
            await _check_connections()
        except Exception as e:
            logger.error(f"[heartbeat] error: {e}")
        await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)


async def _check_connections() -> None:
    connected_ids = set(bridge_pool.list_connected())

    async with async_session() as db:
        result = await db.execute(select(OpenClawInstance))
        instances = result.scalars().all()

        for inst in instances:
            inst_id = str(inst.id)
            should_be_connected = inst_id in connected_ids

            if inst.bridge_connected != should_be_connected:
                inst.bridge_connected = should_be_connected
                if should_be_connected:
                    inst.health = {**inst.health, "status": "running"}
                else:
                    if inst.deploy_status == "deployed":
                        inst.health = {**inst.health, "status": "disconnected"}

        await db.commit()

    if connected_ids:
        logger.debug(f"[heartbeat] {len(connected_ids)} bridge connections active")

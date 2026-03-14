import uuid

import pytest
from sqlalchemy import func, select

from app.db.database import async_session
from app.models.soul import Soul
from app.models.soul_sync_event import SoulSyncEvent
from app.services import sync_service


@pytest.mark.asyncio
async def test_record_heartbeat_ignores_missing_instance():
    missing_instance_id = uuid.uuid4()

    async with async_session() as db:
        soul = (await db.execute(select(Soul).limit(1))).scalar_one()
        before = (
            await db.execute(
                select(func.count())
                .select_from(SoulSyncEvent)
                .where(SoulSyncEvent.instance_id == missing_instance_id)
            )
        ).scalar_one()

        result = await sync_service.record_heartbeat(
            db,
            instance_id=missing_instance_id,
            soul_id=soul.id,
            local_version=1,
            agent_status="ok",
        )

        after = (
            await db.execute(
                select(func.count())
                .select_from(SoulSyncEvent)
                .where(SoulSyncEvent.instance_id == missing_instance_id)
            )
        ).scalar_one()

    assert result == {"status": "ignored", "reason": "instance_not_found"}
    assert after == before

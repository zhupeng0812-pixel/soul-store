import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.soul import Soul
from app.models.soul_version import SoulVersion
from app.schemas.sync import SyncPullRequest, SyncPushRequest


async def get_sync_status(
    db: AsyncSession,
    soul_id: uuid.UUID,
    local_version: int,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> dict:
    result = await db.execute(select(Soul).where(Soul.id == soul_id))
    soul = result.scalar_one_or_none()
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    if owner_id is not None and soul.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not owner")
    if org_id is not None and soul.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in org")
    return {
        "soul_id": soul_id,
        "version": soul.version,
        "has_update": soul.version > local_version,
    }


async def pull(
    db: AsyncSession,
    req: SyncPullRequest,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> dict:
    result = await db.execute(select(Soul).where(Soul.id == req.soul_id))
    soul = result.scalar_one_or_none()
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    if owner_id is not None and soul.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not owner")
    if org_id is not None and soul.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in org")
    if req.from_version >= soul.version:
        return {
            "soul_id": soul.id,
            "version": soul.version,
            "soul": soul.soul,
            "identity": soul.identity,
            "user": soul.user,
            "agents": soul.agents,
            "bootstrap": soul.bootstrap,
            "tools": soul.tools,
            "heartbeat": soul.heartbeat,
            "memory": soul.memory,
            "change_summary": "",
        }
    ver_result = await db.execute(
        select(SoulVersion).where(
            SoulVersion.soul_id == soul.id,
            SoulVersion.version == soul.version,
        )
    )
    ver = ver_result.scalar_one_or_none()
    change_summary = ver.change_summary if ver else ""
    return {
        "soul_id": soul.id,
        "version": soul.version,
        "soul": soul.soul,
        "identity": soul.identity,
        "user": soul.user,
        "agents": soul.agents,
        "bootstrap": soul.bootstrap,
        "tools": soul.tools,
        "heartbeat": soul.heartbeat,
        "memory": soul.memory,
        "change_summary": change_summary,
    }


async def push(
    db: AsyncSession,
    req: SyncPushRequest,
    changed_by: uuid.UUID,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> dict:
    result = await db.execute(select(Soul).where(Soul.id == req.soul_id))
    soul = result.scalar_one_or_none()
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    if owner_id is not None and soul.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not owner")
    if org_id is not None and soul.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in org")
    if soul.version != req.base_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version conflict: expected {req.base_version}, current {soul.version}",
        )
    if req.name is not None:
        soul.name = req.name
    if req.soul is not None:
        soul.soul = req.soul
    if req.identity is not None:
        soul.identity = req.identity
    if req.user is not None:
        soul.user = req.user
    if req.agents is not None:
        soul.agents = req.agents
    if req.bootstrap is not None:
        soul.bootstrap = req.bootstrap
    if req.tools is not None:
        soul.tools = req.tools
    if req.heartbeat is not None:
        soul.heartbeat = req.heartbeat
    if req.memory is not None:
        soul.memory = req.memory
    soul.version += 1
    await db.flush()
    ver = SoulVersion(
        soul_id=soul.id,
        version=soul.version,
        soul=soul.soul,
        identity=soul.identity,
        user=soul.user,
        agents=soul.agents,
        bootstrap=soul.bootstrap,
        tools=soul.tools,
        heartbeat=soul.heartbeat,
        memory=soul.memory,
        changed_by=changed_by,
        change_summary=req.change_summary or f"Sync v{soul.version}",
    )
    db.add(ver)
    await db.flush()
    return {"soul_id": soul.id, "new_version": soul.version, "status": "ok"}

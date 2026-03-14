import logging
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.soul import Soul
from app.models.soul_sync_event import SoulSyncEvent
from app.models.soul_version import SoulVersion
from app.schemas.sync import SyncPullRequest, SyncPushRequest

# ---------------------------------------------------------------------------
# Reverse-sync policy: controls whether a field pushed from shell→core is
# applied immediately, queued for review, or blocked entirely.
# ---------------------------------------------------------------------------
SYNC_POLICY: dict[str, str] = {
    "MEMORY.md": "always",
    "IDENTITY.md": "confirm",
    "SOUL.md": "confirm",
    "USER.md": "confirm",
    "AGENTS.md": "never",
    "TOOLS.md": "never",
    "BOOTSTRAP.md": "never",
    "HEARTBEAT.md": "never",
}
DEFAULT_POLICY = "confirm"  # for unknown files
logger = logging.getLogger(__name__)


# Map from filename (e.g. "MEMORY.md") to Soul model attribute name
_FILE_TO_FIELD: dict[str, str] = {
    "SOUL.md": "soul",
    "IDENTITY.md": "identity",
    "USER.md": "user",
    "AGENTS.md": "agents",
    "BOOTSTRAP.md": "bootstrap",
    "TOOLS.md": "tools",
    "HEARTBEAT.md": "heartbeat",
    "MEMORY.md": "memory",
}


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
    instance_id: uuid.UUID | None = None,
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

    # Determine content being pushed (for single-field pushes)
    field_content: str | None = None
    if req.field:
        attr = _FILE_TO_FIELD.get(req.field)
        if attr:
            field_content = getattr(req, attr, None)

    # Policy check for single-field pushes
    if req.field:
        policy = SYNC_POLICY.get(req.field, DEFAULT_POLICY)
        if policy == "never":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Sync policy: {req.field} cannot be pushed from shell",
            )
        if policy == "confirm":
            # Save to SoulSyncEvent for review – do NOT update soul
            event = SoulSyncEvent(
                soul_id=soul.id,
                instance_id=instance_id,
                direction="push",
                field=req.field,
                content=field_content,
                local_version=req.base_version,
                core_version=soul.version,
                status="pending_review",
                change_summary=req.change_summary or f"Push {req.field} pending review",
            )
            db.add(event)
            await db.flush()
            return {"soul_id": soul.id, "new_version": soul.version, "status": "pending_review"}

    # "always" policy or no field specified – apply changes directly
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

    # Audit event
    event = SoulSyncEvent(
        soul_id=soul.id,
        instance_id=instance_id,
        direction="push",
        field=req.field,
        content=field_content,
        local_version=req.base_version,
        core_version=soul.version,
        status="merged",
        change_summary=req.change_summary or f"Sync v{soul.version}",
    )
    db.add(event)
    await db.flush()
    return {"soul_id": soul.id, "new_version": soul.version, "status": "ok"}


async def record_heartbeat(
    db: AsyncSession,
    instance_id: uuid.UUID,
    soul_id: uuid.UUID,
    local_version: int,
    agent_status: str,
    soul_agent_version: str | None = None,
) -> dict:
    """Update OpenClawInstance heartbeat fields and record a SoulSyncEvent."""
    from app.models.openclaw_instance import OpenClawInstance

    result = await db.execute(
        select(OpenClawInstance).where(OpenClawInstance.id == instance_id)
    )
    instance = result.scalar_one_or_none()
    if instance is None:
        logger.warning(
            "Ignoring soul-agent heartbeat for missing instance %s (soul=%s)",
            instance_id,
            soul_id,
        )
        return {"status": "ignored", "reason": "instance_not_found"}

    if instance.soul_id != soul_id:
        logger.warning(
            "Ignoring soul-agent heartbeat for instance %s with mismatched soul %s (expected %s)",
            instance_id,
            soul_id,
            instance.soul_id,
        )
        return {"status": "ignored", "reason": "soul_mismatch"}

    # Fetch current core version for the soul
    soul_result = await db.execute(select(Soul).where(Soul.id == soul_id))
    soul = soul_result.scalar_one_or_none()
    if soul is None:
        logger.warning(
            "Ignoring soul-agent heartbeat for missing soul %s (instance=%s)",
            soul_id,
            instance_id,
        )
        return {"status": "ignored", "reason": "soul_not_found"}

    instance.soul_agent_status = agent_status
    instance.soul_agent_last_sync = datetime.now(timezone.utc)
    await db.flush()

    event = SoulSyncEvent(
        soul_id=soul_id,
        instance_id=instance_id,
        direction="heartbeat",
        field=None,
        content=None,
        local_version=local_version,
        core_version=soul.version,
        status="ok",
        change_summary=f"heartbeat v={local_version} status={agent_status}",
    )
    db.add(event)
    await db.flush()
    return {"status": "ok"}


async def list_sync_events(
    db: AsyncSession,
    soul_id: uuid.UUID,
    event_status: str | None = None,
    limit: int = 20,
) -> list[SoulSyncEvent]:
    """List SoulSyncEvents for a soul, optionally filtered by status."""
    q = select(SoulSyncEvent).where(SoulSyncEvent.soul_id == soul_id)
    if event_status:
        q = q.where(SoulSyncEvent.status == event_status)
    q = q.order_by(SoulSyncEvent.created_at.desc()).limit(limit)
    result = await db.execute(q)
    return list(result.scalars().all())


async def review_sync_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    action: str,
    reviewed_by: uuid.UUID,
) -> dict:
    """Accept or reject a pending SoulSyncEvent.

    If accepted: apply content to the corresponding soul field and increment version.
    If rejected: mark as rejected.
    """
    result = await db.execute(
        select(SoulSyncEvent).where(SoulSyncEvent.id == event_id)
    )
    event = result.scalar_one_or_none()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    if event.status != "pending_review":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Event is not pending review (current status: {event.status})",
        )

    now = datetime.now(timezone.utc)
    event.reviewed_by = reviewed_by
    event.reviewed_at = now

    if action == "accept":
        # Apply the field content to the soul
        soul_result = await db.execute(select(Soul).where(Soul.id == event.soul_id))
        soul = soul_result.scalar_one_or_none()
        if not soul:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")

        if event.field and event.content is not None:
            attr = _FILE_TO_FIELD.get(event.field)
            if attr:
                setattr(soul, attr, event.content)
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
            changed_by=reviewed_by,
            change_summary=event.change_summary or f"Review-accepted {event.field}",
        )
        db.add(ver)

        event.status = "merged"
        event.core_version = soul.version
        await db.flush()
        return {"status": "accepted", "new_version": soul.version}

    elif action == "reject":
        event.status = "rejected"
        await db.flush()
        return {"status": "rejected"}

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown action: {action}. Use 'accept' or 'reject'.",
        )

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.sync import (
    ReviewEventRequest,
    SyncHeartbeatRequest,
    SyncPullRequest,
    SyncPushRequest,
    SyncStatusResponse,
)
from app.services import sync_service as svc

router = APIRouter(prefix="/sync", tags=["sync"])


@router.get("/status", response_model=SyncStatusResponse)
async def sync_status(
    soul_id: uuid.UUID,
    local_version: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = current_user.id
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    return await svc.get_sync_status(db, soul_id, local_version, owner_id=owner_id, org_id=org_id)


@router.post("/pull")
async def sync_pull(
    body: SyncPullRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = current_user.id
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    return await svc.pull(db, body, owner_id=owner_id, org_id=org_id)


@router.post("/push")
async def sync_push(
    body: SyncPushRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = current_user.id
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    return await svc.push(db, body, changed_by=current_user.id, owner_id=owner_id, org_id=org_id)


@router.post("/heartbeat")
async def sync_heartbeat(
    body: SyncHeartbeatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Receive a heartbeat from a soul-agent sidecar.

    Updates the OpenClawInstance's soul_agent_status / soul_agent_last_sync
    and records a SoulSyncEvent with direction="heartbeat".
    """
    return await svc.record_heartbeat(
        db,
        instance_id=body.instance_id,
        soul_id=body.soul_id,
        local_version=body.local_version,
        agent_status=body.status,
        soul_agent_version=body.soul_agent_version,
    )


@router.get("/events")
async def list_sync_events(
    soul_id: uuid.UUID,
    status: Optional[str] = Query(None, description="Filter by status, e.g. pending_review"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List SoulSyncEvents for a given soul."""
    events = await svc.list_sync_events(db, soul_id=soul_id, event_status=status, limit=limit)
    return [
        {
            "id": str(e.id),
            "soul_id": str(e.soul_id),
            "instance_id": str(e.instance_id) if e.instance_id else None,
            "direction": e.direction,
            "field": e.field,
            "content": e.content,
            "local_version": e.local_version,
            "core_version": e.core_version,
            "status": e.status,
            "reviewed_by": str(e.reviewed_by) if e.reviewed_by else None,
            "reviewed_at": e.reviewed_at.isoformat() if e.reviewed_at else None,
            "change_summary": e.change_summary,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in events
    ]


@router.post("/events/{event_id}/review")
async def review_sync_event(
    event_id: uuid.UUID,
    body: ReviewEventRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Accept or reject a pending SoulSyncEvent."""
    return await svc.review_sync_event(
        db,
        event_id=event_id,
        action=body.action,
        reviewed_by=current_user.id,
    )

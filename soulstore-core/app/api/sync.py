import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.sync import SyncPullRequest, SyncPushRequest, SyncStatusResponse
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

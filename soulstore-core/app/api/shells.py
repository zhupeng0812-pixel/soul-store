import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.shell import (
    ShellCreate,
    ShellHeartbeatUpdate,
    ShellListResponse,
    ShellResponse,
    ShellUpdate,
)
from app.services import shell_service as svc

router = APIRouter(prefix="/shells", tags=["shells"])


@router.post("", response_model=ShellResponse)
async def create_shell(
    body: ShellCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.org_id if current_user.type != "superadmin" else body.org_id
    shell = await svc.create_shell(db, body, org_id=org_id)
    await db.refresh(shell)
    return shell


@router.get("", response_model=list[ShellListResponse])
async def list_shells(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    shells = await svc.list_shells(db, org_id=org_id, limit=min(limit, 100), offset=offset)
    return shells


@router.get("/{shell_id}", response_model=ShellResponse)
async def get_shell(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    shell = await svc.get_shell(db, shell_id, org_id=org_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    return shell


@router.put("/{shell_id}/heartbeat", response_model=ShellResponse)
async def shell_heartbeat(
    shell_id: uuid.UUID,
    body: ShellHeartbeatUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    shell = await svc.get_shell(db, shell_id, org_id=org_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    shell = await svc.heartbeat_shell(db, shell, body)
    await db.refresh(shell)
    return shell


@router.delete("/{shell_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_shell(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    shell = await svc.get_shell(db, shell_id, org_id=org_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    await svc.delete_shell(db, shell)
    return None

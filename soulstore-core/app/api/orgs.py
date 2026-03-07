import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.org import (
    DepartmentCreate,
    DepartmentMembersUpdate,
    DepartmentResponse,
    DepartmentUpdate,
    OrgCreate,
    OrgListResponse,
    OrgResponse,
    OrgUpdate,
)
from app.services import org_service as svc

router = APIRouter(prefix="/orgs", tags=["orgs"])


@router.post("", response_model=OrgResponse)
async def create_org(
    body: OrgCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    org = await svc.create_org(db, current_user.id, body)
    await db.refresh(org)
    return org


@router.get("", response_model=list[OrgListResponse])
async def list_orgs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id_filter = None if current_user.type == "superadmin" else current_user.org_id
    orgs = await svc.list_orgs(db, org_id_filter=org_id_filter)
    return orgs


@router.get("/{org_id}", response_model=OrgResponse)
async def get_org(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org = await svc.get_org(db, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")
    return org


@router.put("/{org_id}", response_model=OrgResponse)
async def update_org(
    org_id: uuid.UUID,
    body: OrgUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    org = await svc.get_org(db, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")
    org = await svc.update_org(db, org, body)
    await db.refresh(org)
    return org


@router.delete("/{org_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_org(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.type != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only superadmin can delete organization")
    org = await svc.get_org(db, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    await svc.delete_org(db, org)
    return None


@router.post("/{org_id}/departments", response_model=DepartmentResponse)
async def create_department(
    org_id: uuid.UUID,
    body: DepartmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")
    dept = await svc.create_department(db, org_id, body)
    await db.refresh(dept)
    return dept


@router.get("/{org_id}/departments", response_model=list[DepartmentResponse])
async def list_departments(
    org_id: uuid.UUID,
    parent_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")
    depts = await svc.list_departments(db, org_id, parent_id=parent_id)
    return depts


@router.post("/{org_id}/sync-dingtalk")
async def sync_dingtalk(
    org_id: uuid.UUID,
    current_user: User = Depends(require_admin_user()),
):
    """Phase 2 预留：从钉钉同步通讯录"""
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")
    return {"message": "Not implemented in Phase 1"}

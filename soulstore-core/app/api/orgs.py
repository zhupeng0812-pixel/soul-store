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
from app.schemas.dingtalk import (
    DingtalkConfigVerifyResponse,
    DingtalkSyncJobResponse,
    OrgDingtalkConfigResponse,
    OrgDingtalkConfigUpsert,
)
from app.schemas.openclaw_web_search import (
    OrgOpenClawWebSearchConfigResponse,
    OrgOpenClawWebSearchConfigUpsert,
)
from app.services import org_service as svc
from app.services import dingtalk_sync_service, org_dingtalk_service, org_openclaw_web_search_service

router = APIRouter(prefix="/orgs", tags=["orgs"])


def _ensure_org_scope(current_user: User, org_id: uuid.UUID) -> None:
    if current_user.type != "superadmin" and current_user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in this org")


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
    _ensure_org_scope(current_user, org_id)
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
    _ensure_org_scope(current_user, org_id)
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
    _ensure_org_scope(current_user, org_id)
    dept = await svc.create_department(db, org_id, body)
    await db.refresh(dept)
    return dept


@router.get("/{org_id}/departments", response_model=list[DepartmentResponse])
async def list_departments(
    org_id: uuid.UUID,
    parent_id: uuid.UUID | None = None,
    include_all: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ensure_org_scope(current_user, org_id)
    depts = await svc.list_departments(db, org_id, parent_id=parent_id, include_all=include_all)
    return depts


@router.get("/{org_id}/dingtalk/config", response_model=OrgDingtalkConfigResponse)
async def get_org_dingtalk_config(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    config = await org_dingtalk_service.get_org_config_or_404(db, org_id)
    return org_dingtalk_service.to_response(config)


@router.put("/{org_id}/dingtalk/config", response_model=OrgDingtalkConfigResponse)
async def update_org_dingtalk_config(
    org_id: uuid.UUID,
    body: OrgDingtalkConfigUpsert,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    config = await org_dingtalk_service.upsert_org_config(
        db,
        org_id,
        body,
        actor_id=current_user.id,
    )
    await db.refresh(config)
    return org_dingtalk_service.to_response(config)


@router.get("/{org_id}/openclaw/web-search/config", response_model=OrgOpenClawWebSearchConfigResponse)
async def get_org_openclaw_web_search_config(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    config = await org_openclaw_web_search_service.get_org_config_or_404(db, org_id)
    return org_openclaw_web_search_service.to_response(config)


@router.put("/{org_id}/openclaw/web-search/config", response_model=OrgOpenClawWebSearchConfigResponse)
async def update_org_openclaw_web_search_config(
    org_id: uuid.UUID,
    body: OrgOpenClawWebSearchConfigUpsert,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    config = await org_openclaw_web_search_service.upsert_org_config(
        db,
        org_id,
        body,
        actor_id=current_user.id,
    )
    await db.refresh(config)
    return org_openclaw_web_search_service.to_response(config)


@router.post("/{org_id}/dingtalk/config/verify", response_model=DingtalkConfigVerifyResponse)
async def verify_org_dingtalk_config(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    config = await org_dingtalk_service.get_org_config_or_404(db, org_id)
    return await org_dingtalk_service.verify_org_config(db, config)


@router.post("/{org_id}/dingtalk/sync", response_model=DingtalkSyncJobResponse)
async def sync_org_dingtalk(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    job = await dingtalk_sync_service.run_manual_sync(
        db,
        org_id,
        started_by=current_user.id,
    )
    should_schedule = job.status == "pending" and job.started_at is None
    await db.commit()
    if should_schedule:
        dingtalk_sync_service.schedule_sync_job(job.id)
    return job


@router.get("/{org_id}/dingtalk/sync-jobs", response_model=list[DingtalkSyncJobResponse])
async def list_org_dingtalk_sync_jobs(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    return await dingtalk_sync_service.list_sync_jobs(db, org_id)


@router.get("/{org_id}/dingtalk/sync-jobs/{job_id}", response_model=DingtalkSyncJobResponse)
async def get_org_dingtalk_sync_job(
    org_id: uuid.UUID,
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    _ensure_org_scope(current_user, org_id)
    job = await dingtalk_sync_service.get_sync_job(db, org_id, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sync job not found")
    return job


@router.post("/{org_id}/sync-dingtalk", response_model=DingtalkSyncJobResponse)
async def sync_dingtalk(
    org_id: uuid.UUID,
    current_user: User = Depends(require_admin_user()),
    db: AsyncSession = Depends(get_db),
):
    """兼容旧路径：从钉钉同步通讯录。"""
    _ensure_org_scope(current_user, org_id)
    job = await dingtalk_sync_service.run_manual_sync(
        db,
        org_id,
        started_by=current_user.id,
    )
    should_schedule = job.status == "pending" and job.started_at is None
    await db.commit()
    if should_schedule:
        dingtalk_sync_service.schedule_sync_job(job.id)
    return job

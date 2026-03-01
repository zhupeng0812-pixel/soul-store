import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user, require_permissions
from app.db.database import get_db
from app.models.user import User
from app.schemas.ecs import (
    EcsCreate,
    EcsListResponse,
    EcsResponse,
    EcsSshConfigResponse,
    EcsUpdate,
    SshExecRequest,
    SshExecResponse,
    SshTestResult,
)
from app.services import ecs_service as ecs_svc
from app.services import ssh_service as ssh_svc

router = APIRouter(prefix="/ecs", tags=["ecs"])


def _ecs_to_response(ecs) -> EcsResponse:
    return EcsResponse(
        id=ecs.id,
        name=ecs.name,
        description=ecs.description,
        provider=ecs.provider,
        region=ecs.region,
        instance_id=ecs.instance_id,
        instance_type=ecs.instance_type,
        image_id=ecs.image_id,
        network=ecs.network,
        hardware=ecs.hardware,
        ssh=EcsSshConfigResponse(
            host=ecs.ssh_host,
            port=ecs.ssh_port,
            username=ecs.ssh_username,
            auth_type=ecs.ssh_auth_type,
        ),
        status=ecs.status,
        shell_id=ecs.shell_id,
        org_id=ecs.org_id,
        owner_id=ecs.owner_id,
        tags=ecs.tags or [],
        created_at=ecs.created_at,
        updated_at=ecs.updated_at,
    )


def _ecs_to_list_response(ecs) -> EcsListResponse:
    return EcsListResponse(
        id=ecs.id,
        name=ecs.name,
        provider=ecs.provider,
        region=ecs.region,
        status=ecs.status,
        shell_id=ecs.shell_id,
        tags=ecs.tags or [],
        network=ecs.network,
        created_at=ecs.created_at,
        updated_at=ecs.updated_at,
    )


def _org_id_for_scope(current_user: User) -> uuid.UUID | None:
    """None = superadmin sees all; otherwise scope by user's org."""
    return None if current_user.type == "superadmin" else current_user.org_id


@router.post("", response_model=EcsResponse)
async def create_ecs(
    body: EcsCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:create")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.create_ecs(db, body, owner_id=current_user.id, org_id=org_id)
    await db.commit()
    await db.refresh(ecs)
    return _ecs_to_response(ecs)


@router.get("", response_model=list[EcsListResponse])
async def list_ecs(
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    tag: str | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    org_id = _org_id_for_scope(current_user)
    ecs_list = await ecs_svc.list_ecs(
        db,
        org_id=org_id,
        owner_id=None,
        limit=min(limit, 100),
        offset=offset,
        status_filter=status,
        tag_filter=tag,
        search=search,
    )
    return [_ecs_to_list_response(e) for e in ecs_list]


@router.get("/{ecs_id}", response_model=EcsResponse)
async def get_ecs(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.get_ecs(db, ecs_id, org_id=org_id)
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return _ecs_to_response(ecs)


@router.put("/{ecs_id}", response_model=EcsResponse)
async def update_ecs(
    ecs_id: uuid.UUID,
    body: EcsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:update")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.get_ecs(db, ecs_id, org_id=org_id)
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    ecs = await ecs_svc.update_ecs(db, ecs, body)
    await db.commit()
    await db.refresh(ecs)
    return _ecs_to_response(ecs)


@router.delete("/{ecs_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ecs(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:delete")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.get_ecs(db, ecs_id, org_id=org_id)
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    await ecs_svc.delete_ecs(db, ecs)
    await db.commit()
    return None


@router.post("/{ecs_id}/ssh/test", response_model=SshTestResult)
async def ecs_ssh_test(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:read")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.get_ecs(db, ecs_id, org_id=org_id)
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return await ssh_svc.test_connection(db, ecs_id)


@router.post("/{ecs_id}/ssh/exec", response_model=SshExecResponse)
async def ecs_ssh_exec(
    ecs_id: uuid.UUID,
    body: SshExecRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("ecs:exec")),
):
    org_id = _org_id_for_scope(current_user)
    ecs = await ecs_svc.get_ecs(db, ecs_id, org_id=org_id)
    if not ecs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    return await ssh_svc.execute_command(
        db,
        ecs_id,
        command=body.command,
        timeout=body.timeout,
        working_directory=body.working_directory,
    )

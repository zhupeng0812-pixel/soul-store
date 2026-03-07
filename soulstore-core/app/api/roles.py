import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.role import RoleCreate, RoleListResponse, RoleResponse, RoleUpdate
from app.services import role_service as svc

router = APIRouter(prefix="/roles", tags=["roles"])


@router.post("", response_model=RoleResponse)
async def create_role(
    body: RoleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("role:create")),
):
    org_id = current_user.org_id if current_user.type != "superadmin" else body.org_id
    role = await svc.create_role(db, body, org_id=org_id)
    await db.refresh(role)
    return role


@router.get("", response_model=list[RoleListResponse])
async def list_roles(
    org_id: uuid.UUID | None = None,
    include_builtin: bool = True,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("role:read")),
):
    filter_org = current_user.org_id if current_user.type != "superadmin" else org_id
    roles = await svc.list_roles(
        db, org_id=filter_org, include_builtin=include_builtin,
        limit=limit, offset=offset,
    )
    return roles


@router.get("/{role_id}", response_model=RoleResponse)
async def get_role(
    role_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("role:read")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    role = await svc.get_role(db, role_id, org_id=org_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    return role


@router.put("/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: uuid.UUID,
    body: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("role:update")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    role = await svc.get_role(db, role_id, org_id=org_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    role = await svc.update_role(db, role, body)
    await db.refresh(role)
    return role


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("role:delete")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    role = await svc.get_role(db, role_id, org_id=org_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    await svc.delete_role(db, role)
    return None

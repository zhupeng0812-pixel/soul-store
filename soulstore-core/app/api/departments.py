import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.org import DepartmentMembersUpdate, DepartmentResponse, DepartmentUpdate
from app.services import org_service as svc

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("/{dept_id}", response_model=DepartmentResponse)
async def get_department(
    dept_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    dept = await svc.get_department(db, dept_id, org_id=org_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    return dept


@router.put("/{dept_id}", response_model=DepartmentResponse)
async def update_department(
    dept_id: uuid.UUID,
    body: DepartmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    dept = await svc.get_department(db, dept_id, org_id=org_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    dept = await svc.update_department(db, dept, body)
    await db.refresh(dept)
    return dept


@router.delete("/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(
    dept_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    dept = await svc.get_department(db, dept_id, org_id=org_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    await svc.delete_department(db, dept)
    return None


@router.put("/{dept_id}/members", status_code=status.HTTP_204_NO_CONTENT)
async def set_department_members(
    dept_id: uuid.UUID,
    body: DepartmentMembersUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user()),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    dept = await svc.get_department(db, dept_id, org_id=org_id)
    if not dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    await svc.set_department_members(db, dept.org_id, dept_id, body.user_ids)
    return None

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserListResponse,
    UserPasswordUpdate,
    UserResponse,
    UserRolesUpdate,
    UserUpdate,
)
from app.services import user_service as svc

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserResponse)
async def create_user(
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.org_id if current_user.type != "superadmin" else body.org_id
    user = await svc.create_user(db, body, creator_org_id=org_id)
    await db.refresh(user)
    return user


@router.get("", response_model=list[UserListResponse])
async def list_users(
    org_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filter_org = current_user.org_id if current_user.type != "superadmin" else org_id
    users = await svc.list_users(
        db, org_id=filter_org, department_id=department_id,
        limit=min(limit, 100), offset=offset,
    )
    return users


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user = await svc.update_user(db, user, body)
    await db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await svc.delete_user(db, user)
    return None


@router.put("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def set_password(
    user_id: uuid.UUID,
    body: UserPasswordUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await svc.set_password(db, user, body.password)
    return None


@router.put("/{user_id}/roles", status_code=status.HTTP_204_NO_CONTENT)
async def set_roles(
    user_id: uuid.UUID,
    body: UserRolesUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await svc.set_roles(db, user, body.role_ids)
    return None

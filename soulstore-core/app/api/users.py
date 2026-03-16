import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import can_assign_user_type, user_type_level
from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.auth.password import verify_password
from app.schemas.user import (
    PaginatedUserListResponse,
    UserCreate,
    UserListResponse,
    UserResourceOverviewResponse,
    UserPasswordChange,
    UserPasswordUpdate,
    UserResponse,
    UserRolesUpdate,
    UserSelfUpdate,
    UserUpdate,
)
from app.services import user_service as svc

router = APIRouter(prefix="/users", tags=["users"])


def _ensure_manageable_user(actor: User, target: User) -> None:
    if user_type_level(target) > user_type_level(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="不能管理更高权限的用户",
        )


def _ensure_assignable_user_type(actor: User, requested_type: str | None) -> None:
    if not can_assign_user_type(actor, requested_type):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="不能授予高于当前账号的用户类型",
        )


# ── 当前用户自助接口 (/me) ────────────────────────────────────────


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息。"""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    body: UserSelfUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """修改当前用户昵称或头像。"""
    if body.display_name is not None:
        current_user.display_name = body.display_name
    if body.avatar is not None:
        current_user.avatar = body.avatar
    await db.flush()
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_my_password(
    body: UserPasswordChange,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """修改当前用户密码；无密码用户可直接完成首次设置。"""
    if current_user.has_password:
        if not body.old_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请输入当前密码",
            )
        if not verify_password(body.old_password, current_user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="旧密码错误",
            )
    await svc.set_password(db, current_user, body.new_password)
    await db.commit()
    return None


@router.get("/me/resource-overview", response_model=UserResourceOverviewResponse)
async def get_my_resource_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取当前登录用户自己的资源概览。"""
    groups = await svc.get_user_resource_overview(db, current_user)
    return {"user": current_user, "groups": groups}


# ── 管理员 CRUD ──────────────────────────────────────────────────


@router.post("", response_model=UserResponse)
async def create_user(
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:create")),
):
    _ensure_assignable_user_type(current_user, body.type)
    org_id = current_user.org_id if current_user.type != "superadmin" else body.org_id
    user = await svc.create_user(db, body, creator_org_id=org_id)
    await db.refresh(user)
    return user


@router.get("", response_model=PaginatedUserListResponse)
async def list_users(
    org_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:read")),
):
    filter_org = current_user.org_id if current_user.type != "superadmin" else org_id
    users, total = await svc.list_users(
        db, org_id=filter_org, department_id=department_id,
        search=search, limit=min(limit, 100), offset=offset,
    )
    return PaginatedUserListResponse(
        total=total,
        items=[UserListResponse.model_validate(u) for u in users],
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:read")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("/{user_id}/resource-overview", response_model=UserResourceOverviewResponse)
async def get_user_resource_overview(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:read")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    groups = await svc.get_user_resource_overview(db, user)
    return {"user": user, "groups": groups}


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:update")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _ensure_manageable_user(current_user, user)
    _ensure_assignable_user_type(current_user, body.type)
    user = await svc.update_user(db, user, body)
    await db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:delete")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _ensure_manageable_user(current_user, user)
    await svc.delete_user(db, user)
    return None


@router.put("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def set_password(
    user_id: uuid.UUID,
    body: UserPasswordUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:update")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _ensure_manageable_user(current_user, user)
    await svc.set_password(db, user, body.password)
    return None


@router.put("/{user_id}/roles", status_code=status.HTTP_204_NO_CONTENT)
async def set_roles(
    user_id: uuid.UUID,
    body: UserRolesUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("user:update")),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    user = await svc.get_user(db, user_id, org_id=org_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _ensure_manageable_user(current_user, user)
    await svc.set_roles(db, user, body.role_ids)
    return None

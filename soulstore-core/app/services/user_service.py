import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserRolesUpdate


async def create_user(
    db: AsyncSession,
    data: UserCreate,
    creator_org_id: uuid.UUID | None = None,
) -> User:
    result = await db.execute(select(User).where(User.username == data.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")
    user = User(
        username=data.username,
        display_name=data.display_name or "",
        email=data.email,
        phone=data.phone,
        password_hash=hash_password(data.password),
        type=data.type,
        status="active",
        org_id=data.org_id or creator_org_id,
        department_ids=[str(d) for d in data.department_ids],
        role_ids=[str(r) for r in data.role_ids],
    )
    db.add(user)
    await db.flush()
    return user


async def get_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return None
    if org_id is not None and user.org_id != org_id and user.type != "superadmin":
        return None
    return user


async def list_users(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[User]:
    q = select(User).order_by(User.created_at.desc())
    if org_id is not None:
        q = q.where(User.org_id == org_id)
    if department_id is not None:
        q = q.where(User.department_ids.contains([str(department_id)]))
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_user(db: AsyncSession, user: User, data: UserUpdate) -> User:
    if data.display_name is not None:
        user.display_name = data.display_name
    if data.email is not None:
        user.email = data.email
    if data.phone is not None:
        user.phone = data.phone
    if data.type is not None:
        user.type = data.type
    if data.status is not None:
        user.status = data.status
    if data.org_id is not None:
        user.org_id = data.org_id
    if data.department_ids is not None:
        user.department_ids = [str(d) for d in data.department_ids]
    if data.role_ids is not None:
        user.role_ids = [str(r) for r in data.role_ids]
    await db.flush()
    return user


async def set_password(db: AsyncSession, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    await db.flush()


async def set_roles(db: AsyncSession, user: User, role_ids: list[uuid.UUID]) -> None:
    user.role_ids = [str(r) for r in role_ids]
    await db.flush()


async def delete_user(db: AsyncSession, user: User) -> None:
    user.status = "disabled"
    await db.flush()

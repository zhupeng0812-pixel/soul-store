import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.builtin_roles import BUILTIN_ROLE_SPECS
from app.models.role import Role
from app.schemas.role import RoleCreate, RoleUpdate


async def create_role(
    db: AsyncSession,
    data: RoleCreate,
    org_id: uuid.UUID | None = None,
) -> Role:
    result = await db.execute(
        select(Role).where(Role.org_id == org_id, Role.name == data.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role name already exists in this org")
    role = Role(
        org_id=data.org_id or org_id,
        name=data.name,
        display_name=data.display_name,
        description=data.description or "",
        is_builtin=False,
        permissions=data.permissions or [],
    )
    db.add(role)
    await db.flush()
    return role


async def get_role(
    db: AsyncSession,
    role_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> Role | None:
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        return None
    if org_id is not None and role.org_id is not None and role.org_id != org_id:
        return None
    return role


async def list_roles(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    include_builtin: bool = True,
    limit: int = 100,
    offset: int = 0,
) -> list[Role]:
    q = select(Role).order_by(Role.name)
    if org_id is not None:
        q = q.where((Role.org_id == org_id) | (Role.org_id.is_(None)))
    if not include_builtin:
        q = q.where(Role.is_builtin.is_(False))
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def ensure_builtin_roles(db: AsyncSession) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for spec in BUILTIN_ROLE_SPECS:
        result = await db.execute(
            select(Role).where(
                Role.name == spec["name"],
                Role.is_builtin.is_(True),
                Role.org_id.is_(None),
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.display_name = spec["display_name"]
            existing.description = spec["description"]
            existing.permissions = spec["permissions"]
            roles[spec["name"]] = existing
            continue

        role = Role(
            org_id=None,
            name=spec["name"],
            display_name=spec["display_name"],
            description=spec["description"],
            is_builtin=True,
            permissions=spec["permissions"],
        )
        db.add(role)
        await db.flush()
        roles[spec["name"]] = role
    return roles


async def update_role(db: AsyncSession, role: Role, data: RoleUpdate) -> Role:
    if role.is_builtin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot update builtin role")
    if data.name is not None:
        role.name = data.name
    if data.display_name is not None:
        role.display_name = data.display_name
    if data.description is not None:
        role.description = data.description
    if data.permissions is not None:
        role.permissions = data.permissions
    await db.flush()
    return role


async def delete_role(db: AsyncSession, role: Role) -> None:
    if role.is_builtin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete builtin role")
    await db.delete(role)
    await db.flush()

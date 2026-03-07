import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.role import Role
from app.models.user import User


def is_superadmin(user: User | None) -> bool:
    return getattr(user, "type", None) == "superadmin"


def is_admin(user: User | None) -> bool:
    return getattr(user, "type", None) in {"superadmin", "admin"}


def org_scope(user: User) -> uuid.UUID | None:
    return None if is_superadmin(user) else user.org_id


def owner_scope(user: User) -> uuid.UUID | None:
    return None if is_admin(user) else user.id


def api_key_permissions(user: User) -> list[str] | None:
    return getattr(user, "_api_key_permissions", None)


async def collect_user_permissions(db: AsyncSession, user: User) -> set[str]:
    if is_admin(user):
        return {"*"}

    role_ids = user.role_ids or []
    if not role_ids:
        return set()

    role_uuids = [uuid.UUID(rid) if isinstance(rid, str) else rid for rid in role_ids]
    result = await db.execute(select(Role).where(Role.id.in_(role_uuids)))
    permissions: set[str] = set()
    for role in result.scalars().all():
        permissions.update(role.permissions or [])
    return permissions

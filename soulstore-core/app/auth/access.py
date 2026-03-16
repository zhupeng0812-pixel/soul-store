import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.role import Role
from app.models.user import User

_USER_TYPE_LEVELS = {
    "normal": 0,
    "admin": 1,
    "superadmin": 2,
}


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


def user_type_level(user: User | str | None) -> int:
    user_type = getattr(user, "type", user)
    return _USER_TYPE_LEVELS.get(user_type, -1)


def can_assign_user_type(actor: User | str | None, assigned_type: str | None) -> bool:
    if assigned_type is None:
        return True
    return user_type_level(actor) >= user_type_level(assigned_type)


# Implicit permissions granted to every normal authenticated user.
# These cover basic "own-resource" access; owner_scope already ensures
# users can only see/modify their own resources.
_NORMAL_USER_IMPLICIT_PERMISSIONS: set[str] = {
    "shell:read",
    "shell:create",
    "shell:update",
    "soul:read",
    "soul:create",
    "soul:update",
}


async def collect_user_permissions(db: AsyncSession, user: User) -> set[str]:
    if is_admin(user):
        return {"*"}

    permissions = set(_NORMAL_USER_IMPLICIT_PERMISSIONS)

    role_ids = user.role_ids or []
    if not role_ids:
        return permissions

    role_uuids = [uuid.UUID(rid) if isinstance(rid, str) else rid for rid in role_ids]
    result = await db.execute(select(Role).where(Role.id.in_(role_uuids)))
    for role in result.scalars().all():
        permissions.update(role.permissions or [])
    return permissions

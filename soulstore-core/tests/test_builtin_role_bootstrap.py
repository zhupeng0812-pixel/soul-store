from sqlalchemy import delete, select

from app.db.database import async_session
from app.models.role import Role
from app.services import role_service


async def test_ensure_builtin_roles_bootstraps_missing_roles():
    async with async_session() as session:
        await session.execute(
            delete(Role).where(
                Role.is_builtin.is_(True),
                Role.org_id.is_(None),
                Role.name.in_(["org_admin", "member"]),
            )
        )
        await session.commit()

        roles = await role_service.ensure_builtin_roles(session)
        await session.commit()

        assert set(roles.keys()) == {"org_admin", "member"}

        result = await session.execute(
            select(Role).where(
                Role.is_builtin.is_(True),
                Role.org_id.is_(None),
                Role.name.in_(["org_admin", "member"]),
            )
        )
        restored = {role.name for role in result.scalars().all()}
        assert restored == {"org_admin", "member"}

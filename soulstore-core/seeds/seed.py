"""
Seed superadmin user and a builtin soul template.
Run after: uv run alembic upgrade head
Usage: uv run python -m seeds.seed
"""
import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.config import settings
from app.db.database import async_session
from app.models.organization import Organization
from app.models.template import SoulTemplate
from app.models.user import User


async def ensure_superadmin(session: AsyncSession) -> User:
    result = await session.execute(
        select(User).where(User.username == settings.superadmin_username)
    )
    user = result.scalar_one_or_none()
    if user:
        print(f"Superadmin already exists: {user.username}")
        return user
    user = User(
        username=settings.superadmin_username,
        display_name="Super Admin",
        password_hash=hash_password(settings.superadmin_password),
        type="superadmin",
        status="active",
        org_id=None,
    )
    session.add(user)
    await session.flush()
    print(f"Created superadmin: {user.username}")
    return user


async def ensure_builtin_template(session: AsyncSession, author_id: uuid.UUID) -> None:
    result = await session.execute(
        select(SoulTemplate).where(
            SoulTemplate.name == "default",
            SoulTemplate.is_builtin.is_(True),
        )
    )
    if result.scalar_one_or_none():
        print("Builtin template 'default' already exists")
        return
    tpl = SoulTemplate(
        name="default",
        description="Default soul template with minimal sections",
        category="general",
        tags=["default", "minimal"],
        icon="🤖",
        is_builtin=True,
        soul="# Soul\n\nDescribe the soul's purpose and core.\n",
        identity="# Identity\n\nDefine identity and persona.\n",
        user="# User\n\nUser-facing instructions.\n",
        agents="# Agents\n\nAgent definitions.\n",
        bootstrap="# Bootstrap\n\nStartup behavior.\n",
        tools="# Tools\n\nAvailable tools.\n",
        heartbeat="# Heartbeat\n\nHeartbeat / scheduling.\n",
        usage_count=0,
        author_id=author_id,
        org_id=None,
    )
    session.add(tpl)
    await session.flush()
    print("Created builtin template: default")


async def main() -> None:
    async with async_session() as session:
        try:
            user = await ensure_superadmin(session)
            await ensure_builtin_template(session, user.id)
            await session.commit()
        except Exception as e:
            await session.rollback()
            raise e


if __name__ == "__main__":
    asyncio.run(main())

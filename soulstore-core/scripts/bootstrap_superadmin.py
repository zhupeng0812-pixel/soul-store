"""Ensure the configured superadmin account exists.

Usage:
  uv run python scripts/bootstrap_superadmin.py

Environment:
  SOUL_DEPLOY_RESET_SUPERADMIN_PASSWORD=1  # optional, reset existing password to config value
"""
import asyncio
import os
import sys

from sqlalchemy import select

from app.auth.password import hash_password
from app.config import settings
from app.db.database import async_session
from app.models.organization import Organization  # noqa: F401
from app.models.user import User


def _env_truthy(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


async def main() -> None:
    reset_password = _env_truthy("SOUL_DEPLOY_RESET_SUPERADMIN_PASSWORD", default=False)

    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.username == settings.superadmin_username)
        )
        user = result.scalar_one_or_none()

        if user:
            if user.type != "superadmin":
                print(
                    f"User '{settings.superadmin_username}' already exists but is not superadmin.",
                    file=sys.stderr,
                )
                sys.exit(1)

            if reset_password:
                user.password_hash = hash_password(settings.superadmin_password)
                await session.commit()
                print(
                    f"Superadmin '{settings.superadmin_username}' already exists; "
                    "password reset to config value."
                )
            else:
                print(
                    f"Superadmin '{settings.superadmin_username}' already exists; "
                    "password unchanged."
                )
            return

        user = User(
            username=settings.superadmin_username,
            display_name="Super Admin",
            password_hash=hash_password(settings.superadmin_password),
            type="superadmin",
            status="active",
            org_id=None,
            department_ids=[],
            role_ids=[],
            external_ids={},
        )
        session.add(user)
        await session.commit()
        print(f"Created superadmin: {settings.superadmin_username}")


if __name__ == "__main__":
    asyncio.run(main())

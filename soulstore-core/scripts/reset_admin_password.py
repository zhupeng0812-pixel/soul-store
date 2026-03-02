"""仅重置 admin 用户密码为配置中的 superadmin_password。用法: uv run python scripts/reset_admin_password.py"""
import asyncio
import sys

from sqlalchemy import select

from app.auth.password import hash_password
from app.config import settings
from app.db.database import async_session
from app.models.user import User


async def main() -> None:
    async with async_session() as session:
        r = await session.execute(select(User).where(User.username == settings.superadmin_username))
        user = r.scalar_one_or_none()
        if not user:
            print(f"User '{settings.superadmin_username}' not found.", file=sys.stderr)
            sys.exit(1)
        user.password_hash = hash_password(settings.superadmin_password)
        await session.commit()
    print(f"Password for '{settings.superadmin_username}' has been reset to config value.")


if __name__ == "__main__":
    asyncio.run(main())

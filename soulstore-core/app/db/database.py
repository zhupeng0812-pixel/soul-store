import os

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

_engine_kw = {"echo": settings.debug}
if os.environ.get("SOULSTORE_TEST"):
    _engine_kw["poolclass"] = pool.NullPool
engine = create_async_engine(settings.database_url, **_engine_kw)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

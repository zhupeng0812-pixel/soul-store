import hashlib
import secrets
from datetime import datetime, timezone

import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.apikey import ApiKey
from app.schemas.apikey import ApiKeyCreate


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _prefix(key: str, length: int = 8) -> str:
    return key[:length] if len(key) >= length else key


def generate_key() -> str:
    return "sk_" + secrets.token_urlsafe(32)


async def create_apikey(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: ApiKeyCreate,
) -> tuple[ApiKey, str]:
    raw_key = generate_key()
    key_hash = _hash_key(raw_key)
    key_prefix = _prefix(raw_key, 12)
    apikey = ApiKey(
        user_id=user_id,
        name=data.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        permissions=data.permissions or [],
    )
    db.add(apikey)
    await db.flush()
    return apikey, raw_key


async def get_apikey(
    db: AsyncSession,
    apikey_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
) -> ApiKey | None:
    result = await db.execute(select(ApiKey).where(ApiKey.id == apikey_id))
    ak = result.scalar_one_or_none()
    if not ak:
        return None
    if user_id is not None and ak.user_id != user_id:
        return None
    return ak


async def list_apikeys(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[ApiKey]:
    result = await db.execute(
        select(ApiKey).where(ApiKey.user_id == user_id).order_by(ApiKey.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def verify_apikey(db: AsyncSession, raw_key: str) -> ApiKey | None:
    if not raw_key or not raw_key.startswith("sk_"):
        return None
    key_hash = _hash_key(raw_key)
    result = await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    ak = result.scalar_one_or_none()
    if not ak:
        return None
    ak.last_used_at = datetime.now(timezone.utc)
    await db.flush()
    return ak


async def delete_apikey(db: AsyncSession, apikey: ApiKey) -> None:
    await db.delete(apikey)
    await db.flush()

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_gateway import LLMClientKey
from app.models.user import User
from app.utils.crypto import decrypt_credential, encrypt_credential

DEFAULT_ALLOWED_ENDPOINTS = [
    "/v1/models",
    "/v1/chat/completions",
    "/v1/responses",
    "/v1/embeddings",
]


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _prefix(key: str, length: int = 12) -> str:
    return key[:length] if len(key) >= length else key


def generate_key() -> str:
    return "slk_" + secrets.token_urlsafe(32)


async def _get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


async def create_llm_client_key(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    source_type: str = "user",
    notes: str | None = None,
    expires_at: datetime | None = None,
    allowed_models: list[str] | None = None,
    is_default: bool = False,
    metadata_json: dict | None = None,
) -> tuple[LLMClientKey, str]:
    user = await _get_user(db, user_id)
    raw_key = generate_key()
    if is_default:
        current_defaults = (
            await db.execute(
                select(LLMClientKey).where(
                    LLMClientKey.user_id == user_id,
                    LLMClientKey.is_default.is_(True),
                    LLMClientKey.status == "active",
                )
            )
        ).scalars().all()
        for row in current_defaults:
            row.is_default = False
    key = LLMClientKey(
        user_id=user_id,
        org_id=user.org_id,
        name=name,
        key_prefix=_prefix(raw_key),
        key_hash=_hash_key(raw_key),
        key_secret_encrypted=encrypt_credential(raw_key),
        status="active",
        is_default=is_default,
        source_type=source_type,
        notes=notes,
        expires_at=expires_at,
        allowed_endpoints=list(DEFAULT_ALLOWED_ENDPOINTS),
        allowed_models=list(allowed_models or []),
        metadata_json=metadata_json or {},
    )
    db.add(key)
    await db.flush()
    return key, raw_key


async def ensure_default_llm_client_key(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> tuple[LLMClientKey, str | None]:
    now = datetime.now(timezone.utc)
    existing = (
        await db.execute(
            select(LLMClientKey).where(
                LLMClientKey.user_id == user_id,
                LLMClientKey.is_default.is_(True),
                LLMClientKey.status == "active",
            )
        )
    ).scalar_one_or_none()
    if existing and (existing.expires_at is None or existing.expires_at > now):
        return existing, None
    key, raw = await create_llm_client_key(
        db,
        user_id=user_id,
        name="Default LLM Key",
        source_type="default",
        is_default=True,
    )
    return key, raw


async def list_user_keys(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> list[LLMClientKey]:
    await ensure_default_llm_client_key(db, user_id=user_id)
    rows = (
        await db.execute(
            select(LLMClientKey)
            .where(LLMClientKey.user_id == user_id)
            .order_by(LLMClientKey.is_default.desc(), LLMClientKey.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


async def get_key(
    db: AsyncSession,
    *,
    key_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
) -> LLMClientKey | None:
    key = await db.get(LLMClientKey, key_id)
    if not key:
        return None
    if user_id is not None and key.user_id != user_id:
        return None
    return key


async def verify_llm_client_key(
    db: AsyncSession,
    *,
    raw_key: str,
) -> LLMClientKey | None:
    if not raw_key or not raw_key.startswith("slk_"):
        return None
    row = (
        await db.execute(
            select(LLMClientKey).where(LLMClientKey.key_hash == _hash_key(raw_key))
        )
    ).scalar_one_or_none()
    if not row or row.status != "active":
        return None
    now = datetime.now(timezone.utc)
    if row.expires_at is not None and row.expires_at <= now:
        row.status = "expired"
        row.last_used_at = now
        await db.flush()
        return None
    row.last_used_at = now
    await db.flush()
    return row


async def revoke_llm_client_key(
    db: AsyncSession,
    *,
    key: LLMClientKey,
) -> None:
    if key.is_default:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Default key must be rotated instead of revoked",
        )
    key.status = "revoked"
    key.revoked_at = datetime.now(timezone.utc)
    await db.flush()


async def rotate_llm_client_key(
    db: AsyncSession,
    *,
    key: LLMClientKey,
) -> tuple[LLMClientKey, str]:
    new_key, raw = await create_llm_client_key(
        db,
        user_id=key.user_id,
        name=key.name,
        source_type=key.source_type,
        notes=key.notes,
        expires_at=key.expires_at,
        allowed_models=list(key.allowed_models or []),
        is_default=bool(key.is_default),
        metadata_json=dict(key.metadata_json or {}),
    )
    key.status = "rotated"
    key.is_default = False
    key.revoked_at = datetime.now(timezone.utc)
    await db.flush()
    return new_key, raw


async def create_managed_openclaw_key(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    instance_id: uuid.UUID,
    instance_name: str,
) -> LLMClientKey:
    key, _ = await create_llm_client_key(
        db,
        user_id=user_id,
        name=f"OpenClaw {instance_name}",
        source_type="openclaw_managed",
        is_default=False,
        metadata_json={"instance_id": str(instance_id)},
    )
    return key


async def find_managed_openclaw_key_for_instance(
    db: AsyncSession,
    *,
    instance_id: uuid.UUID,
) -> LLMClientKey | None:
    rows = (
        await db.execute(
            select(LLMClientKey)
            .where(
                LLMClientKey.source_type == "openclaw_managed",
                LLMClientKey.status == "active",
            )
            .order_by(LLMClientKey.created_at.desc())
        )
    ).scalars().all()
    instance_id_str = str(instance_id)
    for row in rows:
        metadata = row.metadata_json or {}
        if str(metadata.get("instance_id") or "") == instance_id_str:
            return row
    return None


async def ensure_managed_openclaw_key(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    instance_id: uuid.UUID,
    instance_name: str,
) -> LLMClientKey:
    existing = await find_managed_openclaw_key_for_instance(
        db,
        instance_id=instance_id,
    )
    if existing is not None:
        return existing
    return await create_managed_openclaw_key(
        db,
        user_id=user_id,
        instance_id=instance_id,
        instance_name=instance_name,
    )


def decrypt_client_key_secret(key: LLMClientKey) -> str:
    return decrypt_credential(key.key_secret_encrypted)

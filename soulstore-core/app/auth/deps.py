import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import collect_user_permissions, is_admin
from app.auth.jwt import decode_token
from app.db.database import async_session, get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def _resolve_current_user(
    db: AsyncSession,
    *,
    token: str | None,
    api_key: str | None,
) -> User:
    if api_key:
        from app.services.apikey_service import verify_apikey
        ak = await verify_apikey(db, api_key)
        if ak:
            result = await db.execute(select(User).where(User.id == ak.user_id))
            user = result.scalar_one_or_none()
            if user and user.status == "active":
                setattr(user, "_api_key_permissions", list(ak.permissions or []))
                return user
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API Key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Try JWT decode first; if it fails, fall back to API key verification.
    # soul-agent sends API keys as Bearer <key> (no X-API-Key header).
    try:
        payload = decode_token(token)
    except HTTPException:
        from app.services.apikey_service import verify_apikey
        ak = await verify_apikey(db, token)
        if ak:
            result = await db.execute(select(User).where(User.id == ak.user_id))
            user = result.scalar_one_or_none()
            if user and user.status == "active":
                setattr(user, "_api_key_permissions", list(ak.permissions or []))
                return user
        raise
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_id = uuid.UUID(sub) if isinstance(sub, str) else sub
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier",
            headers={"WWW-Authenticate": "Bearer"},
        )
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
    api_key: str | None = Depends(api_key_header),
) -> User:
    return await _resolve_current_user(db, token=token, api_key=api_key)


async def get_current_user_stream(
    token: str | None = Depends(oauth2_scheme),
    api_key: str | None = Depends(api_key_header),
) -> User:
    async with async_session() as db:
        return await _resolve_current_user(db, token=token, api_key=api_key)


def require_admin_user(*permissions: str):
    async def _check(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if not is_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin only",
            )
        key_permissions = getattr(current_user, "_api_key_permissions", None)
        if not permissions or not key_permissions:
            return current_user
        # API Key 是用户的受限代理，命中管理路由时仍需满足 Key 权限子集。
        user_permissions = await collect_user_permissions(db, current_user)
        user_permissions &= set(key_permissions)
        for required in permissions:
            if required not in user_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions",
                )
        return current_user

    return _check


def require_permissions(*permissions: str):
    async def _check(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if not permissions:
            return current_user
        key_permissions = getattr(current_user, "_api_key_permissions", None)
        if is_admin(current_user) and not key_permissions:
            return current_user
        user_permissions = await collect_user_permissions(db, current_user)
        if key_permissions:
            user_permissions &= set(key_permissions)
        for required in permissions:
            if required not in user_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions",
                )
        return current_user

    return _check

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import decode_token
from app.db.database import get_db
from app.models.role import Role
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
    api_key: str | None = Depends(api_key_header),
) -> User:
    if api_key:
        from app.services.apikey_service import verify_apikey
        ak = await verify_apikey(db, api_key)
        if ak:
            result = await db.execute(select(User).where(User.id == ak.user_id))
            user = result.scalar_one_or_none()
            if user and user.status == "active":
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


def require_permissions(*permissions: str):
    async def _check(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if not permissions:
            return current_user
        if getattr(current_user, "type", None) == "superadmin":
            return current_user
        role_ids = current_user.role_ids or []
        if not role_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        role_uuids = [
            uuid.UUID(rid) if isinstance(rid, str) else rid for rid in role_ids
        ]
        result = await db.execute(select(Role).where(Role.id.in_(role_uuids)))
        roles = result.scalars().all()
        user_permissions: set[str] = set()
        for role in roles:
            for perm in role.permissions or []:
                user_permissions.add(perm)
        for required in permissions:
            if required not in user_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions",
                )
        return current_user

    return _check

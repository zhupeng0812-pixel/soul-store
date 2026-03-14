from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_access_token, create_refresh_token, decode_token
from app.auth.password import verify_password
from app.config import settings
from app.models.user import User
from app.schemas.auth import TokenResponse, UserInfo
from app.services.org_dingtalk_service import ResolvedDingtalkLoginConfig, resolve_runtime_login_config


def issue_tokens_for_user(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id), "type": "access"}),
        refresh_token=create_refresh_token({"sub": str(user.id), "type": "refresh"}),
    )


async def login(
    db: AsyncSession,
    username: str,
    password: str,
) -> TokenResponse:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive",
        )
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()
    return issue_tokens_for_user(user)


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> TokenResponse:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    import uuid

    try:
        user_id = uuid.UUID(sub) if isinstance(sub, str) else sub
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    return issue_tokens_for_user(user)


async def authenticate_dingtalk_user(
    db: AsyncSession,
    auth_code: str,
    org_id=None,
) -> User:
    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.user_service import create_user_from_dingtalk, find_user_by_dingtalk_union_id

    if org_id is None and settings.dingtalk_app_key and settings.dingtalk_app_secret:
        config = ResolvedDingtalkLoginConfig(
            org_id=None,
            app_key=settings.dingtalk_app_key,
            app_secret=settings.dingtalk_app_secret,
            redirect_uri=settings.dingtalk_redirect_uri,
            login_policy="auto_create_within_org" if settings.dingtalk_auto_register else "synced_only",
            source="env",
        )
    else:
        config = await resolve_runtime_login_config(db, org_id)

    token_data = await exchange_auth_code(
        auth_code,
        app_key=config.app_key,
        app_secret=config.app_secret,
    )
    dt_access_token = token_data.get("accessToken") or token_data.get("access_token")
    if not dt_access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="DingTalk authorization failed",
        )

    dt_user = await get_user_info(dt_access_token)
    union_id = dt_user.get("unionId")
    if not union_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Missing DingTalk unionId",
        )

    user = await find_user_by_dingtalk_union_id(db, union_id, org_id=config.org_id)
    if user is None and config.org_id is not None:
        cross_org_user = await find_user_by_dingtalk_union_id(db, union_id)
        if cross_org_user and cross_org_user.org_id != config.org_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This DingTalk account is already linked to another organization",
            )

    if not user:
        if config.login_policy == "synced_only":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This DingTalk account is not linked to a local user",
            )
        user = await create_user_from_dingtalk(
            db,
            dt_user,
            org_id=config.org_id,
            sync_status="pending_sync" if config.org_id is not None else "active",
        )

    sync_status = (user.external_ids or {}).get("dingtalk_sync_status")
    if sync_status == "removed":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This DingTalk account has been disabled",
        )

    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive",
        )

    return user


async def login_with_dingtalk(
    db: AsyncSession,
    auth_code: str,
    org_id=None,
) -> TokenResponse:
    user = await authenticate_dingtalk_user(db, auth_code, org_id=org_id)
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()
    return issue_tokens_for_user(user)


def user_to_info(user: User) -> UserInfo:
    return UserInfo(
        id=user.id,
        username=user.username,
        display_name=user.display_name or "",
        email=user.email,
        phone=user.phone,
        avatar=user.avatar,
        type=user.type,
        org_id=user.org_id,
        department_ids=user.department_ids or [],
        role_ids=user.role_ids or [],
        has_password=user.has_password,
        dingtalk_bound=bool((user.external_ids or {}).get("dingtalk_union_id")),
        dingtalk_sync_status=(user.external_ids or {}).get("dingtalk_sync_status"),
    )

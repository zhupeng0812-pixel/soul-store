from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_access_token, create_refresh_token, decode_token
from app.auth.password import verify_password
from app.config import settings
from app.models.user import User
from app.schemas.auth import TokenResponse, UserInfo


async def login(
    db: AsyncSession,
    username: str,
    password: str,
) -> TokenResponse:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    if not verify_password(password, user.password_hash):
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    if user.status != "active":
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive",
        )
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()
    payload = {"sub": str(user.id), "type": "access"}
    access = create_access_token(payload)
    refresh_payload = {"sub": str(user.id), "type": "refresh"}
    refresh = create_refresh_token(refresh_payload)
    return TokenResponse(access_token=access, refresh_token=refresh)


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> TokenResponse:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    sub = payload.get("sub")
    if not sub:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    import uuid

    try:
        user_id = uuid.UUID(sub) if isinstance(sub, str) else sub
    except (ValueError, TypeError):
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.status != "active":
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    access = create_access_token({"sub": str(user.id), "type": "access"})
    new_refresh = create_refresh_token({"sub": str(user.id), "type": "refresh"})
    return TokenResponse(access_token=access, refresh_token=new_refresh)


async def login_with_dingtalk(
    db: AsyncSession,
    auth_code: str,
) -> TokenResponse:
    """钉钉扫码登录：authCode → 换 token → 获取用户 → 查找或创建 → 签发 JWT。"""
    from fastapi import HTTPException, status as http_status

    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.user_service import (
        create_user_from_dingtalk,
        find_user_by_dingtalk_union_id,
    )

    if not settings.dingtalk_app_key:
        raise HTTPException(
            status_code=http_status.HTTP_501_NOT_IMPLEMENTED,
            detail="钉钉登录未配置",
        )

    # 1. authCode → accessToken
    token_data = await exchange_auth_code(auth_code)
    dt_access_token = token_data.get("accessToken")
    if not dt_access_token:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="钉钉授权失败",
        )

    # 2. accessToken → 用户信息
    dt_user = await get_user_info(dt_access_token)
    union_id = dt_user.get("unionId")
    if not union_id:
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="无法获取钉钉用户标识",
        )

    # 3. 查找已绑定用户
    user = await find_user_by_dingtalk_union_id(db, union_id)

    # 4. 自动注册
    if not user:
        if not settings.dingtalk_auto_register:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="该钉钉账号未绑定系统用户，请联系管理员",
            )
        user = await create_user_from_dingtalk(db, dt_user)

    if user.status != "active":
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="用户已被禁用",
        )

    # 5. 签发 JWT
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()
    access = create_access_token({"sub": str(user.id), "type": "access"})
    refresh = create_refresh_token({"sub": str(user.id), "type": "refresh"})
    return TokenResponse(access_token=access, refresh_token=refresh)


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
    )

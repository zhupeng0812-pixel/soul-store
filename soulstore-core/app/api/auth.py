from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.config import settings
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import (
    DingtalkBindRequest,
    DingtalkConfigResponse,
    DingtalkLoginRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserInfo,
)
from app.services.auth_service import login as do_login
from app.services.auth_service import login_with_dingtalk, refresh_tokens, user_to_info

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await do_login(db, body.username, body.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    return await refresh_tokens(db, body.refresh_token)


# ── 钉钉 SSO ────────────────────────────────────────────────────────


@router.get("/dingtalk/config", response_model=DingtalkConfigResponse)
async def dingtalk_config():
    """返回钉钉登录公开配置（AppKey 和 redirect_uri），供前端初始化扫码组件。"""
    enabled = bool(settings.dingtalk_app_key and settings.dingtalk_app_secret)
    return DingtalkConfigResponse(
        enabled=enabled,
        app_key=settings.dingtalk_app_key if enabled else "",
        redirect_uri=settings.dingtalk_redirect_uri if enabled else "",
    )


@router.post("/dingtalk", response_model=TokenResponse)
async def auth_dingtalk(
    body: DingtalkLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """钉钉扫码登录：前端传入 authCode，后端换 token 并签发 JWT。"""
    return await login_with_dingtalk(db, body.auth_code)


@router.post("/dingtalk/bind", response_model=UserInfo)
async def bind_dingtalk(
    body: DingtalkBindRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """已登录用户绑定钉钉账号。"""
    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.user_service import bind_dingtalk as do_bind

    token_data = await exchange_auth_code(body.auth_code)
    dt_user = await get_user_info(token_data["accessToken"])
    user = await do_bind(db, current_user, dt_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


@router.delete("/dingtalk/bind", response_model=UserInfo)
async def unbind_dingtalk(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """解绑钉钉账号（需已设置密码）。"""
    from app.services.user_service import unbind_dingtalk as do_unbind

    user = await do_unbind(db, current_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


# ── 其他 ────────────────────────────────────────────────────────────


@router.post("/logout")
async def logout():
    """登出：客户端丢弃 token。Phase 1 无服务端吊销。"""
    return {"message": "ok"}


@router.get("/me", response_model=UserInfo)
async def me(current_user: User = Depends(get_current_user)):
    return user_to_info(current_user)

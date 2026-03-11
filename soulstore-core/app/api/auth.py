import uuid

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
from app.schemas.dingtalk import DingtalkLoginOptionsResponse
from app.services.auth_service import login as do_login
from app.services.auth_service import login_with_dingtalk, refresh_tokens, user_to_info
from app.services import org_dingtalk_service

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


@router.get("/dingtalk/login-options", response_model=DingtalkLoginOptionsResponse)
async def dingtalk_login_options(
    db: AsyncSession = Depends(get_db),
):
    items = await org_dingtalk_service.list_public_login_options(db)
    return DingtalkLoginOptionsResponse(organizations=items)


@router.get("/dingtalk/config", response_model=DingtalkConfigResponse)
async def dingtalk_config(
    org_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    """返回钉钉登录公开配置（AppKey 和 redirect_uri），供前端初始化扫码组件。"""
    if org_id:
        return await org_dingtalk_service.get_public_login_config(db, org_id)

    enabled = bool(
        settings.dingtalk_app_key
        and settings.dingtalk_app_secret
        and settings.dingtalk_redirect_uri
    )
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
    return await login_with_dingtalk(db, body.auth_code, org_id=body.org_id)


@router.post("/dingtalk/bind", response_model=UserInfo)
async def bind_dingtalk(
    body: DingtalkBindRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """已登录用户绑定钉钉账号。"""
    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.user_service import bind_dingtalk as do_bind
    from app.services.org_dingtalk_service import resolve_runtime_login_config

    target_org_id = current_user.org_id or body.org_id
    config = await resolve_runtime_login_config(db, target_org_id)
    token_data = await exchange_auth_code(
        body.auth_code,
        app_key=config.app_key,
        app_secret=config.app_secret,
    )
    dt_access_token = token_data.get("accessToken") or token_data.get("access_token")
    if not dt_access_token:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="钉钉授权失败，未返回 access token",
        )
    dt_user = await get_user_info(dt_access_token)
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

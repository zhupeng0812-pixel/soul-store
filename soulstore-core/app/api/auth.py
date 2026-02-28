from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse, UserInfo
from app.services.auth_service import login as do_login
from app.services.auth_service import refresh_tokens, user_to_info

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


@router.post("/dingtalk")
async def auth_dingtalk():
    """Phase 2 预留：钉钉 OAuth 回调登录"""
    return {"message": "Not implemented in Phase 1"}


@router.post("/logout")
async def logout():
    """登出：客户端丢弃 token。Phase 1 无服务端吊销。"""
    return {"message": "ok"}


@router.get("/me", response_model=UserInfo)
async def me(current_user: User = Depends(get_current_user)):
    return user_to_info(current_user)

"""钉钉 OAuth2 扫码登录服务：authCode 换 token → 获取用户信息。"""

import httpx
from fastapi import HTTPException, status

from app.config import settings

DINGTALK_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/userAccessToken"
DINGTALK_USER_URL = "https://api.dingtalk.com/v1.0/contact/users/me"


def _ensure_configured() -> None:
    if not settings.dingtalk_app_key or not settings.dingtalk_app_secret:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="钉钉登录未配置",
        )


async def exchange_auth_code(auth_code: str) -> dict:
    """用钉钉 authCode 换取用户 accessToken。"""
    _ensure_configured()
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            DINGTALK_TOKEN_URL,
            json={
                "clientId": settings.dingtalk_app_key,
                "clientSecret": settings.dingtalk_app_secret,
                "code": auth_code,
                "grantType": "authorization_code",
            },
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"钉钉授权码无效或已过期: {resp.text}",
            )
        return resp.json()


async def get_user_info(access_token: str) -> dict:
    """用钉钉 accessToken 获取用户基本信息。"""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            DINGTALK_USER_URL,
            headers={"x-acs-dingtalk-access-token": access_token},
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取钉钉用户信息失败: {resp.text}",
            )
        return resp.json()

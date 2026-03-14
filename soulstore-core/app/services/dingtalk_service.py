"""钉钉 OAuth / 通讯录服务。"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException, status

from app.config import settings

DINGTALK_USER_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/userAccessToken"
DINGTALK_APP_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/accessToken"
DINGTALK_USER_URL = "https://api.dingtalk.com/v1.0/contact/users/me"
DINGTALK_OAPI_BASE = "https://oapi.dingtalk.com"


def _ensure_credentials(
    app_key: str | None = None,
    app_secret: str | None = None,
) -> tuple[str, str]:
    resolved_key = (app_key or settings.dingtalk_app_key or "").strip()
    resolved_secret = (app_secret or settings.dingtalk_app_secret or "").strip()
    if not resolved_key or not resolved_secret:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="钉钉登录未配置",
        )
    return resolved_key, resolved_secret


def _ensure_configured() -> None:
    _ensure_credentials()


def _extract_access_token(data: dict[str, Any]) -> str | None:
    return (
        data.get("accessToken")
        or data.get("access_token")
        or (data.get("result") or {}).get("accessToken")
        or (data.get("result") or {}).get("access_token")
    )


def _extract_result(data: dict[str, Any]) -> Any:
    if "result" in data:
        return data["result"]
    return data


def _ensure_oapi_success(data: dict[str, Any], prefix: str) -> dict[str, Any]:
    errcode = data.get("errcode", 0)
    if errcode not in (0, "0", None):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"{prefix}: {data.get('errmsg') or data.get('message') or 'unknown error'}",
        )
    return data


async def exchange_auth_code(
    auth_code: str,
    *,
    app_key: str | None = None,
    app_secret: str | None = None,
) -> dict:
    """用钉钉 authCode 换取用户 accessToken。"""
    resolved_key, resolved_secret = _ensure_credentials(app_key, app_secret)
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            DINGTALK_USER_TOKEN_URL,
            json={
                "clientId": resolved_key,
                "clientSecret": resolved_secret,
                "code": auth_code,
                "grantType": "authorization_code",
            },
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"钉钉授权码无效或已过期: {resp.text}",
            )
        data = resp.json()
        if not _extract_access_token(data):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="钉钉授权失败，未返回 access token",
            )
        return data


async def get_user_info(access_token: str) -> dict:
    """用钉钉 accessToken 获取用户基本信息。"""
    async with httpx.AsyncClient(timeout=15) as client:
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


async def get_app_access_token(
    *,
    app_key: str | None = None,
    app_secret: str | None = None,
) -> dict:
    """获取钉钉应用 access token，用于组织通讯录同步。"""
    resolved_key, resolved_secret = _ensure_credentials(app_key, app_secret)
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            DINGTALK_APP_TOKEN_URL,
            json={
                "appKey": resolved_key,
                "appSecret": resolved_secret,
            },
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取钉钉应用 access token 失败: {resp.text}",
            )
        data = resp.json()
        if not _extract_access_token(data):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="钉钉应用 access token 响应无效",
            )
        return data


async def _post_oapi(
    path: str,
    access_token: str,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            f"{DINGTALK_OAPI_BASE}{path}",
            params={"access_token": access_token},
            json=body or {},
        )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"钉钉接口调用失败: {path}: {resp.text}",
            )
        return _ensure_oapi_success(resp.json(), f"钉钉接口调用失败: {path}")


async def list_department_children(access_token: str, dept_id: int | str = 1) -> list[dict]:
    data = await _post_oapi(
        "/topapi/v2/department/listsub",
        access_token,
        {"dept_id": int(dept_id)},
    )
    result = _extract_result(data)
    if isinstance(result, dict):
        if isinstance(result.get("departments"), list):
            return result["departments"]
        if isinstance(result.get("dept_list"), list):
            return result["dept_list"]
    if isinstance(result, list):
        return result
    return []


async def list_department_users(access_token: str, dept_id: int | str) -> list[dict]:
    cursor = 0
    users: list[dict] = []
    while True:
        data = await _post_oapi(
            "/topapi/v2/user/list",
            access_token,
            {
                "dept_id": int(dept_id),
                "cursor": cursor,
                "size": 100,
                "contain_access_limit": True,
            },
        )
        result = _extract_result(data) or {}
        chunk = result.get("list") or result.get("user_list") or []
        if isinstance(chunk, list):
            users.extend(chunk)
        has_more = bool(result.get("has_more"))
        next_cursor = result.get("next_cursor")
        if not has_more:
            break
        cursor = int(next_cursor or 0)
    return users


async def get_user_by_userid(access_token: str, user_id: str) -> dict:
    data = await _post_oapi(
        "/topapi/v2/user/get",
        access_token,
        {"userid": user_id},
    )
    result = _extract_result(data)
    return result if isinstance(result, dict) else {}


async def get_userid_by_unionid(access_token: str, union_id: str) -> str | None:
    data = await _post_oapi(
        "/topapi/user/getbyunionid",
        access_token,
        {"unionid": union_id},
    )
    result = _extract_result(data)
    if isinstance(result, dict):
        return result.get("userid") or result.get("userId")
    return None

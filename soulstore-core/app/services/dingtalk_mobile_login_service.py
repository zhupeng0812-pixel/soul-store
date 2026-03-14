from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.dingtalk_desktop_login import DingtalkDesktopLogin
from app.schemas.auth import TokenResponse
from app.schemas.dingtalk import (
    DingtalkMobileLoginStartResponse,
)
from app.services.auth_service import authenticate_dingtalk_user, issue_tokens_for_user
from app.services.org_dingtalk_service import resolve_runtime_login_config

MOBILE_DINGTALK_AUTH_URL = "https://login.dingtalk.com/oauth2/auth"
MOBILE_DINGTALK_STATE_PREFIX = "soulstore-mobile:"
MOBILE_DINGTALK_STATE_TYPE = "dingtalk_mobile_state"
MOBILE_DINGTALK_LOGIN_TTL_MINUTES = 10
MOBILE_DINGTALK_REDIRECT = "soulmobile://auth/dingtalk"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _build_state_token(login: DingtalkDesktopLogin) -> str:
    payload = {
        "type": MOBILE_DINGTALK_STATE_TYPE,
        "sub": str(login.id),
        "org_id": str(login.org_id) if login.org_id else None,
        "redirect": login.redirect_path,
        "exp": login.expires_at,
    }
    signed = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return f"{MOBILE_DINGTALK_STATE_PREFIX}{signed}"


def _decode_state_token(raw_state: str) -> dict:
    if not isinstance(raw_state, str) or not raw_state.startswith(MOBILE_DINGTALK_STATE_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid mobile DingTalk login state",
        )

    token = raw_state[len(MOBILE_DINGTALK_STATE_PREFIX):]
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mobile DingTalk login state has expired or is invalid",
        ) from exc

    if payload.get("type") != MOBILE_DINGTALK_STATE_TYPE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid mobile DingTalk login state",
        )
    return payload


def _ensure_not_expired(login: DingtalkDesktopLogin) -> None:
    if login.expires_at <= _utcnow():
        if login.status not in {"expired", "exchanged"}:
            login.status = "expired"
            login.error_message = "Mobile DingTalk login transaction expired"
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Mobile DingTalk login expired, please restart the login flow",
        )


async def _load_login_by_id(
    db: AsyncSession,
    login_id: uuid.UUID,
) -> DingtalkDesktopLogin:
    result = await db.execute(
        select(DingtalkDesktopLogin).where(DingtalkDesktopLogin.id == login_id)
    )
    login = result.scalar_one_or_none()
    if not login:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mobile DingTalk login transaction not found",
        )
    return login


def _build_auth_url(*, app_key: str, redirect_uri: str, state_token: str) -> str:
    return f"{MOBILE_DINGTALK_AUTH_URL}?{urlencode({
        'redirect_uri': redirect_uri,
        'client_id': app_key,
        'scope': 'openid',
        'response_type': 'code',
        'state': state_token,
        'prompt': 'consent',
    })}"


async def start_dingtalk_mobile_login(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None,
) -> DingtalkMobileLoginStartResponse:
    config = await resolve_runtime_login_config(db, org_id)
    login = DingtalkDesktopLogin(
        org_id=config.org_id,
        status="pending",
        redirect_path=MOBILE_DINGTALK_REDIRECT,
        app_key_snapshot=config.app_key,
        redirect_uri_snapshot=config.redirect_uri,
        poll_token_hash=_hash_token(secrets.token_urlsafe(32)),
        expires_at=_utcnow() + timedelta(minutes=MOBILE_DINGTALK_LOGIN_TTL_MINUTES),
    )
    db.add(login)
    await db.flush()

    state_token = _build_state_token(login)
    return DingtalkMobileLoginStartResponse(
        login_id=login.id,
        org_id=login.org_id,
        app_key=config.app_key,
        redirect_uri=config.redirect_uri,
        state=state_token,
        redirect=login.redirect_path,
        auth_url=_build_auth_url(
            app_key=config.app_key,
            redirect_uri=config.redirect_uri,
            state_token=state_token,
        ),
        expires_at=login.expires_at,
    )


async def exchange_dingtalk_mobile_login(
    db: AsyncSession,
    *,
    auth_code: str,
    state_token: str,
) -> TokenResponse:
    payload = _decode_state_token(state_token)
    try:
        login_id = uuid.UUID(str(payload.get("sub")))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid mobile DingTalk login state",
        ) from exc

    login = await _load_login_by_id(db, login_id)
    _ensure_not_expired(login)

    if login.status == "exchanged":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mobile DingTalk login result already consumed",
        )

    expected_org_id = str(login.org_id) if login.org_id else ""
    state_org_id = str(payload.get("org_id") or "")
    if state_org_id != expected_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mobile DingTalk login organization mismatch",
        )

    state_redirect = str(payload.get("redirect") or "")
    if state_redirect != login.redirect_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mobile DingTalk login redirect mismatch",
        )

    config = await resolve_runtime_login_config(db, login.org_id)
    if (
        config.app_key != login.app_key_snapshot
        or config.redirect_uri != login.redirect_uri_snapshot
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="DingTalk login configuration changed, please restart the mobile login flow",
        )

    user = await authenticate_dingtalk_user(db, auth_code, org_id=login.org_id)
    now = _utcnow()
    user.last_login_at = now
    login.user_id = user.id
    login.status = "exchanged"
    login.completed_source = "mobile"
    login.completed_at = now
    login.authorized_at = now
    login.exchanged_at = now
    login.error_message = None
    await db.flush()

    return issue_tokens_for_user(user)

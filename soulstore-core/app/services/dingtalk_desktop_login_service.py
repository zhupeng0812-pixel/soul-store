from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit, urlunsplit

from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_access_token, create_refresh_token
from app.config import settings
from app.models.dingtalk_desktop_login import DingtalkDesktopLogin
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.schemas.dingtalk import (
    DingtalkDesktopLoginCompleteResponse,
    DingtalkDesktopLoginStartResponse,
    DingtalkDesktopLoginStatusResponse,
)
from app.services.auth_service import authenticate_dingtalk_user
from app.services.org_dingtalk_service import resolve_runtime_login_config

DESKTOP_DINGTALK_STATE_PREFIX = "soulstore-desktop:"
DESKTOP_DINGTALK_STATE_TYPE = "dingtalk_desktop_state"
DESKTOP_DINGTALK_LOGIN_TTL_MINUTES = 10
DESKTOP_DINGTALK_REDIRECT_FALLBACK = "/desktop/workspaces"
DESKTOP_DINGTALK_AUTH_URL = "https://login.dingtalk.com/oauth2/auth"
FINALIZED_DINGTALK_DESKTOP_LOGIN_STATUSES = {"authorized", "exchanged"}
DESKTOP_DINGTALK_CALLBACK_PATH = "/api/v1/auth/dingtalk/desktop/callback"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_desktop_redirect(value: str | None) -> str:
    normalized = (value or "").strip()
    if normalized.startswith("/desktop"):
        return normalized
    return DESKTOP_DINGTALK_REDIRECT_FALLBACK


def _hash_poll_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _build_state_token(login: DingtalkDesktopLogin) -> str:
    payload = {
        "type": DESKTOP_DINGTALK_STATE_TYPE,
        "sub": str(login.id),
        "org_id": str(login.org_id) if login.org_id else None,
        "redirect": login.redirect_path,
        "exp": login.expires_at,
    }
    signed = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return f"{DESKTOP_DINGTALK_STATE_PREFIX}{signed}"


def _build_auth_url(*, app_key: str, redirect_uri: str, state_token: str) -> str:
    return f"{DESKTOP_DINGTALK_AUTH_URL}?{urlencode({
        'redirect_uri': redirect_uri,
        'client_id': app_key,
        'scope': 'openid',
        'response_type': 'code',
        'state': state_token,
        'prompt': 'consent',
    })}"


def _derive_desktop_callback_uri(public_redirect_uri: str) -> str:
    parts = urlsplit((public_redirect_uri or "").strip())
    if not parts.scheme or not parts.netloc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desktop DingTalk login redirect_uri is invalid",
        )
    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            DESKTOP_DINGTALK_CALLBACK_PATH,
            "",
            "",
        )
    )


def _decode_state_token(raw_state: str) -> dict:
    if not isinstance(raw_state, str) or not raw_state.startswith(DESKTOP_DINGTALK_STATE_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid desktop DingTalk login state",
        )

    token = raw_state[len(DESKTOP_DINGTALK_STATE_PREFIX):]
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desktop DingTalk login state has expired or is invalid",
        ) from exc

    if payload.get("type") != DESKTOP_DINGTALK_STATE_TYPE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid desktop DingTalk login state",
        )
    return payload


def _ensure_not_expired(login: DingtalkDesktopLogin) -> None:
    if login.expires_at <= _utcnow():
        if login.status not in {"expired", "exchanged"}:
            login.status = "expired"
            login.error_message = "Desktop DingTalk login transaction expired"
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Desktop DingTalk login expired, please restart the QR flow",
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
            detail="Desktop DingTalk login transaction not found",
        )
    return login


async def _load_login_for_device(
    db: AsyncSession,
    login_id: uuid.UUID,
    poll_token: str,
) -> DingtalkDesktopLogin:
    login = await _load_login_by_id(db, login_id)
    if not secrets.compare_digest(login.poll_token_hash, _hash_poll_token(poll_token)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid desktop DingTalk poll token",
        )
    _ensure_not_expired(login)
    return login


def _to_status_response(login: DingtalkDesktopLogin) -> DingtalkDesktopLoginStatusResponse:
    return DingtalkDesktopLoginStatusResponse(
        login_id=login.id,
        org_id=login.org_id,
        status=login.status,
        redirect=login.redirect_path,
        expires_at=login.expires_at,
        authorized_at=login.authorized_at,
        exchanged_at=login.exchanged_at,
        error_message=login.error_message,
    )


async def start_dingtalk_desktop_login(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None,
    redirect: str | None,
) -> DingtalkDesktopLoginStartResponse:
    config = await resolve_runtime_login_config(db, org_id)
    desktop_callback_uri = _derive_desktop_callback_uri(config.redirect_uri)
    poll_token = secrets.token_urlsafe(32)
    login = DingtalkDesktopLogin(
        org_id=config.org_id,
        status="pending",
        redirect_path=_normalize_desktop_redirect(redirect),
        app_key_snapshot=config.app_key,
        redirect_uri_snapshot=desktop_callback_uri,
        poll_token_hash=_hash_poll_token(poll_token),
        expires_at=_utcnow() + timedelta(minutes=DESKTOP_DINGTALK_LOGIN_TTL_MINUTES),
    )
    db.add(login)
    await db.flush()
    state_token = _build_state_token(login)

    return DingtalkDesktopLoginStartResponse(
        login_id=login.id,
        org_id=login.org_id,
        app_key=config.app_key,
        redirect_uri=desktop_callback_uri,
        state=state_token,
        poll_token=poll_token,
        redirect=login.redirect_path,
        auth_url=_build_auth_url(
            app_key=config.app_key,
            redirect_uri=desktop_callback_uri,
            state_token=state_token,
        ),
        expires_at=login.expires_at,
    )


async def get_dingtalk_desktop_login_status(
    db: AsyncSession,
    *,
    login_id: uuid.UUID,
    poll_token: str,
) -> DingtalkDesktopLoginStatusResponse:
    login = await _load_login_for_device(db, login_id, poll_token)
    await db.flush()
    return _to_status_response(login)


async def complete_dingtalk_desktop_login(
    db: AsyncSession,
    *,
    auth_code: str,
    state_token: str,
) -> DingtalkDesktopLoginCompleteResponse:
    payload = _decode_state_token(state_token)
    try:
        login_id = uuid.UUID(str(payload.get("sub")))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid desktop DingTalk login state",
        ) from exc

    login = await _load_login_by_id(db, login_id)
    _ensure_not_expired(login)

    if login.status in FINALIZED_DINGTALK_DESKTOP_LOGIN_STATUSES and login.user_id:
        return DingtalkDesktopLoginCompleteResponse(
            ok=True,
            login_id=login.id,
            status=login.status,
            redirect=login.redirect_path,
        )

    expected_org_id = str(login.org_id) if login.org_id else ""
    state_org_id = str(payload.get("org_id") or "")
    if state_org_id != expected_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desktop DingTalk login organization mismatch",
        )

    state_redirect = str(payload.get("redirect") or "")
    if state_redirect != login.redirect_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desktop DingTalk login redirect mismatch",
        )

    config = await resolve_runtime_login_config(db, login.org_id)
    if config.app_key != login.app_key_snapshot:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="DingTalk login configuration changed, please restart the QR flow",
        )

    user = await authenticate_dingtalk_user(db, auth_code, org_id=login.org_id)
    login.user_id = user.id
    login.status = "authorized"
    login.completed_source = "web"
    login.completed_at = _utcnow()
    login.authorized_at = login.completed_at
    login.error_message = None
    await db.flush()

    return DingtalkDesktopLoginCompleteResponse(
        ok=True,
        login_id=login.id,
        status=login.status,
        redirect=login.redirect_path,
    )


async def exchange_dingtalk_desktop_login(
    db: AsyncSession,
    *,
    login_id: uuid.UUID,
    poll_token: str,
) -> TokenResponse:
    login = await _load_login_for_device(db, login_id, poll_token)

    if login.status == "exchanged":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Desktop DingTalk login result already consumed",
        )
    if login.status != "authorized" or not login.user_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Desktop DingTalk login is not authorized yet",
        )

    result = await db.execute(select(User).where(User.id == login.user_id))
    user = result.scalar_one_or_none()
    if not user or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    now = _utcnow()
    user.last_login_at = now
    login.status = "exchanged"
    login.exchanged_at = now
    login.error_message = None
    await db.flush()

    return TokenResponse(
        access_token=create_access_token({"sub": str(user.id), "type": "access"}),
        refresh_token=create_refresh_token({"sub": str(user.id), "type": "refresh"}),
    )

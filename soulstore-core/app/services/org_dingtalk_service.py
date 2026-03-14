from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.org_dingtalk_config import OrgDingtalkConfig
from app.models.organization import Organization
from app.schemas.dingtalk import (
    DingtalkConfigVerifyResponse,
    DingtalkPublicConfigResponse,
    DingtalkPublicLoginOptionResponse,
    OrgDingtalkConfigResponse,
    OrgDingtalkConfigUpsert,
)
from app.services.dingtalk_service import get_app_access_token
from app.utils.crypto import decrypt_credential, encrypt_credential


@dataclass
class ResolvedDingtalkLoginConfig:
    org_id: uuid.UUID | None
    app_key: str
    app_secret: str
    redirect_uri: str
    login_policy: str
    source: str = "db"
    corp_id: str | None = None


def _mask_secret(encrypted: str | None) -> str:
    if not encrypted:
        return ""
    return "********"


def _ensure_redirect_uri(value: str) -> str:
    normalized = (value or "").strip()
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="redirect_uri 不能为空",
        )
    return normalized


def _ensure_app_key(value: str) -> str:
    normalized = (value or "").strip()
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="app_key 不能为空",
        )
    return normalized


def _normalize_policy(value: str) -> str:
    if value not in ("synced_only", "auto_create_within_org"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不支持的登录策略",
        )
    return value


def to_response(config: OrgDingtalkConfig) -> OrgDingtalkConfigResponse:
    return OrgDingtalkConfigResponse(
        id=config.id,
        org_id=config.org_id,
        enabled=config.enabled,
        app_key=config.app_key or "",
        redirect_uri=config.redirect_uri or "",
        login_policy=config.login_policy or "synced_only",
        corp_id=config.corp_id,
        has_secret=bool(config.app_secret_encrypted),
        app_secret_masked=_mask_secret(config.app_secret_encrypted),
        last_verified_at=config.last_verified_at,
        last_verified_result_json=config.last_verified_result_json or {},
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


async def get_org_config(db: AsyncSession, org_id: uuid.UUID) -> OrgDingtalkConfig | None:
    result = await db.execute(
        select(OrgDingtalkConfig).where(OrgDingtalkConfig.org_id == org_id)
    )
    return result.scalar_one_or_none()


async def get_org_config_or_404(db: AsyncSession, org_id: uuid.UUID) -> OrgDingtalkConfig:
    config = await get_org_config(db, org_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该组织尚未配置钉钉登录",
        )
    return config


async def upsert_org_config(
    db: AsyncSession,
    org_id: uuid.UUID,
    body: OrgDingtalkConfigUpsert,
    *,
    actor_id: uuid.UUID | None,
) -> OrgDingtalkConfig:
    config = await get_org_config(db, org_id)
    if not config:
        config = OrgDingtalkConfig(
            org_id=org_id,
            created_by=actor_id,
        )
        db.add(config)

    config.enabled = body.enabled
    config.app_key = _ensure_app_key(body.app_key)
    config.redirect_uri = _ensure_redirect_uri(body.redirect_uri)
    config.login_policy = _normalize_policy(body.login_policy)
    config.corp_id = (body.corp_id or "").strip() or None
    config.updated_by = actor_id

    if body.app_secret is not None and body.app_secret.strip():
        config.app_secret_encrypted = encrypt_credential(body.app_secret.strip())

    if config.enabled and not config.app_secret_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="启用钉钉登录前必须提供 AppSecret",
        )

    await db.flush()
    return config


async def verify_org_config(
    db: AsyncSession,
    config: OrgDingtalkConfig,
) -> DingtalkConfigVerifyResponse:
    if not config.app_secret_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="当前组织尚未配置 AppSecret",
        )

    app_secret = decrypt_credential(config.app_secret_encrypted)
    token_data = await get_app_access_token(app_key=config.app_key, app_secret=app_secret)
    checked_at = datetime.now(timezone.utc)
    access_token = token_data.get("accessToken") or token_data.get("access_token")
    config.last_verified_at = checked_at
    config.last_verified_result_json = {
        "ok": True,
        "access_token_received": bool(access_token),
    }
    await db.flush()
    return DingtalkConfigVerifyResponse(
        ok=True,
        detail="钉钉配置校验通过",
        corp_id=config.corp_id,
        checked_at=checked_at,
    )


async def list_public_login_options(db: AsyncSession) -> list[DingtalkPublicLoginOptionResponse]:
    result = await db.execute(
        select(Organization, OrgDingtalkConfig)
        .join(OrgDingtalkConfig, OrgDingtalkConfig.org_id == Organization.id)
        .where(
            and_(
                OrgDingtalkConfig.enabled.is_(True),
                OrgDingtalkConfig.app_key != "",
                OrgDingtalkConfig.redirect_uri != "",
                OrgDingtalkConfig.app_secret_encrypted.is_not(None),
                OrgDingtalkConfig.app_secret_encrypted != "",
            )
        )
        .order_by(Organization.created_at.desc())
    )
    items: list[DingtalkPublicLoginOptionResponse] = []
    for org, _config in result.all():
        items.append(DingtalkPublicLoginOptionResponse(org_id=org.id, org_name=org.name))
    return items


async def get_public_login_config(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> DingtalkPublicConfigResponse:
    config = await get_org_config_or_404(db, org_id)
    if not config.enabled or not config.app_key or not config.redirect_uri or not config.app_secret_encrypted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该组织未启用钉钉登录",
        )
    return DingtalkPublicConfigResponse(
        enabled=True,
        org_id=org_id,
        app_key=config.app_key,
        redirect_uri=config.redirect_uri,
    )


async def resolve_runtime_login_config(
    db: AsyncSession,
    org_id: uuid.UUID | None,
) -> ResolvedDingtalkLoginConfig:
    if org_id is not None:
        config = await get_org_config_or_404(db, org_id)
        if not config.enabled or not config.app_secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="目标组织未启用钉钉登录",
            )
        if not config.redirect_uri:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="目标组织缺少 redirect_uri 配置",
            )
        return ResolvedDingtalkLoginConfig(
            org_id=config.org_id,
            app_key=config.app_key,
            app_secret=decrypt_credential(config.app_secret_encrypted),
            redirect_uri=config.redirect_uri,
            login_policy=config.login_policy,
            corp_id=config.corp_id,
        )

    # 兼容旧的单组织开发模式
    if settings.dingtalk_app_key and settings.dingtalk_app_secret and settings.dingtalk_redirect_uri:
        return ResolvedDingtalkLoginConfig(
            org_id=None,
            app_key=settings.dingtalk_app_key,
            app_secret=settings.dingtalk_app_secret,
            redirect_uri=settings.dingtalk_redirect_uri,
            login_policy="auto_create_within_org" if settings.dingtalk_auto_register else "synced_only",
            source="env",
        )

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="钉钉登录未配置",
    )

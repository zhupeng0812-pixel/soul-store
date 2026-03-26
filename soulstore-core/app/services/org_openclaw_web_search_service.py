from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.org_openclaw_web_search_config import OrgOpenClawWebSearchConfig
from app.schemas.openclaw_web_search import (
    OrgOpenClawWebSearchConfigResponse,
    OrgOpenClawWebSearchConfigUpsert,
)
from app.utils.crypto import decrypt_credential, encrypt_credential

DEFAULT_PROVIDER = "kimi"
SUPPORTED_PROVIDERS = {DEFAULT_PROVIDER}
PROVIDER_API_ENV_NAMES = {
    "kimi": "MOONSHOT_API_KEY",
}
PROVIDER_PLUGIN_IDS = {
    "kimi": "moonshot",
}


@dataclass
class ResolvedOpenClawWebSearchConfig:
    provider: str
    plugin_id: str
    api_env_name: str | None
    api_key: str | None
    base_url: str | None
    model: str | None
    source: str = "platform"


def _mask_secret(encrypted: str | None) -> str:
    if not encrypted:
        return ""
    return "********"


def _normalize_provider(value: str | None) -> str:
    normalized = (value or "").strip().lower() or DEFAULT_PROVIDER
    if normalized not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"暂不支持的 web_search provider: {normalized}",
        )
    return normalized


def _platform_provider() -> str:
    return _normalize_provider(settings.openclaw_web_search_provider)


def _platform_api_key(provider: str) -> str:
    if provider == "kimi":
        if (settings.openclaw_web_search_moonshot_api_key or "").strip():
            return (settings.openclaw_web_search_moonshot_api_key or "").strip()
        return (settings.openclaw_web_search_kimi_api_key or "").strip()
    return ""


def _platform_base_url(provider: str) -> str:
    if provider == "kimi":
        if (settings.openclaw_web_search_moonshot_base_url or "").strip():
            return (settings.openclaw_web_search_moonshot_base_url or "").strip()
        return (settings.openclaw_web_search_kimi_base_url or "").strip()
    return ""


def _platform_model(provider: str) -> str:
    if provider == "kimi":
        if (settings.openclaw_web_search_moonshot_model or "").strip():
            return (settings.openclaw_web_search_moonshot_model or "").strip()
        return (settings.openclaw_web_search_kimi_model or "").strip()
    return ""


def to_response(config: OrgOpenClawWebSearchConfig) -> OrgOpenClawWebSearchConfigResponse:
    return OrgOpenClawWebSearchConfigResponse(
        id=config.id,
        org_id=config.org_id,
        enabled=config.enabled,
        provider=_normalize_provider(config.provider),
        has_api_key=bool(config.api_key_encrypted),
        api_key_masked=_mask_secret(config.api_key_encrypted),
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


async def get_org_config(db: AsyncSession, org_id: uuid.UUID) -> OrgOpenClawWebSearchConfig | None:
    result = await db.execute(
        select(OrgOpenClawWebSearchConfig).where(OrgOpenClawWebSearchConfig.org_id == org_id)
    )
    return result.scalar_one_or_none()


async def get_org_config_or_404(db: AsyncSession, org_id: uuid.UUID) -> OrgOpenClawWebSearchConfig:
    config = await get_org_config(db, org_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该组织尚未配置 OpenClaw Web Search 覆盖",
        )
    return config


async def upsert_org_config(
    db: AsyncSession,
    org_id: uuid.UUID,
    body: OrgOpenClawWebSearchConfigUpsert,
    *,
    actor_id: uuid.UUID | None,
) -> OrgOpenClawWebSearchConfig:
    config = await get_org_config(db, org_id)
    if not config:
        config = OrgOpenClawWebSearchConfig(
            org_id=org_id,
            created_by=actor_id,
        )
        db.add(config)

    provider = _normalize_provider(body.provider)
    config.enabled = bool(body.enabled)
    config.provider = provider
    config.updated_by = actor_id

    if body.api_key is not None and body.api_key.strip():
        config.api_key_encrypted = encrypt_credential(body.api_key.strip())

    if config.enabled and not config.api_key_encrypted and not _platform_api_key(provider):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="启用组织级覆盖前，必须提供组织 API Key，或先配置平台默认 API Key",
        )

    await db.flush()
    return config


async def resolve_effective_config(
    db: AsyncSession,
    org_id: uuid.UUID | None,
) -> ResolvedOpenClawWebSearchConfig:
    platform_provider = _platform_provider()
    platform_plugin_id = PROVIDER_PLUGIN_IDS.get(platform_provider, platform_provider)
    platform_env_name = PROVIDER_API_ENV_NAMES.get(platform_provider)
    platform_key = _platform_api_key(platform_provider) or None
    platform_base_url = _platform_base_url(platform_provider) or None
    platform_model = _platform_model(platform_provider) or None

    if org_id is not None:
        config = await get_org_config(db, org_id)
        if config and config.enabled:
            provider = _normalize_provider(config.provider)
            api_key = (
                decrypt_credential(config.api_key_encrypted)
                if config.api_key_encrypted
                else (_platform_api_key(provider) or None)
            )
            return ResolvedOpenClawWebSearchConfig(
                provider=provider,
                plugin_id=PROVIDER_PLUGIN_IDS.get(provider, provider),
                api_env_name=PROVIDER_API_ENV_NAMES.get(provider),
                api_key=api_key,
                base_url=_platform_base_url(provider) or None,
                model=_platform_model(provider) or None,
                source="org",
            )

    return ResolvedOpenClawWebSearchConfig(
        provider=platform_provider,
        plugin_id=platform_plugin_id,
        api_env_name=platform_env_name,
        api_key=platform_key,
        base_url=platform_base_url,
        model=platform_model,
        source="platform",
    )


def build_runtime_env(config: ResolvedOpenClawWebSearchConfig | None) -> dict[str, str]:
    if not config or not config.api_env_name or not config.api_key:
        return {}
    return {config.api_env_name: config.api_key}

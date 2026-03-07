"""Model Provider 管理服务。"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.model_provider import Model, ModelProvider
from app.schemas.model import ModelProviderCreate, ModelProviderUpdate
from app.utils.crypto import encrypt_credential


async def create_provider(
    db: AsyncSession,
    data: ModelProviderCreate,
    org_id: uuid.UUID | None = None,
) -> ModelProvider:
    api_key_encrypted = None
    if data.api_key:
        api_key_encrypted = encrypt_credential(data.api_key)

    provider = ModelProvider(
        org_id=org_id,
        name=data.name,
        display_name=data.display_name,
        api_type=data.api_type,
        base_url=data.base_url,
        api_key_encrypted=api_key_encrypted,
        is_builtin=False,
        enabled=data.enabled,
        config=data.config or {},
    )
    db.add(provider)
    await db.flush()
    return provider


async def list_providers(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> list[ModelProvider]:
    q = select(ModelProvider).order_by(
        ModelProvider.is_builtin.desc(), ModelProvider.name.asc()
    )
    if org_id is not None:
        q = q.where(
            (ModelProvider.org_id == org_id) | (ModelProvider.org_id.is_(None))
        )
    if enabled_only:
        q = q.where(ModelProvider.enabled.is_(True))
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_provider(
    db: AsyncSession,
    provider_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> ModelProvider | None:
    result = await db.execute(
        select(ModelProvider).where(ModelProvider.id == provider_id)
    )
    provider = result.scalar_one_or_none()
    if not provider:
        return None
    if org_id is not None and provider.org_id not in (None, org_id):
        return None
    if enabled_only and not provider.enabled:
        return None
    return provider


async def update_provider(
    db: AsyncSession,
    provider: ModelProvider,
    data: ModelProviderUpdate,
) -> ModelProvider:
    if data.name is not None:
        provider.name = data.name
    if data.display_name is not None:
        provider.display_name = data.display_name
    if data.api_type is not None:
        provider.api_type = data.api_type
    if data.base_url is not None:
        provider.base_url = data.base_url
    if data.api_key is not None:
        provider.api_key_encrypted = encrypt_credential(data.api_key)
    if data.enabled is not None:
        provider.enabled = data.enabled
    if data.config is not None:
        provider.config = data.config
    await db.flush()
    return provider


async def delete_provider(
    db: AsyncSession,
    provider: ModelProvider,
) -> None:
    if provider.is_builtin:
        raise ValueError("Cannot delete builtin provider")
    await db.delete(provider)
    await db.flush()


async def get_provider_with_model_count(
    db: AsyncSession,
    provider_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> tuple[ModelProvider | None, int]:
    """Return provider + count of models."""
    provider = await get_provider(db, provider_id, org_id=org_id, enabled_only=enabled_only)
    if not provider:
        return None, 0
    count_query = select(func.count()).select_from(Model).where(Model.provider_id == provider_id)
    if enabled_only:
        count_query = count_query.where(Model.enabled.is_(True))
    count_result = await db.execute(count_query)
    count = count_result.scalar() or 0
    return provider, count


async def get_providers_with_model_counts(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> list[tuple[ModelProvider, int]]:
    """List providers, each paired with its model count."""
    providers = await list_providers(db, org_id=org_id, enabled_only=enabled_only)
    if not providers:
        return []
    provider_ids = [p.id for p in providers]
    count_result = await db.execute(
        select(Model.provider_id, func.count())
        .where(Model.provider_id.in_(provider_ids))
        .group_by(Model.provider_id)
    )
    count_map: dict[uuid.UUID, int] = {row[0]: row[1] for row in count_result.all()}
    return [(p, count_map.get(p.id, 0)) for p in providers]

"""Model 和 InstanceModel 管理服务。"""

import uuid

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.model_provider import InstanceModel, Model, ModelProvider
from app.schemas.model import InstanceModelItem, ModelCreate, ModelUpdate
from app.utils.crypto import encrypt_credential


# ── Model CRUD ──────────────────────────────────────────────────


async def create_model(
    db: AsyncSession,
    provider_id: uuid.UUID,
    data: ModelCreate,
) -> Model:
    model = Model(
        provider_id=provider_id,
        model_id=data.model_id,
        display_name=data.display_name,
        description=data.description,
        reasoning=data.reasoning,
        input_modalities=data.input_modalities or ["text"],
        output_modalities=data.output_modalities or ["text"],
        context_window=data.context_window,
        max_tokens=data.max_tokens,
        cost_input=data.cost_input,
        cost_output=data.cost_output,
        cost_cache_read=data.cost_cache_read,
        cost_cache_write=data.cost_cache_write,
        enabled=data.enabled,
        sort_order=data.sort_order,
        config=data.config or {},
    )
    db.add(model)
    await db.flush()
    return model


async def list_models_by_provider(
    db: AsyncSession,
    provider_id: uuid.UUID,
    enabled_only: bool = False,
) -> list[Model]:
    query = (
        select(Model)
        .where(Model.provider_id == provider_id)
        .options(selectinload(Model.provider))
        .order_by(Model.sort_order.asc(), Model.model_id.asc())
    )
    if enabled_only:
        query = query.where(Model.enabled.is_(True))
    result = await db.execute(query)
    return list(result.scalars().all())


async def list_all_models(
    db: AsyncSession,
    enabled_only: bool = False,
    search: str | None = None,
    org_id: uuid.UUID | None = None,
) -> list[Model]:
    q = (
        select(Model)
        .join(Model.provider)
        .options(selectinload(Model.provider))
        .order_by(Model.sort_order.asc(), Model.model_id.asc())
    )
    if enabled_only:
        q = q.where(Model.enabled.is_(True), ModelProvider.enabled.is_(True))
    if search:
        pattern = f"%{search}%"
        q = q.where(
            or_(
                Model.model_id.ilike(pattern),
                Model.display_name.ilike(pattern),
            )
        )
    if org_id is not None:
        q = q.where(
            (ModelProvider.org_id == org_id) | (ModelProvider.org_id.is_(None))
        )
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_model(
    db: AsyncSession,
    model_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> Model | None:
    result = await db.execute(
        select(Model)
        .where(Model.id == model_id)
        .options(selectinload(Model.provider))
    )
    model = result.scalar_one_or_none()
    if not model:
        return None
    provider = model.provider
    if org_id is not None and provider and provider.org_id not in (None, org_id):
        return None
    if enabled_only and (not model.enabled or (provider is not None and not provider.enabled)):
        return None
    return model


async def get_model_by_full_name(
    db: AsyncSession,
    *,
    full_name: str,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> Model | None:
    provider_name, _, raw_model_id = full_name.partition("/")
    if not provider_name or not raw_model_id:
        return None
    models = await list_all_models(db, enabled_only=enabled_only, org_id=org_id)
    for model in models:
        provider = model.provider
        if not provider:
            continue
        if provider.name == provider_name and model.model_id == raw_model_id:
            return model
    return None


async def update_model(
    db: AsyncSession,
    model: Model,
    data: ModelUpdate,
) -> Model:
    if data.model_id is not None:
        model.model_id = data.model_id
    if data.display_name is not None:
        model.display_name = data.display_name
    if data.description is not None:
        model.description = data.description
    if data.reasoning is not None:
        model.reasoning = data.reasoning
    if data.input_modalities is not None:
        model.input_modalities = data.input_modalities
    if data.output_modalities is not None:
        model.output_modalities = data.output_modalities
    if data.context_window is not None:
        model.context_window = data.context_window
    if data.max_tokens is not None:
        model.max_tokens = data.max_tokens
    if data.cost_input is not None:
        model.cost_input = data.cost_input
    if data.cost_output is not None:
        model.cost_output = data.cost_output
    if data.cost_cache_read is not None:
        model.cost_cache_read = data.cost_cache_read
    if data.cost_cache_write is not None:
        model.cost_cache_write = data.cost_cache_write
    if data.enabled is not None:
        model.enabled = data.enabled
    if data.sort_order is not None:
        model.sort_order = data.sort_order
    if data.config is not None:
        model.config = data.config
    await db.flush()
    return model


async def delete_model(
    db: AsyncSession,
    model: Model,
) -> None:
    await db.delete(model)
    await db.flush()


# ── Instance Models ─────────────────────────────────────────────


async def set_instance_models(
    db: AsyncSession,
    instance_id: uuid.UUID,
    items: list[InstanceModelItem],
) -> list[InstanceModel]:
    """Replace all instance model bindings for an instance."""
    # Delete existing bindings
    await db.execute(
        delete(InstanceModel).where(InstanceModel.instance_id == instance_id)
    )

    new_records: list[InstanceModel] = []
    for idx, item in enumerate(items):
        api_key_encrypted = None
        if item.api_key:
            api_key_encrypted = encrypt_credential(item.api_key)
        record = InstanceModel(
            instance_id=instance_id,
            model_id=item.model_id,
            is_default=item.is_default,
            api_key_encrypted=api_key_encrypted,
            config=item.config or {},
            sort_order=idx,
        )
        db.add(record)
        new_records.append(record)

    await db.flush()
    return new_records


async def get_instance_models(
    db: AsyncSession,
    instance_id: uuid.UUID,
) -> list[InstanceModel]:
    result = await db.execute(
        select(InstanceModel)
        .where(InstanceModel.instance_id == instance_id)
        .options(selectinload(InstanceModel.model).selectinload(Model.provider))
        .order_by(InstanceModel.sort_order.asc())
    )
    return list(result.scalars().all())

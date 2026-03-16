from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_gateway import LLMModelRoute
from app.schemas.llm_gateway import LLMModelRouteCreate, LLMModelRouteUpdate
from app.services import model_service as model_svc
from app.utils.model_names import build_model_full_name


@dataclass
class ResolvedLLMRoute:
    route_id: uuid.UUID | None
    published_name: str
    litellm_model: str
    provider_id: uuid.UUID | None
    provider_name: str | None
    model_id: uuid.UUID | None
    model_name: str | None
    source: str
    config: dict[str, Any]


async def list_routes(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> list[LLMModelRoute]:
    q = select(LLMModelRoute).order_by(LLMModelRoute.published_name.asc())
    if org_id is not None:
        q = q.where((LLMModelRoute.org_id == org_id) | (LLMModelRoute.org_id.is_(None)))
    if enabled_only:
        q = q.where(LLMModelRoute.enabled.is_(True))
    rows = (await db.execute(q)).scalars().all()
    return list(rows)


async def get_route(
    db: AsyncSession,
    *,
    route_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> LLMModelRoute | None:
    route = await db.get(LLMModelRoute, route_id)
    if not route:
        return None
    if org_id is not None and route.org_id not in (None, org_id):
        return None
    return route


async def create_route(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None,
    data: LLMModelRouteCreate,
) -> LLMModelRoute:
    provider_id = data.provider_id
    provider_name_snapshot = None
    model_name_snapshot = None
    published_name = (data.published_name or "").strip()
    litellm_model = (data.litellm_model or "").strip()
    if data.model_id:
        model = await model_svc.get_model(db, data.model_id, org_id=org_id)
        if model and model.provider:
            provider_id = provider_id or model.provider.id
            provider_name_snapshot = model.provider.name
            model_name_snapshot = model.display_name or model.model_id
            published_name = published_name or build_model_full_name(
                model.provider.name,
                model.model_id,
            )
            litellm_model = litellm_model or published_name
    if not published_name or not litellm_model:
        raise ValueError("published_name and litellm_model are required")
    duplicate_q = select(LLMModelRoute).where(LLMModelRoute.published_name == published_name)
    if org_id is None:
        duplicate_q = duplicate_q.where(LLMModelRoute.org_id.is_(None))
    else:
        duplicate_q = duplicate_q.where(LLMModelRoute.org_id == org_id)
    duplicate = (await db.execute(duplicate_q.limit(1))).scalar_one_or_none()
    if duplicate:
        raise ValueError(f"published_name '{published_name}' already exists in this scope")
    route = LLMModelRoute(
        org_id=org_id,
        provider_id=provider_id,
        model_id=data.model_id,
        published_name=published_name,
        litellm_model=litellm_model,
        provider_name_snapshot=provider_name_snapshot,
        model_name_snapshot=model_name_snapshot,
        enabled=data.enabled,
        notes=data.notes,
        config=data.config or {},
    )
    db.add(route)
    await db.flush()
    await db.refresh(route)
    return route


async def update_route(
    db: AsyncSession,
    *,
    route: LLMModelRoute,
    data: LLMModelRouteUpdate,
) -> LLMModelRoute:
    if data.published_name is not None and data.published_name != route.published_name:
        duplicate_q = select(LLMModelRoute).where(
            LLMModelRoute.published_name == data.published_name,
            LLMModelRoute.id != route.id,
        )
        if route.org_id is None:
            duplicate_q = duplicate_q.where(LLMModelRoute.org_id.is_(None))
        else:
            duplicate_q = duplicate_q.where(LLMModelRoute.org_id == route.org_id)
        duplicate = (await db.execute(duplicate_q.limit(1))).scalar_one_or_none()
        if duplicate:
            raise ValueError(f"published_name '{data.published_name}' already exists in this scope")
        route.published_name = data.published_name
    if data.litellm_model is not None:
        route.litellm_model = data.litellm_model
    if data.enabled is not None:
        route.enabled = data.enabled
    if data.notes is not None:
        route.notes = data.notes
    if data.config is not None:
        route.config = data.config
    await db.flush()
    await db.refresh(route)
    return route


async def delete_route(
    db: AsyncSession,
    *,
    route: LLMModelRoute,
) -> None:
    await db.delete(route)
    await db.flush()


async def find_route_by_published_name(
    db: AsyncSession,
    *,
    published_name: str,
    org_id: uuid.UUID | None = None,
) -> LLMModelRoute | None:
    q = select(LLMModelRoute).where(LLMModelRoute.published_name == published_name)
    if org_id is not None:
        q = q.where((LLMModelRoute.org_id == org_id) | (LLMModelRoute.org_id.is_(None)))
    q = q.order_by(LLMModelRoute.org_id.desc().nulls_last())
    row = (await db.execute(q)).scalars().first()
    return row


async def resolve_route_for_model(
    db: AsyncSession,
    *,
    published_name: str,
    org_id: uuid.UUID | None = None,
) -> ResolvedLLMRoute | None:
    route = await find_route_by_published_name(db, published_name=published_name, org_id=org_id)
    if route and route.enabled:
        provider_id = route.provider_id
        provider_name = route.provider_name_snapshot
        model_name = route.model_name_snapshot
        if route.model_id is not None and (
            provider_id is None or provider_name is None or model_name is None
        ):
            model = await model_svc.get_model(
                db,
                route.model_id,
                org_id=org_id,
                enabled_only=False,
            )
            if model and model.provider:
                provider_id = provider_id or model.provider.id
                provider_name = provider_name or model.provider.name
                model_name = model_name or model.model_id
        return ResolvedLLMRoute(
            route_id=route.id,
            published_name=route.published_name,
            litellm_model=route.litellm_model,
            provider_id=provider_id,
            provider_name=provider_name,
            model_id=route.model_id,
            model_name=model_name,
            source="route",
            config=route.config or {},
        )

    model = await model_svc.get_model_by_full_name(
        db,
        full_name=published_name,
        org_id=org_id,
        enabled_only=True,
    )
    if not model or not model.provider:
        return None
    resolved_name = build_model_full_name(model.provider.name, model.model_id)
    return ResolvedLLMRoute(
        route_id=None,
        published_name=resolved_name,
        litellm_model=resolved_name,
        provider_id=model.provider.id,
        provider_name=model.provider.name,
        model_id=model.id,
        model_name=model.model_id,
        source="implicit",
        config={},
    )


async def list_published_models(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None = None,
    allowed_models: list[str] | None = None,
) -> list[dict]:
    allowed = {item for item in (allowed_models or []) if item}
    rows: list[dict] = []
    seen: set[str] = set()

    for route in await list_routes(db, org_id=org_id, enabled_only=True):
        if allowed and route.published_name not in allowed:
            continue
        rows.append(
            {
                "published_name": route.published_name,
                "litellm_model": route.litellm_model,
                "provider_name": route.provider_name_snapshot,
                "model_id": route.model_id,
                "display_name": route.model_name_snapshot,
                "source": "route",
            }
        )
        seen.add(route.published_name)

    models = await model_svc.list_all_models(db, enabled_only=True, org_id=org_id)
    for model in models:
        provider = model.provider
        if not provider:
            continue
        published_name = build_model_full_name(provider.name, model.model_id)
        if published_name in seen or (allowed and published_name not in allowed):
            continue
        rows.append(
            {
                "published_name": published_name,
                "litellm_model": published_name,
                "provider_name": provider.name,
                "model_id": model.id,
                "display_name": model.display_name,
                "source": "implicit",
            }
        )
        seen.add(published_name)
    rows.sort(key=lambda item: item["published_name"])
    return rows

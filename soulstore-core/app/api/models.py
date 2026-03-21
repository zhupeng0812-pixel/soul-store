"""Model API endpoints."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope, owner_scope
from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.model import (
    InstanceModelResponse,
    InstanceModelItem,
    InstanceModelsSet,
    ModelResponse,
    ModelTestCompletionRequest,
    ModelUpdate,
    ProviderBrief,
    TestResult,
)
from app.services import model_provider_service as provider_svc
from app.services import model_service as model_svc
from app.services import openclaw_service as oc_svc
from app.services import llm_model_route_service as route_svc
from app.services.llm_adapter import llm_adapter
from app.utils.crypto import decrypt_credential
from app.utils.model_names import build_model_full_name, derive_instance_runtime_model_refs

router = APIRouter(prefix="/models", tags=["models"])


def _model_to_response(model) -> ModelResponse:
    provider_brief = None
    if model.provider:
        provider_brief = ProviderBrief(
            id=model.provider.id,
            name=model.provider.name,
            display_name=model.provider.display_name,
        )
    full_name = (
        build_model_full_name(model.provider.name, model.model_id)
        if model.provider
        else model.model_id
    )
    return ModelResponse(
        id=model.id,
        provider_id=model.provider_id,
        provider=provider_brief,
        model_id=model.model_id,
        display_name=model.display_name,
        description=model.description,
        full_name=full_name,
        reasoning=model.reasoning,
        input_modalities=model.input_modalities or ["text"],
        output_modalities=model.output_modalities or ["text"],
        context_window=model.context_window,
        max_tokens=model.max_tokens,
        cost_input=float(model.cost_input) if model.cost_input is not None else None,
        cost_output=float(model.cost_output) if model.cost_output is not None else None,
        cost_cache_read=float(model.cost_cache_read) if model.cost_cache_read is not None else None,
        cost_cache_write=(
            float(model.cost_cache_write) if model.cost_cache_write is not None else None
        ),
        enabled=model.enabled,
        sort_order=model.sort_order,
        config=model.config or {},
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _instance_model_to_response(im, runtime_full_name: str | None = None) -> InstanceModelResponse:
    model_resp = None
    if im.model:
        model_resp = _model_to_response(im.model)
        if runtime_full_name:
            model_resp = model_resp.model_copy(update={"full_name": runtime_full_name})
    return InstanceModelResponse(
        id=im.id,
        model=model_resp,
        is_default=im.is_default,
        has_api_key=bool(im.api_key_encrypted),
        config=im.config or {},
        sort_order=im.sort_order,
    )


def _select_gateway_route_for_model(model, routes):
    provider = getattr(model, "provider", None)
    full_name = build_model_full_name(provider.name if provider else None, model.model_id)
    candidates = [
        route
        for route in routes
        if route.enabled and route.model_id == model.id
    ]
    if not candidates:
        return None
    exact = next((route for route in candidates if route.published_name == full_name), None)
    return exact or candidates[0]


# ── Model CRUD ──────────────────────────────────────────────────


@router.get("", response_model=list[ModelResponse])
async def list_models(
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    search: str | None = Query(None, description="Search by model_id or display_name"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    models = await model_svc.list_all_models(
        db,
        enabled_only=enabled is True if admin_user else True,
        search=search,
        org_id=org_scope(current_user),
    )
    return [_model_to_response(m) for m in models]


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model = await model_svc.get_model(
        db,
        model_id,
        org_id=org_scope(current_user),
        enabled_only=not is_admin(current_user),
    )
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    return _model_to_response(model)


@router.put("/{model_id}", response_model=ModelResponse)
async def update_model(
    model_id: uuid.UUID,
    body: ModelUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    model = await model_svc.get_model(db, model_id, org_id=org_scope(current_user))
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    model = await model_svc.update_model(db, model, body)
    model = await model_svc.get_model(db, model.id, org_id=org_scope(current_user))
    return _model_to_response(model)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    model = await model_svc.get_model(db, model_id, org_id=org_scope(current_user))
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    await model_svc.delete_model(db, model)
    return None


# ── Model Test ──────────────────────────────────────────────────


@router.post("/test-completion", response_model=TestResult)
async def test_unsaved_model(
    body: ModelTestCompletionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    """Test a model with provided (unsaved) or provider-stored credentials."""
    api_type = body.api_type
    base_url = body.base_url
    api_key = body.api_key or ""

    # If provider_id is given, resolve credentials from the provider
    if body.provider_id:
        provider = await provider_svc.get_provider(
            db,
            body.provider_id,
            org_id=org_scope(current_user),
        )
        if not provider:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found"
            )
        if not api_type:
            api_type = provider.api_type
        if not base_url:
            base_url = provider.base_url
        if not api_key and provider.api_key_encrypted:
            api_key = decrypt_credential(provider.api_key_encrypted)

    if not api_type or not base_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="api_type and base_url are required",
        )

    result = await llm_adapter.test_completion(api_type, base_url, api_key, body.model_id)
    return TestResult(
        success=result.success,
        latency_ms=result.latency_ms,
        first_token_ms=result.first_token_ms,
        message=result.message,
        response_preview=result.response_preview,
        error=result.error,
        tested_at=datetime.now(timezone.utc),
    )


@router.post("/{model_id}/test", response_model=TestResult)
async def test_saved_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    """Test a saved model using its provider's stored credentials."""
    model = await model_svc.get_model(db, model_id, org_id=org_scope(current_user))
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    provider = model.provider
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Model has no provider"
        )
    api_key = ""
    if provider.api_key_encrypted:
        api_key = decrypt_credential(provider.api_key_encrypted)
    result = await llm_adapter.test_completion(
        provider.api_type, provider.base_url, api_key, model.model_id
    )
    return TestResult(
        success=result.success,
        latency_ms=result.latency_ms,
        first_token_ms=result.first_token_ms,
        message=result.message,
        response_preview=result.response_preview,
        error=result.error,
        tested_at=datetime.now(timezone.utc),
    )


# ── Instance Models ─────────────────────────────────────────────


@router.put(
    "/instances/{instance_id}/models",
    response_model=list[InstanceModelResponse],
)
async def set_instance_models(
    instance_id: uuid.UUID,
    body: InstanceModelsSet,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Replace all model bindings for an instance."""
    resolved_models = {}
    selected_routes_by_model_id = {}
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    for item in body.models:
        model = await model_svc.get_model(
            db,
            item.model_id,
            org_id=org_scope(current_user),
            enabled_only=not is_admin(current_user),
        )
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
        resolved_models[item.model_id] = model
    if body.models and (instance.llm_access_mode or "gateway") == "gateway":
        routes = await route_svc.list_routes(
            db,
            org_id=org_scope(current_user),
            enabled_only=True,
        )
        for item in body.models:
            model = resolved_models.get(item.model_id)
            if model is None:
                continue
            route = _select_gateway_route_for_model(model, routes)
            if route is not None:
                selected_routes_by_model_id[item.model_id] = route

    normalized_items = []
    for item in body.models:
        config = dict(item.config or {})
        if (instance.llm_access_mode or "gateway") == "gateway":
            route = selected_routes_by_model_id.get(item.model_id)
            if route is not None:
                config["gateway_published_name"] = route.published_name
            else:
                config.pop("gateway_published_name", None)
        normalized_items.append(
            InstanceModelItem(
                model_id=item.model_id,
                is_default=item.is_default,
                api_key=item.api_key,
                config=config,
            )
        )

    await model_svc.set_instance_models(db, instance_id, normalized_items)
    if body.models:
        default_item = next((item for item in body.models if item.is_default), body.models[0])
        default_model = resolved_models.get(default_item.model_id)
        if default_model and default_model.provider:
            instance.model_provider = default_model.provider.name
            default_route = selected_routes_by_model_id.get(default_item.model_id)
            instance.model_name = (
                default_route.published_name
                if default_route is not None
                else build_model_full_name(default_model.provider.name, default_model.model_id)
            )
            instance.deploy_status = "needs_redeploy"
            await db.flush()
    records = await model_svc.get_instance_models(db, instance_id)
    runtime_full_names = {
        getattr(ref.binding, "id", id(ref.binding)): ref.full_name
        for ref in derive_instance_runtime_model_refs(
            records,
            llm_access_mode=getattr(instance, "llm_access_mode", None),
        )
    }
    return [
        _instance_model_to_response(
            r,
            runtime_full_name=runtime_full_names.get(getattr(r, "id", id(r))),
        )
        for r in records
    ]


@router.get(
    "/instances/{instance_id}/models",
    response_model=list[InstanceModelResponse],
)
async def get_instance_models(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all model bindings for an instance."""
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    records = await model_svc.get_instance_models(db, instance_id)
    runtime_full_names = {
        getattr(ref.binding, "id", id(ref.binding)): ref.full_name
        for ref in derive_instance_runtime_model_refs(
            records,
            llm_access_mode=getattr(instance, "llm_access_mode", None),
        )
    }
    return [
        _instance_model_to_response(
            r,
            runtime_full_name=runtime_full_names.get(getattr(r, "id", id(r))),
        )
        for r in records
    ]

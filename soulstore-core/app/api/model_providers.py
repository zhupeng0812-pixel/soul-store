"""Model Provider API endpoints."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope
from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.model import (
    ModelCreate,
    ModelProviderCreate,
    ModelProviderResponse,
    ModelProviderUpdate,
    ModelResponse,
    ProviderBrief,
    ProviderTestConnectionRequest,
    TestResult,
)
from app.services import model_provider_service as provider_svc
from app.services import model_service as model_svc
from app.services.llm_adapter import llm_adapter
from app.utils.crypto import decrypt_credential
from app.utils.model_names import build_model_full_name

router = APIRouter(prefix="/model-providers", tags=["model-providers"])


def _provider_to_response(provider, model_count: int = 0) -> ModelProviderResponse:
    return ModelProviderResponse(
        id=provider.id,
        org_id=provider.org_id,
        name=provider.name,
        display_name=provider.display_name,
        api_type=provider.api_type,
        base_url=provider.base_url,
        has_api_key=bool(provider.api_key_encrypted),
        is_builtin=provider.is_builtin,
        enabled=provider.enabled,
        model_count=model_count,
        config=provider.config or {},
        last_check_at=getattr(provider, "last_check_at", None),
        last_check_ok=getattr(provider, "last_check_ok", None),
        created_at=provider.created_at,
        updated_at=provider.updated_at,
    )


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


# ── Provider CRUD ───────────────────────────────────────────────

# 静态路径必须在 /{provider_id} 之前，否则 POST /test-connection 可能被误匹配导致 404
@router.post("/test-connection", response_model=TestResult)
async def test_unsaved_connection(
    body: ProviderTestConnectionRequest,
    current_user: User = Depends(require_admin_user("model:write")),
):
    """Test connectivity with provided (unsaved) credentials."""
    result = await llm_adapter.test_connection(body.api_type, body.base_url, body.api_key)
    return TestResult(
        success=result.success,
        latency_ms=result.latency_ms,
        first_token_ms=result.first_token_ms,
        message=result.message,
        response_preview=result.response_preview,
        error=result.error,
        tested_at=datetime.now(timezone.utc),
    )


@router.post("", response_model=ModelProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(
    body: ModelProviderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    org_id = org_scope(current_user)
    provider = await provider_svc.create_provider(db, body, org_id=org_id)
    await db.flush()
    return _provider_to_response(provider, model_count=0)


@router.get("", response_model=list[ModelProviderResponse])
async def list_providers(
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    org_id = org_scope(current_user)
    pairs = await provider_svc.get_providers_with_model_counts(
        db,
        org_id=org_id,
        enabled_only=enabled is True if admin_user else True,
    )
    return [_provider_to_response(p, count) for p, count in pairs]


@router.get("/{provider_id}", response_model=ModelProviderResponse)
async def get_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    provider, count = await provider_svc.get_provider_with_model_count(
        db,
        provider_id,
        org_id=org_scope(current_user),
        enabled_only=not admin_user,
    )
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    return _provider_to_response(provider, count)


@router.put("/{provider_id}", response_model=ModelProviderResponse)
async def update_provider(
    provider_id: uuid.UUID,
    body: ModelProviderUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    provider = await provider_svc.get_provider(db, provider_id, org_id=org_scope(current_user))
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    provider = await provider_svc.update_provider(db, provider, body)
    _, count = await provider_svc.get_provider_with_model_count(
        db,
        provider_id,
        org_id=org_scope(current_user),
    )
    return _provider_to_response(provider, count)


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    provider = await provider_svc.get_provider(db, provider_id, org_id=org_scope(current_user))
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    try:
        await provider_svc.delete_provider(db, provider)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return None


# ── Provider Test ───────────────────────────────────────────────


@router.post("/{provider_id}/test", response_model=TestResult)
async def test_saved_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    """Test connectivity for a saved provider using its stored credentials."""
    provider = await provider_svc.get_provider(db, provider_id, org_id=org_scope(current_user))
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    api_key = ""
    if provider.api_key_encrypted:
        api_key = decrypt_credential(provider.api_key_encrypted)
    result = await llm_adapter.test_connection(provider.api_type, provider.base_url, api_key)
    return TestResult(
        success=result.success,
        latency_ms=result.latency_ms,
        first_token_ms=result.first_token_ms,
        message=result.message,
        response_preview=result.response_preview,
        error=result.error,
        tested_at=datetime.now(timezone.utc),
    )


# ── Models under Provider ──────────────────────────────────────


@router.post(
    "/{provider_id}/models",
    response_model=ModelResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_model_for_provider(
    provider_id: uuid.UUID,
    body: ModelCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    provider = await provider_svc.get_provider(db, provider_id, org_id=org_scope(current_user))
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    model = await model_svc.create_model(db, provider_id, body)
    # Reload with provider relationship
    model = await model_svc.get_model(db, model.id)
    return _model_to_response(model)


@router.get("/{provider_id}/models", response_model=list[ModelResponse])
async def list_models_for_provider(
    provider_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    provider = await provider_svc.get_provider(
        db,
        provider_id,
        org_id=org_scope(current_user),
        enabled_only=not admin_user,
    )
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")
    models = await model_svc.list_models_by_provider(
        db,
        provider_id,
        enabled_only=not admin_user,
    )
    return [_model_to_response(m) for m in models]

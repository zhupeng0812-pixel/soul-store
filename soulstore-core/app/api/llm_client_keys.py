from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.llm_gateway import (
    LLMClientKeyCreate,
    LLMClientKeyCreateResponse,
    LLMClientKeyResponse,
    LLMClientKeyRotateResponse,
    LLMGatewayAccessInfoResponse,
    LLMGatewayPublishedModel,
)
from app.services import llm_client_key_service as key_svc
from app.services import llm_model_route_service as route_svc
from app.services import token_governance_service as quota_svc

router = APIRouter(prefix="/llm-client-keys", tags=["llm-client-keys"])


def _build_gateway_base_url(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    return f"{base}/api/v1/llm-gateway/v1"


@router.get("", response_model=list[LLMClientKeyResponse])
async def list_my_llm_client_keys(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = await key_svc.list_user_keys(db, user_id=current_user.id)
    return rows


@router.post("", response_model=LLMClientKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_my_llm_client_key(
    body: LLMClientKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row, raw = await key_svc.create_llm_client_key(
        db,
        user_id=current_user.id,
        name=body.name,
        notes=body.notes,
        expires_at=body.expires_at,
        allowed_models=body.allowed_models,
    )
    await db.refresh(row)
    payload = LLMClientKeyResponse.model_validate(row).model_dump()
    return LLMClientKeyCreateResponse(**payload, key=raw)


@router.post("/{key_id}/rotate", response_model=LLMClientKeyRotateResponse)
async def rotate_my_llm_client_key(
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = await key_svc.get_key(db, key_id=key_id, user_id=current_user.id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LLM key not found")
    rotated, raw = await key_svc.rotate_llm_client_key(db, key=row)
    await db.refresh(rotated)
    payload = LLMClientKeyResponse.model_validate(rotated).model_dump()
    return LLMClientKeyRotateResponse(**payload, key=raw)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_my_llm_client_key(
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = await key_svc.get_key(db, key_id=key_id, user_id=current_user.id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LLM key not found")
    await key_svc.revoke_llm_client_key(db, key=row)
    return None


@router.get("/access-info", response_model=LLMGatewayAccessInfoResponse)
async def get_my_gateway_access_info(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    default_key, _ = await key_svc.ensure_default_llm_client_key(db, user_id=current_user.id)
    published_models = await route_svc.list_published_models(
        db,
        org_id=current_user.org_id,
        allowed_models=list(default_key.allowed_models or []),
    )
    quota_response = await quota_svc.summarize_user_quota(db, user_id=current_user.id)
    return LLMGatewayAccessInfoResponse(
        base_url=_build_gateway_base_url(request),
        default_key_id=default_key.id,
        default_key_prefix=default_key.key_prefix,
        supported_endpoints=list(default_key.allowed_endpoints or []),
        models=[LLMGatewayPublishedModel(**item) for item in published_models],
        quota_summary=quota_svc_api_response(current_user, quota_response),
    )


def quota_svc_api_response(user: User, summary: quota_svc.QuotaSummary):
    from app.api.token_usage import _quota_summary_response

    return _quota_summary_response(user, summary)


@router.get("/users/{user_id}", response_model=list[LLMClientKeyResponse])
async def list_user_llm_client_keys(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:read")),
):
    target_user = await db.get(User, user_id)
    if not target_user or (
        current_user.type != "superadmin" and target_user.org_id != current_user.org_id
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    rows = await key_svc.list_user_keys(db, user_id=user_id)
    return rows

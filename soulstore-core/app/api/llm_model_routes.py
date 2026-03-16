from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope
from app.auth.deps import require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.llm_gateway import LLMModelRouteCreate, LLMModelRouteResponse, LLMModelRouteUpdate
from app.services import llm_model_route_service as route_svc

router = APIRouter(prefix="/llm-model-routes", tags=["llm-model-routes"])


@router.get("", response_model=list[LLMModelRouteResponse])
async def list_llm_model_routes(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    rows = await route_svc.list_routes(db, org_id=org_scope(current_user))
    return rows


@router.post("", response_model=LLMModelRouteResponse, status_code=status.HTTP_201_CREATED)
async def create_llm_model_route(
    body: LLMModelRouteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    try:
        row = await route_svc.create_route(db, org_id=org_scope(current_user), data=body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return row


@router.put("/{route_id}", response_model=LLMModelRouteResponse)
async def update_llm_model_route(
    route_id: uuid.UUID,
    body: LLMModelRouteUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    row = await route_svc.get_route(db, route_id=route_id, org_id=org_scope(current_user))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    try:
        row = await route_svc.update_route(db, route=row, data=body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return row


@router.delete("/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_llm_model_route(
    route_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    row = await route_svc.get_route(db, route_id=route_id, org_id=org_scope(current_user))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    await route_svc.delete_route(db, route=row)
    return None

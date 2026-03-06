"""Graph visualization API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.graph import GraphResponse
from app.services import graph_service

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/topology", response_model=GraphResponse)
async def get_topology(
    center_type: str | None = Query(None, description="Focus center: soul | shell"),
    center_id: uuid.UUID | None = Query(None, description="Center entity ID"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return topology graph data (User -> Soul -> Shell -> ECS)."""
    return await graph_service.get_topology(
        db,
        org_id=current_user.org_id,
        center_type=center_type,
        center_id=center_id,
    )


@router.get("/org-tree", response_model=GraphResponse)
async def get_org_tree(
    include_users: bool = Query(True, description="Include user nodes"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return organization tree graph data (Org -> Department -> User)."""
    if not current_user.org_id:
        return GraphResponse(nodes=[], edges=[])
    return await graph_service.get_org_tree(
        db,
        org_id=current_user.org_id,
        include_users=include_users,
    )

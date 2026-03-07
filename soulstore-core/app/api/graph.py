"""Graph visualization API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin_user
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
    current_user: User = Depends(require_admin_user("monitor:read")),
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
    org_id: uuid.UUID | None = Query(None, description="Organization ID (superadmin only)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    """Return organization tree graph data (Org -> Department -> User)."""
    # Resolve which org to visualize
    if org_id and current_user.type == "superadmin":
        target_org_id = org_id
    elif current_user.org_id:
        target_org_id = current_user.org_id
    else:
        # Superadmin without org: pick the first available org
        from sqlalchemy import select as sa_select
        from app.models.organization import Organization
        first_org = (await db.execute(sa_select(Organization).limit(1))).scalar_one_or_none()
        target_org_id = first_org.id if first_org else None

    if not target_org_id:
        return GraphResponse(nodes=[], edges=[])
    return await graph_service.get_org_tree(
        db,
        org_id=target_org_id,
        include_users=include_users,
    )

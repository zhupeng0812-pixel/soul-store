import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.possession import PossessionCreate, PossessionListResponse, PossessionResponse
from app.services import possession_service as svc

router = APIRouter(prefix="/possessions", tags=["possessions"])


@router.post("", response_model=PossessionResponse)
async def create_possession(
    body: PossessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    pos = await svc.bind(
        db, body.soul_id, body.shell_id, created_by=current_user.id, org_id=org_id
    )
    await db.refresh(pos)
    return pos


@router.get("", response_model=list[PossessionListResponse])
async def list_possessions(
    soul_id: uuid.UUID | None = None,
    shell_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    items = await svc.list_possessions(
        db, soul_id=soul_id, shell_id=shell_id, org_id=org_id,
        limit=min(limit, 100), offset=offset,
    )
    return items


@router.delete("/{possession_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_possession(
    possession_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    ok = await svc.unbind(db, possession_id, org_id=org_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Possession not found")
    return None

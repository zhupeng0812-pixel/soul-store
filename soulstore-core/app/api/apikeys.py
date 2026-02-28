import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.apikey import ApiKeyCreate, ApiKeyCreateResponse, ApiKeyListResponse, ApiKeyResponse
from app.services import apikey_service as svc

router = APIRouter(prefix="/apikeys", tags=["apikeys"])


@router.post("", response_model=ApiKeyCreateResponse)
async def create_apikey(
    body: ApiKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    apikey, raw_key = await svc.create_apikey(db, current_user.id, body)
    await db.refresh(apikey)
    return ApiKeyCreateResponse(
        id=apikey.id,
        name=apikey.name,
        key=raw_key,
        key_prefix=apikey.key_prefix,
        permissions=apikey.permissions or [],
        created_at=apikey.created_at,
    )


@router.get("", response_model=list[ApiKeyListResponse])
async def list_apikeys(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = await svc.list_apikeys(db, current_user.id, limit=min(limit, 100), offset=offset)
    return items


@router.get("/{apikey_id}", response_model=ApiKeyResponse)
async def get_apikey(
    apikey_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ak = await svc.get_apikey(db, apikey_id, user_id=current_user.id)
    if not ak:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API Key not found")
    return ak


@router.delete("/{apikey_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_apikey(
    apikey_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ak = await svc.get_apikey(db, apikey_id, user_id=current_user.id)
    if not ak:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API Key not found")
    await svc.delete_apikey(db, ak)
    return None

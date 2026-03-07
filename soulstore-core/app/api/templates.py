import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.template import (
    TemplateCreate,
    TemplateListResponse,
    TemplateResponse,
    TemplateUpdate,
)
from app.services import template_service as svc

router = APIRouter(prefix="/templates", tags=["templates"])


@router.post("", response_model=TemplateResponse)
async def create_template(
    body: TemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.create_template(
        db, author_id=current_user.id, org_id=current_user.org_id, data=body
    )
    await db.refresh(tpl)
    return tpl


@router.get("", response_model=list[TemplateListResponse])
async def list_templates(
    builtin_only: bool = False,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    author_id = owner_scope(current_user)
    items = await svc.list_templates(
        db,
        org_id=org_scope(current_user),
        author_id=author_id,
        builtin_only=builtin_only,
        category=category,
        limit=min(limit, 100),
        offset=offset,
    )
    return items


@router.get("/builtin", response_model=list[TemplateListResponse])
async def list_builtin_templates(
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = await svc.list_templates(
        db,
        org_id=current_user.org_id,
        builtin_only=True,
        category=category,
        limit=min(limit, 100),
        offset=offset,
    )
    return items


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        author_id=owner_scope(current_user),
    )
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found"
        )
    return tpl


class TemplateForkRequest(BaseModel):
    name: str


@router.post("/{template_id}/fork", response_model=TemplateResponse)
async def fork_template(
    template_id: uuid.UUID,
    body: TemplateForkRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        author_id=owner_scope(current_user),
    )
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found"
        )
    new_tpl = await svc.fork_template(
        db, tpl, body.name, author_id=current_user.id, org_id=current_user.org_id
    )
    await db.refresh(new_tpl)
    return new_tpl


@router.put("/{template_id}", response_model=TemplateResponse)
async def put_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        author_id=owner_scope(current_user),
    )
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found"
        )
    if tpl.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cannot update builtin template"
        )
    if tpl.author_id != current_user.id and not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not author of this template"
        )
    tpl = await svc.update_template(db, tpl, body)
    await db.refresh(tpl)
    return tpl


@router.patch("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        author_id=owner_scope(current_user),
    )
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found"
        )
    if tpl.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cannot update builtin template"
        )
    if tpl.author_id != current_user.id and not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not author of this template"
        )
    tpl = await svc.update_template(db, tpl, body)
    await db.refresh(tpl)
    return tpl


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = await svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        author_id=owner_scope(current_user),
    )
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Template not found"
        )
    if tpl.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete builtin template"
        )
    if tpl.author_id != current_user.id and not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not author of this template"
        )
    await svc.delete_template(db, tpl)
    return None

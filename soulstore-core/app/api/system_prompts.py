"""System Prompt 模板库 API。"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope
from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.model import SystemPromptTemplateCreate, SystemPromptTemplateResponse
from app.services import system_prompt_service as spt_svc

router = APIRouter(prefix="/system-prompt-templates", tags=["system-prompts"])


@router.get("", response_model=list[SystemPromptTemplateResponse])
async def list_templates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await spt_svc.list_templates(db, org_id=org_scope(current_user))


@router.post("", response_model=SystemPromptTemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: SystemPromptTemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    return await spt_svc.create_template(
        db,
        name=body.name,
        content=body.content,
        org_id=org_scope(current_user),
        created_by=current_user.id,
    )


@router.put("/{template_id}", response_model=SystemPromptTemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    body: SystemPromptTemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    tmpl = await spt_svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        include_global=current_user.type == "superadmin",
    )
    if not tmpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return await spt_svc.update_template(db, tmpl, name=body.name, content=body.content)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("model:write")),
):
    tmpl = await spt_svc.get_template(
        db,
        template_id,
        org_id=org_scope(current_user),
        include_global=current_user.type == "superadmin",
    )
    if not tmpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    await spt_svc.delete_template(db, tmpl)
    return None

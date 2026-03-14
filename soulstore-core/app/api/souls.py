import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import async_session, get_db
from app.models.user import User
from app.schemas.soul import (
    PaginatedSoulListResponse,
    SoulCreate,
    SoulImportRequest,
    SoulListResponse,
    SoulResponse,
    SoulUpdate,
    SoulVersionResponse,
)
from app.schemas.template import TemplateResponse
from app.services import soul_service as svc
from app.services import deploy_service
from app.services import openclaw_service as oc_svc
from app.services import user_service as user_svc
from app.services.bridge_connection_pool import bridge_pool


async def _sync_soul_background(soul_id: uuid.UUID) -> None:
    """Run soul-to-instances sync in a background task (own DB session)."""
    async with async_session() as db:
        try:
            synced = await deploy_service.sync_soul_to_instances(db, soul_id)
            if synced > 0:
                await db.commit()
        except Exception:
            pass


async def _push_soul_sync_background(soul_id: uuid.UUID) -> None:
    """通过 Bridge WS 向已连接的实例推送 soul.sync 信号，触发立即拉取。"""
    async with async_session() as db:
        try:
            instances = await oc_svc.list_instances_by_soul_id(db, soul_id)
            for inst in instances:
                inst_id = str(inst.id)
                if bridge_pool.is_connected(inst_id):
                    frame = {
                        "type": "req",
                        "id": f"soul-sync-{uuid.uuid4().hex[:8]}",
                        "method": "soul.sync",
                        "params": {"soul_id": str(soul_id)},
                    }
                    await bridge_pool.send_to_instance(inst_id, frame)
        except Exception:
            pass

router = APIRouter(prefix="/souls", tags=["souls"])


async def _resolve_target_owner(
    db: AsyncSession,
    current_user: User,
    requested_owner_id: uuid.UUID | None,
) -> User:
    if requested_owner_id is None or requested_owner_id == current_user.id:
        return current_user

    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有管理员可以为其他用户创建 Soul",
        )

    target_user = await user_svc.get_user(
        db,
        requested_owner_id,
        org_id=org_scope(current_user),
    )
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="目标用户不存在",
        )
    return target_user


async def _ensure_normal_user_can_create_soul(
    db: AsyncSession,
    owner: User,
) -> None:
    if owner.type != "normal":
        return
    soul_count = await svc.count_owner_souls(db, owner.id, owner.org_id)
    if soul_count >= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="普通用户暂时只能创建一个 Soul",
        )


@router.post("", response_model=SoulResponse)
async def create_soul(
    body: SoulCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_owner = await _resolve_target_owner(db, current_user, body.owner_id)
    await _ensure_normal_user_can_create_soul(db, target_owner)
    soul = await svc.create_soul(db, target_owner.id, target_owner.org_id, body)
    await db.refresh(soul)
    return soul


@router.get("", response_model=PaginatedSoulListResponse)
async def list_souls(
    search: str = "",
    department_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    souls = await svc.list_soul_summaries(
        db,
        owner_id=owner_id,
        org_id=org_scope(current_user),
        search=search,
        department_id=department_id,
        limit=min(limit, 100),
        offset=offset,
    )
    total = await svc.count_soul_summaries(
        db,
        owner_id=owner_id,
        org_id=org_scope(current_user),
        search=search,
        department_id=department_id,
    )
    return PaginatedSoulListResponse(
        total=total,
        items=[SoulListResponse(**item) for item in souls],
    )


@router.post("/import", response_model=SoulResponse)
async def import_soul(
    body: SoulImportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    target_owner = await _resolve_target_owner(db, current_user, body.owner_id)
    await _ensure_normal_user_can_create_soul(db, target_owner)
    soul = await svc.import_soul(db, target_owner.id, target_owner.org_id, body)
    await db.refresh(soul)
    return soul


@router.get("/{soul_id}", response_model=SoulResponse)
async def get_soul(
    soul_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    return soul


@router.put("/{soul_id}", response_model=SoulResponse)
async def put_soul(
    soul_id: uuid.UUID,
    body: SoulUpdate,
    change_summary: str = "",
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    soul = await svc.update_soul(db, soul, body, current_user.id, change_summary)
    await db.refresh(soul)
    # Sync to instances in background — SSH operations must not block the HTTP response
    if background_tasks is not None:
        background_tasks.add_task(_sync_soul_background, soul.id)
        background_tasks.add_task(_push_soul_sync_background, soul.id)
    return soul


@router.patch("/{soul_id}", response_model=SoulResponse)
async def update_soul(
    soul_id: uuid.UUID,
    body: SoulUpdate,
    change_summary: str = "",
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    soul = await svc.update_soul(db, soul, body, current_user.id, change_summary)
    await db.refresh(soul)
    # Sync to instances in background — SSH operations must not block the HTTP response
    if background_tasks is not None:
        background_tasks.add_task(_sync_soul_background, soul.id)
        background_tasks.add_task(_push_soul_sync_background, soul.id)
    return soul


@router.post("/{soul_id}/export", response_model=SoulResponse)
async def export_soul(
    soul_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    return soul


class SaveAsTemplateRequest(BaseModel):
    name: str
    description: str = ""
    category: str = "general"
    tags: list[str] = []
    icon: str = "🤖"


@router.post("/{soul_id}/save-as-template", response_model=TemplateResponse)
async def save_soul_as_template(
    soul_id: uuid.UUID,
    body: SaveAsTemplateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    tpl = await svc.save_as_template(
        db, soul, body.name, body.description, body.category, body.tags, body.icon,
        author_id=current_user.id, org_id=current_user.org_id,
    )
    await db.refresh(tpl)
    return tpl


@router.delete("/{soul_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_soul(
    soul_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    await svc.delete_soul(db, soul)
    return None


@router.get("/{soul_id}/versions", response_model=list[SoulVersionResponse])
async def list_soul_versions(
    soul_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    versions = await svc.get_soul_versions(
        db, soul_id, owner_id=owner_id, limit=min(limit, 100), offset=offset
    )
    return versions


@router.get("/{soul_id}/versions/{version}", response_model=SoulVersionResponse)
async def get_soul_version(
    soul_id: uuid.UUID,
    version: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    owner_id = owner_scope(current_user)
    soul = await svc.get_soul(
        db, soul_id, owner_id=owner_id, org_id=org_scope(current_user)
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    ver = await svc.get_soul_version(db, soul_id, version, owner_id=owner_id)
    if not ver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Version not found"
        )
    return ver

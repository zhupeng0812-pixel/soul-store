"""Skills API — 技能管理全生命周期。

GET    /skills                        列表（分页+过滤）
POST   /skills                        创建（自动解析 frontmatter）
GET    /skills/{id}                   详情
PUT    /skills/{id}                   更新（仅 draft/rejected）
DELETE /skills/{id}                   删除（仅 draft，非 builtin）

POST   /skills/{id}/submit-review     提交审核（draft/rejected → pending_review）
POST   /skills/{id}/review            审核（admin: approve/reject）
POST   /skills/{id}/deprecate         下架（admin: approved → deprecated）
POST   /skills/{id}/restore           恢复（admin: deprecated → approved）

GET    /instances/{id}/skills         已安装技能列表
POST   /instances/{id}/skills         安装技能
DELETE /instances/{id}/skills/{sid}   卸载
PATCH  /instances/{id}/skills/{sid}   启用/禁用/配置

POST   /instances/{id}/env-report     Sidecar 上报环境信息
POST   /instances/{id}/refresh-env    手动触发环境重采集
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.skill import InstanceSkill, Skill
from app.models.user import User
from app.schemas.skill import (
    EnvReportRequest,
    InstanceSkillResponse,
    SkillCreate,
    SkillInstallRequest,
    SkillListItem,
    SkillResponse,
    SkillReviewRequest,
    SkillUpdate,
    SkillUpdateRequest,
    parse_skill_md,
    validate_transition,
)
from app.services import openclaw_service as oc_svc
from app.services.bridge_connection_pool import bridge_pool

router = APIRouter(tags=["skills"])


# ─── 辅助函数 ─────────────────────────────────────────────────────────────────

def _require_admin(user: User) -> None:
    if user.type not in ("superadmin", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")


def _check_edit_allowed(skill: Skill) -> None:
    if skill.status not in ("draft", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill in '{skill.status}' status cannot be edited",
        )


def _check_delete_allowed(skill: Skill) -> None:
    if skill.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in skills cannot be deleted",
        )
    if skill.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only 'draft' skills can be deleted",
        )


async def _get_skill_or_404(db: AsyncSession, skill_id: uuid.UUID) -> Skill:
    result = await db.execute(select(Skill).where(Skill.id == skill_id))
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    return skill


def _check_compatibility(skill: Skill, instance) -> None:
    """检查 Skill 与实例的依赖兼容性。"""
    available_bins = set(getattr(instance, "available_bins", []) or [])
    available_env = set(getattr(instance, "available_env", []) or [])
    platform_os = getattr(instance, "platform_os", "linux") or "linux"

    missing_bins = [b for b in (skill.requires_bins or []) if b not in available_bins]
    missing_env = [e for e in (skill.requires_env or []) if e not in available_env]
    os_mismatch = bool(skill.requires_os) and platform_os not in skill.requires_os

    if missing_bins or missing_env or os_mismatch:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "依赖兼容性检查未通过",
                "missing_bins": missing_bins,
                "missing_env": missing_env,
                "os_mismatch": os_mismatch,
            },
        )


# ─── Skill CRUD ───────────────────────────────────────────────────────────────

@router.get("/skills", response_model=list[SkillListItem])
async def list_skills(
    category: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    q: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取技能列表。非 admin 只能看到 approved 的技能。"""
    is_admin = current_user.type in ("superadmin", "admin")
    query = select(Skill)

    if not is_admin:
        query = query.where(Skill.status == "approved")
    elif status_filter:
        query = query.where(Skill.status == status_filter)

    if category:
        query = query.where(Skill.category == category)
    if q:
        query = query.where(
            or_(
                Skill.display_name.ilike(f"%{q}%"),
                Skill.description.ilike(f"%{q}%"),
                Skill.slug.ilike(f"%{q}%"),
            )
        )

    query = query.order_by(Skill.install_count.desc(), Skill.created_at.desc())
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    return list(result.scalars().all())


@router.post("/skills", response_model=SkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(
    body: SkillCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建技能（自动解析 frontmatter）。"""
    # 解析 frontmatter
    try:
        parsed = parse_skill_md(body.skill_content)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    slug = body.slug or parsed.get("slug")
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="slug is required (either in frontmatter 'name' field or request body)",
        )

    # 检查 slug 唯一性
    existing = await db.execute(select(Skill).where(Skill.slug == slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill with slug '{slug}' already exists",
        )

    skill = Skill(
        slug=slug,
        display_name=body.display_name,
        description=body.description if body.description is not None else parsed.get("description"),
        version=body.version or parsed.get("version", "0.1.0"),
        author_id=current_user.id,
        category=body.category,
        tags=body.tags,
        status="draft",
        skill_content=body.skill_content,
        extra_files=body.extra_files,
        requires_env=body.requires_env if body.requires_env is not None else parsed.get("requires_env", []),
        requires_bins=body.requires_bins if body.requires_bins is not None else parsed.get("requires_bins", []),
        requires_os=body.requires_os if body.requires_os is not None else parsed.get("requires_os", []),
        is_builtin=False,
    )
    db.add(skill)
    await db.flush()
    await db.refresh(skill)
    return skill


@router.get("/skills/{skill_id}", response_model=SkillResponse)
async def get_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id)
    is_admin = current_user.type in ("superadmin", "admin")
    if not is_admin and skill.status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    return skill


@router.put("/skills/{skill_id}", response_model=SkillResponse)
async def update_skill(
    skill_id: uuid.UUID,
    body: SkillUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id)
    _check_edit_allowed(skill)

    update_data = body.model_dump(exclude_none=True)

    # 如果更新了 skill_content，重新解析 frontmatter
    if "skill_content" in update_data:
        try:
            parsed = parse_skill_md(update_data["skill_content"])
            for k in ("description", "version", "requires_env", "requires_bins", "requires_os"):
                if k not in update_data:
                    v = parsed.get(k)
                    if v is not None:
                        update_data[k] = v
        except ValueError:
            pass  # frontmatter 解析失败时忽略，保留原有值

    for k, v in update_data.items():
        setattr(skill, k, v)
    skill.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(skill)
    return skill


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id)
    _check_delete_allowed(skill)
    await db.delete(skill)


# ─── 审核流程 ─────────────────────────────────────────────────────────────────

@router.post("/skills/{skill_id}/submit-review", response_model=SkillResponse)
async def submit_review(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """作者提交审核（draft/rejected → pending_review）。"""
    skill = await _get_skill_or_404(db, skill_id)
    try:
        validate_transition(skill.status, "pending_review")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    skill.status = "pending_review"
    skill.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(skill)
    return skill


@router.post("/skills/{skill_id}/review", response_model=SkillResponse)
async def review_skill(
    skill_id: uuid.UUID,
    body: SkillReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """admin 审核（approve/reject）。"""
    _require_admin(current_user)
    skill = await _get_skill_or_404(db, skill_id)

    target = "approved" if body.action == "approve" else "rejected"
    if body.action == "reject" and not body.note:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="reject requires a review note",
        )
    try:
        validate_transition(skill.status, target)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    skill.status = target
    skill.review_note = body.note
    skill.reviewed_by = current_user.id
    skill.reviewed_at = datetime.now(timezone.utc)
    skill.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(skill)
    return skill


@router.post("/skills/{skill_id}/deprecate", response_model=SkillResponse)
async def deprecate_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """admin 下架（approved → deprecated）。"""
    _require_admin(current_user)
    skill = await _get_skill_or_404(db, skill_id)
    try:
        validate_transition(skill.status, "deprecated")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    skill.status = "deprecated"
    skill.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(skill)
    return skill


@router.post("/skills/{skill_id}/restore", response_model=SkillResponse)
async def restore_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """admin 恢复（deprecated → approved）。"""
    _require_admin(current_user)
    skill = await _get_skill_or_404(db, skill_id)
    try:
        validate_transition(skill.status, "approved")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    skill.status = "approved"
    skill.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(skill)
    return skill


# ─── 实例技能安装/卸载 ────────────────────────────────────────────────────────

@router.get("/instances/{instance_id}/skills", response_model=list[InstanceSkillResponse])
async def list_instance_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取实例已安装技能列表。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill)
        .options(selectinload(InstanceSkill.skill))
        .where(InstanceSkill.instance_id == instance_id)
        .order_by(InstanceSkill.installed_at.desc())
    )
    return list(result.scalars().all())


@router.post("/instances/{instance_id}/skills", response_model=InstanceSkillResponse, status_code=status.HTTP_201_CREATED)
async def install_skill(
    instance_id: uuid.UUID,
    body: SkillInstallRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """安装技能到实例（含兼容性校验）。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    skill = await _get_skill_or_404(db, body.skill_id)
    if skill.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only approved skills can be installed",
        )

    # 兼容性校验
    _check_compatibility(skill, instance)

    # 幂等：已安装则直接返回
    existing = await db.execute(
        select(InstanceSkill)
        .options(selectinload(InstanceSkill.skill))
        .where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == body.skill_id,
        )
    )
    inst_skill = existing.scalar_one_or_none()
    if inst_skill:
        return inst_skill

    # 创建安装记录
    inst_skill = InstanceSkill(
        instance_id=instance_id,
        skill_id=body.skill_id,
        config=body.config,
        enabled=True,
    )
    db.add(inst_skill)

    # install_count +1
    await db.execute(
        update(Skill).where(Skill.id == body.skill_id).values(
            install_count=Skill.install_count + 1
        )
    )
    await db.flush()

    # 通知 Bridge 同步技能到 Sidecar
    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(instance_id_str, {
            "type": "event",
            "event": "skill.install",
            "slug": skill.slug,
            "skill_content": skill.skill_content,
            "extra_files": skill.extra_files,
            "config": body.config,
        })

    await db.refresh(inst_skill)
    # 重新加载关联
    result = await db.execute(
        select(InstanceSkill)
        .options(selectinload(InstanceSkill.skill))
        .where(InstanceSkill.id == inst_skill.id)
    )
    return result.scalar_one()


@router.delete("/instances/{instance_id}/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def uninstall_skill(
    instance_id: uuid.UUID,
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """卸载实例技能。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill).where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == skill_id,
        )
    )
    inst_skill = result.scalar_one_or_none()
    if not inst_skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not installed")

    # 内置技能不可卸载
    skill = await _get_skill_or_404(db, skill_id)
    if skill.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in skills cannot be uninstalled",
        )

    await db.delete(inst_skill)

    # 通知 Bridge
    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(instance_id_str, {
            "type": "event",
            "event": "skill.uninstall",
            "slug": skill.slug,
        })


@router.patch("/instances/{instance_id}/skills/{skill_id}", response_model=InstanceSkillResponse)
async def update_instance_skill(
    instance_id: uuid.UUID,
    skill_id: uuid.UUID,
    body: SkillUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新实例技能配置（启用/禁用/config）。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill)
        .options(selectinload(InstanceSkill.skill))
        .where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == skill_id,
        )
    )
    inst_skill = result.scalar_one_or_none()
    if not inst_skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not installed")

    if body.enabled is not None:
        inst_skill.enabled = body.enabled
    if body.config is not None:
        inst_skill.config = body.config

    await db.flush()

    # 通知 Bridge
    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        skill = await _get_skill_or_404(db, skill_id)
        await bridge_pool.send_to_instance(instance_id_str, {
            "type": "event",
            "event": "skill.config",
            "slug": skill.slug,
            "enabled": inst_skill.enabled,
            "config": inst_skill.config,
        })

    await db.refresh(inst_skill)
    return inst_skill


# ─── 环境采集 ─────────────────────────────────────────────────────────────────

@router.post("/instances/{instance_id}/env-report", status_code=status.HTTP_204_NO_CONTENT)
async def env_report(
    instance_id: uuid.UUID,
    body: EnvReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Sidecar 上报环境信息。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance.available_bins = body.available_bins
    instance.available_env = body.available_env
    instance.platform_os = body.platform_os
    await db.flush()


@router.post("/instances/{instance_id}/refresh-env", status_code=status.HTTP_204_NO_CONTENT)
async def refresh_env(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """手动触发 Sidecar 重新采集环境信息。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(instance_id_str, {
            "type": "event",
            "event": "env.refresh",
        })
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )


# ─── 实例资源监控（F7-16）──────────────────────────────────────────────────────

import time as _time
from datetime import datetime as _dt, timezone as _tz
from typing import Optional as _Optional
from pydantic import BaseModel as _BaseModel

from app.models.chat import ChatMessage as _ChatMessage
from sqlalchemy import func as _func


class InstanceResourceStats(_BaseModel):
    instance_id: uuid.UUID
    bridge_connected: bool
    deploy_status: str
    soul_agent_status: _Optional[str] = None
    soul_agent_last_sync: _Optional[_dt] = None
    available_bins: list[str]
    available_env: list[str]
    platform_os: str
    skill_count: int
    enabled_skill_count: int
    model_provider: _Optional[str] = None
    model_name: _Optional[str] = None
    last_message_at: _Optional[_dt] = None
    message_count: int = 0
    collected_at: _dt


@router.get("/instances/{instance_id}/stats", response_model=InstanceResourceStats)
async def get_instance_stats(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """返回 OpenClaw 实例的资源快照（环境 + Bridge + 技能 + 模型 + 聊天活跃度）。"""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    skills_result = await db.execute(
        select(InstanceSkill).where(InstanceSkill.instance_id == instance_id)
    )
    inst_skills = skills_result.scalars().all()

    # 聊天活跃度：最后消息时间 + 总消息数
    chat_agg = await db.execute(
        select(
            _func.max(_ChatMessage.created_at).label("last_at"),
            _func.count(_ChatMessage.id).label("total"),
        ).where(_ChatMessage.instance_id == instance_id)
    )
    row = chat_agg.one()
    last_message_at = row.last_at
    message_count = row.total or 0

    return InstanceResourceStats(
        instance_id=instance_id,
        bridge_connected=bridge_pool.is_connected(str(instance_id)),
        deploy_status=instance.deploy_status or "unknown",
        soul_agent_status=instance.soul_agent_status,
        soul_agent_last_sync=instance.soul_agent_last_sync,
        available_bins=instance.available_bins or [],
        available_env=instance.available_env or [],
        platform_os=instance.platform_os or "linux",
        skill_count=len(inst_skills),
        enabled_skill_count=sum(1 for s in inst_skills if s.enabled),
        model_provider=instance.model_provider,
        model_name=instance.model_name,
        last_message_at=last_message_at,
        message_count=message_count,
        collected_at=_dt.now(_tz.utc),
    )

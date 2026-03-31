import uuid

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import Department
from app.models.possession import Possession
from app.models.shell import Shell
from app.models.soul import Soul
from app.models.soul_version import SoulVersion
from app.models.template import SoulTemplate
from app.models.user import User
from app.schemas.soul import SoulCreate, SoulImportRequest, SoulUpdate


async def create_soul(
    db: AsyncSession,
    owner_id: uuid.UUID,
    org_id: uuid.UUID | None,
    data: SoulCreate,
) -> Soul:
    soul = Soul(
        name=data.name,
        version=1,
        template_id=data.template_id,
        soul=data.soul or "",
        identity=data.identity or "",
        user=data.user or "",
        agents=data.agents or "",
        bootstrap=data.bootstrap or "",
        tools=data.tools or "",
        heartbeat=data.heartbeat or "",
        memory=data.memory or "",
        owner_id=owner_id,
        org_id=org_id,
    )
    if data.template_id:
        result = await db.execute(
            select(SoulTemplate).where(SoulTemplate.id == data.template_id)
        )
        tpl = result.scalar_one_or_none()
        if tpl:
            soul.soul = soul.soul or tpl.soul or ""
            soul.identity = soul.identity or tpl.identity or ""
            soul.user = soul.user or tpl.user or ""
            soul.agents = soul.agents or tpl.agents or ""
            soul.bootstrap = soul.bootstrap or tpl.bootstrap or ""
            soul.tools = soul.tools or tpl.tools or ""
            tpl.usage_count += 1
    db.add(soul)
    await db.flush()
    # first version
    ver = SoulVersion(
        soul_id=soul.id,
        version=1,
        soul=soul.soul,
        identity=soul.identity,
        user=soul.user,
        agents=soul.agents,
        bootstrap=soul.bootstrap,
        tools=soul.tools,
        heartbeat=soul.heartbeat,
        memory=soul.memory,
        changed_by=owner_id,
        change_summary="Initial version",
    )
    db.add(ver)
    await db.flush()
    return soul


async def count_owner_souls(
    db: AsyncSession,
    owner_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> int:
    q = select(func.count()).select_from(Soul).where(Soul.owner_id == owner_id)
    if org_id is not None:
        q = q.where(Soul.org_id == org_id)
    result = await db.execute(q)
    return int(result.scalar_one() or 0)


async def get_soul(
    db: AsyncSession,
    soul_id: uuid.UUID,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> Soul | None:
    q = select(Soul).where(Soul.id == soul_id)
    if owner_id is not None:
        q = q.where(Soul.owner_id == owner_id)
    if org_id is not None:
        q = q.where(Soul.org_id == org_id)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def list_souls(
    db: AsyncSession,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Soul]:
    q = select(Soul).order_by(Soul.updated_at.desc())
    if owner_id is not None:
        q = q.where(Soul.owner_id == owner_id)
    if org_id is not None:
        q = q.where(Soul.org_id == org_id)
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def list_soul_summaries(
    db: AsyncSession,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    search: str = "",
    department_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    q = select(Soul, User).join(User, Soul.owner_id == User.id)
    if owner_id is not None:
        q = q.where(Soul.owner_id == owner_id)
    if org_id is not None:
        q = q.where(Soul.org_id == org_id)
    if department_id is not None:
        q = q.where(User.department_ids.contains([str(department_id)]))
    if search.strip():
        pattern = f"%{search.strip()}%"
        q = q.where(
            or_(
                Soul.name.ilike(pattern),
                User.display_name.ilike(pattern),
                User.username.ilike(pattern),
            )
        )
    q = q.order_by(Soul.updated_at.desc()).limit(limit).offset(offset)

    rows = (await db.execute(q)).all()
    users = [user for _, user in rows]
    dept_ids: set[uuid.UUID] = set()
    for user in users:
        for did in user.department_ids or []:
            try:
                dept_ids.add(uuid.UUID(str(did)))
            except (ValueError, TypeError):
                continue

    dept_name_map: dict[str, str] = {}
    if dept_ids:
        dept_rows = (
            await db.execute(select(Department).where(Department.id.in_(list(dept_ids))))
        ).scalars().all()
        dept_name_map = {str(dept.id): dept.name for dept in dept_rows}

    summaries: list[dict] = []
    for soul, user in rows:
        raw_department_ids = [str(did) for did in (user.department_ids or []) if str(did)]
        safe_department_ids: list[uuid.UUID] = []
        for did in raw_department_ids:
            try:
                safe_department_ids.append(uuid.UUID(did))
            except (ValueError, TypeError):
                continue
        summaries.append(
            {
                "id": soul.id,
                "name": soul.name,
                "version": soul.version,
                "template_id": soul.template_id,
                "owner_id": soul.owner_id,
                "owner_display_name": user.display_name or user.username,
                "owner_username": user.username,
                "owner_department_ids": safe_department_ids,
                "owner_department_names": [
                    dept_name_map[did] for did in raw_department_ids if did in dept_name_map
                ],
                "org_id": soul.org_id,
                "created_at": soul.created_at,
                "updated_at": soul.updated_at,
            }
        )
    return summaries


async def count_soul_summaries(
    db: AsyncSession,
    owner_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    search: str = "",
    department_id: uuid.UUID | None = None,
) -> int:
    q = select(Soul.id).join(User, Soul.owner_id == User.id)
    if owner_id is not None:
        q = q.where(Soul.owner_id == owner_id)
    if org_id is not None:
        q = q.where(Soul.org_id == org_id)
    if department_id is not None:
        q = q.where(User.department_ids.contains([str(department_id)]))
    if search.strip():
        pattern = f"%{search.strip()}%"
        q = q.where(
            or_(
                Soul.name.ilike(pattern),
                User.display_name.ilike(pattern),
                User.username.ilike(pattern),
            )
        )
    result = await db.execute(select(func.count()).select_from(q.subquery()))
    return int(result.scalar_one() or 0)


async def update_soul(
    db: AsyncSession,
    soul: Soul,
    data: SoulUpdate,
    changed_by: uuid.UUID,
    change_summary: str = "",
) -> Soul:
    if data.name is not None:
        soul.name = data.name
    if data.soul is not None:
        soul.soul = data.soul
    if data.identity is not None:
        soul.identity = data.identity
    if data.user is not None:
        soul.user = data.user
    if data.agents is not None:
        soul.agents = data.agents
    if data.bootstrap is not None:
        soul.bootstrap = data.bootstrap
    if data.tools is not None:
        soul.tools = data.tools
    if data.heartbeat is not None:
        soul.heartbeat = data.heartbeat
    if data.memory is not None:
        soul.memory = data.memory
    soul.version += 1
    await db.flush()
    ver = SoulVersion(
        soul_id=soul.id,
        version=soul.version,
        soul=soul.soul,
        identity=soul.identity,
        user=soul.user,
        agents=soul.agents,
        bootstrap=soul.bootstrap,
        tools=soul.tools,
        heartbeat=soul.heartbeat,
        memory=soul.memory,
        changed_by=changed_by,
        change_summary=change_summary or f"Version {soul.version}",
    )
    db.add(ver)
    await db.flush()
    return soul


async def delete_soul(db: AsyncSession, soul: Soul) -> None:
    direct_shells = (
        await db.execute(
            select(Shell.id, Shell.name)
            .where(Shell.soul_id == soul.id)
            .order_by(Shell.updated_at.desc())
        )
    ).all()
    possession_shells = (
        await db.execute(
            select(Shell.id, Shell.name)
            .join(Possession, Possession.shell_id == Shell.id)
            .where(Possession.soul_id == soul.id)
            .order_by(Shell.updated_at.desc())
        )
    ).all()
    bound_shells = []
    seen_shell_ids: set[uuid.UUID] = set()
    for shell_id, shell_name in [*direct_shells, *possession_shells]:
        if shell_id in seen_shell_ids:
            continue
        seen_shell_ids.add(shell_id)
        bound_shells.append((shell_id, shell_name))
    if bound_shells:
        display_names = [name.strip() or str(shell_id) for shell_id, name in bound_shells]
        preview = "、".join(display_names[:5])
        if len(display_names) > 5:
            preview = f"{preview} 等 {len(display_names)} 个实例"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该灵魂仍被以下实例绑定：{preview}。请先解绑后再删除。",
        )
    await db.execute(delete(SoulVersion).where(SoulVersion.soul_id == soul.id))
    await db.flush()
    try:
        await db.delete(soul)
        await db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该灵魂仍被其他资源引用，请先解绑相关实例后再删除。",
        ) from exc


async def import_soul(
    db: AsyncSession,
    owner_id: uuid.UUID,
    org_id: uuid.UUID | None,
    data: SoulImportRequest,
) -> Soul:
    create_data = SoulCreate(**data.model_dump())
    return await create_soul(db, owner_id, org_id, create_data)


async def save_as_template(
    db: AsyncSession,
    soul: Soul,
    name: str,
    description: str = "",
    category: str = "general",
    tags: list[str] | None = None,
    icon: str = "🤖",
    author_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> SoulTemplate:
    from app.schemas.template import TemplateCreate
    from app.services import template_service as tpl_svc
    data = TemplateCreate(
        name=name,
        description=description,
        category=category,
        tags=tags or [],
        icon=icon,
        soul=soul.soul or "",
        identity=soul.identity or "",
        user=soul.user or "",
        agents=soul.agents or "",
        bootstrap=soul.bootstrap or "",
        tools=soul.tools or "",
        heartbeat=soul.heartbeat or "",
    )
    return await tpl_svc.create_template(db, author_id, org_id, data)


async def get_soul_versions(
    db: AsyncSession,
    soul_id: uuid.UUID,
    owner_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[SoulVersion]:
    q = select(SoulVersion).where(SoulVersion.soul_id == soul_id)
    if owner_id is not None:
        q = q.join(Soul, SoulVersion.soul_id == Soul.id).where(
            Soul.owner_id == owner_id
        )
    q = q.order_by(SoulVersion.version.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_soul_version(
    db: AsyncSession,
    soul_id: uuid.UUID,
    version: int,
    owner_id: uuid.UUID | None = None,
) -> SoulVersion | None:
    q = select(SoulVersion).where(
        SoulVersion.soul_id == soul_id,
        SoulVersion.version == version,
    )
    result = await db.execute(q)
    return result.scalar_one_or_none()

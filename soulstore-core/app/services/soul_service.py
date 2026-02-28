import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.soul import Soul
from app.models.soul_version import SoulVersion
from app.models.template import SoulTemplate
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
    await db.execute(delete(SoulVersion).where(SoulVersion.soul_id == soul.id))
    await db.flush()
    await db.delete(soul)
    await db.flush()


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

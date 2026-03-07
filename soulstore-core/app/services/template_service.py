import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.template import SoulTemplate
from app.schemas.template import TemplateCreate, TemplateUpdate


async def create_template(
    db: AsyncSession,
    author_id: uuid.UUID | None,
    org_id: uuid.UUID | None,
    data: TemplateCreate,
) -> SoulTemplate:
    tpl = SoulTemplate(
        name=data.name,
        description=data.description or "",
        category=data.category or "general",
        tags=data.tags or [],
        icon=data.icon or "🤖",
        is_builtin=False,
        soul=data.soul or "",
        identity=data.identity or "",
        user=data.user or "",
        agents=data.agents or "",
        bootstrap=data.bootstrap or "",
        tools=data.tools or "",
        heartbeat=data.heartbeat or "",
        usage_count=0,
        author_id=author_id,
        org_id=org_id,
    )
    db.add(tpl)
    await db.flush()
    return tpl


async def get_template(
    db: AsyncSession,
    template_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    author_id: uuid.UUID | None = None,
) -> SoulTemplate | None:
    result = await db.execute(
        select(SoulTemplate).where(SoulTemplate.id == template_id)
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        return None
    if org_id is None and author_id is None:
        return tpl
    if tpl.is_builtin or tpl.org_id is None or tpl.org_id == org_id:
        if author_id is not None and not tpl.is_builtin and tpl.author_id != author_id:
            return None
        return tpl
    return None


async def list_templates(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    author_id: uuid.UUID | None = None,
    builtin_only: bool = False,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[SoulTemplate]:
    q = select(SoulTemplate).order_by(SoulTemplate.usage_count.desc())
    if builtin_only:
        q = q.where(SoulTemplate.is_builtin.is_(True))
    else:
        if org_id is not None:
            q = q.where(
                (SoulTemplate.is_builtin.is_(True))
                | (SoulTemplate.org_id.is_(None))
                | (SoulTemplate.org_id == org_id)
            )
        if author_id is not None:
            q = q.where(
                SoulTemplate.is_builtin.is_(True)
                | (SoulTemplate.org_id.is_(None))
                | (SoulTemplate.author_id == author_id)
            )
    if category:
        q = q.where(SoulTemplate.category == category)
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_template(
    db: AsyncSession,
    tpl: SoulTemplate,
    data: TemplateUpdate,
) -> SoulTemplate:
    if data.name is not None:
        tpl.name = data.name
    if data.description is not None:
        tpl.description = data.description
    if data.category is not None:
        tpl.category = data.category
    if data.tags is not None:
        tpl.tags = data.tags
    if data.icon is not None:
        tpl.icon = data.icon
    if data.soul is not None:
        tpl.soul = data.soul
    if data.identity is not None:
        tpl.identity = data.identity
    if data.user is not None:
        tpl.user = data.user
    if data.agents is not None:
        tpl.agents = data.agents
    if data.bootstrap is not None:
        tpl.bootstrap = data.bootstrap
    if data.tools is not None:
        tpl.tools = data.tools
    if data.heartbeat is not None:
        tpl.heartbeat = data.heartbeat
    await db.flush()
    return tpl


async def delete_template(db: AsyncSession, tpl: SoulTemplate) -> None:
    await db.delete(tpl)
    await db.flush()


async def fork_template(
    db: AsyncSession,
    tpl: SoulTemplate,
    new_name: str,
    author_id: uuid.UUID | None,
    org_id: uuid.UUID | None,
) -> SoulTemplate:
    from app.schemas.template import TemplateCreate
    data = TemplateCreate(
        name=new_name,
        description=tpl.description or "",
        category=tpl.category or "general",
        tags=tpl.tags or [],
        icon=tpl.icon or "🤖",
        soul=tpl.soul or "",
        identity=tpl.identity or "",
        user=tpl.user or "",
        agents=tpl.agents or "",
        bootstrap=tpl.bootstrap or "",
        tools=tpl.tools or "",
        heartbeat=tpl.heartbeat or "",
    )
    return await create_template(db, author_id, org_id, data)

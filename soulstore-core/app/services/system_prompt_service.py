"""System Prompt 模板库 CRUD 服务。"""
from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_health import SystemPromptTemplate


async def list_templates(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
) -> list[SystemPromptTemplate]:
    """列出全局模板 + 指定 org 的私有模板。"""
    stmt = select(SystemPromptTemplate).where(
        or_(
            SystemPromptTemplate.org_id.is_(None),
            SystemPromptTemplate.org_id == org_id,
        )
    ).order_by(SystemPromptTemplate.created_at.asc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_template(
    db: AsyncSession, template_id: uuid.UUID
) -> SystemPromptTemplate | None:
    result = await db.execute(
        select(SystemPromptTemplate).where(SystemPromptTemplate.id == template_id)
    )
    return result.scalar_one_or_none()


async def create_template(
    db: AsyncSession,
    name: str,
    content: str,
    org_id: uuid.UUID | None = None,
    created_by: uuid.UUID | None = None,
) -> SystemPromptTemplate:
    tmpl = SystemPromptTemplate(
        name=name,
        content=content,
        org_id=org_id,
        created_by=created_by,
    )
    db.add(tmpl)
    await db.flush()
    return tmpl


async def update_template(
    db: AsyncSession,
    template: SystemPromptTemplate,
    name: str | None = None,
    content: str | None = None,
) -> SystemPromptTemplate:
    if name is not None:
        template.name = name
    if content is not None:
        template.content = content
    await db.flush()
    await db.refresh(template)
    return template


async def delete_template(db: AsyncSession, template: SystemPromptTemplate) -> None:
    await db.delete(template)
    await db.flush()

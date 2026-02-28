import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.possession import Possession
from app.models.shell import Shell
from app.models.soul import Soul


async def bind(
    db: AsyncSession,
    soul_id: uuid.UUID,
    shell_id: uuid.UUID,
    created_by: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> Possession:
    result = await db.execute(select(Possession).where(Possession.soul_id == soul_id, Possession.shell_id == shell_id))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already bound")
    soul_result = await db.execute(select(Soul).where(Soul.id == soul_id))
    soul = soul_result.scalar_one_or_none()
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    if org_id is not None and soul.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Soul not in org")
    shell_result = await db.execute(select(Shell).where(Shell.id == shell_id))
    shell = shell_result.scalar_one_or_none()
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    if org_id is not None and shell.org_id is not None and shell.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Shell not in org")
    pos = Possession(soul_id=soul_id, shell_id=shell_id, created_by=created_by)
    db.add(pos)
    await db.flush()
    return pos


async def unbind(db: AsyncSession, possession_id: uuid.UUID, org_id: uuid.UUID | None = None) -> bool:
    result = await db.execute(select(Possession).where(Possession.id == possession_id))
    pos = result.scalar_one_or_none()
    if not pos:
        return False
    if org_id is not None:
        soul_result = await db.execute(select(Soul).where(Soul.id == pos.soul_id))
        soul = soul_result.scalar_one_or_none()
        if soul and soul.org_id != org_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not in org")
    await db.delete(pos)
    await db.flush()
    return True


async def get_possession(
    db: AsyncSession,
    possession_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> Possession | None:
    result = await db.execute(select(Possession).where(Possession.id == possession_id))
    pos = result.scalar_one_or_none()
    if not pos:
        return None
    if org_id is not None:
        soul_result = await db.execute(select(Soul).where(Soul.id == pos.soul_id))
        soul = soul_result.scalar_one_or_none()
        if soul and soul.org_id != org_id:
            return None
    return pos


async def list_possessions(
    db: AsyncSession,
    soul_id: uuid.UUID | None = None,
    shell_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Possession]:
    q = select(Possession).order_by(Possession.created_at.desc())
    if soul_id is not None:
        q = q.where(Possession.soul_id == soul_id)
    if shell_id is not None:
        q = q.where(Possession.shell_id == shell_id)
    if org_id is not None:
        q = q.join(Soul, Possession.soul_id == Soul.id).where(Soul.org_id == org_id)
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())

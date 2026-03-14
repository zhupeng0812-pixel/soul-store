import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shell import Shell
from app.schemas.shell import ShellCreate, ShellUpdate, ShellHeartbeatUpdate


async def create_shell(
    db: AsyncSession,
    data: ShellCreate,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
) -> Shell:
    shell = Shell(
        name=data.name,
        shell_type=data.shell_type,
        agent_type=data.agent_type,
        source=data.source,
        provision=data.provision or {},
        endpoints=data.endpoints or {},
        network=data.network or {},
        capabilities=data.capabilities or {},
        hardware=data.hardware or {},
        health={"status": "unknown"},
        org_id=data.org_id or org_id,
        owner_id=owner_id,
        ecs_id=data.ecs_id,
        soul_id=data.soul_id,
    )
    db.add(shell)
    await db.flush()
    return shell


async def get_shell(
    db: AsyncSession,
    shell_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
) -> Shell | None:
    result = await db.execute(select(Shell).where(Shell.id == shell_id))
    shell = result.scalar_one_or_none()
    if not shell:
        return None
    if org_id is not None and shell.org_id is not None and shell.org_id != org_id:
        return None
    if owner_id is not None and shell.owner_id != owner_id:
        return None
    return shell


async def list_shells(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    shell_type: str | None = None,
    ecs_id: uuid.UUID | None = None,
    search: str = "",
    limit: int = 50,
    offset: int = 0,
) -> list[Shell]:
    q = select(Shell).order_by(Shell.updated_at.desc())
    if org_id is not None:
        q = q.where((Shell.org_id == org_id) | (Shell.org_id.is_(None)))
    if owner_id is not None:
        q = q.where(Shell.owner_id == owner_id)
    if shell_type is not None:
        q = q.where(Shell.shell_type == shell_type)
    if ecs_id is not None:
        q = q.where(Shell.ecs_id == ecs_id)
    if search.strip():
        q = q.where(Shell.name.ilike(f"%{search.strip()}%"))
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def count_shells(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    shell_type: str | None = None,
    ecs_id: uuid.UUID | None = None,
    search: str = "",
) -> int:
    q = select(Shell.id)
    if org_id is not None:
        q = q.where((Shell.org_id == org_id) | (Shell.org_id.is_(None)))
    if owner_id is not None:
        q = q.where(Shell.owner_id == owner_id)
    if shell_type is not None:
        q = q.where(Shell.shell_type == shell_type)
    if ecs_id is not None:
        q = q.where(Shell.ecs_id == ecs_id)
    if search.strip():
        q = q.where(Shell.name.ilike(f"%{search.strip()}%"))
    result = await db.execute(select(func.count()).select_from(q.subquery()))
    return int(result.scalar_one() or 0)


async def update_shell(db: AsyncSession, shell: Shell, data: ShellUpdate) -> Shell:
    if data.name is not None:
        shell.name = data.name
    if data.agent_type is not None:
        shell.agent_type = data.agent_type
    if data.provision is not None:
        shell.provision = data.provision
    if data.endpoints is not None:
        shell.endpoints = data.endpoints
    if data.network is not None:
        shell.network = data.network
    if data.capabilities is not None:
        shell.capabilities = data.capabilities
    if data.hardware is not None:
        shell.hardware = data.hardware
    if data.soul_id is not None:
        shell.soul_id = data.soul_id
    await db.flush()
    return shell


async def heartbeat_shell(
    db: AsyncSession,
    shell: Shell,
    data: ShellHeartbeatUpdate,
) -> Shell:
    if data.health:
        shell.health = data.health
    if data.endpoints is not None:
        shell.endpoints = data.endpoints
    await db.flush()
    return shell


async def delete_shell(db: AsyncSession, shell: Shell) -> None:
    await db.delete(shell)
    await db.flush()

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import Department
from app.models.organization import Organization
from app.models.user import User
from app.schemas.org import DepartmentCreate, DepartmentUpdate, DepartmentMembersUpdate, OrgCreate, OrgUpdate


async def create_org(db: AsyncSession, owner_id: uuid.UUID, data: OrgCreate) -> Organization:
    result = await db.execute(select(Organization).where(Organization.name == data.name))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organization name already exists")
    org = Organization(
        name=data.name,
        logo=data.logo,
        owner_id=owner_id,
        plan=data.plan,
        settings=data.settings or {},
    )
    db.add(org)
    await db.flush()
    return org


async def get_org(db: AsyncSession, org_id: uuid.UUID) -> Organization | None:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalar_one_or_none()


async def list_orgs(
    db: AsyncSession,
    org_id_filter: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Organization]:
    q = select(Organization).order_by(Organization.created_at.desc())
    if org_id_filter is not None:
        q = q.where(Organization.id == org_id_filter)
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_org(db: AsyncSession, org: Organization, data: OrgUpdate) -> Organization:
    if data.name is not None:
        org.name = data.name
    if data.logo is not None:
        org.logo = data.logo
    if data.plan is not None:
        org.plan = data.plan
    if data.settings is not None:
        org.settings = data.settings
    await db.flush()
    return org


async def delete_org(db: AsyncSession, org: Organization) -> None:
    """删除组织：先删除其下所有部门，若有用户归属该组织则拒绝删除。"""
    # 删除该组织下所有部门
    await db.execute(delete(Department).where(Department.org_id == org.id))
    await db.flush()
    # 若有用户属于该组织则不允许删除
    result = await db.execute(select(User).where(User.org_id == org.id).limit(1))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="组织下仍有用户，请先移除或转移用户后再删除",
        )
    await db.delete(org)
    await db.flush()


# --- Departments ---


async def create_department(
    db: AsyncSession,
    org_id: uuid.UUID,
    data: DepartmentCreate,
) -> Department:
    dept = Department(
        org_id=org_id,
        name=data.name,
        parent_id=data.parent_id,
        sort_order=data.sort_order,
        leader_user_id=data.leader_user_id,
    )
    db.add(dept)
    await db.flush()
    return dept


async def get_department(
    db: AsyncSession,
    dept_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> Department | None:
    result = await db.execute(select(Department).where(Department.id == dept_id))
    dept = result.scalar_one_or_none()
    if not dept:
        return None
    if org_id is not None and dept.org_id != org_id:
        return None
    return dept


async def list_departments(
    db: AsyncSession,
    org_id: uuid.UUID,
    parent_id: uuid.UUID | None = None,
    *,
    include_all: bool = False,
) -> list[Department]:
    q = select(Department).where(Department.org_id == org_id).order_by(Department.sort_order, Department.created_at)
    if include_all:
        pass
    elif parent_id is not None:
        q = q.where(Department.parent_id == parent_id)
    else:
        q = q.where(Department.parent_id.is_(None))
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_department(db: AsyncSession, dept: Department, data: DepartmentUpdate) -> Department:
    if data.name is not None:
        dept.name = data.name
    if data.parent_id is not None:
        dept.parent_id = data.parent_id
    if data.sort_order is not None:
        dept.sort_order = data.sort_order
    if data.leader_user_id is not None:
        dept.leader_user_id = data.leader_user_id
    await db.flush()
    return dept


async def set_department_members(
    db: AsyncSession,
    org_id: uuid.UUID,
    dept_id: uuid.UUID,
    user_ids: list[uuid.UUID],
) -> None:
    from sqlalchemy import update
    result = await db.execute(select(User).where(User.org_id == org_id))
    users = result.scalars().all()
    for u in users:
        ids = [uuid.UUID(x) if isinstance(x, str) else x for x in (u.department_ids or [])]
        if u.id in user_ids:
            if dept_id not in ids:
                ids.append(dept_id)
        else:
            ids = [i for i in ids if i != dept_id]
        u.department_ids = [str(i) for i in ids]
    await db.flush()


async def delete_department(db: AsyncSession, dept: Department) -> None:
    await db.delete(dept)
    await db.flush()

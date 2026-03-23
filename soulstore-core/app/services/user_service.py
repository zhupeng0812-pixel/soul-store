import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.password import hash_password
from app.models.openclaw_instance import OpenClawInstance
from app.models.role import Role
from app.models.shell import Shell
from app.models.skill import Skill
from app.models.soul import Soul
from app.models.template import SoulTemplate
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserRolesUpdate

DEFAULT_ROLE_BY_TYPE = {
    "admin": "org_admin",
    "normal": "member",
}


async def _resolve_role_ids(
    db: AsyncSession,
    user_type: str,
    role_ids: list[uuid.UUID] | None,
) -> list[str]:
    if role_ids:
        return [str(r) for r in role_ids]

    default_role_name = DEFAULT_ROLE_BY_TYPE.get(user_type)
    if not default_role_name:
        return []

    result = await db.execute(
        select(Role.id).where(
            Role.name == default_role_name,
            Role.is_builtin.is_(True),
            Role.org_id.is_(None),
        )
    )
    role_id = result.scalar_one_or_none()
    return [str(role_id)] if role_id else []


async def create_user(
    db: AsyncSession,
    data: UserCreate,
    creator_org_id: uuid.UUID | None = None,
) -> User:
    result = await db.execute(select(User).where(User.username == data.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")
    user = User(
        username=data.username,
        display_name=data.display_name or "",
        email=data.email,
        phone=data.phone,
        password_hash=hash_password(data.password),
        type=data.type,
        status="active",
        org_id=data.org_id or creator_org_id,
        department_ids=[str(d) for d in data.department_ids],
        role_ids=await _resolve_role_ids(db, data.type, data.role_ids),
    )
    db.add(user)
    await db.flush()
    return user


async def ensure_default_role_assignments(
    db: AsyncSession,
    builtin_roles: dict[str, Role],
) -> None:
    result = await db.execute(select(User))
    users = list(result.scalars().all())
    for user in users:
        if user.type == "superadmin":
            continue
        if user.role_ids:
            continue
        default_role = builtin_roles.get("org_admin" if user.type == "admin" else "member")
        if not default_role:
            continue
        user.role_ids = [str(default_role.id)]


async def get_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return None
    if org_id is not None and user.org_id != org_id and user.type != "superadmin":
        return None
    return user


async def list_users(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[User], int]:
    q = select(User)
    if org_id is not None:
        q = q.where(User.org_id == org_id)
    if department_id is not None:
        q = q.where(User.department_ids.contains([str(department_id)]))
    if search:
        pattern = f"%{search}%"
        q = q.where(
            User.username.ilike(pattern) | User.display_name.ilike(pattern)
        )

    from sqlalchemy import func

    count_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    q = q.order_by(User.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all()), total


async def get_user_resource_overview(
    db: AsyncSession,
    user: User,
) -> list[dict]:
    souls = (
        await db.execute(
            select(Soul)
            .where(Soul.owner_id == user.id)
            .order_by(Soul.updated_at.desc())
        )
    ).scalars().all()

    shells = (
        await db.execute(
            select(Shell)
            .where(Shell.owner_id == user.id, Shell.shell_type != "openclaw")
            .order_by(Shell.updated_at.desc())
        )
    ).scalars().all()

    openclaw_instances = (
        await db.execute(
            select(OpenClawInstance)
            .options(selectinload(OpenClawInstance.image))
            .where(OpenClawInstance.owner_id == user.id)
            .order_by(OpenClawInstance.updated_at.desc())
        )
    ).scalars().all()

    templates = (
        await db.execute(
            select(SoulTemplate)
            .where(SoulTemplate.author_id == user.id)
            .order_by(SoulTemplate.updated_at.desc())
        )
    ).scalars().all()

    skills = (
        await db.execute(
            select(Skill)
            .where(Skill.author_id == user.id)
            .order_by(Skill.updated_at.desc())
        )
    ).scalars().all()

    return [
        {
            "group_type": "souls",
            "label": "灵魂",
            "count": len(souls),
            "items": [
                {
                    "id": soul.id,
                    "resource_type": "soul",
                    "name": soul.name,
                    "subtitle": f"版本 v{soul.version}",
                    "status": soul.visibility,
                    "created_at": soul.created_at,
                    "updated_at": soul.updated_at,
                    "extra": {
                        "version": soul.version,
                        "template_id": soul.template_id,
                        "visibility": soul.visibility,
                    },
                }
                for soul in souls
            ],
        },
        {
            "group_type": "shells",
            "label": "Shell",
            "count": len(shells),
            "items": [
                {
                    "id": shell.id,
                    "resource_type": "shell",
                    "name": shell.name,
                    "subtitle": f"{shell.shell_type} / {shell.agent_type}",
                    "status": (shell.health or {}).get("status"),
                    "created_at": shell.created_at,
                    "updated_at": shell.updated_at,
                    "extra": {
                        "shell_type": shell.shell_type,
                        "agent_type": shell.agent_type,
                        "source": shell.source,
                        "ecs_id": shell.ecs_id,
                        "soul_id": shell.soul_id,
                    },
                }
                for shell in shells
            ],
        },
        {
            "group_type": "openclaw_instances",
            "label": "OpenClaw 实例",
            "count": len(openclaw_instances),
            "items": [
                {
                    "id": instance.id,
                    "resource_type": "openclaw",
                    "name": instance.name,
                    "subtitle": " · ".join(
                        part
                        for part in [
                            instance.image_name or "未绑定镜像",
                            (
                                f"{instance.model_provider}/{instance.model_name}"
                                if instance.model_provider and instance.model_name
                                else None
                            ),
                        ]
                        if part
                    ) or "未配置镜像与模型",
                    "status": instance.deploy_status,
                    "created_at": instance.created_at,
                    "updated_at": instance.updated_at,
                    "extra": {
                        "ecs_id": instance.ecs_id,
                        "soul_id": instance.soul_id,
                        "image_id": instance.image_id,
                        "image_name": instance.image_name,
                        "model_provider": instance.model_provider,
                        "model_name": instance.model_name,
                        "bridge_connected": instance.bridge_connected,
                    },
                }
                for instance in openclaw_instances
            ],
        },
        {
            "group_type": "templates",
            "label": "灵魂模板",
            "count": len(templates),
            "items": [
                {
                    "id": template.id,
                    "resource_type": "template",
                    "name": template.name,
                    "subtitle": f"{template.category} · 使用 {template.usage_count} 次",
                    "status": "builtin" if template.is_builtin else "custom",
                    "created_at": template.created_at,
                    "updated_at": template.updated_at,
                    "extra": {
                        "category": template.category,
                        "tags": template.tags or [],
                        "usage_count": template.usage_count,
                    },
                }
                for template in templates
            ],
        },
        {
            "group_type": "skills",
            "label": "Skills",
            "count": len(skills),
            "items": [
                {
                    "id": skill.id,
                    "resource_type": "skill",
                    "name": skill.display_name,
                    "subtitle": f"{skill.slug} · {skill.category} · {skill.version}",
                    "status": skill.status,
                    "created_at": skill.created_at,
                    "updated_at": skill.updated_at,
                    "extra": {
                        "slug": skill.slug,
                        "category": skill.category,
                        "version": skill.version,
                        "install_count": skill.install_count,
                        "tags": skill.tags or [],
                    },
                }
                for skill in skills
            ],
        },
    ]


async def update_user(db: AsyncSession, user: User, data: UserUpdate) -> User:
    if data.display_name is not None:
        user.display_name = data.display_name
    if data.email is not None:
        user.email = data.email
    if data.phone is not None:
        user.phone = data.phone
    if data.type is not None:
        user.type = data.type
    if data.status is not None:
        user.status = data.status
    if data.org_id is not None:
        user.org_id = data.org_id
    if data.department_ids is not None:
        user.department_ids = [str(d) for d in data.department_ids]
    if data.role_ids is not None:
        user.role_ids = [str(r) for r in data.role_ids]
    await db.flush()
    return user


async def set_password(db: AsyncSession, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    await db.flush()


async def set_roles(db: AsyncSession, user: User, role_ids: list[uuid.UUID]) -> None:
    user.role_ids = [str(r) for r in role_ids]
    await db.flush()


async def delete_user(db: AsyncSession, user: User) -> None:
    user.status = "disabled"
    await db.flush()


# ── 钉钉 SSO 辅助 ──────────────────────────────────────────────────


async def find_user_by_dingtalk_union_id(
    db: AsyncSession,
    union_id: str,
    org_id: uuid.UUID | None = None,
) -> User | None:
    """通过 external_ids.dingtalk_union_id 查找用户。"""
    from sqlalchemy import text

    q = select(User).where(text("external_ids->>'dingtalk_union_id' = :uid")).params(uid=union_id)
    if org_id is not None:
        q = q.where(User.org_id == org_id)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def find_user_by_dingtalk_user_id(
    db: AsyncSession,
    user_id: str,
    org_id: uuid.UUID | None = None,
) -> User | None:
    """通过 external_ids.dingtalk_user_id 查找用户。"""
    from sqlalchemy import text

    q = select(User).where(text("external_ids->>'dingtalk_user_id' = :uid")).params(uid=user_id)
    if org_id is not None:
        q = q.where(User.org_id == org_id)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def _resolve_available_email(
    db: AsyncSession,
    email: str | None,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> str | None:
    normalized = (email or "").strip().lower()
    if not normalized:
        return None
    q = select(User.id).where(User.email == normalized)
    if exclude_user_id is not None:
        q = q.where(User.id != exclude_user_id)
    result = await db.execute(q)
    if result.scalar_one_or_none():
        return None
    return normalized


async def apply_dingtalk_user_profile(
    db: AsyncSession,
    user: User,
    dt_user: dict,
    *,
    org_id: uuid.UUID | None = None,
    department_ids: list[uuid.UUID] | None = None,
    sync_status: str | None = None,
) -> User:
    union_id = str(dt_user.get("unionId") or dt_user.get("unionid") or "").strip()
    open_id = str(dt_user.get("openId") or dt_user.get("openid") or "").strip()
    dingtalk_user_id = str(dt_user.get("userId") or dt_user.get("userid") or "").strip()

    user.display_name = dt_user.get("name") or dt_user.get("nick") or user.display_name or ""
    user.email = await _resolve_available_email(db, dt_user.get("email"), exclude_user_id=user.id)
    user.phone = dt_user.get("mobile") or user.phone
    user.avatar = dt_user.get("avatarUrl") or dt_user.get("avatar") or user.avatar
    if org_id is not None:
        user.org_id = org_id
    if department_ids is not None:
        user.department_ids = [str(item) for item in department_ids]
    if not user.role_ids:
        user.role_ids = await _resolve_role_ids(db, "normal", None)

    ext = dict(user.external_ids or {})
    if union_id:
        ext["dingtalk_union_id"] = union_id
    if open_id:
        ext["dingtalk_open_id"] = open_id
    if dingtalk_user_id:
        ext["dingtalk_user_id"] = dingtalk_user_id
    if sync_status:
        ext["dingtalk_sync_status"] = sync_status
    user.external_ids = ext
    await db.flush()
    return user


async def create_user_from_dingtalk(
    db: AsyncSession,
    dt_user: dict,
    *,
    org_id: uuid.UUID | None = None,
    department_ids: list[uuid.UUID] | None = None,
    sync_status: str = "pending_sync",
) -> User:
    """从钉钉用户信息自动创建 SoulStore 用户。"""
    union_id = str(dt_user.get("unionId") or dt_user.get("unionid") or "").strip()
    if not union_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="钉钉用户缺少 unionId，无法创建账号",
        )
    # 生成唯一用户名
    base_username = f"dt_{union_id[:8]}"
    username = base_username
    suffix = 0
    while True:
        existing = await db.execute(select(User).where(User.username == username))
        if not existing.scalar_one_or_none():
            break
        suffix += 1
        username = f"{base_username}_{suffix}"

    user = User(
        username=username,
        display_name=dt_user.get("name") or dt_user.get("nick", ""),
        email=await _resolve_available_email(db, dt_user.get("email")),
        phone=dt_user.get("mobile"),
        avatar=dt_user.get("avatarUrl") or dt_user.get("avatar"),
        password_hash="",  # 钉钉登录用户无密码
        type="normal",
        status="active",
        org_id=org_id,
        department_ids=[str(item) for item in (department_ids or [])],
        role_ids=await _resolve_role_ids(db, "normal", None),
        external_ids={
            "dingtalk_union_id": union_id,
            "dingtalk_open_id": dt_user.get("openId", ""),
            "dingtalk_user_id": dt_user.get("userId", ""),
            "dingtalk_sync_status": sync_status,
        },
    )
    db.add(user)
    await db.flush()
    return user


async def bind_dingtalk(db: AsyncSession, user: User, dt_user: dict) -> User:
    """将钉钉身份绑定到已有用户。"""
    union_id = str(dt_user.get("unionId") or dt_user.get("unionid") or "").strip()
    # 检查 unionId 是否已被其他用户绑定
    existing = await find_user_by_dingtalk_union_id(db, union_id)
    if existing and existing.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该钉钉账号已绑定其他用户",
        )
    return await apply_dingtalk_user_profile(
        db,
        user,
        dt_user,
        org_id=user.org_id,
        department_ids=[uuid.UUID(x) if isinstance(x, str) else x for x in (user.department_ids or [])],
        sync_status="active",
    )


async def unbind_dingtalk(db: AsyncSession, user: User) -> User:
    """解绑钉钉身份（需已设置密码）。"""
    if not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请先设置密码后再解绑钉钉",
        )
    ext = dict(user.external_ids or {})
    ext.pop("dingtalk_union_id", None)
    ext.pop("dingtalk_open_id", None)
    ext.pop("dingtalk_user_id", None)
    ext.pop("dingtalk_sync_status", None)
    user.external_ids = ext
    await db.flush()
    return user

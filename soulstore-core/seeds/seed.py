"""
Seed initial data for SoulStore development.

Creates:
  1. Superadmin user (admin / admin123)
  2. Builtin Soul template
  3. Demo Soul (灵魂: SoulStore 助手)
  4. Local ECS (127.0.0.1, 模拟本地开发机)
  5. OpenClaw 实例 (绑定 Soul + ECS, 使用固定 bridge_token)

Run after: uv run alembic upgrade head
Usage:    uv run python -m seeds.seed
"""
import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.config import settings
from app.db.database import async_session
from app.models.ecs import EcsInstance, EcsSshCredential
from app.models.openclaw_instance import OpenClawInstance
from app.models.organization import Organization
from app.models.soul import Soul
from app.models.template import SoulTemplate
from app.models.user import User
from app.utils.crypto import encrypt_credential

DEV_BRIDGE_TOKEN = "localdev-bridge-00000000000000000000000000000000"
DEV_GATEWAY_TOKEN = "localdev-gateway-0000000000000000000000000000"


async def ensure_superadmin(session: AsyncSession) -> User:
    result = await session.execute(
        select(User).where(User.username == settings.superadmin_username)
    )
    user = result.scalar_one_or_none()
    if user:
        print(f"  Superadmin already exists: {user.username}")
        return user
    user = User(
        username=settings.superadmin_username,
        display_name="Super Admin",
        password_hash=hash_password(settings.superadmin_password),
        type="superadmin",
        status="active",
        org_id=None,
    )
    session.add(user)
    await session.flush()
    print(f"  Created superadmin: {user.username}")
    return user


async def ensure_builtin_template(session: AsyncSession, author_id: uuid.UUID) -> SoulTemplate | None:
    result = await session.execute(
        select(SoulTemplate).where(
            SoulTemplate.name == "default",
            SoulTemplate.is_builtin.is_(True),
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        print("  Builtin template 'default' already exists")
        return existing
    tpl = SoulTemplate(
        name="default",
        description="Default soul template with minimal sections",
        category="general",
        tags=["default", "minimal"],
        icon="🤖",
        is_builtin=True,
        soul="# Soul\n\nDescribe the soul's purpose and core.\n",
        identity="# Identity\n\nDefine identity and persona.\n",
        user="# User\n\nUser-facing instructions.\n",
        agents="# Agents\n\nAgent definitions.\n",
        bootstrap="# Bootstrap\n\nStartup behavior.\n",
        tools="# Tools\n\nAvailable tools.\n",
        heartbeat="# Heartbeat\n\nHeartbeat / scheduling.\n",
        usage_count=0,
        author_id=author_id,
        org_id=None,
    )
    session.add(tpl)
    await session.flush()
    print("  Created builtin template: default")
    return tpl


async def ensure_demo_soul(
    session: AsyncSession,
    owner_id: uuid.UUID,
    template_id: uuid.UUID | None = None,
) -> Soul:
    result = await session.execute(
        select(Soul).where(Soul.name == "SoulStore 助手")
    )
    existing = result.scalar_one_or_none()
    if existing:
        print(f"  Demo soul already exists: {existing.name} ({existing.id})")
        return existing

    soul = Soul(
        name="SoulStore 助手",
        version=1,
        template_id=template_id,
        soul=(
            "你是 SoulStore 平台的智能助手。你乐于助人、知识渊博、"
            "思维清晰。回答问题时条理分明，善于用简洁的语言解释复杂概念。"
        ),
        identity=(
            "名称: SoulStore 助手\n"
            "性格: 友善、专业、耐心\n"
            "语言: 中文为主，支持英文\n"
            "风格: 简洁明了，适当使用 Markdown 格式化"
        ),
        user="用户是 SoulStore 平台的开发者或管理员，可能询问技术问题或寻求帮助。",
        agents="main: 默认对话 Agent，处理一般对话和问答。",
        bootstrap="启动时向用户问好，简要介绍自己的能力。",
        tools="",
        heartbeat="",
        memory="",
        owner_id=owner_id,
        org_id=None,
    )
    session.add(soul)
    await session.flush()
    print(f"  Created demo soul: {soul.name} ({soul.id})")
    return soul


async def ensure_local_ecs(session: AsyncSession, owner_id: uuid.UUID) -> EcsInstance:
    result = await session.execute(
        select(EcsInstance).where(
            EcsInstance.name == "local-dev-machine",
            EcsInstance.provider == "local",
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        print(f"  Local ECS already exists: {existing.name} ({existing.id})")
        return existing

    ecs = EcsInstance(
        name="local-dev-machine",
        description="本地开发机 (127.0.0.1)，用于开发和端到端验证",
        provider="local",
        region="local",
        instance_id="local-dev",
        instance_type="dev-machine",
        network={"public_ip": "127.0.0.1"},
        hardware={},
        ssh_host="127.0.0.1",
        ssh_port=22,
        ssh_username="dev",
        ssh_auth_type="password",
        status="running",
        shell_id=None,
        org_id=None,
        owner_id=owner_id,
        tags=["local", "dev"],
    )
    session.add(ecs)
    await session.flush()

    cred = EcsSshCredential(
        ecs_id=ecs.id,
        encrypted_password=encrypt_credential("local-dev-password"),
        encrypted_private_key=None,
        encrypted_passphrase=None,
    )
    session.add(cred)
    await session.flush()
    print(f"  Created local ECS: {ecs.name} ({ecs.id})")
    return ecs


async def ensure_openclaw_instance(
    session: AsyncSession,
    ecs: EcsInstance,
    soul: Soul,
) -> OpenClawInstance:
    result = await session.execute(
        select(OpenClawInstance).where(OpenClawInstance.bridge_token == DEV_BRIDGE_TOKEN)
    )
    existing = result.scalar_one_or_none()
    if existing:
        print(f"  OpenClaw instance already exists: {existing.name} ({existing.id})")
        print(f"    bridge_token = {DEV_BRIDGE_TOKEN}")
        return existing

    instance = OpenClawInstance(
        name="local-dev-agent",
        shell_type="openclaw",
        agent_type="openclaw",
        source="platform",
        provision={},
        endpoints={"gateway": "ws://127.0.0.1:18789"},
        network={},
        capabilities={"chat": True, "tools": True},
        hardware={},
        health={"status": "unknown"},
        org_id=None,
        ecs_id=ecs.id,
        soul_id=soul.id,
        gateway_token=encrypt_credential(DEV_GATEWAY_TOKEN),
        bridge_token=DEV_BRIDGE_TOKEN,
        model_provider="google",
        model_name="google/gemini-2.5-flash-preview-04-17",
        api_key_encrypted=None,
        deploy_status="pending",
        bridge_connected=False,
    )
    session.add(instance)
    await session.flush()

    print(f"  Created OpenClaw instance: {instance.name} ({instance.id})")
    print(f"    bridge_token = {DEV_BRIDGE_TOKEN}")
    print(f"    ecs          = {ecs.name} ({ecs.id})")
    print(f"    soul         = {soul.name} ({soul.id})")
    return instance


async def main() -> None:
    print("=== SoulStore Seed ===\n")

    async with async_session() as session:
        try:
            print("[1/5] Superadmin user")
            user = await ensure_superadmin(session)

            print("[2/5] Builtin template")
            tpl = await ensure_builtin_template(session, user.id)

            print("[3/5] Demo Soul")
            soul = await ensure_demo_soul(
                session, user.id, template_id=tpl.id if tpl else None
            )

            print("[4/5] Local ECS (127.0.0.1)")
            ecs = await ensure_local_ecs(session, user.id)

            print("[5/5] OpenClaw instance")
            instance = await ensure_openclaw_instance(session, ecs, soul)

            await session.commit()

            print("\n=== Seed Complete ===")
            print(f"\n  Login:        admin / admin123")
            print(f"  Core API:     http://localhost:8000/docs")
            print(f"  UI:           http://localhost:5174")
            print(f"  Bridge Token: {DEV_BRIDGE_TOKEN}")
            print(f"\n  启动 mock bridge 进行聊天测试:")
            print(f"    python3 scripts/mock-bridge-client.py {DEV_BRIDGE_TOKEN}")
            print()

        except Exception as e:
            await session.rollback()
            raise e


if __name__ == "__main__":
    asyncio.run(main())

"""OpenClaw 实例管理服务 —— Shell 子类的专属业务逻辑。"""

import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.openclaw_instance import OpenClawInstance
from app.schemas.shell import OpenClawInstanceCreate, OpenClawInstanceUpdate
from app.utils.crypto import encrypt_credential


async def create_openclaw_instance(
    db: AsyncSession,
    data: OpenClawInstanceCreate,
    org_id: uuid.UUID | None = None,
) -> OpenClawInstance:
    gateway_token = secrets.token_hex(32)
    bridge_token = secrets.token_hex(32)

    api_key_encrypted = None
    if data.api_key:
        api_key_encrypted = encrypt_credential(data.api_key)

    endpoints = data.endpoints or {}
    if data.model_base_url:
        endpoints["model_base_url"] = data.model_base_url

    instance = OpenClawInstance(
        name=data.name,
        shell_type="openclaw",
        agent_type="openclaw",
        source="platform",
        provision=data.provision or {},
        endpoints=endpoints,
        network=data.network or {},
        capabilities=data.capabilities or {},
        hardware=data.hardware or {},
        health={"status": "unknown"},
        org_id=data.org_id or org_id,
        ecs_id=data.ecs_id,
        soul_id=data.soul_id,
        gateway_token=encrypt_credential(gateway_token),
        bridge_token=bridge_token,
        model_provider=data.model_provider,
        model_name=data.model_name,
        api_key_encrypted=api_key_encrypted,
        deploy_status="pending",
        bridge_connected=False,
    )
    db.add(instance)
    await db.flush()

    # Return gateway_token in plain text on the response so caller can use it.
    # It's stored encrypted; we stash the plain value on a transient attribute.
    instance._plain_gateway_token = gateway_token  # type: ignore[attr-defined]
    return instance


async def get_openclaw_instance(
    db: AsyncSession,
    shell_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> OpenClawInstance | None:
    result = await db.execute(
        select(OpenClawInstance).where(OpenClawInstance.id == shell_id)
    )
    instance = result.scalar_one_or_none()
    if not instance:
        return None
    if org_id is not None and instance.org_id is not None and instance.org_id != org_id:
        return None
    return instance


async def list_openclaw_instances(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    ecs_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[OpenClawInstance]:
    q = select(OpenClawInstance).order_by(OpenClawInstance.updated_at.desc())
    if org_id is not None:
        q = q.where(
            (OpenClawInstance.org_id == org_id) | (OpenClawInstance.org_id.is_(None))
        )
    if ecs_id is not None:
        q = q.where(OpenClawInstance.ecs_id == ecs_id)
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def update_openclaw_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    data: OpenClawInstanceUpdate,
) -> OpenClawInstance:
    if data.name is not None:
        instance.name = data.name
    if data.soul_id is not None:
        instance.soul_id = data.soul_id
    if data.model_provider is not None:
        instance.model_provider = data.model_provider
    if data.model_name is not None:
        instance.model_name = data.model_name
    if data.api_key is not None:
        instance.api_key_encrypted = encrypt_credential(data.api_key)
    if data.model_base_url is not None:
        eps = instance.endpoints or {}
        eps["model_base_url"] = data.model_base_url
        instance.endpoints = eps
    await db.flush()
    return instance


async def update_deploy_status(
    db: AsyncSession,
    instance: OpenClawInstance,
    deploy_status: str,
) -> OpenClawInstance:
    instance.deploy_status = deploy_status
    await db.flush()
    return instance


async def update_bridge_connected(
    db: AsyncSession,
    instance: OpenClawInstance,
    connected: bool,
) -> OpenClawInstance:
    instance.bridge_connected = connected
    await db.flush()
    return instance


async def get_instance_by_bridge_token(
    db: AsyncSession,
    bridge_token: str,
) -> OpenClawInstance | None:
    """通过 bridge_token 查找实例（plugin WS 连接认证时使用）。"""
    result = await db.execute(
        select(OpenClawInstance).where(OpenClawInstance.bridge_token == bridge_token)
    )
    return result.scalar_one_or_none()

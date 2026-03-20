"""OpenClaw 实例管理服务 —— Shell 子类的专属业务逻辑。"""

from copy import deepcopy
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.openclaw_image import OpenClawImage
from app.models.openclaw_instance import OpenClawInstance
from app.services import llm_client_key_service as llm_key_svc
from app.services import openclaw_config_service as config_svc
from app.schemas.shell import OpenClawInstanceCreate, OpenClawInstanceUpdate
from app.services import openclaw_image_service as image_svc
from app.utils.crypto import encrypt_credential


def _apply_soul_binding_update(
    instance: OpenClawInstance,
    soul_id: uuid.UUID | None,
) -> None:
    previous_soul_id = instance.soul_id
    instance.soul_id = soul_id
    if previous_soul_id != soul_id:
        if soul_id is None:
            # 解绑 Soul：清除 soul-agent 凭证，下次部署不再生成 sidecar。
            instance.soul_agent_token = None
            config_svc.clear_workspace_soul_rebind_pending(instance)
        else:
            config_svc.mark_workspace_soul_rebind_pending(instance)
    elif soul_id is None:
        instance.soul_agent_token = None
        config_svc.clear_workspace_soul_rebind_pending(instance)
    instance.deploy_status = "needs_redeploy"


async def create_openclaw_instance(
    db: AsyncSession,
    data: OpenClawInstanceCreate,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
) -> OpenClawInstance:
    gateway_token = secrets.token_hex(32)
    bridge_token = secrets.token_hex(32)

    api_key_encrypted = None
    if data.api_key:
        api_key_encrypted = encrypt_credential(data.api_key)

    endpoints = data.endpoints or {}
    if data.model_base_url:
        endpoints["model_base_url"] = data.model_base_url

    image: OpenClawImage | None = None
    if data.image_id:
        image = await image_svc.get_image(db, data.image_id, org_id=data.org_id or org_id)
    if image is None:
        image = await image_svc.get_default_image(db)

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
        owner_id=owner_id,
        ecs_id=data.ecs_id,
        soul_id=data.soul_id,
        image_id=image.id if image else None,
        llm_client_key_id=None,
        gateway_token=encrypt_credential(gateway_token),
        bridge_token=bridge_token,
        llm_access_mode=data.llm_access_mode,
        model_provider=data.model_provider,
        model_name=data.model_name,
        api_key_encrypted=api_key_encrypted,
        deploy_status="pending",
        bridge_connected=False,
    )
    db.add(instance)
    await db.flush()

    if data.llm_access_mode == "gateway" and owner_id is not None:
        managed_key = await llm_key_svc.ensure_managed_openclaw_key(
            db,
            user_id=owner_id,
            instance_id=instance.id,
            instance_name=data.name,
        )
        instance.llm_client_key_id = managed_key.id
        await db.flush()

    # Return gateway_token in plain text on the response so caller can use it.
    # It's stored encrypted; we stash the plain value on a transient attribute.
    instance._plain_gateway_token = gateway_token  # type: ignore[attr-defined]
    return instance


async def get_openclaw_instance(
    db: AsyncSession,
    shell_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
) -> OpenClawInstance | None:
    result = await db.execute(
        select(OpenClawInstance)
        .options(selectinload(OpenClawInstance.image))
        .where(OpenClawInstance.id == shell_id)
    )
    instance = result.scalar_one_or_none()
    if not instance:
        return None
    if org_id is not None and instance.org_id is not None and instance.org_id != org_id:
        return None
    if owner_id is not None and instance.owner_id != owner_id:
        return None
    return instance


async def list_openclaw_instances(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    ecs_id: uuid.UUID | None = None,
    search: str = "",
    limit: int = 50,
    offset: int = 0,
) -> list[OpenClawInstance]:
    q = (
        select(OpenClawInstance)
        .options(selectinload(OpenClawInstance.image))
        .order_by(OpenClawInstance.updated_at.desc())
    )
    if org_id is not None:
        q = q.where(
            (OpenClawInstance.org_id == org_id) | (OpenClawInstance.org_id.is_(None))
        )
    if owner_id is not None:
        q = q.where(OpenClawInstance.owner_id == owner_id)
    if ecs_id is not None:
        q = q.where(OpenClawInstance.ecs_id == ecs_id)
    if search.strip():
        q = q.where(OpenClawInstance.name.ilike(f"%{search.strip()}%"))
    q = q.limit(limit).offset(offset)
    result = await db.execute(q)
    return list(result.scalars().all())


async def count_openclaw_instances(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    ecs_id: uuid.UUID | None = None,
    search: str = "",
) -> int:
    q = select(OpenClawInstance.id)
    if org_id is not None:
        q = q.where(
            (OpenClawInstance.org_id == org_id) | (OpenClawInstance.org_id.is_(None))
        )
    if owner_id is not None:
        q = q.where(OpenClawInstance.owner_id == owner_id)
    if ecs_id is not None:
        q = q.where(OpenClawInstance.ecs_id == ecs_id)
    if search.strip():
        q = q.where(OpenClawInstance.name.ilike(f"%{search.strip()}%"))
    result = await db.execute(select(func.count()).select_from(q.subquery()))
    return int(result.scalar_one() or 0)


async def update_openclaw_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    data: OpenClawInstanceUpdate,
    owner_id: uuid.UUID | None = None,
) -> OpenClawInstance:
    fields_set = data.model_fields_set
    if data.name is not None:
        instance.name = data.name
    if "soul_id" in fields_set:
        _apply_soul_binding_update(instance, data.soul_id)
    if data.image_id is not None:
        instance.image_id = data.image_id
        instance.deploy_status = "needs_redeploy"
    if data.llm_access_mode is not None:
        instance.llm_access_mode = data.llm_access_mode
        instance.deploy_status = "needs_redeploy"
        if data.llm_access_mode == "gateway" and instance.llm_client_key_id is None and instance.owner_id is not None:
            managed_key = await llm_key_svc.ensure_managed_openclaw_key(
                db,
                user_id=instance.owner_id,
                instance_id=instance.id,
                instance_name=instance.name,
            )
            instance.llm_client_key_id = managed_key.id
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
    if owner_id is not None:
        instance.owner_id = owner_id
    await db.flush()
    return instance


async def patch_openclaw_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    data: OpenClawInstanceUpdate,
    owner_id: uuid.UUID | None = None,
) -> OpenClawInstance:
    """部分更新实例字段，支持显式将 soul_id 设为 null（解绑）。"""
    fields_set = data.model_fields_set
    if "name" in fields_set and data.name is not None:
        instance.name = data.name
    if "soul_id" in fields_set:
        _apply_soul_binding_update(instance, data.soul_id)
    if "image_id" in fields_set:
        instance.image_id = data.image_id
        instance.deploy_status = "needs_redeploy"
    if "llm_access_mode" in fields_set and data.llm_access_mode is not None:
        instance.llm_access_mode = data.llm_access_mode
        instance.deploy_status = "needs_redeploy"
        if data.llm_access_mode == "gateway" and instance.llm_client_key_id is None and instance.owner_id is not None:
            managed_key = await llm_key_svc.ensure_managed_openclaw_key(
                db,
                user_id=instance.owner_id,
                instance_id=instance.id,
                instance_name=instance.name,
            )
            instance.llm_client_key_id = managed_key.id
    if "model_provider" in fields_set and data.model_provider is not None:
        instance.model_provider = data.model_provider
    if "model_name" in fields_set and data.model_name is not None:
        instance.model_name = data.model_name
    if "api_key" in fields_set and data.api_key is not None:
        instance.api_key_encrypted = encrypt_credential(data.api_key)
    if "model_base_url" in fields_set and data.model_base_url is not None:
        eps = instance.endpoints or {}
        eps["model_base_url"] = data.model_base_url
        instance.endpoints = eps
    if "browser_enabled" in fields_set and data.browser_enabled is not None:
        provision = deepcopy(instance.provision or {})
        settings = provision.setdefault("openclaw_settings", {})
        agent_defaults = settings.setdefault("agent_defaults", {})
        agent_defaults["browser_enabled"] = data.browser_enabled
        instance.provision = provision
    if owner_id is not None:
        instance.owner_id = owner_id
    await db.flush()
    return instance


async def list_instances_by_soul_id(
    db: AsyncSession,
    soul_id: uuid.UUID,
) -> list[OpenClawInstance]:
    """查找所有绑定指定 Soul 的实例（用于 soul.sync 推送）。"""
    result = await db.execute(
        select(OpenClawInstance)
        .options(selectinload(OpenClawInstance.image))
        .where(OpenClawInstance.soul_id == soul_id)
    )
    return list(result.scalars().all())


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
        select(OpenClawInstance)
        .options(selectinload(OpenClawInstance.image))
        .where(OpenClawInstance.bridge_token == bridge_token)
    )
    return result.scalar_one_or_none()


async def update_channel_settings(
    db: AsyncSession,
    instance: OpenClawInstance,
    channels: dict,
) -> OpenClawInstance:
    config_svc.save_channel_settings(instance, channels)
    instance.deploy_status = "needs_redeploy"
    await db.flush()
    return instance


async def update_manual_openclaw_config(
    db: AsyncSession,
    instance: OpenClawInstance,
    mode: str,
    config: dict | None,
) -> OpenClawInstance:
    config_svc.save_manual_config(instance, mode, config)
    instance.deploy_status = "needs_redeploy"
    await db.flush()
    return instance

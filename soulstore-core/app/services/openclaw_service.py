"""OpenClaw 实例管理服务 —— Shell 子类的专属业务逻辑。"""

from copy import deepcopy
from dataclasses import dataclass
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.openclaw_image import OpenClawImage
from app.models.openclaw_instance import OpenClawInstance
from app.models.soul import Soul
from app.services import llm_client_key_service as llm_key_svc
from app.services import openclaw_config_service as config_svc
from app.schemas.shell import OpenClawInstanceCreate, OpenClawInstanceUpdate
from app.services import openclaw_image_service as image_svc
from app.utils.crypto import encrypt_credential


def _apply_runtime_setting_overrides(
    provision: dict | None,
    *,
    browser_enabled: bool | None = None,
    kimi_web_search_enabled: bool | None = None,
) -> dict:
    next_provision = deepcopy(provision or {})
    settings = next_provision.setdefault("openclaw_settings", {})
    if browser_enabled is not None:
        agent_defaults = settings.setdefault("agent_defaults", {})
        agent_defaults["browser_enabled"] = browser_enabled
    if kimi_web_search_enabled is not None:
        runtime_settings = settings.setdefault("runtime", {})
        runtime_settings["kimi_web_search_enabled"] = kimi_web_search_enabled
    return next_provision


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


@dataclass(slots=True)
class ChatReadiness:
    ready: bool
    blockers: list[str]


def _evaluate_chat_readiness(
    instance: OpenClawInstance,
    *,
    bridge_connected: bool | None = None,
    soul_exists: bool | None = None,
    soul_owner_id: uuid.UUID | None = None,
) -> ChatReadiness:
    blockers: list[str] = []
    effective_bridge_connected = getattr(instance, "bridge_connected", False) if bridge_connected is None else bridge_connected
    source = getattr(instance, "source", "platform")
    soul_id = getattr(instance, "soul_id", None)
    owner_id = getattr(instance, "owner_id", None)
    soul_agent_status = getattr(instance, "soul_agent_status", None)
    soul_agent_last_sync = getattr(instance, "soul_agent_last_sync", None)

    if not effective_bridge_connected:
        blockers.append("bridge_offline")

    if source != "local_manual":
        return ChatReadiness(ready=not blockers, blockers=blockers)

    if soul_id is None:
        blockers.append("missing_soul_binding")
    if owner_id is None:
        blockers.append("missing_instance_owner")
    if soul_id is not None and soul_exists is False:
        blockers.append("soul_not_found")
    elif soul_id is not None and soul_exists is True and soul_owner_id is None:
        blockers.append("missing_soul_owner")
    elif (
        soul_id is not None
        and soul_exists is True
        and soul_owner_id is not None
        and owner_id is not None
        and soul_owner_id != owner_id
    ):
        blockers.append("owner_mismatch")
    if (soul_agent_status or "").strip().lower() != "online":
        blockers.append("soul_agent_offline")
    if soul_agent_last_sync is None:
        blockers.append("soul_not_synced")

    return ChatReadiness(ready=not blockers, blockers=blockers)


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

    provision = _apply_runtime_setting_overrides(
        data.provision,
        browser_enabled=data.browser_enabled,
        kimi_web_search_enabled=data.kimi_web_search_enabled,
    )

    instance = OpenClawInstance(
        name=data.name,
        shell_type="openclaw",
        agent_type="openclaw",
        source=data.source,
        provision=provision,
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


async def get_chat_readiness(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    bridge_connected: bool | None = None,
) -> ChatReadiness:
    soul_exists: bool | None = None
    soul_owner_id: uuid.UUID | None = None
    source = getattr(instance, "source", "platform")
    soul_id = getattr(instance, "soul_id", None)
    if source == "local_manual" and soul_id is not None:
        result = await db.execute(
            select(Soul.owner_id).where(Soul.id == soul_id)
        )
        row = result.first()
        soul_exists = row is not None
        if row is not None:
            soul_owner_id = row[0]
    return _evaluate_chat_readiness(
        instance,
        bridge_connected=bridge_connected,
        soul_exists=soul_exists,
        soul_owner_id=soul_owner_id,
    )


async def build_chat_readiness_map(
    db: AsyncSession,
    instances: list[OpenClawInstance],
) -> dict[uuid.UUID, ChatReadiness]:
    if not instances:
        return {}

    soul_ids = {
        instance.soul_id
        for instance in instances
        if instance.source == "local_manual" and instance.soul_id is not None
    }
    soul_owner_map: dict[uuid.UUID, uuid.UUID | None] = {}
    if soul_ids:
        result = await db.execute(
            select(Soul.id, Soul.owner_id).where(Soul.id.in_(soul_ids))
        )
        soul_owner_map = {soul_id: owner_id for soul_id, owner_id in result.all()}

    readiness_map: dict[uuid.UUID, ChatReadiness] = {}
    for instance in instances:
        soul_exists = None
        soul_owner_id = None
        if instance.source == "local_manual" and instance.soul_id is not None:
            soul_exists = instance.soul_id in soul_owner_map
            soul_owner_id = soul_owner_map.get(instance.soul_id)
        readiness_map[instance.id] = _evaluate_chat_readiness(
            instance,
            soul_exists=soul_exists,
            soul_owner_id=soul_owner_id,
        )
    return readiness_map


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
        instance.provision = _apply_runtime_setting_overrides(
            instance.provision,
            browser_enabled=data.browser_enabled,
        )
        instance.deploy_status = "needs_redeploy"
    if "kimi_web_search_enabled" in fields_set and data.kimi_web_search_enabled is not None:
        instance.provision = _apply_runtime_setting_overrides(
            instance.provision,
            kimi_web_search_enabled=data.kimi_web_search_enabled,
        )
        instance.deploy_status = "needs_redeploy"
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


async def register_local_openclaw_instance(
    db: AsyncSession,
    instance: OpenClawInstance,
    *,
    name: str | None = None,
    platform_os: str | None = None,
    endpoints: dict | None = None,
    network: dict | None = None,
    capabilities: dict | None = None,
    hardware: dict | None = None,
    health: dict | None = None,
) -> OpenClawInstance:
    if name is not None:
        instance.name = name
    if platform_os is not None:
        instance.platform_os = platform_os
    if endpoints:
        merged_endpoints = dict(instance.endpoints or {})
        merged_endpoints.update(endpoints)
        instance.endpoints = merged_endpoints
    if network:
        merged_network = dict(instance.network or {})
        merged_network.update(network)
        instance.network = merged_network
    if capabilities:
        merged_capabilities = dict(instance.capabilities or {})
        merged_capabilities.update(capabilities)
        instance.capabilities = merged_capabilities
    if hardware:
        merged_hardware = dict(instance.hardware or {})
        merged_hardware.update(hardware)
        instance.hardware = merged_hardware
    if health:
        merged_health = dict(instance.health or {})
        merged_health.update(health)
        instance.health = merged_health

    if instance.deploy_status in {"pending", "failed", "stopped", "needs_redeploy"}:
        instance.deploy_status = "connecting"

    await db.flush()
    return instance

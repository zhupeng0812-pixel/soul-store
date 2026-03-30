import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope, owner_scope
from app.auth.deps import get_current_user, require_permissions
from app.db.database import async_session, get_db
from app.models.user import User
from app.schemas.shell import (
    OpenClawChannelSettingsResponse,
    OpenClawChannelSettingsUpdate,
    OpenClawEnvironmentDiagnosisRequest,
    OpenClawEnvironmentDiagnosisResponse,
    OpenClawEnvironmentOverviewResponse,
    OpenClawLocalRegistrationRequest,
    OpenClawEnvironmentRecipeResponse,
    OpenClawEnvironmentTaskCreateRequest,
    OpenClawEnvironmentTaskResponse,
    OpenClawJsonConfigResponse,
    OpenClawJsonConfigUpdate,
    OpenClawInstanceCreate,
    OpenClawInstanceListResponse,
    OpenClawInstanceResponse,
    OpenClawRuntimeModelResponse,
    OpenClawRuntimeModelsResponse,
    OpenClawInstanceUpdate,
    OpenClawSecretEnvResponse,
    OpenClawSecretEnvUpdateRequest,
    PaginatedOpenClawInstanceListResponse,
    PaginatedShellListResponse,
    ShellCreate,
    ShellHeartbeatUpdate,
    ShellListResponse,
    ShellResponse,
    ShellUpdate,
)
from app.services import ecs_service as ecs_svc
from app.services import deploy_service
from app.services import model_service as model_svc
from app.services import openclaw_config_service as config_svc
from app.services import openclaw_environment_service as env_svc
from app.services import openclaw_image_service as image_svc
from app.services import openclaw_service as oc_svc
from app.services import openclaw_secret_env_service as secret_env_svc
from app.services import shell_service as svc
from app.services import soul_service as soul_svc
from app.utils.openclaw_runtime_models import build_openclaw_runtime_model_catalog

router = APIRouter(prefix="/shells", tags=["shells"])
logger = logging.getLogger(__name__)
_background_tasks: set[asyncio.Task] = set()


def _track_background_task(task: asyncio.Task) -> None:
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def _deploy_openclaw_instance_in_background(
    instance_id: uuid.UUID,
    core_ws_url: str,
) -> None:
    try:
        async with async_session() as db:
            instance = await oc_svc.get_openclaw_instance(db, instance_id)
            if not instance:
                return
            if instance.deploy_status not in {"configuring", "deploying"}:
                logger.info(
                    "[deploy] skip background deploy for %s with status=%s",
                    instance_id,
                    instance.deploy_status,
                )
                return
            if instance.deploy_status == "configuring":
                await oc_svc.update_deploy_status(db, instance, "deploying")
                await db.commit()
            ok = await deploy_service.deploy_instance(db, instance, core_ws_url)
            await db.commit()
            if not ok:
                logger.warning("[deploy] background deploy failed for %s", instance_id)
    except Exception as exc:
        logger.exception("[deploy] background deploy crashed for %s", instance_id)
        async with async_session() as db:
            instance = await oc_svc.get_openclaw_instance(db, instance_id)
            if not instance:
                return
            instance.deploy_status = "failed"
            instance.health = {"error": f"Deploy task crashed: {str(exc)[:500]}"}
            await db.commit()


def _start_background_openclaw_deploy(
    instance_id: uuid.UUID,
    core_ws_url: str,
) -> None:
    task = asyncio.create_task(_deploy_openclaw_instance_in_background(instance_id, core_ws_url))
    _track_background_task(task)


def _resource_scopes(current_user: User) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    return org_scope(current_user), owner_scope(current_user)


async def _serialize_openclaw_instance(
    db: AsyncSession,
    instance,
) -> OpenClawInstanceResponse:
    readiness = await oc_svc.get_chat_readiness(db, instance)
    payload = OpenClawInstanceResponse.model_validate(instance)
    return payload.model_copy(
        update={
            "chat_ready": readiness.ready,
            "chat_ready_blockers": readiness.blockers,
        }
    )


async def _serialize_openclaw_instances(
    db: AsyncSession,
    instances: list,
) -> list[OpenClawInstanceListResponse]:
    readiness_map = await oc_svc.build_chat_readiness_map(db, instances)
    items: list[OpenClawInstanceListResponse] = []
    for instance in instances:
        readiness = readiness_map.get(instance.id)
        payload = OpenClawInstanceListResponse.model_validate(instance)
        items.append(
            payload.model_copy(
                update={
                    "chat_ready": readiness.ready if readiness else False,
                    "chat_ready_blockers": readiness.blockers if readiness else [],
                }
            )
        )
    return items


def _validate_openclaw_create_mode(body: OpenClawInstanceCreate) -> None:
    if body.source == "local_manual":
        if body.soul_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="soul_id is required when source=local_manual",
            )
        return
    if body.ecs_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ecs_id is required unless source=local_manual",
        )


async def _validate_shell_dependencies(
    db: AsyncSession,
    current_user: User,
    ecs_id: uuid.UUID | None = None,
    soul_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
) -> None:
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    effective_org_id = scoped_org_id if scoped_org_id is not None else org_id
    if ecs_id is not None:
        ecs = await ecs_svc.get_ecs(
            db,
            ecs_id,
            org_id=effective_org_id,
            owner_id=scoped_owner_id,
        )
        if not ecs:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ECS not found")
    if soul_id is not None:
        soul = await soul_svc.get_soul(
            db,
            soul_id,
            owner_id=scoped_owner_id,
            org_id=effective_org_id,
        )
        if not soul:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")


async def _resolve_openclaw_instance_owner_id(
    db: AsyncSession,
    current_user: User,
    soul_id: uuid.UUID | None,
    org_id: uuid.UUID | None = None,
) -> uuid.UUID:
    if soul_id is None:
        return current_user.id

    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    effective_org_id = scoped_org_id if scoped_org_id is not None else org_id
    soul = await soul_svc.get_soul(
        db,
        soul_id,
        owner_id=scoped_owner_id,
        org_id=effective_org_id,
    )
    if not soul:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soul not found")
    return soul.owner_id or current_user.id


async def _resolve_instance_bridge_ws_url(
    db: AsyncSession,
    instance,
) -> str:
    from app.config import settings

    core_ws_url = getattr(settings, "bridge_ws_url", "ws://localhost:8000/api/v1/bridge/ws")
    if not instance.ecs_id:
        return core_ws_url
    is_local = await deploy_service._is_local_ecs(db, instance.ecs_id)
    if not is_local and settings.bridge_ws_url_public:
        return settings.bridge_ws_url_public
    return core_ws_url


async def _resolve_openclaw_image_id(
    db: AsyncSession,
    current_user: User,
    image_id: uuid.UUID | None,
) -> uuid.UUID:
    if image_id is None:
        image = await image_svc.get_default_image(db)
        return image.id
    image = await image_svc.get_image(
        db,
        image_id,
        org_id=org_scope(current_user),
        enabled_only=not is_admin(current_user),
    )
    if not image:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw image not found")
    return image.id


# ── Generic Shell CRUD ──────────────────────────────────────────


@router.post("", response_model=ShellResponse)
async def create_shell(
    body: ShellCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:create")),
):
    scoped_org_id = org_scope(current_user)
    org_id = body.org_id if scoped_org_id is None else scoped_org_id
    await _validate_shell_dependencies(
        db,
        current_user,
        ecs_id=body.ecs_id,
        soul_id=body.soul_id,
        org_id=org_id,
    )
    shell = await svc.create_shell(db, body, org_id=org_id, owner_id=current_user.id)
    await db.refresh(shell)
    return shell


@router.get("", response_model=PaginatedShellListResponse)
async def list_shells(
    shell_type: str | None = Query(None, description="Filter by shell_type"),
    ecs_id: uuid.UUID | None = Query(None),
    search: str = Query(""),
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    shells = await svc.list_shells(
        db,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
        shell_type=shell_type,
        ecs_id=ecs_id,
        search=search,
        limit=min(limit, 100),
        offset=offset,
    )
    total = await svc.count_shells(
        db,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
        shell_type=shell_type,
        ecs_id=ecs_id,
        search=search,
    )
    return PaginatedShellListResponse(
        total=total,
        items=[ShellListResponse.model_validate(shell) for shell in shells],
    )


@router.get("/{shell_id}", response_model=ShellResponse)
async def get_shell(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    shell = await svc.get_shell(db, shell_id, org_id=scoped_org_id, owner_id=scoped_owner_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    return shell


@router.put("/{shell_id}", response_model=ShellResponse)
async def update_shell(
    shell_id: uuid.UUID,
    body: ShellUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    shell = await svc.get_shell(db, shell_id, org_id=scoped_org_id, owner_id=scoped_owner_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    if body.soul_id is not None:
        await _validate_shell_dependencies(db, current_user, soul_id=body.soul_id)
    shell = await svc.update_shell(db, shell, body)
    await db.refresh(shell)
    return shell


@router.put("/{shell_id}/heartbeat", response_model=ShellResponse)
async def shell_heartbeat(
    shell_id: uuid.UUID,
    body: ShellHeartbeatUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    shell = await svc.get_shell(db, shell_id, org_id=scoped_org_id, owner_id=scoped_owner_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    shell = await svc.heartbeat_shell(db, shell, body)
    await db.refresh(shell)
    return shell


@router.delete("/{shell_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_shell(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:delete")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    shell = await svc.get_shell(db, shell_id, org_id=scoped_org_id, owner_id=scoped_owner_id)
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    # OpenClaw 实例删除前先在 ECS 上停止并移除容器
    if getattr(shell, "shell_type", None) == "openclaw" and shell.ecs_id:
        instance = await oc_svc.get_openclaw_instance(
            db,
            shell_id,
            org_id=scoped_org_id,
            owner_id=scoped_owner_id,
        )
        if instance:
            await deploy_service.teardown_instance(db, instance)
    await svc.delete_shell(db, shell)
    return None


# ── OpenClaw Instance Endpoints ─────────────────────────────────


@router.post("/openclaw", response_model=OpenClawInstanceResponse, status_code=status.HTTP_201_CREATED)
async def create_openclaw_instance(
    body: OpenClawInstanceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:create")),
):
    _validate_openclaw_create_mode(body)
    scoped_org_id = org_scope(current_user)
    org_id = body.org_id if scoped_org_id is None else scoped_org_id
    image_id = await _resolve_openclaw_image_id(db, current_user, body.image_id)
    await _validate_shell_dependencies(
        db,
        current_user,
        ecs_id=body.ecs_id,
        soul_id=body.soul_id,
        org_id=org_id,
    )
    instance_owner_id = await _resolve_openclaw_instance_owner_id(
        db,
        current_user,
        body.soul_id,
        org_id=org_id,
    )
    body = body.model_copy(update={"org_id": org_id, "image_id": image_id})
    instance = await oc_svc.create_openclaw_instance(
        db,
        body,
        org_id=org_id,
        owner_id=instance_owner_id,
    )
    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=org_id,
        owner_id=owner_scope(current_user),
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.get("/openclaw/list", response_model=PaginatedOpenClawInstanceListResponse)
async def list_openclaw_instances(
    ecs_id: uuid.UUID | None = Query(None),
    search: str = Query(""),
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instances = await oc_svc.list_openclaw_instances(
        db,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
        ecs_id=ecs_id,
        search=search,
        limit=min(limit, 100),
        offset=offset,
    )
    total = await oc_svc.count_openclaw_instances(
        db,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
        ecs_id=ecs_id,
        search=search,
    )
    return PaginatedOpenClawInstanceListResponse(
        total=total,
        items=await _serialize_openclaw_instances(db, instances),
    )


@router.get("/openclaw/{shell_id}", response_model=OpenClawInstanceResponse)
async def get_openclaw_instance(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return await _serialize_openclaw_instance(db, instance)


@router.post("/openclaw/{shell_id}/register-local", response_model=OpenClawInstanceResponse)
async def register_local_openclaw_instance(
    shell_id: uuid.UUID,
    body: OpenClawLocalRegistrationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    if instance.source != "local_manual":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only local_manual instances can be registered from a local runtime",
        )
    instance = await oc_svc.register_local_openclaw_instance(
        db,
        instance,
        name=body.name,
        platform_os=body.platform_os,
        endpoints=body.endpoints,
        network=body.network,
        capabilities=body.capabilities,
        hardware=body.hardware,
        health=body.health,
    )
    await db.commit()
    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.get("/openclaw/{shell_id}/runtime-models", response_model=OpenClawRuntimeModelsResponse)
async def get_openclaw_runtime_models(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    bindings = await model_svc.get_instance_models(db, instance.id)
    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    mode, _, _, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    runtime_catalog = build_openclaw_runtime_model_catalog(
        effective_config,
        instance_models=bindings,
    )
    return OpenClawRuntimeModelsResponse(
        mode=mode,
        primary_model_full_name=runtime_catalog.get("primary_model_full_name"),
        models=[
            OpenClawRuntimeModelResponse.model_validate(item)
            for item in runtime_catalog.get("models", [])
        ],
    )


@router.put("/openclaw/{shell_id}", response_model=OpenClawInstanceResponse)
async def update_openclaw_instance(
    shell_id: uuid.UUID,
    body: OpenClawInstanceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    if body.soul_id is not None:
        await _validate_shell_dependencies(db, current_user, soul_id=body.soul_id)
    next_owner_id = (
        await _resolve_openclaw_instance_owner_id(db, current_user, body.soul_id, org_id=scoped_org_id)
        if body.soul_id is not None
        else None
    )
    if body.image_id is not None:
        image_id = await _resolve_openclaw_image_id(db, current_user, body.image_id)
        body = body.model_copy(update={"image_id": image_id})
    instance = await oc_svc.update_openclaw_instance(db, instance, body, owner_id=next_owner_id)
    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.patch("/openclaw/{shell_id}", response_model=OpenClawInstanceResponse)
async def patch_openclaw_instance(
    shell_id: uuid.UUID,
    body: OpenClawInstanceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    """部分更新 OpenClaw 实例（name / soul_id 等），soul_id 可设为 null 解绑。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    if body.soul_id is not None:
        await _validate_shell_dependencies(db, current_user, soul_id=body.soul_id)
    next_owner_id = (
        await _resolve_openclaw_instance_owner_id(db, current_user, body.soul_id, org_id=scoped_org_id)
        if "soul_id" in body.model_fields_set and body.soul_id is not None
        else None
    )
    if "image_id" in body.model_fields_set:
        image_id = await _resolve_openclaw_image_id(db, current_user, body.image_id)
        body = body.model_copy(update={"image_id": image_id})
    instance = await oc_svc.patch_openclaw_instance(db, instance, body, owner_id=next_owner_id)
    await db.commit()
    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.get("/openclaw/{shell_id}/channels", response_model=OpenClawChannelSettingsResponse)
async def get_openclaw_channel_settings(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return OpenClawChannelSettingsResponse(
        **config_svc.get_channel_settings(instance),
        config_mode=config_svc.get_config_mode(instance),
    )


@router.put("/openclaw/{shell_id}/channels", response_model=OpenClawChannelSettingsResponse)
async def update_openclaw_channel_settings(
    shell_id: uuid.UUID,
    body: OpenClawChannelSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    config_mode = config_svc.get_config_mode(instance)
    if config_mode == "manual":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="当前实例处于 manual 模式，结构化渠道配置不会修改最终生效配置。请改用 openclaw.json，或先切回 generated 模式后再保存。",
        )

    was_running = instance.deploy_status in deploy_service.RUNNING_DEPLOY_STATUSES
    instance = await oc_svc.update_channel_settings(db, instance, body.model_dump())
    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    mode, generated_config, _, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    seed_runtime_env = await deploy_service.resolve_instance_runtime_seed_env(
        db,
        instance,
        mode=mode,
        generated_config=generated_config,
        effective_config=effective_config,
    )
    instance.openclaw_config = deploy_service.build_redacted_config_view(
        instance,
        effective_config,
        mode,
    )

    remote_path, remote_error = await deploy_service.sync_effective_openclaw_config_to_remote(
        db,
        instance,
        effective_config,
        seed_runtime_env=seed_runtime_env,
        ensure_plugins=True,
    )
    runtime_applied = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None
    if remote_path and not remote_error:
        runtime_applied, runtime_apply_action, runtime_apply_error = await deploy_service.apply_runtime_config_if_running(
            db,
            instance,
            was_running=was_running,
            config=effective_config,
        )
    await db.commit()
    return OpenClawChannelSettingsResponse(
        **config_svc.get_channel_settings(instance),
        config_mode=mode,
        remote_synced=bool(remote_path and not remote_error),
        remote_sync_error=remote_error,
        remote_path=remote_path,
        runtime_applied=runtime_applied,
        runtime_apply_action=runtime_apply_action,
        runtime_apply_error=runtime_apply_error,
    )


@router.get("/openclaw/{shell_id}/secret-env", response_model=OpenClawSecretEnvResponse)
async def get_openclaw_secret_env(
    shell_id: uuid.UUID,
    keys: list[str] | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return OpenClawSecretEnvResponse(
        items=secret_env_svc.build_secret_env_state(instance, requested_keys=keys),
    )


@router.put("/openclaw/{shell_id}/secret-env", response_model=OpenClawSecretEnvResponse)
async def update_openclaw_secret_env(
    shell_id: uuid.UUID,
    body: OpenClawSecretEnvUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    was_running = instance.deploy_status in deploy_service.RUNNING_DEPLOY_STATUSES
    secret_env_svc.save_secret_env_values(
        instance,
        body.values,
        clear_keys=body.clear_keys,
    )
    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    mode, generated_config, _, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    seed_runtime_env = await deploy_service.resolve_instance_runtime_seed_env(
        db,
        instance,
        mode=mode,
        generated_config=generated_config,
        effective_config=effective_config,
    )
    remote_path, remote_error = await deploy_service.sync_effective_openclaw_config_to_remote(
        db,
        instance,
        effective_config,
        seed_runtime_env=seed_runtime_env,
        ensure_plugins=True,
    )
    runtime_applied = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None
    if remote_path and not remote_error:
        runtime_applied, runtime_apply_action, runtime_apply_error = await deploy_service.apply_runtime_config_if_running(
            db,
            instance,
            was_running=was_running,
            config=effective_config,
        )
    await db.commit()
    return OpenClawSecretEnvResponse(
        items=secret_env_svc.build_secret_env_state(instance),
        remote_synced=bool(remote_path and not remote_error),
        remote_sync_error=remote_error,
        remote_path=remote_path,
        runtime_applied=runtime_applied,
        runtime_apply_action=runtime_apply_action,
        runtime_apply_error=runtime_apply_error,
    )


@router.get("/openclaw/{shell_id}/environment/overview", response_model=OpenClawEnvironmentOverviewResponse)
async def get_openclaw_environment_overview(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return await env_svc.get_environment_overview(db, instance)


@router.get("/openclaw/{shell_id}/environment/recipes", response_model=list[OpenClawEnvironmentRecipeResponse])
async def list_openclaw_environment_recipes(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return await env_svc.list_environment_recipes(db, instance)


@router.post("/openclaw/{shell_id}/environment/diagnose", response_model=OpenClawEnvironmentDiagnosisResponse)
async def diagnose_openclaw_environment(
    shell_id: uuid.UUID,
    body: OpenClawEnvironmentDiagnosisRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    payload = body or OpenClawEnvironmentDiagnosisRequest()
    return await env_svc.diagnose_environment(
        db,
        instance,
        skill_id=payload.skill_id,
        skill_slug=payload.skill_slug,
    )


@router.post("/openclaw/{shell_id}/environment/tasks", response_model=OpenClawEnvironmentTaskResponse)
async def create_openclaw_environment_task(
    shell_id: uuid.UUID,
    body: OpenClawEnvironmentTaskCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    try:
        return await env_svc.create_environment_task(
            db,
            instance,
            recipe_key=body.recipe_key,
            trigger_source=body.trigger_source,
            skill_id=body.skill_id,
            skill_slug=body.skill_slug,
        )
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported environment recipe")
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get("/openclaw/{shell_id}/environment/tasks", response_model=list[OpenClawEnvironmentTaskResponse])
async def list_openclaw_environment_tasks(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    return await env_svc.list_environment_tasks(instance.id)


@router.get("/openclaw/{shell_id}/environment/tasks/{task_id}", response_model=OpenClawEnvironmentTaskResponse)
async def get_openclaw_environment_task(
    shell_id: uuid.UUID,
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:read")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    task = await env_svc.get_environment_task(instance.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment task not found")
    return task


@router.get("/openclaw/{shell_id}/openclaw-config", response_model=OpenClawJsonConfigResponse)
async def get_openclaw_json_config(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    mode, generated_config, manual_config, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    generated_config_view = deploy_service.build_redacted_config_view(instance, generated_config, "generated")
    effective_config_view = deploy_service.build_redacted_config_view(instance, effective_config, mode)
    return OpenClawJsonConfigResponse(
        mode=mode,
        generated_config=generated_config_view,
        manual_config=manual_config,
        effective_config=effective_config_view,
    )


@router.put("/openclaw/{shell_id}/openclaw-config", response_model=OpenClawJsonConfigResponse)
async def update_openclaw_json_config(
    shell_id: uuid.UUID,
    body: OpenClawJsonConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:update")),
):
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    was_running = instance.deploy_status in deploy_service.RUNNING_DEPLOY_STATUSES
    instance = await oc_svc.update_manual_openclaw_config(db, instance, body.mode, body.config)
    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    mode, generated_config, manual_config, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    generated_config_view = deploy_service.build_redacted_config_view(instance, generated_config, "generated")
    effective_config_view = deploy_service.build_redacted_config_view(instance, effective_config, mode)
    instance.openclaw_config = effective_config_view
    seed_runtime_env = await deploy_service.resolve_instance_runtime_seed_env(
        db,
        instance,
        mode=mode,
        generated_config=generated_config,
        effective_config=effective_config,
    )

    remote_path, remote_error = await deploy_service.sync_effective_openclaw_config_to_remote(
        db,
        instance,
        effective_config,
        seed_runtime_env=seed_runtime_env,
        ensure_plugins=True,
    )
    runtime_applied = False
    runtime_apply_action: str | None = None
    runtime_apply_error: str | None = None
    if remote_path and not remote_error:
        runtime_applied, runtime_apply_action, runtime_apply_error = await deploy_service.apply_runtime_config_if_running(
            db,
            instance,
            was_running=was_running,
            config=effective_config,
        )
    await db.commit()
    return OpenClawJsonConfigResponse(
        mode=mode,
        generated_config=generated_config_view,
        manual_config=manual_config,
        effective_config=effective_config_view,
        remote_synced=bool(remote_path and not remote_error),
        remote_sync_error=remote_error,
        remote_path=remote_path,
        runtime_applied=runtime_applied,
        runtime_apply_action=runtime_apply_action,
        runtime_apply_error=runtime_apply_error,
    )


@router.post("/openclaw/{shell_id}/deploy", response_model=OpenClawInstanceResponse)
async def deploy_openclaw_instance(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:deploy")),
):
    """触发 OpenClaw 实例部署（通过 SSH 到 ECS 执行 docker compose up）。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")
    if not instance.ecs_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Instance has no ECS assigned")
    if instance.deploy_status in {"configuring", "deploying"}:
        return await _serialize_openclaw_instance(db, instance)

    await oc_svc.update_deploy_status(db, instance, "configuring")
    instance.health = {"status": "queued"}

    from app.config import settings
    core_ws_url = getattr(settings, "bridge_ws_url", "ws://localhost:8000/api/v1/bridge/ws")
    await db.commit()
    instance = (
        await oc_svc.get_openclaw_instance(
            db,
            instance.id,
            org_id=scoped_org_id,
            owner_id=scoped_owner_id,
        )
        or instance
    )
    _start_background_openclaw_deploy(instance.id, core_ws_url)
    return await _serialize_openclaw_instance(db, instance)


@router.post("/openclaw/{shell_id}/stop", response_model=OpenClawInstanceResponse)
async def stop_openclaw_instance(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:stop")),
):
    """停止 OpenClaw 实例。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    ok = await deploy_service.stop_instance(db, instance)
    if not ok:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Stop failed")

    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.post("/openclaw/{shell_id}/restart", response_model=OpenClawInstanceResponse)
async def restart_openclaw_instance(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:restart")),
):
    """重启 OpenClaw 实例。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    bridge_ws_url = await _resolve_instance_bridge_ws_url(db, instance)
    _, _, _, effective_config = await deploy_service.resolve_effective_openclaw_config(
        db,
        instance,
        bridge_ws_url,
    )
    ok = await deploy_service.restart_instance(db, instance, config=effective_config)
    if not ok:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Restart failed")

    reloaded = await oc_svc.get_openclaw_instance(
        db,
        instance.id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    return await _serialize_openclaw_instance(db, reloaded or instance)


@router.get("/openclaw/{shell_id}/logs")
async def get_openclaw_instance_logs(
    shell_id: uuid.UUID,
    lines: int = Query(100, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:logs")),
):
    """获取 OpenClaw 实例容器日志。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    logs = await deploy_service.get_instance_logs(db, instance, lines=lines)
    return {"logs": logs}


@router.get("/openclaw/{shell_id}/deploy-logs")
async def get_deploy_logs(
    shell_id: uuid.UUID,
    limit: int = Query(10, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:logs")),
):
    """获取部署历史记录（最近 N 条）。"""
    scoped_org_id, scoped_owner_id = _resource_scopes(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        shell_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw instance not found")

    logs = await deploy_service.get_deploy_logs(db, shell_id, limit=limit)
    return [
        {
            "id": str(log.id),
            "action": log.action,
            "status": log.status,
            "log_text": log.log_text,
            "started_at": log.started_at.isoformat() if log.started_at else None,
            "finished_at": log.finished_at.isoformat() if log.finished_at else None,
        }
        for log in logs
    ]


@router.post("/ecs/{ecs_id}/update-soul-agents")
async def batch_update_soul_agents(
    ecs_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions("shell:deploy")),
):
    """批量重启 ECS 上所有 soul-agent sidecar，使其使用最新镜像。"""
    result = await deploy_service.batch_update_soul_agents(db, ecs_id)
    return result

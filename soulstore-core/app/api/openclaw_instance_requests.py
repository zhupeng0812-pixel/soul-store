import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope
from app.auth.deps import get_current_user
from app.db.database import async_session, get_db
from app.models.user import User
from app.schemas.openclaw_instance_request import (
    OpenClawInstanceRequestCreate,
    OpenClawInstanceRequestResponse,
)
from app.schemas.model import InstanceModelItem
from app.schemas.shell import OpenClawInstanceCreate
from app.services import deploy_service
from app.services import openclaw_instance_request_service as req_svc
from app.services import model_service as model_svc
from app.services import openclaw_service as oc_svc
from app.services import shell_service as shell_svc
from app.utils.model_names import build_model_full_name

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/openclaw-instance-requests", tags=["openclaw-instance-requests"])
_background_tasks: set[asyncio.Task] = set()


async def _resolve_openclaw_image_id(
    db: AsyncSession,
    current_user: User,
    image_id: uuid.UUID | None,
) -> uuid.UUID | None:
    from app.api.shells import _resolve_openclaw_image_id as _resolve_image

    return await _resolve_image(db, current_user, image_id)


async def _validate_request_dependencies(
    db: AsyncSession,
    current_user: User,
    body: OpenClawInstanceRequestCreate,
) -> tuple[
    uuid.UUID | None,
    list[InstanceModelItem],
    str,
    str,
]:
    from app.api.shells import _validate_shell_dependencies as _validate_dependencies

    if body.soul_id is not None:
        await _validate_dependencies(db, current_user, soul_id=body.soul_id)
    image_id = await _resolve_openclaw_image_id(db, current_user, body.image_id)

    if not body.models:
        return (
            image_id,
            [],
            body.model_provider,
            body.model_name,
        )

    resolved_models = []
    for item in body.models:
        model = await model_svc.get_model(
            db,
            item.model_id,
            org_id=org_scope(current_user),
            enabled_only=True,
        )
        if not model or not model.provider:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected model not found",
            )
        resolved_models.append(model)

    default_model_id = body.default_model_id or body.models[0].model_id
    default_model = next((model for model in resolved_models if model.id == default_model_id), None)
    if not default_model or not default_model.provider:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Default model must be one of the selected models",
        )

    return (
        image_id,
        [
            InstanceModelItem(model_id=model.id, is_default=model.id == default_model_id)
            for model in resolved_models
        ],
        default_model.provider.name,
        build_model_full_name(default_model.provider.name, default_model.model_id),
    )


def _track_background_task(task: asyncio.Task) -> None:
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def _cleanup_request_instance(
    db: AsyncSession,
    request,
    current_user: User,
) -> None:
    if not request.instance_id:
        return

    instance = await oc_svc.get_openclaw_instance(
        db,
        request.instance_id,
        org_id=org_scope(current_user),
        owner_id=req_svc.requester_scope_for_user(current_user),
    )
    if not instance:
        return

    try:
        if instance.ecs_id:
            await deploy_service.teardown_instance(db, instance)
    except Exception:
        logger.warning("openclaw request instance teardown failed", exc_info=True)

    await shell_svc.delete_shell(db, instance)


async def _deploy_request_in_background(request_id: uuid.UUID, instance_id: uuid.UUID) -> None:
    try:
        async with async_session() as db:
            request = await req_svc.get_request(db, request_id)
            instance = await oc_svc.get_openclaw_instance(db, instance_id)
            if not request or not instance:
                return

            from app.config import settings

            core_ws_url = getattr(settings, "bridge_ws_url", "ws://localhost:8000/api/v1/bridge/ws")
            ok = await deploy_service.deploy_instance(db, instance, core_ws_url)
            instance = await oc_svc.get_openclaw_instance(db, instance_id) or instance
            request = await req_svc.get_request(db, request_id) or request

            if ok:
                await req_svc.mark_fulfilled(db, request)
            else:
                error_msg = (instance.health or {}).get("error", "Deploy failed")
                await req_svc.mark_failed(db, request, f"Deploy failed: {error_msg}")
            await db.commit()
    except Exception as exc:
        logger.exception("openclaw request background deploy failed")
        async with async_session() as db:
            request = await req_svc.get_request(db, request_id)
            if request:
                await req_svc.mark_failed(db, request, f"Provision task crashed: {exc}")
                await db.commit()


async def _create_and_start_request(
    body: OpenClawInstanceRequestCreate,
    db: AsyncSession,
    current_user: User,
) -> OpenClawInstanceRequestResponse:
    org_id = org_scope(current_user)
    request = await req_svc.create_request(
        db,
        body,
        requester_id=current_user.id,
        org_id=org_id,
    )
    await req_svc.mark_approved(db, request, reviewed_by=current_user.id)

    try:
        image_id, requested_models, resolved_provider, resolved_model_name = await _validate_request_dependencies(
            db,
            current_user,
            body,
        )
        request.model_provider = resolved_provider
        request.model_name = resolved_model_name
        await db.flush()
        target_ecs = await req_svc.select_auto_target_ecs(db, current_user)
        if not target_ecs:
            await req_svc.mark_failed(db, request, "No ECS available for auto allocation")
            await db.commit()
            await db.refresh(request)
            return request

        await req_svc.mark_provisioning(db, request, target_ecs_id=target_ecs.id)
        instance = await oc_svc.create_openclaw_instance(
            db,
            OpenClawInstanceCreate(
                name=body.name,
                ecs_id=target_ecs.id,
                soul_id=body.soul_id,
                org_id=org_id,
                image_id=image_id,
                model_provider=resolved_provider,
                model_name=resolved_model_name,
                model_base_url=body.model_base_url,
            ),
            org_id=org_id,
            owner_id=current_user.id,
        )
        if requested_models:
            await model_svc.set_instance_models(db, instance.id, requested_models)
        instance_id = instance.id
        request.instance_id = instance_id
        await db.flush()
    except Exception as exc:
        detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
        failure_reason = detail if isinstance(detail, str) else str(detail)
        await req_svc.mark_failed(db, request, failure_reason or "Request provisioning failed")
        await db.commit()
        await db.refresh(request)
        return request

    await db.commit()
    await db.refresh(request)
    task = asyncio.create_task(_deploy_request_in_background(request.id, instance_id))
    _track_background_task(task)
    return request


@router.post("", response_model=OpenClawInstanceRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_openclaw_instance_request(
    body: OpenClawInstanceRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await _create_and_start_request(body, db, current_user)


@router.get("", response_model=list[OpenClawInstanceRequestResponse])
async def list_openclaw_instance_requests(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requests = await req_svc.list_requests(
        db,
        org_id=org_scope(current_user),
        requester_id=req_svc.requester_scope_for_user(current_user),
        limit=min(limit, 100),
        offset=offset,
    )
    return requests


@router.get("/{request_id}", response_model=OpenClawInstanceRequestResponse)
async def get_openclaw_instance_request(
    request_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    request = await req_svc.get_request(
        db,
        request_id,
        org_id=org_scope(current_user),
        requester_id=req_svc.requester_scope_for_user(current_user),
    )
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OpenClaw instance request not found",
        )
    return request


@router.post(
    "/{request_id}/retry",
    response_model=OpenClawInstanceRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def retry_openclaw_instance_request(
    request_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    request = await req_svc.get_request(
        db,
        request_id,
        org_id=org_scope(current_user),
        requester_id=req_svc.requester_scope_for_user(current_user),
    )
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OpenClaw instance request not found",
        )
    if not req_svc.can_retry_request(request):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed, rejected, or cancelled requests can be retried",
        )

    retry_payload = await req_svc.clone_request_payload(db, request)
    await _cleanup_request_instance(db, request, current_user)
    await db.commit()
    return await _create_and_start_request(retry_payload, db, current_user)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_openclaw_instance_request(
    request_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    request = await req_svc.get_request(
        db,
        request_id,
        org_id=org_scope(current_user),
        requester_id=req_svc.requester_scope_for_user(current_user),
    )
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OpenClaw instance request not found",
        )
    if not req_svc.can_delete_request(request):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed, rejected, or cancelled requests can be deleted",
        )

    await _cleanup_request_instance(db, request, current_user)
    await db.delete(request)
    await db.commit()
    return None

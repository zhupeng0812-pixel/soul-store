import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin
from app.models.ecs import EcsInstance
from app.models.openclaw_instance_request import OpenClawInstanceRequest
from app.models.user import User
from app.schemas.openclaw_instance_request import (
    OpenClawInstanceRequestCreate,
    validate_request_transition,
)
from app.services import ecs_service as ecs_svc
from app.services import model_service as model_svc

AUTO_APPROVAL_NOTE = "Auto-approved by soul-core default policy"
RETRYABLE_REQUEST_STATUSES = {"failed", "rejected", "cancelled"}
DELETABLE_REQUEST_STATUSES = {"failed", "rejected", "cancelled"}


async def create_request(
    db: AsyncSession,
    data: OpenClawInstanceRequestCreate,
    requester_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> OpenClawInstanceRequest:
    request = OpenClawInstanceRequest(
        org_id=org_id,
        requester_id=requester_id,
        name=data.name,
        reason=data.reason,
        image_id=data.image_id,
        default_model_id=data.default_model_id,
        soul_id=data.soul_id,
        requested_model_ids=[str(item.model_id) for item in data.models],
        model_provider=data.model_provider,
        model_name=data.model_name,
        model_base_url=data.model_base_url,
        status="pending_review",
        approval_mode="auto_default",
    )
    db.add(request)
    await db.flush()
    return request


async def get_request(
    db: AsyncSession,
    request_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    requester_id: uuid.UUID | None = None,
) -> OpenClawInstanceRequest | None:
    result = await db.execute(
        select(OpenClawInstanceRequest).where(OpenClawInstanceRequest.id == request_id)
    )
    request = result.scalar_one_or_none()
    if not request:
        return None
    if org_id is not None and request.org_id is not None and request.org_id != org_id:
        return None
    if requester_id is not None and request.requester_id != requester_id:
        return None
    return request


async def list_requests(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    requester_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[OpenClawInstanceRequest]:
    query = (
        select(OpenClawInstanceRequest)
        .order_by(OpenClawInstanceRequest.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if org_id is not None:
        query = query.where(
            (OpenClawInstanceRequest.org_id == org_id)
            | (OpenClawInstanceRequest.org_id.is_(None))
        )
    if requester_id is not None:
        query = query.where(OpenClawInstanceRequest.requester_id == requester_id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def transition_request(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
    target: str,
) -> OpenClawInstanceRequest:
    validate_request_transition(request.status, target)
    request.status = target
    await db.flush()
    return request


async def mark_approved(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
    reviewed_by: uuid.UUID | None,
    note: str = AUTO_APPROVAL_NOTE,
) -> OpenClawInstanceRequest:
    await transition_request(db, request, "approved")
    request.reviewed_by = reviewed_by
    request.review_note = note
    request.reviewed_at = datetime.now(timezone.utc)
    await db.flush()
    return request


async def mark_provisioning(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
    target_ecs_id: uuid.UUID | None,
) -> OpenClawInstanceRequest:
    await transition_request(db, request, "provisioning")
    request.target_ecs_id = target_ecs_id
    request.failure_reason = None
    await db.flush()
    return request


async def mark_fulfilled(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
) -> OpenClawInstanceRequest:
    await transition_request(db, request, "fulfilled")
    request.fulfilled_at = datetime.now(timezone.utc)
    request.failure_reason = None
    await db.flush()
    return request


async def mark_failed(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
    failure_reason: str,
) -> OpenClawInstanceRequest:
    if request.status in {"pending_review", "approved", "provisioning"}:
        await transition_request(db, request, "failed")
    else:
        request.status = "failed"
    request.failure_reason = failure_reason[:4000]
    await db.flush()
    return request


def can_retry_request(request: OpenClawInstanceRequest) -> bool:
    return request.status in RETRYABLE_REQUEST_STATUSES


def can_delete_request(request: OpenClawInstanceRequest) -> bool:
    return request.status in DELETABLE_REQUEST_STATUSES


async def clone_request_payload(
    db: AsyncSession,
    request: OpenClawInstanceRequest,
) -> OpenClawInstanceRequestCreate:
    requested_model_ids = [
        uuid.UUID(model_id)
        for model_id in (request.requested_model_ids or [])
        if model_id
    ]
    default_model_id = request.default_model_id

    if not requested_model_ids and request.instance_id:
        records = await model_svc.get_instance_models(db, request.instance_id)
        requested_model_ids = [record.model_id for record in records]
        default_model_id = next(
            (record.model_id for record in records if record.is_default),
            default_model_id,
        )

    return OpenClawInstanceRequestCreate(
        name=request.name,
        reason=request.reason,
        image_id=request.image_id,
        soul_id=request.soul_id,
        models=[
            OpenClawInstanceRequestCreate.RequestedModelItem(model_id=model_id)
            for model_id in requested_model_ids
        ],
        default_model_id=default_model_id,
        model_provider=request.model_provider or "anthropic",
        model_name=request.model_name or "anthropic/claude-sonnet-4-20250514",
        model_base_url=request.model_base_url,
    )


def requester_scope_for_user(user: User) -> uuid.UUID | None:
    return None if is_admin(user) else user.id


def _ecs_rank(ecs: EcsInstance) -> tuple[int, float, str]:
    status = (ecs.status or "").lower()
    if status in {"online", "running", "active", "healthy"}:
        priority = 0
    elif status in {"unknown", "idle", ""}:
        priority = 1
    else:
        priority = 2
    updated_at = ecs.updated_at.timestamp() if ecs.updated_at else 0.0
    return (priority, -updated_at, ecs.name or "")


async def select_auto_target_ecs(
    db: AsyncSession,
    current_user: User,
) -> EcsInstance | None:
    # Phase 1: use any ECS visible in the org/global scope. Quota and pool selection stay in TODO.
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    candidates = await ecs_svc.list_ecs(
        db,
        org_id=org_id,
        owner_id=None,
        limit=100,
        offset=0,
    )
    if not candidates:
        return None
    ranked = sorted(candidates, key=_ecs_rank)
    return ranked[0]

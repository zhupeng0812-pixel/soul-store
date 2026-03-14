"""
Token governance / usage APIs.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user, require_admin_user
from app.config import settings
from app.db.database import get_db
from app.models.token_usage import OpenClawSessionTokenSnapshot, TokenUsage, UserTokenQuota
from app.models.user import User
from app.services import token_governance_service as quota_svc

router = APIRouter(prefix="/token-usage", tags=["token-usage"])


def _charged_tokens_expr():
    return func.coalesce(TokenUsage.charged_tokens, TokenUsage.total_tokens)


def _is_admin(user: User) -> bool:
    return user.type in {"superadmin", "admin"}


async def _require_ingest_token(
    x_ingest_token: str | None = Header(default=None, alias="X-Ingest-Token"),
) -> None:
    expected = settings.token_governance_ingest_token.strip()
    if not expected or x_ingest_token != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ingest token",
        )


class TokenUsageRecord(BaseModel):
    id: uuid.UUID
    instance_id: Optional[uuid.UUID] = None
    user_id: Optional[uuid.UUID] = None
    org_id: Optional[uuid.UUID] = None
    session_key: Optional[str] = None
    run_id: Optional[str] = None
    source_request_id: Optional[str] = None
    source_event_id: Optional[str] = None
    provider: Optional[str] = None
    provider_id: Optional[uuid.UUID] = None
    model: str
    model_id: Optional[uuid.UUID] = None
    source_type: str
    record_status: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    charged_tokens: Optional[int] = None
    cost_usd_snapshot: Optional[float] = None
    quota_period_start: Optional[datetime] = None
    quota_period_end: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenUsageSummary(BaseModel):
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    call_count: int
    provider_breakdown: dict[str, int]
    model_breakdown: dict[str, int]
    source_breakdown: dict[str, int]
    status_breakdown: dict[str, int]
    daily_usage: list[dict]
    period_start: datetime
    period_end: datetime


class TokenUsageByInstance(BaseModel):
    instance_id: uuid.UUID
    total_tokens: int
    call_count: int


class TokenUsageByUser(BaseModel):
    user_id: Optional[uuid.UUID]
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    call_count: int


class TokenUsageByProvider(BaseModel):
    provider: str
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    call_count: int


class TokenUsageByModel(BaseModel):
    model: str
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    call_count: int


class UserQuotaSummaryResponse(BaseModel):
    user_id: uuid.UUID
    org_id: uuid.UUID | None = None
    monthly_budget_tokens: int | None = None
    used_tokens: int
    reserved_tokens: int
    remaining_tokens: int | None = None
    warning_threshold_ratio: float
    hard_limit_enabled: bool
    is_unlimited: bool
    active: bool
    warning_reached: bool
    hard_limit_reached: bool
    default_chat_reservation_tokens: int | None = None
    default_playground_reservation_tokens: int | None = None
    notes: str | None = None
    period_start: datetime
    period_end: datetime


class UserQuotaListItemResponse(UserQuotaSummaryResponse):
    username: str
    display_name: str
    status: str


class UserQuotaUpsertRequest(BaseModel):
    monthly_budget_tokens: int = Field(ge=1)
    warning_threshold_ratio: float = Field(default=0.8, ge=0.1, le=1.0)
    hard_limit_enabled: bool = True
    default_chat_reservation_tokens: int | None = Field(default=None, ge=1)
    default_playground_reservation_tokens: int | None = Field(default=None, ge=1)
    active: bool = True
    notes: str | None = None


class OpenClawUsageIngestEvent(BaseModel):
    event_id: str
    instance_id: uuid.UUID
    session_key: str | None = None
    session_id: str | None = None
    run_id: str | None = None
    source_request_id: str | None = None
    trace_id: str | None = None
    span_id: str | None = None
    provider: str | None = None
    model: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int | None = None
    cost_usd_snapshot: float | None = None
    observed_at: datetime | None = None
    payload_json: dict | None = None


class OpenClawUsageIngestBatch(BaseModel):
    events: list[OpenClawUsageIngestEvent]


class OpenClawSessionSnapshotIngestItem(BaseModel):
    snapshot_id: str
    instance_id: uuid.UUID
    session_key: str
    provider: str | None = None
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int
    context_tokens: int | None = None
    observed_at: datetime
    payload_json: dict | None = None


class OpenClawSessionSnapshotIngestBatch(BaseModel):
    snapshots: list[OpenClawSessionSnapshotIngestItem]


class IngestResult(BaseModel):
    ingested: int
    deduped: int


class ReconciliationResult(BaseModel):
    instance_id: uuid.UUID
    session_key: str
    provider: str | None = None
    model: str | None = None
    snapshot_total_tokens: int
    ledger_total_tokens: int
    diff_tokens: int
    status: str
    observed_at: datetime


def _quota_summary_response(
    user: User,
    summary: quota_svc.QuotaSummary,
) -> UserQuotaSummaryResponse:
    quota = summary.quota
    return UserQuotaSummaryResponse(
        user_id=user.id,
        org_id=user.org_id,
        monthly_budget_tokens=summary.monthly_budget_tokens,
        used_tokens=summary.used_tokens,
        reserved_tokens=summary.reserved_tokens,
        remaining_tokens=summary.remaining_tokens,
        warning_threshold_ratio=summary.warning_threshold_ratio,
        hard_limit_enabled=summary.hard_limit_enabled,
        is_unlimited=summary.is_unlimited,
        active=bool(quota.active) if quota else False,
        warning_reached=summary.warning_reached,
        hard_limit_reached=summary.hard_limit_reached,
        default_chat_reservation_tokens=quota.default_chat_reservation_tokens if quota else None,
        default_playground_reservation_tokens=(
            quota.default_playground_reservation_tokens if quota else None
        ),
        notes=quota.notes if quota else None,
        period_start=summary.period_start,
        period_end=summary.period_end,
    )


async def record_token_usage(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None = None,
    instance_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    session_key: str | None = None,
    run_id: str | None = None,
    source_request_id: str | None = None,
    source_event_id: str | None = None,
    provider: str | None = None,
    provider_id: uuid.UUID | None = None,
    model: str = "unknown",
    model_id: uuid.UUID | None = None,
    source_type: str = "unknown",
    record_status: str = "recorded",
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    charged_tokens: int | None = None,
    cost_usd_snapshot: float | None = None,
    usage_payload_raw: dict | None = None,
    created_at: datetime | None = None,
) -> TokenUsage:
    return await quota_svc.create_token_usage_record(
        db,
        org_id=org_id,
        instance_id=instance_id,
        user_id=user_id,
        session_key=session_key,
        run_id=run_id,
        source_request_id=source_request_id,
        source_event_id=source_event_id,
        provider=provider,
        provider_id=provider_id,
        model=model,
        model_id=model_id,
        source_type=source_type,
        record_status=record_status,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        charged_tokens=charged_tokens,
        cost_usd_snapshot=cost_usd_snapshot,
        usage_payload_raw=usage_payload_raw,
        created_at=created_at,
    )


async def _breakdown_dict(
    db: AsyncSession,
    *,
    field_expr,
    label: str,
    period_start: datetime,
    instance_id: uuid.UUID | None = None,
    recorded_only: bool = True,
) -> dict[str, int]:
    q = select(
        field_expr.label(label),
        func.sum(_charged_tokens_expr()).label("total_tokens"),
    ).where(TokenUsage.created_at >= period_start)
    if recorded_only:
        q = q.where(TokenUsage.record_status == "recorded")
    q = q.group_by(field_expr)
    if instance_id:
        q = q.where(TokenUsage.instance_id == instance_id)
    rows = (await db.execute(q)).all()
    return {str(getattr(row, label)): int(row.total_tokens or 0) for row in rows}


@router.get("/my", response_model=list[TokenUsageRecord])
async def list_my_usage(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    q = select(TokenUsage).order_by(TokenUsage.created_at.desc())
    if not _is_admin(current_user):
        q = q.where(TokenUsage.user_id == current_user.id)
    result = await db.execute(q.limit(limit).offset(offset))
    return result.scalars().all()


@router.get("/me/quota-summary", response_model=UserQuotaSummaryResponse)
async def get_my_quota_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    summary = await quota_svc.summarize_user_quota(db, user_id=current_user.id)
    return _quota_summary_response(current_user, summary)


@router.get("/summary", response_model=TokenUsageSummary)
async def get_summary(
    days: int = Query(7, ge=1, le=90, description="统计最近 N 天"),
    instance_id: Optional[uuid.UUID] = Query(None, description="按实例过滤"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    now = datetime.now(timezone.utc)
    period_start = now - timedelta(days=days)

    total_q = select(
        func.coalesce(func.sum(TokenUsage.prompt_tokens), 0).label("prompt_tokens"),
        func.coalesce(func.sum(TokenUsage.completion_tokens), 0).label("completion_tokens"),
        func.coalesce(func.sum(_charged_tokens_expr()), 0).label("total_tokens"),
        func.count(TokenUsage.id).label("call_count"),
    ).where(
        TokenUsage.created_at >= period_start,
        TokenUsage.record_status == "recorded",
    )
    if instance_id:
        total_q = total_q.where(TokenUsage.instance_id == instance_id)
    total_row = (await db.execute(total_q)).one()

    provider_breakdown = await _breakdown_dict(
        db,
        field_expr=func.coalesce(TokenUsage.provider, literal("unknown")),
        label="provider",
        period_start=period_start,
        instance_id=instance_id,
    )
    model_breakdown = await _breakdown_dict(
        db,
        field_expr=TokenUsage.model,
        label="model",
        period_start=period_start,
        instance_id=instance_id,
    )
    source_breakdown = await _breakdown_dict(
        db,
        field_expr=TokenUsage.source_type,
        label="source_type",
        period_start=period_start,
        instance_id=instance_id,
    )
    status_breakdown = await _breakdown_dict(
        db,
        field_expr=TokenUsage.record_status,
        label="record_status",
        period_start=period_start,
        instance_id=instance_id,
        recorded_only=False,
    )

    day_expr = func.date_trunc("day", TokenUsage.created_at)
    daily_q = (
        select(
            day_expr.label("day"),
            func.sum(_charged_tokens_expr()).label("total_tokens"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.record_status == "recorded",
        )
        .group_by(day_expr)
        .order_by(day_expr.asc())
    )
    if instance_id:
        daily_q = daily_q.where(TokenUsage.instance_id == instance_id)
    daily_rows = (await db.execute(daily_q)).all()
    daily_usage = [
        {
            "date": row.day.astimezone(timezone.utc).strftime("%Y-%m-%d"),
            "total_tokens": int(row.total_tokens or 0),
        }
        for row in daily_rows
    ]

    return TokenUsageSummary(
        total_prompt_tokens=int(total_row.prompt_tokens or 0),
        total_completion_tokens=int(total_row.completion_tokens or 0),
        total_tokens=int(total_row.total_tokens or 0),
        call_count=int(total_row.call_count or 0),
        provider_breakdown=provider_breakdown,
        model_breakdown=model_breakdown,
        source_breakdown=source_breakdown,
        status_breakdown=status_breakdown,
        daily_usage=daily_usage,
        period_start=period_start,
        period_end=now,
    )


@router.get("/by-instance", response_model=list[TokenUsageByInstance])
async def summary_by_instance(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    period_start = datetime.now(timezone.utc) - timedelta(days=days)
    q = (
        select(
            TokenUsage.instance_id,
            func.sum(_charged_tokens_expr()).label("total_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.instance_id.is_not(None),
            TokenUsage.record_status == "recorded",
        )
        .group_by(TokenUsage.instance_id)
        .order_by(func.sum(_charged_tokens_expr()).desc())
    )
    rows = (await db.execute(q)).all()
    return [
        TokenUsageByInstance(
            instance_id=row.instance_id,
            total_tokens=int(row.total_tokens or 0),
            call_count=int(row.call_count or 0),
        )
        for row in rows
    ]


@router.get("/by-user", response_model=list[TokenUsageByUser])
async def summary_by_user(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    period_start = datetime.now(timezone.utc) - timedelta(days=days)
    q = (
        select(
            TokenUsage.user_id,
            func.sum(_charged_tokens_expr()).label("total_tokens"),
            func.sum(TokenUsage.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsage.completion_tokens).label("completion_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.record_status == "recorded",
        )
        .group_by(TokenUsage.user_id)
        .order_by(func.sum(_charged_tokens_expr()).desc())
    )
    rows = (await db.execute(q)).all()
    return [
        TokenUsageByUser(
            user_id=row.user_id,
            total_tokens=int(row.total_tokens or 0),
            prompt_tokens=int(row.prompt_tokens or 0),
            completion_tokens=int(row.completion_tokens or 0),
            call_count=int(row.call_count or 0),
        )
        for row in rows
    ]


@router.get("/by-provider", response_model=list[TokenUsageByProvider])
async def summary_by_provider(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    period_start = datetime.now(timezone.utc) - timedelta(days=days)
    provider_expr = func.coalesce(TokenUsage.provider, literal("unknown"))
    q = (
        select(
            provider_expr.label("provider"),
            func.sum(_charged_tokens_expr()).label("total_tokens"),
            func.sum(TokenUsage.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsage.completion_tokens).label("completion_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.record_status == "recorded",
        )
        .group_by(provider_expr)
        .order_by(func.sum(_charged_tokens_expr()).desc())
    )
    rows = (await db.execute(q)).all()
    return [
        TokenUsageByProvider(
            provider=row.provider,
            total_tokens=int(row.total_tokens or 0),
            prompt_tokens=int(row.prompt_tokens or 0),
            completion_tokens=int(row.completion_tokens or 0),
            call_count=int(row.call_count or 0),
        )
        for row in rows
    ]


@router.get("/by-model", response_model=list[TokenUsageByModel])
async def summary_by_model(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("monitor:read")),
):
    period_start = datetime.now(timezone.utc) - timedelta(days=days)
    q = (
        select(
            TokenUsage.model,
            func.sum(_charged_tokens_expr()).label("total_tokens"),
            func.sum(TokenUsage.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsage.completion_tokens).label("completion_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .where(
            TokenUsage.created_at >= period_start,
            TokenUsage.record_status == "recorded",
        )
        .group_by(TokenUsage.model)
        .order_by(func.sum(_charged_tokens_expr()).desc())
    )
    rows = (await db.execute(q)).all()
    return [
        TokenUsageByModel(
            model=row.model,
            total_tokens=int(row.total_tokens or 0),
            prompt_tokens=int(row.prompt_tokens or 0),
            completion_tokens=int(row.completion_tokens or 0),
            call_count=int(row.call_count or 0),
        )
        for row in rows
    ]


@router.get("/quotas", response_model=list[UserQuotaListItemResponse])
async def list_user_quotas(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:read")),
):
    users_q = select(User).order_by(User.username.asc())
    if current_user.type != "superadmin":
        users_q = users_q.where(User.org_id == current_user.org_id)
    users = (await db.execute(users_q)).scalars().all()

    result: list[UserQuotaListItemResponse] = []
    for user in users:
        summary = await quota_svc.summarize_user_quota(db, user_id=user.id)
        summary_data = _quota_summary_response(user, summary).model_dump()
        result.append(
            UserQuotaListItemResponse(
                **summary_data,
                username=user.username,
                display_name=user.display_name,
                status=user.status,
            )
        )
    return result


@router.get("/quotas/{user_id}", response_model=UserQuotaSummaryResponse)
async def get_user_quota(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:read")),
):
    user = await db.get(User, user_id)
    if not user or (current_user.type != "superadmin" and user.org_id != current_user.org_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    summary = await quota_svc.summarize_user_quota(db, user_id=user.id)
    return _quota_summary_response(user, summary)


@router.put("/quotas/{user_id}", response_model=UserQuotaSummaryResponse)
async def upsert_user_quota(
    user_id: uuid.UUID,
    body: UserQuotaUpsertRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:update")),
):
    user = await db.get(User, user_id)
    if not user or (current_user.type != "superadmin" and user.org_id != current_user.org_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    quota = (
        await db.execute(select(UserTokenQuota).where(UserTokenQuota.user_id == user.id))
    ).scalar_one_or_none()
    if quota is None:
        quota = UserTokenQuota(
            user_id=user.id,
            org_id=user.org_id,
            monthly_budget_tokens=body.monthly_budget_tokens,
            warning_threshold_ratio=body.warning_threshold_ratio,
            hard_limit_enabled=body.hard_limit_enabled,
            default_chat_reservation_tokens=body.default_chat_reservation_tokens,
            default_playground_reservation_tokens=body.default_playground_reservation_tokens,
            active=body.active,
            notes=body.notes,
        )
        db.add(quota)
    else:
        quota.org_id = user.org_id
        quota.monthly_budget_tokens = body.monthly_budget_tokens
        quota.warning_threshold_ratio = body.warning_threshold_ratio
        quota.hard_limit_enabled = body.hard_limit_enabled
        quota.default_chat_reservation_tokens = body.default_chat_reservation_tokens
        quota.default_playground_reservation_tokens = body.default_playground_reservation_tokens
        quota.active = body.active
        quota.notes = body.notes
    await db.flush()
    summary = await quota_svc.summarize_user_quota(db, user_id=user.id)
    return _quota_summary_response(user, summary)


@router.delete("/quotas/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_quota(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:update")),
):
    user = await db.get(User, user_id)
    if not user or (current_user.type != "superadmin" and user.org_id != current_user.org_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    quota = (
        await db.execute(select(UserTokenQuota).where(UserTokenQuota.user_id == user.id))
    ).scalar_one_or_none()
    if quota:
        await db.delete(quota)
        await db.flush()
    return None


@router.post("/reconcile", response_model=list[ReconciliationResult])
async def reconcile_sessions(
    instance_id: uuid.UUID | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    only_mismatched: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("quota:read")),
):
    rows = await quota_svc.reconcile_latest_session_snapshots(
        db,
        instance_id=instance_id,
        limit=limit,
    )
    if only_mismatched:
        rows = [item for item in rows if item["status"] != "balanced"]
    return [ReconciliationResult(**item) for item in rows]


@router.post("/ingest/openclaw/usage", response_model=IngestResult, dependencies=[Depends(_require_ingest_token)])
async def ingest_openclaw_usage(
    body: OpenClawUsageIngestBatch,
    db: AsyncSession = Depends(get_db),
):
    ingested = 0
    deduped = 0
    for item in body.events:
        before = (
            await db.execute(
                select(TokenUsage).where(TokenUsage.source_event_id == item.event_id)
            )
        ).scalar_one_or_none()
        await quota_svc.ingest_openclaw_usage_event(
            db,
            event_id=item.event_id,
            instance_id=item.instance_id,
            session_key=item.session_key,
            session_id=item.session_id,
            run_id=item.run_id,
            provider=item.provider,
            model=item.model,
            prompt_tokens=item.prompt_tokens,
            completion_tokens=item.completion_tokens,
            total_tokens=item.total_tokens,
            source_request_id=item.source_request_id,
            trace_id=item.trace_id,
            span_id=item.span_id,
            cost_usd_snapshot=item.cost_usd_snapshot,
            payload_json=item.payload_json,
            observed_at=item.observed_at,
        )
        if before:
            deduped += 1
        else:
            ingested += 1
    return IngestResult(ingested=ingested, deduped=deduped)


@router.post(
    "/ingest/openclaw/session-snapshots",
    response_model=IngestResult,
    dependencies=[Depends(_require_ingest_token)],
)
async def ingest_openclaw_session_snapshots(
    body: OpenClawSessionSnapshotIngestBatch,
    db: AsyncSession = Depends(get_db),
):
    ingested = 0
    deduped = 0
    for item in body.snapshots:
        existing = (
            await db.execute(
                select(OpenClawSessionTokenSnapshot).where(
                    OpenClawSessionTokenSnapshot.snapshot_id == item.snapshot_id
                )
            )
        ).scalar_one_or_none()
        await quota_svc.ingest_openclaw_session_snapshot(
            db,
            snapshot_id=item.snapshot_id,
            instance_id=item.instance_id,
            session_key=item.session_key,
            provider=item.provider,
            model=item.model,
            input_tokens=item.input_tokens,
            output_tokens=item.output_tokens,
            total_tokens=item.total_tokens,
            context_tokens=item.context_tokens,
            payload_json=item.payload_json,
            observed_at=item.observed_at,
        )
        if existing:
            deduped += 1
        else:
            ingested += 1
    return IngestResult(ingested=ingested, deduped=deduped)

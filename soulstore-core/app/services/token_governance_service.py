from __future__ import annotations

import asyncio
import calendar
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.chat import AgentRun, ChatSession
from app.models.model_provider import InstanceModel, Model, ModelProvider
from app.models.openclaw_instance import OpenClawInstance
from app.models.token_usage import (
    OpenClawSessionTokenSnapshot,
    TokenUsage,
    TokenUsageRawEvent,
    UserTokenQuota,
    UserTokenReservation,
)
from app.models.user import User
from app.services import session_registry

logger = logging.getLogger(__name__)

OPENCLAW_USAGE_SOURCES = {
    "openclaw",
    "chat_openclaw",
    "bridge_llm_hook",
    "openclaw_diagnostics",
    "legacy_bridge",
}


@dataclass
class QuotaPeriod:
    start: datetime
    end: datetime


@dataclass
class QuotaSummary:
    quota: UserTokenQuota | None
    period_start: datetime
    period_end: datetime
    used_tokens: int
    reserved_tokens: int
    remaining_tokens: int | None
    monthly_budget_tokens: int | None
    warning_threshold_ratio: float
    hard_limit_enabled: bool
    is_unlimited: bool
    warning_reached: bool
    hard_limit_reached: bool


class QuotaLimitExceededError(Exception):
    def __init__(self, summary: QuotaSummary, requested_tokens: int) -> None:
        self.summary = summary
        self.requested_tokens = requested_tokens
        super().__init__("Token quota exceeded")


def current_quota_period(now: datetime | None = None) -> QuotaPeriod:
    utc_now = now or datetime.now(timezone.utc)
    tz = ZoneInfo(settings.token_governance_timezone)
    local_now = utc_now.astimezone(tz)
    start_local = local_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start_local.month == 12:
        next_year = start_local.year + 1
        next_month = 1
    else:
        next_year = start_local.year
        next_month = start_local.month + 1
    next_local = start_local.replace(year=next_year, month=next_month, day=1)
    return QuotaPeriod(
        start=start_local.astimezone(timezone.utc),
        end=next_local.astimezone(timezone.utc),
    )


def _charged_tokens_expr():
    return func.coalesce(TokenUsage.charged_tokens, TokenUsage.total_tokens)


def _reservation_candidates(source_type: str) -> set[str]:
    if source_type in OPENCLAW_USAGE_SOURCES:
        return OPENCLAW_USAGE_SOURCES
    return {source_type}


def estimate_reservation_tokens(
    source_type: str,
    *,
    requested_max_tokens: int | None = None,
    model_max_tokens: int | None = None,
    quota: UserTokenQuota | None = None,
) -> int:
    if requested_max_tokens and requested_max_tokens > 0:
        return requested_max_tokens
    if model_max_tokens and model_max_tokens > 0:
        return model_max_tokens
    if source_type == "playground":
        return (
            quota.default_playground_reservation_tokens
            if quota and quota.default_playground_reservation_tokens
            else settings.token_quota_default_playground_reservation_tokens
        )
    if source_type in {"openclaw", "chat_openclaw", "bridge_llm_hook"}:
        return (
            quota.default_chat_reservation_tokens
            if quota and quota.default_chat_reservation_tokens
            else settings.token_quota_default_chat_reservation_tokens
        )
    return settings.token_quota_default_openclaw_reservation_tokens


async def expire_stale_reservations(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None = None,
) -> int:
    now = datetime.now(timezone.utc)
    q = select(UserTokenReservation).where(
        UserTokenReservation.status == "reserved",
        UserTokenReservation.expires_at.is_not(None),
        UserTokenReservation.expires_at < now,
    )
    if user_id is not None:
        q = q.where(UserTokenReservation.user_id == user_id)
    rows = (await db.execute(q)).scalars().all()
    for row in rows:
        row.status = "expired"
        row.reason = "expired"
    if rows:
        await db.flush()
    return len(rows)


async def get_user_quota(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> UserTokenQuota | None:
    result = await db.execute(
        select(UserTokenQuota).where(UserTokenQuota.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def summarize_user_quota(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> QuotaSummary:
    period = current_quota_period(now)
    await expire_stale_reservations(db, user_id=user_id)
    quota = await get_user_quota(db, user_id=user_id)

    used_q = await db.execute(
        select(func.coalesce(func.sum(_charged_tokens_expr()), 0)).where(
            TokenUsage.user_id == user_id,
            TokenUsage.created_at >= period.start,
            TokenUsage.created_at < period.end,
            TokenUsage.record_status == "recorded",
        )
    )
    used_tokens = int(used_q.scalar_one() or 0)

    reserved_q = await db.execute(
        select(func.coalesce(func.sum(UserTokenReservation.reserved_tokens), 0)).where(
            UserTokenReservation.user_id == user_id,
            UserTokenReservation.status == "reserved",
            UserTokenReservation.created_at >= period.start,
            UserTokenReservation.created_at < period.end,
        )
    )
    reserved_tokens = int(reserved_q.scalar_one() or 0)

    if not quota or not quota.active:
        return QuotaSummary(
            quota=quota,
            period_start=period.start,
            period_end=period.end,
            used_tokens=used_tokens,
            reserved_tokens=reserved_tokens,
            remaining_tokens=None,
            monthly_budget_tokens=None,
            warning_threshold_ratio=float(settings.token_quota_warn_ratio),
            hard_limit_enabled=False,
            is_unlimited=True,
            warning_reached=False,
            hard_limit_reached=False,
        )

    budget = int(quota.monthly_budget_tokens)
    warning_ratio = float(quota.warning_threshold_ratio)
    remaining = budget - used_tokens - reserved_tokens
    used_plus_reserved = used_tokens + reserved_tokens
    return QuotaSummary(
        quota=quota,
        period_start=period.start,
        period_end=period.end,
        used_tokens=used_tokens,
        reserved_tokens=reserved_tokens,
        remaining_tokens=remaining,
        monthly_budget_tokens=budget,
        warning_threshold_ratio=warning_ratio,
        hard_limit_enabled=bool(quota.hard_limit_enabled),
        is_unlimited=False,
        warning_reached=used_plus_reserved >= int(budget * warning_ratio),
        hard_limit_reached=used_plus_reserved >= budget,
    )


async def reserve_user_quota(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    org_id: uuid.UUID | None,
    source_type: str,
    source_request_id: str | None = None,
    instance_id: uuid.UUID | None = None,
    session_key: str | None = None,
    run_id: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    requested_max_tokens: int | None = None,
    model_max_tokens: int | None = None,
) -> tuple[UserTokenReservation | None, QuotaSummary]:
    summary = await summarize_user_quota(db, user_id=user_id)
    if summary.is_unlimited:
        return None, summary

    quota = summary.quota
    if source_request_id:
        existing = (
            await db.execute(
                select(UserTokenReservation).where(
                    UserTokenReservation.user_id == user_id,
                    UserTokenReservation.source_type == source_type,
                    UserTokenReservation.source_request_id == source_request_id,
                    UserTokenReservation.status == "reserved",
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing, summary

    reserve_tokens = estimate_reservation_tokens(
        source_type,
        requested_max_tokens=requested_max_tokens,
        model_max_tokens=model_max_tokens,
        quota=quota,
    )
    if (
        quota
        and quota.hard_limit_enabled
        and summary.remaining_tokens is not None
        and summary.remaining_tokens < reserve_tokens
    ):
        raise QuotaLimitExceededError(summary, reserve_tokens)

    period = current_quota_period()
    reservation = UserTokenReservation(
        quota_id=quota.id if quota else None,
        user_id=user_id,
        org_id=org_id,
        instance_id=instance_id,
        session_key=session_key,
        run_id=run_id,
        source_request_id=source_request_id,
        source_type=source_type,
        provider=provider,
        model=model,
        reserved_tokens=reserve_tokens,
        status="reserved",
        expires_at=datetime.now(timezone.utc)
        + timedelta(seconds=settings.token_quota_reservation_ttl_seconds),
        quota_period_start=period.start,
        quota_period_end=period.end,
    )
    db.add(reservation)
    await db.flush()

    summary = await summarize_user_quota(db, user_id=user_id)
    return reservation, summary


async def release_reservation_by_request_id(
    db: AsyncSession,
    *,
    source_request_id: str,
    reason: str,
) -> int:
    rows = (
        await db.execute(
            select(UserTokenReservation).where(
                UserTokenReservation.source_request_id == source_request_id,
                UserTokenReservation.status == "reserved",
            )
        )
    ).scalars().all()
    for row in rows:
        row.status = "released"
        row.reason = reason
    if rows:
        await db.flush()
    return len(rows)


async def release_oldest_matching_reservation(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None,
    source_type: str,
    instance_id: uuid.UUID | None = None,
    session_key: str | None = None,
    run_id: str | None = None,
    reason: str,
) -> UserTokenReservation | None:
    q = select(UserTokenReservation).where(
        UserTokenReservation.status == "reserved",
        UserTokenReservation.source_type.in_(_reservation_candidates(source_type)),
    )
    if user_id is not None:
        q = q.where(UserTokenReservation.user_id == user_id)
    if instance_id is not None:
        q = q.where(UserTokenReservation.instance_id == instance_id)
    if session_key:
        q = q.where(UserTokenReservation.session_key == session_key)
    if run_id:
        q = q.where((UserTokenReservation.run_id == run_id) | (UserTokenReservation.run_id.is_(None)))
    q = q.order_by(UserTokenReservation.created_at.asc()).limit(1)
    row = (await db.execute(q)).scalar_one_or_none()
    if not row:
        return None
    row.status = "released"
    row.reason = reason
    if run_id and not row.run_id:
        row.run_id = run_id
    await db.flush()
    return row


async def resolve_chat_owner(
    db: AsyncSession,
    *,
    instance_id: uuid.UUID,
    session_key: str | None = None,
    run_id: str | None = None,
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    resolved_session_key = session_key
    if resolved_session_key is None and run_id:
        run = (
            await db.execute(
                select(AgentRun).where(
                    AgentRun.instance_id == instance_id,
                    AgentRun.run_id == run_id,
                )
            )
        ).scalar_one_or_none()
        resolved_session_key = run.session_key if run else None

    if resolved_session_key:
        session = (
            await db.execute(
                select(ChatSession).where(
                    ChatSession.instance_id == instance_id,
                    ChatSession.session_key == resolved_session_key,
                )
            )
        ).scalar_one_or_none()
        if session and session.owner_id:
            user = await db.get(User, session.owner_id)
            return session.owner_id, (user.org_id if user else None)

    cached_user_id = None
    if resolved_session_key:
        cached_user_id = session_registry.get_user_id(str(instance_id), resolved_session_key)
    if cached_user_id:
        user = await db.get(User, cached_user_id)
        return cached_user_id, (user.org_id if user else None)

    return None, None


async def normalize_model_refs(
    db: AsyncSession,
    *,
    provider_name: str | None,
    model_name: str | None,
    org_id: uuid.UUID | None,
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    if not provider_name:
        return None, None
    providers = (
        await db.execute(
            select(ModelProvider).where(ModelProvider.name == provider_name)
        )
    ).scalars().all()
    provider = None
    for item in providers:
        if org_id is not None and item.org_id == org_id:
            provider = item
            break
        if item.org_id is None and provider is None:
            provider = item
    if not provider:
        return None, None
    if not model_name:
        return provider.id, None
    model = (
        await db.execute(
            select(Model).where(
                Model.provider_id == provider.id,
                Model.model_id == model_name,
            )
        )
    ).scalar_one_or_none()
    return provider.id, (model.id if model else None)


async def resolve_instance_model_context(
    db: AsyncSession,
    *,
    instance: OpenClawInstance,
) -> dict:
    binding = (
        await db.execute(
            select(InstanceModel)
            .where(InstanceModel.instance_id == instance.id)
            .options(selectinload(InstanceModel.model).selectinload(Model.provider))
            .order_by(InstanceModel.is_default.desc(), InstanceModel.sort_order.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if binding and binding.model:
        model = binding.model
        provider = model.provider
        return {
            "provider": provider.name if provider else None,
            "model": model.model_id,
            "provider_id": provider.id if provider else None,
            "model_id": model.id,
            "max_tokens": model.max_tokens,
        }

    provider_id, model_id = await normalize_model_refs(
        db,
        provider_name=instance.model_provider,
        model_name=instance.model_name,
        org_id=instance.org_id,
    )
    model = await db.get(Model, model_id) if model_id else None
    return {
        "provider": instance.model_provider,
        "model": instance.model_name,
        "provider_id": provider_id,
        "model_id": model_id,
        "max_tokens": model.max_tokens if model else None,
    }


async def settle_reservation_for_usage(
    db: AsyncSession,
    *,
    usage: TokenUsage,
) -> UserTokenReservation | None:
    if not usage.user_id:
        return None

    q = select(UserTokenReservation).where(
        UserTokenReservation.user_id == usage.user_id,
        UserTokenReservation.status == "reserved",
        UserTokenReservation.source_type.in_(_reservation_candidates(usage.source_type)),
    )
    if usage.source_request_id:
        q = q.where(UserTokenReservation.source_request_id == usage.source_request_id)
    else:
        if usage.instance_id is not None:
            q = q.where(UserTokenReservation.instance_id == usage.instance_id)
        if usage.session_key:
            q = q.where(UserTokenReservation.session_key == usage.session_key)
        if usage.run_id:
            q = q.where((UserTokenReservation.run_id == usage.run_id) | (UserTokenReservation.run_id.is_(None)))
    q = q.order_by(UserTokenReservation.created_at.asc()).limit(1)
    reservation = (await db.execute(q)).scalar_one_or_none()
    if not reservation:
        return None

    reservation.status = "settled"
    reservation.reason = "usage_recorded"
    reservation.run_id = usage.run_id or reservation.run_id
    reservation.settled_tokens = int(usage.charged_tokens or usage.total_tokens)
    await db.flush()
    return reservation


async def create_token_usage_record(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None = None,
    instance_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    client_key_id: uuid.UUID | None = None,
    gateway_request_id: uuid.UUID | None = None,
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
    cost_usd_snapshot: float | Decimal | None = None,
    usage_payload_raw: dict | None = None,
    created_at: datetime | None = None,
) -> TokenUsage:
    if source_event_id:
        existing = (
            await db.execute(
                select(TokenUsage).where(TokenUsage.source_event_id == source_event_id)
            )
        ).scalar_one_or_none()
        if existing:
            return existing

    resolved_user_id = user_id
    resolved_org_id = org_id
    if resolved_user_id and resolved_org_id is None:
        user = await db.get(User, resolved_user_id)
        resolved_org_id = user.org_id if user else None

    if resolved_user_id is None and instance_id is not None:
        resolved_user_id, resolved_org_id = await resolve_chat_owner(
            db,
            instance_id=instance_id,
            session_key=session_key,
            run_id=run_id,
        )

    if (provider_id is None or model_id is None) and provider:
        provider_id, model_id = await normalize_model_refs(
            db,
            provider_name=provider,
            model_name=model,
            org_id=resolved_org_id,
        )

    period = current_quota_period(created_at)
    record = TokenUsage(
        org_id=resolved_org_id,
        instance_id=instance_id,
        user_id=resolved_user_id,
        client_key_id=client_key_id,
        gateway_request_id=gateway_request_id,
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
        usage_payload_raw=usage_payload_raw,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        charged_tokens=charged_tokens if charged_tokens is not None else prompt_tokens + completion_tokens,
        cost_usd_snapshot=cost_usd_snapshot,
        quota_period_start=period.start,
        quota_period_end=period.end,
        created_at=created_at or datetime.now(timezone.utc),
    )
    db.add(record)
    await db.flush()
    await settle_reservation_for_usage(db, usage=record)
    await db.refresh(record)
    return record


async def ingest_openclaw_usage_event(
    db: AsyncSession,
    *,
    event_id: str,
    instance_id: uuid.UUID,
    session_key: str | None,
    run_id: str | None,
    provider: str | None,
    model: str | None,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int | None = None,
    source_request_id: str | None = None,
    trace_id: str | None = None,
    span_id: str | None = None,
    cost_usd_snapshot: float | None = None,
    payload_json: dict | None = None,
    observed_at: datetime | None = None,
    session_id: str | None = None,
) -> tuple[TokenUsageRawEvent, TokenUsage]:
    existing_raw = (
        await db.execute(
            select(TokenUsageRawEvent).where(TokenUsageRawEvent.event_id == event_id)
        )
    ).scalar_one_or_none()
    existing_usage = (
        await db.execute(
            select(TokenUsage).where(TokenUsage.source_event_id == event_id)
        )
    ).scalar_one_or_none()
    if existing_raw and existing_usage:
        return existing_raw, existing_usage

    resolved_user_id, resolved_org_id = await resolve_chat_owner(
        db,
        instance_id=instance_id,
        session_key=session_key,
        run_id=run_id,
    )
    total = total_tokens if total_tokens is not None else prompt_tokens + completion_tokens

    legacy_row = None
    if run_id:
        legacy_row = (
            await db.execute(
                select(TokenUsage).where(
                    TokenUsage.instance_id == instance_id,
                    TokenUsage.session_key == session_key,
                    TokenUsage.run_id == run_id,
                    TokenUsage.source_type == "legacy_bridge",
                    TokenUsage.record_status == "recorded",
                )
            )
        ).scalar_one_or_none()
        if legacy_row:
            legacy_row.record_status = "replaced"

    raw = existing_raw or TokenUsageRawEvent(
        event_id=event_id,
        source_type="openclaw_diagnostics",
        instance_id=instance_id,
        org_id=resolved_org_id,
        user_id=resolved_user_id,
        session_key=session_key,
        session_id=session_id,
        run_id=run_id,
        source_request_id=source_request_id,
        trace_id=trace_id,
        span_id=span_id,
        provider=provider,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total,
        cost_usd_snapshot=cost_usd_snapshot,
        payload_json=payload_json,
        record_status="ingested",
        observed_at=observed_at or datetime.now(timezone.utc),
    )
    if not existing_raw:
        db.add(raw)
        await db.flush()

    usage = existing_usage or await create_token_usage_record(
        db,
        org_id=resolved_org_id,
        instance_id=instance_id,
        user_id=resolved_user_id,
        session_key=session_key,
        run_id=run_id,
        source_request_id=source_request_id,
        source_event_id=event_id,
        provider=provider,
        model=model or "unknown",
        source_type="openclaw_diagnostics",
        record_status="recorded",
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        charged_tokens=total,
        cost_usd_snapshot=cost_usd_snapshot,
        usage_payload_raw=payload_json,
        created_at=observed_at,
    )
    raw.record_status = "recorded"
    await db.flush()
    return raw, usage


async def ingest_openclaw_session_snapshot(
    db: AsyncSession,
    *,
    snapshot_id: str,
    instance_id: uuid.UUID,
    session_key: str,
    provider: str | None,
    model: str | None,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
    context_tokens: int | None,
    payload_json: dict | None,
    observed_at: datetime,
) -> OpenClawSessionTokenSnapshot:
    existing = (
        await db.execute(
            select(OpenClawSessionTokenSnapshot).where(
                OpenClawSessionTokenSnapshot.snapshot_id == snapshot_id
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing

    snapshot = OpenClawSessionTokenSnapshot(
        snapshot_id=snapshot_id,
        instance_id=instance_id,
        session_key=session_key,
        provider=provider,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        context_tokens=context_tokens,
        payload_json=payload_json,
        observed_at=observed_at,
    )
    db.add(snapshot)
    await db.flush()
    return snapshot


async def reconcile_latest_session_snapshots(
    db: AsyncSession,
    *,
    instance_id: uuid.UUID | None = None,
    limit: int = 200,
) -> list[dict]:
    q = select(OpenClawSessionTokenSnapshot).order_by(OpenClawSessionTokenSnapshot.observed_at.desc())
    if instance_id is not None:
        q = q.where(OpenClawSessionTokenSnapshot.instance_id == instance_id)
    snapshots = (await db.execute(q.limit(limit * 5))).scalars().all()

    latest: dict[tuple[uuid.UUID, str], OpenClawSessionTokenSnapshot] = {}
    for item in snapshots:
        key = (item.instance_id, item.session_key)
        if key not in latest:
            latest[key] = item
        if len(latest) >= limit:
            break

    results: list[dict] = []
    tolerance = max(int(settings.token_reconciliation_tolerance_tokens), 0)
    for item in latest.values():
        ledger_total = int(
            (
                await db.execute(
                    select(func.coalesce(func.sum(_charged_tokens_expr()), 0)).where(
                        TokenUsage.instance_id == item.instance_id,
                        TokenUsage.session_key == item.session_key,
                        TokenUsage.source_type.in_(OPENCLAW_USAGE_SOURCES | {"openclaw_diagnostics"}),
                        TokenUsage.record_status == "recorded",
                    )
                )
            ).scalar_one()
            or 0
        )
        diff = int(item.total_tokens) - ledger_total
        if abs(diff) <= tolerance:
            status = "balanced"
        elif diff > 0:
            status = "under_recorded"
        else:
            status = "over_recorded"
        results.append(
            {
                "instance_id": item.instance_id,
                "session_key": item.session_key,
                "provider": item.provider,
                "model": item.model,
                "snapshot_total_tokens": item.total_tokens,
                "ledger_total_tokens": ledger_total,
                "diff_tokens": diff,
                "status": status,
                "observed_at": item.observed_at,
            }
        )
    return results


async def token_reconciliation_loop() -> None:
    interval = int(settings.token_reconciliation_interval_seconds)
    if interval <= 0:
        return

    from app.db.database import async_session

    while True:
        try:
            async with async_session() as db:
                results = await reconcile_latest_session_snapshots(db, limit=200)
                problematic = [item for item in results if item["status"] != "balanced"]
                if problematic:
                    logger.warning(
                        "[token-governance] reconciliation mismatch count=%s",
                        len(problematic),
                    )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[token-governance] reconciliation loop failed")
        await asyncio.sleep(interval)

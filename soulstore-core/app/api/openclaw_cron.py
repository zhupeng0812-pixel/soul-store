"""OpenClaw cron relay API via bridge req/res."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.openclaw_cron import (
    OpenClawCronJob,
    OpenClawCronJobActionResponse,
    OpenClawCronJobUpdateRequest,
    OpenClawCronRun,
)
from app.services import openclaw_service as oc_svc
from app.services.bridge_connection_pool import bridge_pool

router = APIRouter(prefix="/openclaw", tags=["openclaw-cron"])

_MONTH_ALIASES = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_WEEKDAY_ALIASES = {
    "sun": 0,
    "mon": 1,
    "tue": 2,
    "wed": 3,
    "thu": 4,
    "fri": 5,
    "sat": 6,
}


def _coalesce(*values: Any) -> Any:
    for value in values:
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _normalize_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "enabled", "active", "running", "yes", "on"}:
            return True
        if lowered in {"0", "false", "disabled", "paused", "inactive", "no", "off"}:
            return False
    return None


def _parse_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 1_000_000_000_000:
            timestamp = timestamp / 1000.0
        try:
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            return None
        try:
            return datetime.fromisoformat(normalized.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _normalize_error_message(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value or None
    if isinstance(value, dict):
        return _coalesce(value.get("message"), value.get("detail"), str(value))
    return str(value)


def _job_ref_params(job_id: str, *, mode: str | None = None) -> dict[str, Any]:
    params: dict[str, Any] = {"jobId": job_id}
    if mode:
        params["mode"] = mode
    return params


def _extract_result(frame: dict[str, Any] | None) -> Any:
    if not frame:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="OpenClaw bridge request timed out",
        )
    if not frame.get("ok", False):
        error = _as_dict(frame.get("error"))
        payload = _as_dict(frame.get("payload"))
        detail = _coalesce(
            error.get("message"),
            error.get("detail"),
            _normalize_error_message(payload.get("error")),
            "OpenClaw request failed",
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)
    payload = frame.get("payload")
    if isinstance(payload, dict):
        if "result" in payload:
            return payload.get("result")
        if "data" in payload:
            return payload.get("data")
    return payload


def _extract_items(result: Any, keys: tuple[str, ...]) -> list[Any]:
    if isinstance(result, list):
        return result
    if not isinstance(result, dict):
        return []
    for key in keys:
        items = result.get(key)
        if isinstance(items, list):
            return items
    if result and all(isinstance(value, dict) for value in result.values()):
        normalized: list[dict[str, Any]] = []
        for key, value in result.items():
            item = dict(value)
            item.setdefault("id", key)
            normalized.append(item)
        return normalized
    return []


def _normalize_schedule(raw: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    schedule = _as_dict(raw.get("schedule"))
    schedule_type = _coalesce(
        schedule.get("kind"),
        schedule.get("type"),
        raw.get("schedule_type"),
        raw.get("scheduleType"),
    )
    every_ms = _coalesce(
        schedule.get("everyMs"),
        schedule.get("every_ms"),
    )
    schedule_value = _coalesce(
        schedule.get("expr"),
        schedule.get("at"),
        _format_every_value(every_ms),
        schedule.get("value"),
        schedule.get("expression"),
        raw.get("schedule_value"),
        raw.get("scheduleValue"),
        raw.get("cron"),
        raw.get("every"),
        raw.get("at"),
    )
    schedule_label = _coalesce(
        schedule.get("label"),
        schedule.get("description"),
        raw.get("schedule_label"),
        raw.get("scheduleLabel"),
    )
    if schedule_type is None:
        if raw.get("cron") is not None:
            schedule_type = "cron"
        elif raw.get("every") is not None:
            schedule_type = "every"
        elif raw.get("at") is not None:
            schedule_type = "at"
    return (
        str(schedule_type) if schedule_type is not None else None,
        str(schedule_value) if schedule_value is not None else None,
        str(schedule_label) if schedule_label is not None else None,
    )


def _format_every_value(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        total_ms = int(value)
    except (TypeError, ValueError):
        return None
    if total_ms <= 0:
        return None
    units = (
        ("d", 86_400_000),
        ("h", 3_600_000),
        ("m", 60_000),
        ("s", 1_000),
    )
    for suffix, unit_ms in units:
        if total_ms % unit_ms == 0:
            return f"{total_ms // unit_ms}{suffix}"
    return f"{total_ms}ms"


def _parse_every_value(value: str | None) -> int | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if not normalized:
        return None
    units = {
        "ms": 1,
        "s": 1_000,
        "m": 60_000,
        "h": 3_600_000,
        "d": 86_400_000,
    }
    for suffix in ("ms", "s", "m", "h", "d"):
        if not normalized.endswith(suffix):
            continue
        number_part = normalized[: -len(suffix)].strip()
        if not number_part:
            return None
        try:
            quantity = float(number_part)
        except ValueError:
            return None
        return int(quantity * units[suffix])
    try:
        return int(normalized)
    except ValueError:
        return None


def _resolve_timezone(value: str | None) -> timezone | ZoneInfo:
    if not value:
        return timezone.utc
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError:
        return timezone.utc


def _replace_cron_aliases(expression: str, aliases: dict[str, int] | None) -> str:
    if not aliases:
        return expression
    normalized = expression.lower()
    for alias, value in aliases.items():
        normalized = re.sub(rf"\b{alias}\b", str(value), normalized)
    return normalized


def _parse_cron_field(
    expression: str,
    min_value: int,
    max_value: int,
    *,
    aliases: dict[str, int] | None = None,
    sunday_as_zero: bool = False,
) -> tuple[set[int], bool] | None:
    normalized = _replace_cron_aliases(expression.strip(), aliases)
    if not normalized:
        return None
    is_any = normalized in {"*", "?"}
    if is_any:
        return set(range(min_value, max_value + 1)), True

    values: set[int] = set()
    for part in normalized.split(","):
        token = part.strip()
        if not token:
            return None
        if "/" in token:
            base, step_text = token.split("/", 1)
            try:
                step = int(step_text)
            except ValueError:
                return None
            if step <= 0:
                return None
        else:
            base = token
            step = 1

        if base in {"*", "?"}:
            start, end = min_value, max_value
        elif "-" in base:
            start_text, end_text = base.split("-", 1)
            try:
                start = int(start_text)
                end = int(end_text)
            except ValueError:
                return None
        else:
            try:
                start = int(base)
            except ValueError:
                return None
            end = max_value if step > 1 and token != base else start

        if sunday_as_zero:
            if start == 7:
                start = 0
            if end == 7:
                end = 0
        if start < min_value or start > max_value:
            return None
        if end < min_value or end > max_value:
            return None

        if start == end:
            values.add(start)
            if step > 1:
                for value in range(start + step, max_value + 1, step):
                    values.add(0 if sunday_as_zero and value == 7 else value)
            continue

        if start > end:
            return None
        for value in range(start, end + 1, step):
            values.add(0 if sunday_as_zero and value == 7 else value)

    return values, False


def _cron_day_matches(
    dt_value: datetime,
    day_of_month_values: set[int],
    day_of_month_any: bool,
    day_of_week_values: set[int],
    day_of_week_any: bool,
) -> bool:
    month_day_match = dt_value.day in day_of_month_values
    weekday_match = ((dt_value.weekday() + 1) % 7) in day_of_week_values
    if day_of_month_any and day_of_week_any:
        return True
    if day_of_month_any:
        return weekday_match
    if day_of_week_any:
        return month_day_match
    return month_day_match or weekday_match


def _compute_next_run_at(job: OpenClawCronJob) -> datetime | None:
    if job.next_run_at is not None:
        return job.next_run_at
    if not job.schedule_type or not job.schedule_value:
        return None

    now_utc = datetime.now(timezone.utc)
    schedule_type = job.schedule_type.strip().lower()
    if schedule_type == "at":
        scheduled = _parse_datetime(job.schedule_value)
        if scheduled and scheduled > now_utc:
            return scheduled
        return None
    if schedule_type == "every":
        interval_ms = _parse_every_value(job.schedule_value)
        if interval_ms is None:
            return None
        interval = timedelta(milliseconds=interval_ms)
        anchor = job.last_run_at or job.updated_at or job.created_at or now_utc
        next_run = anchor + interval
        if next_run > now_utc:
            return next_run
        elapsed = now_utc - anchor
        steps = int(elapsed // interval) + 1
        return anchor + (interval * steps)
    if schedule_type != "cron":
        return None

    fields = job.schedule_value.split()
    if len(fields) != 5:
        return None

    minute_field = _parse_cron_field(fields[0], 0, 59)
    hour_field = _parse_cron_field(fields[1], 0, 23)
    day_field = _parse_cron_field(fields[2], 1, 31)
    month_field = _parse_cron_field(fields[3], 1, 12, aliases=_MONTH_ALIASES)
    weekday_field = _parse_cron_field(fields[4], 0, 6, aliases=_WEEKDAY_ALIASES, sunday_as_zero=True)
    if not all((minute_field, hour_field, day_field, month_field, weekday_field)):
        return None

    minute_values, _ = minute_field
    hour_values, _ = hour_field
    day_of_month_values, day_of_month_any = day_field
    month_values, _ = month_field
    day_of_week_values, day_of_week_any = weekday_field
    tzinfo = _resolve_timezone(job.timezone)
    candidate = now_utc.astimezone(tzinfo).replace(second=0, microsecond=0) + timedelta(minutes=1)
    search_limit = candidate + timedelta(days=400)

    while candidate <= search_limit:
        if candidate.month not in month_values:
            candidate = (candidate.replace(day=1, hour=0, minute=0) + timedelta(days=32)).replace(day=1)
            continue
        if not _cron_day_matches(
            candidate,
            day_of_month_values,
            day_of_month_any,
            day_of_week_values,
            day_of_week_any,
        ):
            candidate = (candidate + timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if candidate.hour not in hour_values:
            next_hour = next((value for value in sorted(hour_values) if value > candidate.hour), None)
            if next_hour is None:
                candidate = (candidate + timedelta(days=1)).replace(hour=min(hour_values), minute=0)
            else:
                candidate = candidate.replace(hour=next_hour, minute=0)
            continue
        if candidate.minute not in minute_values:
            next_minute = next((value for value in sorted(minute_values) if value > candidate.minute), None)
            if next_minute is None:
                next_hour = next((value for value in sorted(hour_values) if value > candidate.hour), None)
                if next_hour is None:
                    candidate = (candidate + timedelta(days=1)).replace(hour=min(hour_values), minute=min(minute_values))
                else:
                    candidate = candidate.replace(hour=next_hour, minute=min(minute_values))
            else:
                candidate = candidate.replace(minute=next_minute)
            continue
        return candidate.astimezone(timezone.utc)
    return None


def _run_recency_key(run: OpenClawCronRun) -> tuple[datetime, str]:
    timestamp = run.finished_at or run.started_at or run.triggered_at or datetime.min.replace(tzinfo=timezone.utc)
    return timestamp, run.id


def _enrich_jobs_with_runs(jobs: list[OpenClawCronJob], runs: list[OpenClawCronRun]) -> list[OpenClawCronJob]:
    latest_runs: dict[str, OpenClawCronRun] = {}
    for run in runs:
        if not run.job_id:
            continue
        existing = latest_runs.get(run.job_id)
        if existing is None or _run_recency_key(run) > _run_recency_key(existing):
            latest_runs[run.job_id] = run

    enriched: list[OpenClawCronJob] = []
    for job in jobs:
        data = job.model_dump()
        latest_run = latest_runs.get(job.id)
        if latest_run is not None:
            if data.get("last_run_status") in (None, ""):
                data["last_run_status"] = latest_run.status
            if data.get("last_run_at") is None:
                data["last_run_at"] = latest_run.finished_at or latest_run.started_at or latest_run.triggered_at
            if data.get("last_run_error") in (None, ""):
                data["last_run_error"] = latest_run.error_message
        if data.get("next_run_at") is None:
            data["next_run_at"] = _compute_next_run_at(job)
        enriched.append(OpenClawCronJob(**data))
    return enriched


def _normalize_job(raw_job: Any) -> OpenClawCronJob:
    raw = _as_dict(raw_job)
    last_run = _as_dict(_coalesce(raw.get("lastRun"), raw.get("last_run")))
    source = _as_dict(_coalesce(raw.get("source"), raw.get("metadata")))
    delivery = _as_dict(raw.get("delivery"))
    schedule = _as_dict(raw.get("schedule"))
    schedule_type, schedule_value, schedule_label = _normalize_schedule(raw)

    job_id = str(_coalesce(raw.get("id"), raw.get("jobId"), raw.get("job_id"), ""))
    name = str(
        _coalesce(
            raw.get("name"),
            raw.get("title"),
            raw.get("label"),
            job_id or "未命名任务",
        )
    )
    enabled = _normalize_bool(
        _coalesce(raw.get("enabled"), raw.get("isEnabled"), raw.get("active"))
    )
    paused = _normalize_bool(_coalesce(raw.get("paused"), raw.get("isPaused")))
    if paused is True:
        enabled = False
    elif paused is False and enabled is None:
        enabled = True

    return OpenClawCronJob(
        id=job_id or name,
        name=name,
        description=_coalesce(raw.get("description"), raw.get("prompt")),
        enabled=enabled,
        schedule_type=schedule_type,
        schedule_value=schedule_value,
        schedule_label=schedule_label,
        timezone=_coalesce(
            schedule.get("tz"),
            schedule.get("timezone"),
            schedule.get("timeZone"),
            raw.get("timezone"),
            raw.get("timeZone"),
            raw.get("tz"),
        ),
        next_run_at=_parse_datetime(
            _coalesce(raw.get("nextRunAt"), raw.get("next_run_at"), raw.get("nextRun"))
        ),
        last_run_at=_parse_datetime(
            _coalesce(
                last_run.get("finishedAt"),
                last_run.get("finished_at"),
                raw.get("lastRunAt"),
                raw.get("last_run_at"),
            )
        ),
        last_run_status=_coalesce(
            last_run.get("status"),
            raw.get("lastRunStatus"),
            raw.get("last_run_status"),
        ),
        last_run_error=_normalize_error_message(
            _coalesce(
                last_run.get("error"),
                last_run.get("errorMessage"),
                raw.get("lastRunError"),
                raw.get("last_run_error"),
            )
        ),
        session_target=_coalesce(
            raw.get("sessionTarget"),
            raw.get("session_target"),
            raw.get("session"),
        ),
        delivery_type=_coalesce(
            delivery.get("type"),
            raw.get("deliveryType"),
            raw.get("delivery_type"),
        ),
        source_session_key=_coalesce(
            raw.get("sourceSessionKey"),
            raw.get("source_session_key"),
            source.get("sessionKey"),
            source.get("sourceSessionKey"),
        ),
        source_session_id=_coalesce(
            raw.get("sourceSessionId"),
            raw.get("source_session_id"),
            source.get("sessionId"),
            source.get("sourceSessionId"),
        ),
        agent_id=_coalesce(
            raw.get("agentId"),
            raw.get("agent_id"),
            source.get("agentId"),
            source.get("agent_id"),
        ),
        created_at=_parse_datetime(_coalesce(raw.get("createdAt"), raw.get("created_at"))),
        updated_at=_parse_datetime(_coalesce(raw.get("updatedAt"), raw.get("updated_at"))),
        raw=raw,
    )


def _normalize_run(raw_run: Any) -> OpenClawCronRun:
    raw = _as_dict(raw_run)
    run_id = str(_coalesce(raw.get("id"), raw.get("runId"), raw.get("run_id"), ""))
    return OpenClawCronRun(
        id=run_id or "unknown-run",
        job_id=_coalesce(raw.get("jobId"), raw.get("job_id"), raw.get("cronJobId")),
        job_name=_coalesce(raw.get("jobName"), raw.get("job_name"), raw.get("name")),
        triggered_at=_parse_datetime(
            _coalesce(raw.get("triggeredAt"), raw.get("triggered_at"), raw.get("queuedAt"))
        ),
        started_at=_parse_datetime(_coalesce(raw.get("startedAt"), raw.get("started_at"))),
        finished_at=_parse_datetime(_coalesce(raw.get("finishedAt"), raw.get("finished_at"))),
        status=_coalesce(raw.get("status"), raw.get("state"), raw.get("result")),
        duration_ms=_coalesce(raw.get("durationMs"), raw.get("duration_ms")),
        delivery_status=_coalesce(
            raw.get("deliveryStatus"),
            raw.get("delivery_status"),
            _as_dict(raw.get("delivery")).get("status"),
        ),
        error_message=_normalize_error_message(
            _coalesce(raw.get("error"), raw.get("errorMessage"), raw.get("error_message"))
        ),
        source=_coalesce(raw.get("source"), raw.get("triggerSource"), raw.get("trigger_source")),
        raw=raw,
    )


def _merge_jobs(base: OpenClawCronJob, detail: OpenClawCronJob | None) -> OpenClawCronJob:
    if detail is None:
        return base
    data = base.model_dump()
    detail_data = detail.model_dump()
    for key, value in detail_data.items():
        if key == "raw":
            data[key] = {**value, **data[key]}
            continue
        if data.get(key) in (None, ""):
            data[key] = value
    return OpenClawCronJob(**data)


async def _require_instance(
    db: AsyncSession,
    instance_id: uuid.UUID,
    current_user: User,
):
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    if not bridge_pool.is_connected(str(instance.id)):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )
    return instance


async def _bridge_rpc(
    instance_id: uuid.UUID,
    method: str,
    params: dict[str, Any] | None = None,
    timeout: float = 20.0,
) -> Any:
    frame = {
        "type": "req",
        "id": f"cron-{uuid.uuid4().hex[:8]}",
        "method": method,
        "params": params or {},
    }
    response = await bridge_pool.send_and_wait(str(instance_id), frame, timeout=timeout)
    return _extract_result(response)


async def _fetch_job_detail(instance_id: uuid.UUID, job_id: str) -> OpenClawCronJob | None:
    jobs = await _list_jobs(instance_id)
    for job in jobs:
        if job.id == job_id:
            return job
    return None


async def _list_runs(
    instance_id: uuid.UUID,
    *,
    limit: int = 50,
    job_id: str | None = None,
) -> list[OpenClawCronRun]:
    params: dict[str, Any] = {"limit": limit}
    if job_id:
        params["jobId"] = job_id
    result = await _bridge_rpc(instance_id, "cron.runs", params)
    runs = _extract_items(result, ("runs", "items", "entries"))
    if not runs and isinstance(result, dict) and any(key in result for key in ("run", "data")):
        runs = [_coalesce(result.get("run"), result.get("data"))]
    return [_normalize_run(item) for item in runs]


async def _list_jobs(instance_id: uuid.UUID) -> list[OpenClawCronJob]:
    result = await _bridge_rpc(instance_id, "cron.list")
    jobs = [_normalize_job(item) for item in _extract_items(result, ("jobs", "items", "entries"))]
    if not jobs and isinstance(result, dict) and any(key in result for key in ("job", "data")):
        jobs = [_normalize_job(_coalesce(result.get("job"), result.get("data")))]
    if not jobs:
        return jobs

    runs: list[OpenClawCronRun] = []
    needs_run_backfill = any(job.last_run_status in (None, "") or job.last_run_at is None for job in jobs)
    if needs_run_backfill:
        try:
            runs = await _list_runs(instance_id, limit=min(max(len(jobs) * 5, 20), 200))
        except HTTPException:
            runs = []
    return _enrich_jobs_with_runs(jobs, runs)


def _build_update_patch(body: OpenClawCronJobUpdateRequest) -> dict[str, Any]:
    patch = dict(body.raw_patch)
    schedule = _as_dict(patch.get("schedule"))
    if body.timezone is not None:
        schedule["tz"] = body.timezone
    if body.name is not None:
        patch["name"] = body.name
    if body.description is not None:
        patch["description"] = body.description
    if body.enabled is not None:
        patch["enabled"] = body.enabled
    if body.session_target is not None:
        patch["sessionTarget"] = body.session_target
    if body.delivery is not None:
        patch["delivery"] = body.delivery
    if body.schedule_type is not None or body.schedule_value is not None:
        schedule_kind = str(body.schedule_type or schedule.get("kind") or schedule.get("type") or "").strip().lower() or None
        if schedule_kind is not None:
            schedule["kind"] = schedule_kind
        schedule.pop("type", None)
        schedule.pop("value", None)
        schedule.pop("expression", None)
        schedule.pop("expr", None)
        schedule.pop("at", None)
        schedule.pop("everyMs", None)
        schedule.pop("every_ms", None)
        if body.schedule_value is not None:
            if schedule_kind == "every":
                every_ms = _parse_every_value(body.schedule_value)
                if every_ms is not None:
                    schedule["everyMs"] = every_ms
            elif schedule_kind == "at":
                schedule["at"] = body.schedule_value
            else:
                schedule["expr"] = body.schedule_value
    if schedule:
        patch["schedule"] = schedule
    return patch


@router.get("/{instance_id}/cron/jobs", response_model=list[OpenClawCronJob])
async def list_openclaw_cron_jobs(
    instance_id: uuid.UUID,
    refresh_status: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    _ = refresh_status
    return await _list_jobs(instance_id)


@router.get("/{instance_id}/cron/jobs/{job_id}", response_model=OpenClawCronJob)
async def get_openclaw_cron_job(
    instance_id: uuid.UUID,
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    detail = await _fetch_job_detail(instance_id, job_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cron job not found")
    return detail


@router.patch("/{instance_id}/cron/jobs/{job_id}", response_model=OpenClawCronJob)
async def update_openclaw_cron_job(
    instance_id: uuid.UUID,
    job_id: str,
    body: OpenClawCronJobUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    patch = _build_update_patch(body)
    result = await _bridge_rpc(
        instance_id,
        "cron.update",
        {
            "jobId": job_id,
            "patch": patch,
        },
    )
    if result:
        if isinstance(result, dict) and any(key in result for key in ("job", "data", "result")):
            return _normalize_job(_coalesce(result.get("job"), result.get("data"), result.get("result")))
        if isinstance(result, dict):
            return _normalize_job(result)
    detail = await _fetch_job_detail(instance_id, job_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Cron job updated but refresh failed")
    return detail


@router.post("/{instance_id}/cron/jobs/{job_id}/run", response_model=OpenClawCronJobActionResponse)
async def run_openclaw_cron_job(
    instance_id: uuid.UUID,
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    result = await _bridge_rpc(
        instance_id,
        "cron.run",
        _job_ref_params(job_id, mode="force"),
    )
    raw = _as_dict(result)
    return OpenClawCronJobActionResponse(
        job_id=job_id,
        run_id=_coalesce(raw.get("runId"), raw.get("run_id"), raw.get("id")),
        detail=_coalesce(raw.get("message"), raw.get("status"), "Cron job triggered"),
        raw=raw,
    )


@router.delete("/{instance_id}/cron/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_openclaw_cron_job(
    instance_id: uuid.UUID,
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    await _bridge_rpc(
        instance_id,
        "cron.remove",
        _job_ref_params(job_id),
    )


@router.get("/{instance_id}/cron/runs", response_model=list[OpenClawCronRun])
async def list_openclaw_cron_runs(
    instance_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    job_id: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_instance(db, instance_id, current_user)
    return await _list_runs(instance_id, limit=limit, job_id=job_id)


@router.get("/{instance_id}/cron/jobs/{job_id}/runs", response_model=list[OpenClawCronRun])
async def list_openclaw_cron_job_runs(
    instance_id: uuid.UUID,
    job_id: str,
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_openclaw_cron_runs(
        instance_id=instance_id,
        limit=limit,
        job_id=job_id,
        db=db,
        current_user=current_user,
    )

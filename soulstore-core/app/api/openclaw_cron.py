"""OpenClaw cron relay API via bridge req/res."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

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
        schedule.get("type"),
        raw.get("schedule_type"),
        raw.get("scheduleType"),
    )
    schedule_value = _coalesce(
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


def _normalize_job(raw_job: Any) -> OpenClawCronJob:
    raw = _as_dict(raw_job)
    last_run = _as_dict(_coalesce(raw.get("lastRun"), raw.get("last_run")))
    source = _as_dict(_coalesce(raw.get("source"), raw.get("metadata")))
    delivery = _as_dict(raw.get("delivery"))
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
        timezone=_coalesce(raw.get("timezone"), raw.get("timeZone"), raw.get("tz")),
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
    try:
        result = await _bridge_rpc(
            instance_id,
            "cron.status",
            {"jobId": job_id, "job_id": job_id, "id": job_id},
            timeout=10.0,
        )
    except HTTPException:
        return None
    if isinstance(result, dict) and any(key in result for key in ("job", "data", "result")):
        payload = _coalesce(result.get("job"), result.get("data"), result.get("result"))
        return _normalize_job(payload)
    return _normalize_job(result)


def _build_update_patch(body: OpenClawCronJobUpdateRequest) -> dict[str, Any]:
    patch = dict(body.raw_patch)
    if body.name is not None:
        patch["name"] = body.name
    if body.description is not None:
        patch["description"] = body.description
    if body.enabled is not None:
        patch["enabled"] = body.enabled
    if body.timezone is not None:
        patch["timezone"] = body.timezone
    if body.session_target is not None:
        patch["sessionTarget"] = body.session_target
    if body.delivery is not None:
        patch["delivery"] = body.delivery
    if body.schedule_type is not None or body.schedule_value is not None:
        schedule = _as_dict(patch.get("schedule"))
        if body.schedule_type is not None:
            schedule["type"] = body.schedule_type
        if body.schedule_value is not None:
            schedule["value"] = body.schedule_value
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
    result = await _bridge_rpc(instance_id, "cron.list")
    jobs = [_normalize_job(item) for item in _extract_items(result, ("jobs", "items", "entries"))]
    if not jobs and isinstance(result, dict) and any(key in result for key in ("job", "data")):
        jobs = [_normalize_job(_coalesce(result.get("job"), result.get("data")))]
    if refresh_status and jobs:
        details = await asyncio.gather(
            *[_fetch_job_detail(instance_id, job.id) for job in jobs if job.id],
            return_exceptions=True,
        )
        detail_by_id = {
            detail.id: detail
            for detail in details
            if isinstance(detail, OpenClawCronJob) and detail.id
        }
        jobs = [_merge_jobs(job, detail_by_id.get(job.id)) for job in jobs]
    return jobs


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
        {"jobId": job_id, "job_id": job_id, "id": job_id, "patch": patch, **patch},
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
        {"jobId": job_id, "job_id": job_id, "id": job_id},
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
        {"jobId": job_id, "job_id": job_id, "id": job_id},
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
    params: dict[str, Any] = {"limit": limit}
    if job_id:
        params.update({"jobId": job_id, "job_id": job_id, "id": job_id})
    result = await _bridge_rpc(instance_id, "cron.runs", params)
    runs = _extract_items(result, ("runs", "items", "entries"))
    if not runs and isinstance(result, dict) and any(key in result for key in ("run", "data")):
        runs = [_coalesce(result.get("run"), result.get("data"))]
    return [_normalize_run(item) for item in runs]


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

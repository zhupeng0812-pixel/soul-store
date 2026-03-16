"""Pydantic schemas for OpenClaw cron management."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OpenClawCronJob(BaseModel):
    id: str
    name: str
    description: str | None = None
    enabled: bool | None = None
    schedule_type: str | None = None
    schedule_value: str | None = None
    schedule_label: str | None = None
    timezone: str | None = None
    next_run_at: datetime | None = None
    last_run_at: datetime | None = None
    last_run_status: str | None = None
    last_run_error: str | None = None
    session_target: str | None = None
    delivery_type: str | None = None
    source_session_key: str | None = None
    source_session_id: str | None = None
    agent_id: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class OpenClawCronRun(BaseModel):
    id: str
    job_id: str | None = None
    job_name: str | None = None
    triggered_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    status: str | None = None
    duration_ms: int | None = None
    delivery_status: str | None = None
    error_message: str | None = None
    source: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class OpenClawCronJobUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    schedule_type: str | None = None
    schedule_value: str | None = None
    timezone: str | None = None
    session_target: str | None = None
    delivery: dict[str, Any] | None = None
    raw_patch: dict[str, Any] = Field(default_factory=dict)


class OpenClawCronJobActionResponse(BaseModel):
    ok: bool = True
    job_id: str
    run_id: str | None = None
    detail: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

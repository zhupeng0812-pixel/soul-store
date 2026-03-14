from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import async_session
from app.models.department import Department
from app.models.dingtalk_sync_job import DingtalkSyncJob
from app.models.organization import Organization
from app.models.user import User
from app.services import dingtalk_service
from app.services.org_dingtalk_service import get_org_config_or_404
from app.services.user_service import (
    apply_dingtalk_user_profile,
    create_user_from_dingtalk,
    find_user_by_dingtalk_union_id,
    find_user_by_dingtalk_user_id,
)

ROOT_DEPT_ID = 1
SYNC_RUNNING_STATUSES = ("pending", "running")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _stage_label(stage: str) -> str:
    labels = {
        "pending": "等待开始",
        "preparing": "准备同步",
        "access_token": "获取应用令牌",
        "departments_fetch": "拉取部门树",
        "departments_sync": "写入部门结构",
        "users_fetch": "拉取成员信息",
        "users_sync": "写入成员信息",
        "finalizing": "整理同步结果",
        "finished": "同步完成",
        "failed": "同步失败",
    }
    return labels.get(stage, stage)


def _empty_samples() -> dict[str, list[dict]]:
    return {"created": [], "updated": [], "removed": []}


def _base_summary() -> dict:
    return {
        "stage": "pending",
        "stage_label": _stage_label("pending"),
        "progress_percent": 0,
        "timeline": [],
        "errors": [],
        "department_samples": _empty_samples(),
        "user_samples": _empty_samples(),
        "departments_created": 0,
        "departments_updated": 0,
        "departments_marked_removed": 0,
        "users_created": 0,
        "users_updated": 0,
        "users_marked_removed": 0,
        "departments_seen": 0,
        "users_seen": 0,
    }


def _ensure_summary(value: dict | None) -> dict:
    summary = _base_summary()
    if value:
        summary.update(value)
        if not isinstance(summary.get("timeline"), list):
            summary["timeline"] = []
        if not isinstance(summary.get("errors"), list):
            summary["errors"] = []
        for key in ("department_samples", "user_samples"):
            current = summary.get(key)
            if not isinstance(current, dict):
                summary[key] = _empty_samples()
                continue
            for sample_key in ("created", "updated", "removed"):
                if not isinstance(current.get(sample_key), list):
                    current[sample_key] = []
    return summary


def _append_timeline(summary: dict, title: str, message: str, *, level: str = "info") -> None:
    timeline = summary.setdefault("timeline", [])
    timeline.append(
        {
            "at": _utc_now().isoformat(),
            "level": level,
            "title": title,
            "message": message,
        }
    )
    if len(timeline) > 30:
        del timeline[:-30]


def _append_error(summary: dict, item: dict) -> None:
    errors = summary.setdefault("errors", [])
    errors.append(item)
    if len(errors) > 30:
        del errors[:-30]


def _append_sample(summary: dict, bucket: str, sample_type: str, item: dict, *, limit: int = 12) -> None:
    samples = summary.setdefault(bucket, _empty_samples())
    target = samples.setdefault(sample_type, [])
    if len(target) < limit:
        target.append(item)


def _set_stage(
    summary: dict,
    *,
    stage: str,
    progress_percent: int,
    message: str,
    level: str = "info",
) -> dict:
    summary["stage"] = stage
    summary["stage_label"] = _stage_label(stage)
    summary["progress_percent"] = progress_percent
    _append_timeline(summary, summary["stage_label"], message, level=level)
    return summary


async def _persist_job_summary(
    db: AsyncSession,
    job: DingtalkSyncJob,
    summary: dict,
    *,
    status_value: str | None = None,
    error_message: str | None = None,
) -> None:
    job.summary_json = summary
    if status_value is not None:
        job.status = status_value
    if error_message is not None:
        job.error_message = error_message
    await db.flush()


def _sample_name(record: dict, fallback: str) -> str:
    return (
        str(record.get("name") or record.get("nick") or record.get("dept_name") or fallback).strip()
        or fallback
    )


def _ext_str(data: dict, *keys: str) -> str:
    for key in keys:
        value = data.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


async def list_sync_jobs(
    db: AsyncSession,
    org_id: uuid.UUID,
    *,
    limit: int = 20,
) -> list[DingtalkSyncJob]:
    result = await db.execute(
        select(DingtalkSyncJob)
        .where(DingtalkSyncJob.org_id == org_id)
        .order_by(DingtalkSyncJob.created_at.desc())
        .limit(min(limit, 50))
    )
    return list(result.scalars().all())


async def get_sync_job(
    db: AsyncSession,
    org_id: uuid.UUID,
    job_id: uuid.UUID,
) -> DingtalkSyncJob | None:
    result = await db.execute(
        select(DingtalkSyncJob).where(
            DingtalkSyncJob.id == job_id,
            DingtalkSyncJob.org_id == org_id,
        )
    )
    return result.scalar_one_or_none()


async def _collect_departments(access_token: str, parent_dept_id: int = ROOT_DEPT_ID) -> list[dict]:
    items: list[dict] = []
    children = await dingtalk_service.list_department_children(access_token, parent_dept_id)
    for child in children:
        dept_id = _ext_str(child, "dept_id", "deptId", "id")
        if not dept_id:
            continue
        items.append(
            {
                "dept_id": dept_id,
                "name": child.get("name") or child.get("dept_name") or f"部门{dept_id}",
                "parent_dept_id": None if int(parent_dept_id) == ROOT_DEPT_ID else str(parent_dept_id),
                "sort_order": int(child.get("order") or child.get("sort") or 0),
            }
        )
        items.extend(await _collect_departments(access_token, int(dept_id)))
    return items


async def _sync_departments(
    db: AsyncSession,
    org_id: uuid.UUID,
    remote_departments: list[dict],
) -> tuple[dict[str, uuid.UUID], dict]:
    existing = (
        await db.execute(select(Department).where(Department.org_id == org_id))
    ).scalars().all()
    summary = _ensure_summary({})
    by_remote_id = {
        _ext_str(item.external_ids or {}, "dingtalk_dept_id"): item
        for item in existing
        if _ext_str(item.external_ids or {}, "dingtalk_dept_id")
    }
    local_id_map: dict[str, uuid.UUID] = {}
    created = 0
    updated = 0
    seen: set[str] = set()

    for remote in remote_departments:
        remote_id = remote["dept_id"]
        dept = by_remote_id.get(remote_id)
        parent_remote_id = remote.get("parent_dept_id")
        parent_local_id = local_id_map.get(parent_remote_id) if parent_remote_id else None
        if dept is None:
            dept = Department(
                org_id=org_id,
                name=remote["name"],
                parent_id=parent_local_id,
                sort_order=remote["sort_order"],
                external_ids={
                    "dingtalk_dept_id": remote_id,
                    "dingtalk_sync_status": "active",
                },
            )
            db.add(dept)
            await db.flush()
            created += 1
            _append_sample(
                summary,
                "department_samples",
                "created",
                {"name": remote["name"], "remote_id": remote_id},
            )
            by_remote_id[remote_id] = dept
        else:
            dept.name = remote["name"]
            dept.parent_id = parent_local_id
            dept.sort_order = remote["sort_order"]
            ext = dict(dept.external_ids or {})
            ext["dingtalk_dept_id"] = remote_id
            ext["dingtalk_sync_status"] = "active"
            dept.external_ids = ext
            updated += 1
            _append_sample(
                summary,
                "department_samples",
                "updated",
                {"name": remote["name"], "remote_id": remote_id},
            )
        local_id_map[remote_id] = dept.id
        seen.add(remote_id)

    removed = 0
    for remote_id, dept in by_remote_id.items():
        if remote_id in seen:
            continue
        ext = dict(dept.external_ids or {})
        ext["dingtalk_sync_status"] = "removed"
        dept.external_ids = ext
        removed += 1
        _append_sample(
            summary,
            "department_samples",
            "removed",
            {"name": dept.name, "remote_id": remote_id},
        )

    await db.flush()
    return local_id_map, {
        "department_samples": summary["department_samples"],
        "departments_created": created,
        "departments_updated": updated,
        "departments_marked_removed": removed,
    }


async def _collect_users(access_token: str, remote_departments: list[dict]) -> dict[str, dict]:
    users_by_id: dict[str, dict] = {}
    dept_ids_to_scan = [str(ROOT_DEPT_ID)]
    dept_ids_to_scan.extend(str(remote_dept["dept_id"]) for remote_dept in remote_departments)

    seen_dept_ids: set[str] = set()
    for dept_id in dept_ids_to_scan:
        if dept_id in seen_dept_ids:
            continue
        seen_dept_ids.add(dept_id)
        members = await dingtalk_service.list_department_users(access_token, dept_id)
        for member in members:
            user_id = _ext_str(member, "userid", "userId")
            if not user_id:
                continue
            if user_id not in users_by_id:
                detail = await dingtalk_service.get_user_by_userid(access_token, user_id)
                users_by_id[user_id] = {
                    "detail": detail or {},
                    "dept_ids": set(),
                }
            users_by_id[user_id]["dept_ids"].add(dept_id)
    return users_by_id


async def _sync_users(
    db: AsyncSession,
    org: Organization,
    users_by_remote_id: dict[str, dict],
    dept_local_id_map: dict[str, uuid.UUID],
) -> dict:
    summary = _ensure_summary({})
    created = 0
    updated = 0
    removed = 0
    errors: list[dict] = []

    existing_users = (
        await db.execute(select(User).where(User.org_id == org.id))
    ).scalars().all()
    seen_remote_ids: set[str] = set()

    for remote_user_id, payload in users_by_remote_id.items():
        seen_remote_ids.add(remote_user_id)
        detail = payload["detail"] or {}
        dept_ids = [dept_local_id_map[item] for item in payload["dept_ids"] if item in dept_local_id_map]
        union_id = _ext_str(detail, "unionid", "unionId")
        user = None
        if union_id:
            user = await find_user_by_dingtalk_union_id(db, union_id, org_id=org.id)
            if user is None:
                other = await find_user_by_dingtalk_union_id(db, union_id)
                if other and other.org_id != org.id:
                    error = {
                        "type": "cross_org_union_id_conflict",
                        "union_id": union_id,
                        "user_id": str(other.id),
                        "name": _sample_name(detail, remote_user_id),
                    }
                    errors.append(error)
                    _append_error(summary, error)
                    _append_timeline(
                        summary,
                        "跳过冲突成员",
                        f"成员 {_sample_name(detail, remote_user_id)} 已在其他组织绑定相同 unionId，已跳过。",
                        level="warning",
                    )
                    continue
        if user is None:
            user = await find_user_by_dingtalk_user_id(db, remote_user_id, org_id=org.id)

        detail_with_user_id = dict(detail)
        detail_with_user_id.setdefault("userId", remote_user_id)
        if user is None:
            user = await create_user_from_dingtalk(
                db,
                detail_with_user_id,
                org_id=org.id,
                department_ids=dept_ids,
                sync_status="active",
            )
            created += 1
            _append_sample(
                summary,
                "user_samples",
                "created",
                {"name": _sample_name(detail_with_user_id, remote_user_id), "remote_id": remote_user_id},
            )
        else:
            await apply_dingtalk_user_profile(
                db,
                user,
                detail_with_user_id,
                org_id=org.id,
                department_ids=dept_ids,
                sync_status="active",
            )
            updated += 1
            _append_sample(
                summary,
                "user_samples",
                "updated",
                {"name": _sample_name(detail_with_user_id, remote_user_id), "remote_id": remote_user_id},
            )

    for user in existing_users:
        ext = dict(user.external_ids or {})
        remote_user_id = _ext_str(ext, "dingtalk_user_id")
        union_id = _ext_str(ext, "dingtalk_union_id")
        if not remote_user_id and not union_id:
            continue
        if remote_user_id and remote_user_id in seen_remote_ids:
            continue
        ext["dingtalk_sync_status"] = "removed"
        user.external_ids = ext
        user.department_ids = []
        removed += 1
        _append_sample(
            summary,
            "user_samples",
            "removed",
            {"name": user.display_name or user.username, "remote_id": remote_user_id or union_id},
        )

    await db.flush()
    return {
        "user_samples": summary["user_samples"],
        "users_created": created,
        "users_updated": updated,
        "users_marked_removed": removed,
        "errors": errors,
    }


async def get_active_sync_job(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> DingtalkSyncJob | None:
    result = await db.execute(
        select(DingtalkSyncJob)
        .where(
            DingtalkSyncJob.org_id == org_id,
            DingtalkSyncJob.status.in_(SYNC_RUNNING_STATUSES),
        )
        .order_by(DingtalkSyncJob.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def enqueue_manual_sync(
    db: AsyncSession,
    org_id: uuid.UUID,
    *,
    started_by: uuid.UUID | None,
) -> DingtalkSyncJob:
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    existing_job = await get_active_sync_job(db, org_id)
    if existing_job is not None:
        return existing_job

    config = await get_org_config_or_404(db, org_id)
    if not config.enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该组织尚未启用钉钉配置",
        )

    job = DingtalkSyncJob(
        org_id=org_id,
        trigger_mode="manual",
        status="pending",
        started_by=started_by,
        started_at=None,
        summary_json=_set_stage(
            _ensure_summary({}),
            stage="pending",
            progress_percent=0,
            message="同步任务已创建，等待开始执行。",
        ),
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)
    return job


async def _run_sync_job(job_id: uuid.UUID) -> None:
    async with async_session() as db:
        job = (await db.execute(select(DingtalkSyncJob).where(DingtalkSyncJob.id == job_id))).scalar_one_or_none()
        if not job:
            return
        org = (await db.execute(select(Organization).where(Organization.id == job.org_id))).scalar_one_or_none()
        if not org:
            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="failed",
                progress_percent=100,
                message="同步失败：组织不存在。",
                level="error",
            )
            _append_error(summary, {"type": "organization_not_found", "detail": "Organization not found"})
            job.finished_at = _utc_now()
            await _persist_job_summary(db, job, summary, status_value="failed", error_message="Organization not found")
            await db.commit()
            return

        try:
            config = await get_org_config_or_404(db, org.id)
            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="preparing",
                progress_percent=5,
                message=f"开始同步组织「{org.name}」的钉钉通讯录。",
            )
            job.status = "running"
            job.started_at = _utc_now()
            job.error_message = None
            await _persist_job_summary(db, job, summary)
            await db.commit()

            if not config.enabled:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="该组织尚未启用钉钉配置",
                )

            from app.utils.crypto import decrypt_credential

            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="access_token",
                progress_percent=15,
                message="正在获取钉钉应用 access token。",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            token_data = await dingtalk_service.get_app_access_token(
                app_key=config.app_key,
                app_secret=decrypt_credential(config.app_secret_encrypted or ""),
            )
            access_token = token_data.get("accessToken") or token_data.get("access_token")
            if not access_token:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="钉钉未返回应用 access token",
                )

            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="departments_fetch",
                progress_percent=30,
                message="正在拉取钉钉部门树。",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            remote_departments = await _collect_departments(access_token, ROOT_DEPT_ID)
            summary = _ensure_summary(job.summary_json)
            summary["departments_seen"] = len(remote_departments)
            summary = _set_stage(
                summary,
                stage="departments_sync",
                progress_percent=50,
                message=f"已拉取 {len(remote_departments)} 个部门，开始写入本地结构。",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            dept_local_id_map, dept_summary = await _sync_departments(db, org.id, remote_departments)
            summary = _ensure_summary(job.summary_json)
            summary.update(dept_summary)
            summary = _set_stage(
                summary,
                stage="users_fetch",
                progress_percent=65,
                message="部门同步完成，开始拉取成员信息。",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            users_by_remote_id = await _collect_users(access_token, remote_departments)
            summary = _ensure_summary(job.summary_json)
            summary["users_seen"] = len(users_by_remote_id)
            summary = _set_stage(
                summary,
                stage="users_sync",
                progress_percent=82,
                message=f"已拉取 {len(users_by_remote_id)} 名成员，开始写入本地用户。",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            user_summary = await _sync_users(db, org, users_by_remote_id, dept_local_id_map)
            summary = _ensure_summary(job.summary_json)
            summary.update(user_summary)
            final_status = "success" if not user_summary["errors"] else "partial_success"
            summary = _set_stage(
                summary,
                stage="finalizing",
                progress_percent=95,
                message="正在整理同步结果并生成摘要。",
                level="warning" if final_status == "partial_success" else "info",
            )
            await _persist_job_summary(db, job, summary)
            await db.commit()

            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="finished",
                progress_percent=100,
                message="同步完成。",
                level="warning" if final_status == "partial_success" else "success",
            )
            job.finished_at = _utc_now()
            await _persist_job_summary(db, job, summary, status_value=final_status)
            await db.commit()
        except HTTPException as exc:
            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="failed",
                progress_percent=100,
                message=f"同步失败：{exc.detail}",
                level="error",
            )
            _append_error(summary, {"type": "http_error", "detail": str(exc.detail)})
            job.finished_at = _utc_now()
            await _persist_job_summary(db, job, summary, status_value="failed", error_message=str(exc.detail))
            await db.commit()
        except Exception as exc:  # pragma: no cover - defensive
            summary = _set_stage(
                _ensure_summary(job.summary_json),
                stage="failed",
                progress_percent=100,
                message=f"同步失败：{exc}",
                level="error",
            )
            _append_error(summary, {"type": "unexpected_error", "detail": str(exc)})
            job.finished_at = _utc_now()
            await _persist_job_summary(db, job, summary, status_value="failed", error_message=str(exc))
            await db.commit()


def schedule_sync_job(job_id: uuid.UUID) -> None:
    asyncio.create_task(_run_sync_job(job_id))


async def run_manual_sync(
    db: AsyncSession,
    org_id: uuid.UUID,
    *,
    started_by: uuid.UUID | None,
) -> DingtalkSyncJob:
    job = await enqueue_manual_sync(db, org_id, started_by=started_by)
    return job

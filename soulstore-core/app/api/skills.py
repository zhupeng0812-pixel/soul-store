"""Skills API - package/release/artifact/install lifecycle."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel as _BaseModel
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.chat import ChatMessage as _ChatMessage
from app.models.skill import InstanceSkill, Skill, SkillArtifact, SkillRelease, SkillReviewEvent
from app.models.user import User
from app.schemas.skill import (
    EnvReportRequest,
    InstanceSkillCatalogItem,
    InstanceSkillResponse,
    SkillArtifactResponse,
    SkillCreate,
    SkillInstallRequest,
    SkillListItem,
    SkillReleaseCreate,
    SkillReleaseResponse,
    SkillResponse,
    SkillReviewRequest,
    SkillSyncReportRequest,
    SkillUpdate,
    SkillUpdateRequest,
    validate_release_transition,
    validate_transition,
)
from app.services import openclaw_service as oc_svc
from app.services.bridge_connection_pool import bridge_pool
from app.services.skill_bundle_service import build_bundle_archive, validate_bundle_inputs
from app.services.skill_storage_service import (
    build_artifact_manifest,
    generate_download_url,
    open_local_artifact,
    store_skill_bundle,
)

router = APIRouter(tags=["skills"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_admin(user: User) -> bool:
    return user.type in ("superadmin", "admin")


def _require_admin(user: User) -> None:
    if not _is_admin(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")


def _check_edit_allowed(skill: Skill) -> None:
    if skill.status not in ("draft", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill in '{skill.status}' status cannot be edited",
        )


def _check_delete_allowed(skill: Skill) -> None:
    if skill.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in skills cannot be deleted",
        )
    if skill.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only 'draft' skills can be deleted",
        )


def _compatibility_from_skill(skill: Skill, instance) -> dict:
    available_bins = set(getattr(instance, "available_bins", []) or [])
    available_env = set(getattr(instance, "available_env", []) or [])
    platform_os = getattr(instance, "platform_os", "linux") or "linux"

    missing_bins = [b for b in (skill.requires_bins or []) if b not in available_bins]
    missing_env = [e for e in (skill.requires_env or []) if e not in available_env]
    os_mismatch = bool(skill.requires_os) and platform_os not in skill.requires_os
    return {
        "compatible": not (missing_bins or missing_env or os_mismatch),
        "missing_bins": missing_bins,
        "missing_env": missing_env,
        "os_mismatch": os_mismatch,
    }


def _check_compatibility(skill: Skill, instance) -> None:
    compatibility = _compatibility_from_skill(skill, instance)
    if not compatibility["compatible"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "依赖兼容性检查未通过",
                **compatibility,
            },
        )


async def _get_skill_or_404(
    db: AsyncSession, skill_id: uuid.UUID, *, with_releases: bool = False
) -> Skill:
    query = select(Skill).where(Skill.id == skill_id)
    query = query.execution_options(populate_existing=True)
    if with_releases:
        query = query.options(
            selectinload(Skill.latest_release).selectinload(SkillRelease.artifacts),
            selectinload(Skill.latest_approved_release).selectinload(SkillRelease.artifacts),
        )
    result = await db.execute(query)
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    return skill


async def _get_release_or_404(
    db: AsyncSession, release_id: uuid.UUID, *, with_artifacts: bool = True
) -> SkillRelease:
    query = select(SkillRelease).where(SkillRelease.id == release_id)
    query = query.execution_options(populate_existing=True)
    if with_artifacts:
        query = query.options(
            selectinload(SkillRelease.artifacts),
            selectinload(SkillRelease.skill),
        )
    result = await db.execute(query)
    release = result.scalar_one_or_none()
    if not release:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill release not found")
    return release


async def _get_artifact_or_404(db: AsyncSession, artifact_id: uuid.UUID) -> SkillArtifact:
    result = await db.execute(
        select(SkillArtifact)
        .options(selectinload(SkillArtifact.release).selectinload(SkillRelease.skill))
        .where(SkillArtifact.id == artifact_id)
    )
    artifact = result.scalar_one_or_none()
    if not artifact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill artifact not found")
    return artifact


def _artifact_to_response(artifact: SkillArtifact) -> SkillArtifactResponse:
    download_url = generate_download_url(artifact)
    download_path = None if download_url else f"/api/v1/skill-artifacts/{artifact.id}/download"
    return SkillArtifactResponse(
        id=artifact.id,
        release_id=artifact.release_id,
        artifact_type=artifact.artifact_type,
        storage_backend=artifact.storage_backend,
        oss_bucket=artifact.oss_bucket,
        oss_key=artifact.oss_key,
        sha256=artifact.sha256,
        size=artifact.size,
        compressed_size=artifact.compressed_size,
        content_type=artifact.content_type,
        install_required=artifact.install_required,
        lazy_download=artifact.lazy_download,
        artifact_manifest_json=artifact.artifact_manifest_json,
        created_at=artifact.created_at,
        download_url=download_url,
        download_path=download_path,
    )


def _release_to_response(release: SkillRelease) -> SkillReleaseResponse:
    artifacts = [_artifact_to_response(a) for a in (release.artifacts or [])]
    return SkillReleaseResponse(
        id=release.id,
        skill_id=release.skill_id,
        version=release.version,
        release_status=release.release_status,
        manifest_json=release.manifest_json or {},
        source_ref_json=release.source_ref_json or {},
        validation_summary=release.validation_summary or {},
        review_note=release.review_note,
        reviewed_by=release.reviewed_by,
        reviewed_at=release.reviewed_at,
        created_by=release.created_by,
        artifact_digest=release.artifact_digest,
        artifact_count=release.artifact_count,
        published_at=release.published_at,
        created_at=release.created_at,
        updated_at=release.updated_at,
        artifacts=artifacts,
    )


def _skill_to_response(skill: Skill) -> SkillResponse:
    latest_release = _release_to_response(skill.latest_release) if skill.latest_release else None
    latest_approved_release = (
        _release_to_response(skill.latest_approved_release)
        if skill.latest_approved_release
        else None
    )
    return SkillResponse(
        id=skill.id,
        slug=skill.slug,
        display_name=skill.display_name,
        description=skill.description,
        version=skill.version,
        author_id=skill.author_id,
        category=skill.category,
        tags=list(skill.tags or []),
        status=skill.status,
        source_type=skill.source_type,
        visibility=skill.visibility,
        skill_content=skill.skill_content,
        extra_files=skill.extra_files or {},
        requires_env=list(skill.requires_env or []),
        requires_bins=list(skill.requires_bins or []),
        requires_os=list(skill.requires_os or []),
        is_builtin=skill.is_builtin,
        review_note=skill.review_note,
        reviewed_by=skill.reviewed_by,
        reviewed_at=skill.reviewed_at,
        install_count=skill.install_count,
        latest_release_id=skill.latest_release_id,
        latest_approved_release_id=skill.latest_approved_release_id,
        latest_release=latest_release,
        latest_approved_release=latest_approved_release,
        created_at=skill.created_at,
        updated_at=skill.updated_at,
    )


def _create_review_event(
    *,
    release_id: uuid.UUID,
    action: str,
    actor_id: uuid.UUID | None,
    note: str | None = None,
    validation_summary: dict | None = None,
) -> SkillReviewEvent:
    return SkillReviewEvent(
        release_id=release_id,
        action=action,
        note=note,
        actor_id=actor_id,
        validation_summary=validation_summary or {},
    )


def _apply_skill_snapshot(skill: Skill, release: SkillRelease) -> None:
    manifest = release.manifest_json or {}
    requires = (manifest.get("requires") or {})
    skill.version = release.version
    skill.description = manifest.get("description") or skill.description
    skill.skill_content = release.skill_content_snapshot
    skill.extra_files = release.extra_files_snapshot or {}
    skill.requires_os = list(requires.get("os") or [])
    skill.requires_bins = list(requires.get("bins") or [])
    skill.requires_env = list(requires.get("env") or [])


async def _create_release_artifact(
    *,
    db: AsyncSession,
    skill: Skill,
    version: str,
    skill_content: str,
    extra_files: dict[str, str],
    requires_env: list[str],
    requires_bins: list[str],
    requires_os: list[str],
    created_by: uuid.UUID | None,
    release_status: str,
    source_ref_json: dict | None = None,
    reviewed_by: uuid.UUID | None = None,
    reviewed_at: datetime | None = None,
    review_note: str | None = None,
    published_at: datetime | None = None,
) -> SkillRelease:
    validation = validate_bundle_inputs(
        slug=skill.slug,
        version=version,
        skill_content=skill_content,
        extra_files=extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        source_type=skill.source_type,
    )
    bundle_bytes, validation = build_bundle_archive(
        skill_content=skill_content,
        validation=validation,
    )
    object_key, stored = store_skill_bundle(
        slug=skill.slug,
        version=version,
        artifact_type="main_bundle",
        body=bundle_bytes,
    )

    release = SkillRelease(
        skill_id=skill.id,
        version=version,
        release_status=release_status,
        manifest_json=validation.manifest,
        skill_content_snapshot=skill_content,
        extra_files_snapshot=validation.normalized_extra_files,
        source_ref_json=source_ref_json or {},
        validation_summary=validation.model_dump(),
        created_by=created_by,
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at,
        review_note=review_note,
        artifact_digest=validation.bundle_sha256,
        artifact_count=1,
        published_at=published_at,
    )
    artifact = SkillArtifact(
        artifact_type="main_bundle",
        storage_backend=stored.storage_backend,
        oss_bucket=stored.oss_bucket,
        oss_key=stored.oss_key,
        local_path=stored.local_path,
        sha256=stored.sha256,
        size=stored.size,
        compressed_size=stored.compressed_size,
        content_type=stored.content_type,
        install_required=True,
        lazy_download=False,
        artifact_manifest_json=build_artifact_manifest(
            object_key=object_key,
            validation_summary=validation.model_dump(),
            artifact_type="main_bundle",
        ),
    )
    release.artifacts.append(artifact)
    db.add(release)
    await db.flush()
    return release


async def _refresh_release_bundle(
    *,
    release: SkillRelease,
    skill: Skill,
    skill_content: str,
    extra_files: dict[str, str],
    requires_env: list[str],
    requires_bins: list[str],
    requires_os: list[str],
    source_ref_json: dict | None = None,
) -> SkillRelease:
    validation = validate_bundle_inputs(
        slug=skill.slug,
        version=release.version,
        skill_content=skill_content,
        extra_files=extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        source_type=skill.source_type,
    )
    bundle_bytes, validation = build_bundle_archive(
        skill_content=skill_content,
        validation=validation,
    )
    object_key, stored = store_skill_bundle(
        slug=skill.slug,
        version=release.version,
        artifact_type="main_bundle",
        body=bundle_bytes,
    )

    release.manifest_json = validation.manifest
    release.skill_content_snapshot = skill_content
    release.extra_files_snapshot = validation.normalized_extra_files
    release.source_ref_json = source_ref_json or release.source_ref_json or {}
    release.validation_summary = validation.model_dump()
    release.artifact_digest = validation.bundle_sha256
    release.artifact_count = 1
    release.updated_at = _now()

    if release.artifacts:
        artifact = release.artifacts[0]
        artifact.storage_backend = stored.storage_backend
        artifact.oss_bucket = stored.oss_bucket
        artifact.oss_key = stored.oss_key
        artifact.local_path = stored.local_path
        artifact.sha256 = stored.sha256
        artifact.size = stored.size
        artifact.compressed_size = stored.compressed_size
        artifact.content_type = stored.content_type
        artifact.artifact_manifest_json = build_artifact_manifest(
            object_key=object_key,
            validation_summary=validation.model_dump(),
            artifact_type="main_bundle",
        )
    else:
        release.artifacts.append(
            SkillArtifact(
                artifact_type="main_bundle",
                storage_backend=stored.storage_backend,
                oss_bucket=stored.oss_bucket,
                oss_key=stored.oss_key,
                local_path=stored.local_path,
                sha256=stored.sha256,
                size=stored.size,
                compressed_size=stored.compressed_size,
                content_type=stored.content_type,
                install_required=True,
                lazy_download=False,
                artifact_manifest_json=build_artifact_manifest(
                    object_key=object_key,
                    validation_summary=validation.model_dump(),
                    artifact_type="main_bundle",
                ),
            )
        )
    return release


async def _ensure_release_backfill(db: AsyncSession, skill: Skill) -> Skill:
    if skill.latest_release_id:
        return skill

    release_status = skill.status or "draft"
    release = await _create_release_artifact(
        db=db,
        skill=skill,
        version=skill.version,
        skill_content=skill.skill_content,
        extra_files=skill.extra_files or {},
        requires_env=list(skill.requires_env or []),
        requires_bins=list(skill.requires_bins or []),
        requires_os=list(skill.requires_os or []),
        created_by=skill.author_id,
        release_status=release_status,
        reviewed_by=skill.reviewed_by,
        reviewed_at=skill.reviewed_at,
        review_note=skill.review_note,
        published_at=skill.reviewed_at if release_status in ("approved", "deprecated") else None,
    )
    skill.latest_release_id = release.id
    if release_status in ("approved", "deprecated"):
        skill.latest_approved_release_id = release.id
    db.add(
        _create_review_event(
            release_id=release.id,
            action="backfill",
            actor_id=skill.author_id,
            note="Backfilled from legacy skill row",
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    return await _get_skill_or_404(db, skill.id, with_releases=True)


def _target_release_for_legacy_review(skill: Skill) -> SkillRelease | None:
    if skill.latest_release and skill.latest_release.release_status in {"draft", "pending_review", "rejected"}:
        return skill.latest_release
    if skill.latest_approved_release and skill.status in {"approved", "deprecated"}:
        return skill.latest_approved_release
    return skill.latest_release or skill.latest_approved_release


def _sync_skill_after_release_transition(skill: Skill, release: SkillRelease) -> None:
    if release.release_status == "approved":
        skill.latest_approved_release_id = release.id
        skill.status = "approved"
        skill.review_note = release.review_note
        skill.reviewed_by = release.reviewed_by
        skill.reviewed_at = release.reviewed_at
        _apply_skill_snapshot(skill, release)
    elif release.release_status == "deprecated":
        if skill.latest_approved_release_id == release.id:
            skill.status = "deprecated"
            skill.review_note = release.review_note
            skill.reviewed_by = release.reviewed_by
            skill.reviewed_at = release.reviewed_at
            _apply_skill_snapshot(skill, release)
    elif release.release_status in {"draft", "pending_review", "rejected"} and not skill.latest_approved_release_id:
        skill.status = release.release_status
        skill.review_note = release.review_note
        skill.reviewed_by = release.reviewed_by
        skill.reviewed_at = release.reviewed_at
        _apply_skill_snapshot(skill, release)


def _instance_skill_to_response(inst_skill: InstanceSkill) -> InstanceSkillResponse:
    release = _release_to_response(inst_skill.release) if inst_skill.release else None
    skill = SkillListItem.model_validate(inst_skill.skill) if inst_skill.skill else None
    return InstanceSkillResponse(
        id=inst_skill.id,
        instance_id=inst_skill.instance_id,
        skill_id=inst_skill.skill_id,
        release_id=inst_skill.release_id,
        enabled=inst_skill.enabled,
        config=inst_skill.config or {},
        install_state=inst_skill.install_state,
        runtime_status=inst_skill.runtime_status,
        last_synced_at=inst_skill.last_synced_at,
        last_error=inst_skill.last_error,
        installed_at=inst_skill.installed_at,
        updated_at=inst_skill.updated_at,
        skill=skill,
        release=release,
    )


def _instance_payload_for_bridge(inst_skill: InstanceSkill) -> dict:
    release = inst_skill.release
    if not release:
        raise HTTPException(status_code=500, detail="Installed skill release is missing")
    return {
        "type": "event",
        "event": "skill.install",
        "slug": inst_skill.skill.slug,
        "release_id": str(release.id),
        "version": release.version,
        "skill_content": release.skill_content_snapshot,
        "extra_files": release.extra_files_snapshot or {},
        "config": inst_skill.config or {},
    }


@router.get("/skills", response_model=list[SkillListItem])
async def list_skills(
    category: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    q: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Skill)
    if not _is_admin(current_user):
        query = query.where(Skill.status == "approved")
    elif status_filter:
        query = query.where(Skill.status == status_filter)
    if category:
        query = query.where(Skill.category == category)
    if q:
        query = query.where(
            or_(
                Skill.display_name.ilike(f"%{q}%"),
                Skill.description.ilike(f"%{q}%"),
                Skill.slug.ilike(f"%{q}%"),
            )
        )
    query = query.order_by(Skill.is_builtin.desc(), Skill.install_count.desc(), Skill.created_at.desc())
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    return [SkillListItem.model_validate(skill) for skill in result.scalars().all()]


@router.post("/skills", response_model=SkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(
    body: SkillCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.schemas.skill import parse_skill_md

    try:
        parsed = parse_skill_md(body.skill_content)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    slug = body.slug or parsed.get("slug")
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="slug is required (either in frontmatter 'name' field or request body)",
        )

    existing = await db.execute(select(Skill).where(Skill.slug == slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill with slug '{slug}' already exists",
        )

    description = body.description if body.description is not None else parsed.get("description")
    version = body.version or parsed.get("version", "0.1.0")
    requires_env = body.requires_env if body.requires_env is not None else parsed.get("requires_env", [])
    requires_bins = body.requires_bins if body.requires_bins is not None else parsed.get("requires_bins", [])
    requires_os = body.requires_os if body.requires_os is not None else parsed.get("requires_os", [])

    skill = Skill(
        slug=slug,
        display_name=body.display_name,
        description=description,
        version=version,
        author_id=current_user.id,
        category=body.category,
        tags=body.tags,
        status="draft",
        source_type=body.source_type,
        visibility=body.visibility,
        skill_content=body.skill_content,
        extra_files=body.extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        is_builtin=False,
    )
    db.add(skill)
    await db.flush()

    release = await _create_release_artifact(
        db=db,
        skill=skill,
        version=version,
        skill_content=body.skill_content,
        extra_files=body.extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        created_by=current_user.id,
        release_status="draft",
    )
    skill.latest_release_id = release.id
    db.add(
        _create_review_event(
            release_id=release.id,
            action="created",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    await db.refresh(skill)
    skill = await _get_skill_or_404(db, skill.id, with_releases=True)
    return _skill_to_response(skill)


@router.get("/skills/{skill_id}", response_model=SkillResponse)
async def get_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    if not _is_admin(current_user) and skill.status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    if not skill.latest_release_id:
        skill = await _ensure_release_backfill(db, skill)
        skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.put("/skills/{skill_id}", response_model=SkillResponse)
async def update_skill(
    skill_id: uuid.UUID,
    body: SkillUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.schemas.skill import parse_skill_md

    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)
    _check_edit_allowed(skill)

    release = _target_release_for_legacy_review(skill)
    if not release or release.release_status not in {"draft", "rejected"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Editable draft release not found")

    update_data = body.model_dump(exclude_none=True)
    if "display_name" in update_data:
        skill.display_name = update_data["display_name"]
    if "category" in update_data:
        skill.category = update_data["category"]
    if "tags" in update_data:
        skill.tags = update_data["tags"]
    if "visibility" in update_data:
        skill.visibility = update_data["visibility"]

    skill_content = update_data.get("skill_content", release.skill_content_snapshot)
    extra_files = update_data.get("extra_files", release.extra_files_snapshot or {})
    try:
        parsed = parse_skill_md(skill_content)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    description = update_data.get("description")
    if description is None:
        description = parsed.get("description") or skill.description
    version = update_data.get("version") or parsed.get("version") or release.version
    requires_env = update_data.get("requires_env")
    if requires_env is None:
        requires_env = parsed.get("requires_env", [])
    requires_bins = update_data.get("requires_bins")
    if requires_bins is None:
        requires_bins = parsed.get("requires_bins", [])
    requires_os = update_data.get("requires_os")
    if requires_os is None:
        requires_os = parsed.get("requires_os", [])

    if version != release.version:
        conflict = await db.execute(
            select(SkillRelease).where(
                SkillRelease.skill_id == skill.id,
                SkillRelease.version == version,
                SkillRelease.id != release.id,
            )
        )
        if conflict.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Release version '{version}' already exists",
            )
        release.version = version

    skill.description = description
    skill.skill_content = skill_content
    skill.extra_files = extra_files
    skill.requires_env = requires_env
    skill.requires_bins = requires_bins
    skill.requires_os = requires_os
    skill.version = release.version
    skill.updated_at = _now()

    await _refresh_release_bundle(
        release=release,
        skill=skill,
        skill_content=skill_content,
        extra_files=extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
    )
    await db.flush()
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id)
    _check_delete_allowed(skill)
    await db.delete(skill)


@router.get("/skills/{skill_id}/releases", response_model=list[SkillReleaseResponse])
async def list_skill_releases(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id)
    if not _is_admin(current_user) and skill.status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    await _ensure_release_backfill(db, skill)
    result = await db.execute(
        select(SkillRelease)
        .options(selectinload(SkillRelease.artifacts))
        .where(SkillRelease.skill_id == skill_id)
        .order_by(SkillRelease.created_at.desc())
    )
    releases = result.scalars().all()
    return [_release_to_response(release) for release in releases]


@router.post("/skills/{skill_id}/releases", response_model=SkillReleaseResponse, status_code=status.HTTP_201_CREATED)
async def create_skill_release(
    skill_id: uuid.UUID,
    body: SkillReleaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.schemas.skill import parse_skill_md

    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)

    try:
        parsed = parse_skill_md(body.skill_content)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    version = body.version or parsed.get("version")
    if not version:
        raise HTTPException(status_code=422, detail="version is required")
    existing = await db.execute(
        select(SkillRelease).where(SkillRelease.skill_id == skill.id, SkillRelease.version == version)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Release version '{version}' already exists",
        )

    description = body.description if body.description is not None else parsed.get("description") or skill.description
    requires_env = body.requires_env if body.requires_env is not None else parsed.get("requires_env", [])
    requires_bins = body.requires_bins if body.requires_bins is not None else parsed.get("requires_bins", [])
    requires_os = body.requires_os if body.requires_os is not None else parsed.get("requires_os", [])

    release = await _create_release_artifact(
        db=db,
        skill=skill,
        version=version,
        skill_content=body.skill_content,
        extra_files=body.extra_files,
        requires_env=requires_env,
        requires_bins=requires_bins,
        requires_os=requires_os,
        created_by=current_user.id,
        release_status="draft",
        source_ref_json=body.source_ref,
    )
    skill.latest_release_id = release.id
    if not skill.latest_approved_release_id:
        skill.description = description
        skill.status = "draft"
        _apply_skill_snapshot(skill, release)
    db.add(
        _create_review_event(
            release_id=release.id,
            action="created",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    release = await _get_release_or_404(db, release.id)
    return _release_to_response(release)


@router.post("/skills/{skill_id}/submit-review", response_model=SkillResponse)
async def submit_review(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)
    release = _target_release_for_legacy_review(skill)
    if not release:
        raise HTTPException(status_code=409, detail="Skill release not found")
    try:
        validate_release_transition(release.release_status, "pending_review")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    release.release_status = "pending_review"
    release.updated_at = _now()
    if not skill.latest_approved_release_id:
        skill.status = "pending_review"
        skill.updated_at = _now()
    db.add(
        _create_review_event(
            release_id=release.id,
            action="submit_review",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.post("/skill-releases/{release_id}/submit-review", response_model=SkillReleaseResponse)
async def submit_release_review(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    release = await _get_release_or_404(db, release_id)
    try:
        validate_release_transition(release.release_status, "pending_review")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    release.release_status = "pending_review"
    release.updated_at = _now()
    db.add(
        _create_review_event(
            release_id=release.id,
            action="submit_review",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    if release.skill and not release.skill.latest_approved_release_id:
        release.skill.status = "pending_review"
    await db.flush()
    release = await _get_release_or_404(db, release.id)
    return _release_to_response(release)


async def _review_release(
    *,
    release: SkillRelease,
    skill: Skill,
    body: SkillReviewRequest,
    current_user: User,
    db: AsyncSession,
) -> SkillRelease:
    _require_admin(current_user)
    target_status = "approved" if body.action == "approve" else "rejected"
    try:
        validate_release_transition(release.release_status, target_status)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    if body.action == "reject" and not body.note:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="reject requires a review note")

    release.release_status = target_status
    release.review_note = body.note
    release.reviewed_by = current_user.id
    release.reviewed_at = _now()
    release.updated_at = _now()
    if body.action == "approve":
        release.published_at = release.reviewed_at
        skill.latest_approved_release_id = release.id
        skill.latest_release_id = release.id
    _sync_skill_after_release_transition(skill, release)
    skill.updated_at = _now()
    db.add(
        _create_review_event(
            release_id=release.id,
            action=body.action,
            actor_id=current_user.id,
            note=body.note,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    return release


@router.post("/skills/{skill_id}/review", response_model=SkillResponse)
async def review_skill(
    skill_id: uuid.UUID,
    body: SkillReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)
    release = _target_release_for_legacy_review(skill)
    if not release:
        raise HTTPException(status_code=409, detail="Skill release not found")
    await _review_release(release=release, skill=skill, body=body, current_user=current_user, db=db)
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.post("/skill-releases/{release_id}/review", response_model=SkillReleaseResponse)
async def review_skill_release(
    release_id: uuid.UUID,
    body: SkillReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    release = await _get_release_or_404(db, release_id)
    await _review_release(release=release, skill=release.skill, body=body, current_user=current_user, db=db)
    release = await _get_release_or_404(db, release_id)
    return _release_to_response(release)


@router.post("/skills/{skill_id}/deprecate", response_model=SkillResponse)
async def deprecate_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)
    release = skill.latest_approved_release
    if not release:
        raise HTTPException(status_code=409, detail="Approved release not found")
    try:
        validate_release_transition(release.release_status, "deprecated")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    release.release_status = "deprecated"
    release.reviewed_by = current_user.id
    release.reviewed_at = _now()
    skill.status = "deprecated"
    skill.reviewed_by = current_user.id
    skill.reviewed_at = release.reviewed_at
    skill.updated_at = _now()
    db.add(
        _create_review_event(
            release_id=release.id,
            action="deprecate",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.post("/skills/{skill_id}/restore", response_model=SkillResponse)
async def restore_skill(
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_admin(current_user)
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    await _ensure_release_backfill(db, skill)
    release = skill.latest_approved_release
    if not release:
        raise HTTPException(status_code=409, detail="Approved release not found")
    try:
        validate_release_transition(release.release_status, "approved")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    release.release_status = "approved"
    release.reviewed_by = current_user.id
    release.reviewed_at = _now()
    release.published_at = release.reviewed_at
    skill.status = "approved"
    skill.reviewed_by = current_user.id
    skill.reviewed_at = release.reviewed_at
    _apply_skill_snapshot(skill, release)
    skill.updated_at = _now()
    db.add(
        _create_review_event(
            release_id=release.id,
            action="restore",
            actor_id=current_user.id,
            validation_summary=release.validation_summary,
        )
    )
    await db.flush()
    skill = await _get_skill_or_404(db, skill_id, with_releases=True)
    return _skill_to_response(skill)


@router.get("/skill-releases/{release_id}/artifacts", response_model=list[SkillArtifactResponse])
async def list_release_artifacts(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    release = await _get_release_or_404(db, release_id)
    skill = release.skill
    if not _is_admin(current_user) and release.release_status != "approved":
        raise HTTPException(status_code=404, detail="Skill release not found")
    if not _is_admin(current_user) and skill.status != "approved":
        raise HTTPException(status_code=404, detail="Skill release not found")
    return [_artifact_to_response(artifact) for artifact in release.artifacts]


@router.get("/skill-releases/{release_id}/artifact", response_model=SkillArtifactResponse)
async def get_primary_release_artifact(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    release = await _get_release_or_404(db, release_id)
    if not release.artifacts:
        raise HTTPException(status_code=404, detail="Skill release artifact not found")
    if not _is_admin(current_user) and release.release_status != "approved":
        raise HTTPException(status_code=404, detail="Skill release not found")
    return _artifact_to_response(release.artifacts[0])


@router.get("/skill-artifacts/{artifact_id}/download")
async def download_skill_artifact(
    artifact_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    artifact = await _get_artifact_or_404(db, artifact_id)
    release = artifact.release
    if not _is_admin(current_user) and release.release_status != "approved":
        raise HTTPException(status_code=404, detail="Skill artifact not found")
    if artifact.storage_backend == "aliyun_oss":
        download_url = generate_download_url(artifact)
        if not download_url:
            raise HTTPException(status_code=503, detail="Skill artifact download unavailable")
        return RedirectResponse(download_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
    local_path = open_local_artifact(artifact)
    return FileResponse(
        local_path,
        media_type=artifact.content_type or "application/octet-stream",
        filename=Path(local_path).name,
    )


@router.get("/instances/{instance_id}/skills", response_model=list[InstanceSkillResponse])
async def list_instance_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(InstanceSkill.instance_id == instance_id)
        .order_by(InstanceSkill.installed_at.desc())
    )
    return [_instance_skill_to_response(item) for item in result.scalars().all()]


@router.get("/instances/{instance_id}/skills/catalog", response_model=list[InstanceSkillCatalogItem])
async def list_instance_skill_catalog(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(Skill)
        .options(selectinload(Skill.latest_approved_release).selectinload(SkillRelease.artifacts))
        .where(Skill.status == "approved")
        .order_by(Skill.install_count.desc(), Skill.created_at.desc())
    )
    items: list[InstanceSkillCatalogItem] = []
    for skill in result.scalars().all():
        if not skill.latest_approved_release_id:
            await _ensure_release_backfill(db, skill)
            skill = await _get_skill_or_404(db, skill.id, with_releases=True)
        compatibility = _compatibility_from_skill(skill, instance)
        items.append(
            InstanceSkillCatalogItem(
                skill=SkillListItem.model_validate(skill),
                latest_approved_release=(
                    _release_to_response(skill.latest_approved_release)
                    if skill.latest_approved_release
                    else None
                ),
                **compatibility,
            )
        )
    return items


@router.post("/instances/{instance_id}/skills", response_model=InstanceSkillResponse, status_code=status.HTTP_201_CREATED)
async def install_skill(
    instance_id: uuid.UUID,
    body: SkillInstallRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    release: SkillRelease | None = None
    skill: Skill | None = None
    if body.release_id:
        release = await _get_release_or_404(db, body.release_id)
        skill = release.skill
        if release.release_status != "approved":
            raise HTTPException(status_code=409, detail="Only approved releases can be installed")
    else:
        skill = await _get_skill_or_404(db, body.skill_id)
        await _ensure_release_backfill(db, skill)
        release = skill.latest_approved_release or skill.latest_release
        if not release or release.release_status != "approved":
            raise HTTPException(status_code=409, detail="Only approved skills can be installed")

    _check_compatibility(skill, instance)

    existing = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == skill.id,
        )
    )
    inst_skill = existing.scalar_one_or_none()
    if inst_skill:
        changed = False
        if inst_skill.release_id != release.id:
            inst_skill.release_id = release.id
            inst_skill.install_state = "installed"
            inst_skill.runtime_status = "pending"
            inst_skill.last_error = None
            changed = True
        if body.config and inst_skill.config != body.config:
            inst_skill.config = body.config
            changed = True
        if changed:
            inst_skill.updated_at = _now()
            await db.flush()
        inst_skill = (
            await db.execute(
                select(InstanceSkill)
                .options(
                    selectinload(InstanceSkill.skill),
                    selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
                )
                .where(InstanceSkill.id == inst_skill.id)
            )
        ).scalar_one()
        return _instance_skill_to_response(inst_skill)

    inst_skill = InstanceSkill(
        instance_id=instance_id,
        skill_id=skill.id,
        release_id=release.id,
        config=body.config,
        enabled=True,
        install_state="installed",
        runtime_status="pending",
    )
    db.add(inst_skill)
    await db.execute(update(Skill).where(Skill.id == skill.id).values(install_count=Skill.install_count + 1))
    await db.flush()

    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        inst_skill = (
            await db.execute(
                select(InstanceSkill)
                .options(
                    selectinload(InstanceSkill.skill),
                    selectinload(InstanceSkill.release),
                )
                .where(InstanceSkill.id == inst_skill.id)
            )
        ).scalar_one()
        await bridge_pool.send_to_instance(instance_id_str, _instance_payload_for_bridge(inst_skill))

    inst_skill = (
        await db.execute(
            select(InstanceSkill)
            .options(
                selectinload(InstanceSkill.skill),
                selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
            )
            .where(InstanceSkill.id == inst_skill.id)
        )
    ).scalar_one()
    return _instance_skill_to_response(inst_skill)


@router.delete("/instances/{instance_id}/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def uninstall_skill(
    instance_id: uuid.UUID,
    skill_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill)
        .options(selectinload(InstanceSkill.skill))
        .where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == skill_id,
        )
    )
    inst_skill = result.scalar_one_or_none()
    if not inst_skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not installed")

    skill = inst_skill.skill or await _get_skill_or_404(db, skill_id)
    if skill.is_builtin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Built-in skills cannot be uninstalled",
        )

    await db.delete(inst_skill)
    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(
            instance_id_str,
            {
                "type": "event",
                "event": "skill.uninstall",
                "slug": skill.slug,
            },
        )


@router.patch("/instances/{instance_id}/skills/{skill_id}", response_model=InstanceSkillResponse)
async def update_instance_skill(
    instance_id: uuid.UUID,
    skill_id: uuid.UUID,
    body: SkillUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(
            InstanceSkill.instance_id == instance_id,
            InstanceSkill.skill_id == skill_id,
        )
    )
    inst_skill = result.scalar_one_or_none()
    if not inst_skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not installed")

    if body.enabled is not None:
        inst_skill.enabled = body.enabled
        inst_skill.runtime_status = "disabled" if not body.enabled else inst_skill.runtime_status
    if body.config is not None:
        inst_skill.config = body.config
    inst_skill.updated_at = _now()
    await db.flush()

    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(
            instance_id_str,
            {
                "type": "event",
                "event": "skill.config",
                "slug": inst_skill.skill.slug,
                "release_id": str(inst_skill.release_id) if inst_skill.release_id else None,
                "enabled": inst_skill.enabled,
                "config": inst_skill.config,
            },
        )

    return _instance_skill_to_response(inst_skill)


@router.get("/instances/{instance_id}/skills/effective", response_model=list[InstanceSkillResponse])
async def get_effective_instance_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_instance_skills(instance_id=instance_id, db=db, current_user=current_user)


@router.post("/instances/{instance_id}/skills/sync-report", response_model=InstanceSkillResponse)
async def report_instance_skill_sync(
    instance_id: uuid.UUID,
    body: SkillSyncReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    query = (
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release).selectinload(SkillRelease.artifacts),
        )
        .where(InstanceSkill.instance_id == instance_id)
    )
    if body.install_id:
        query = query.where(InstanceSkill.id == body.install_id)
    elif body.skill_id:
        query = query.where(InstanceSkill.skill_id == body.skill_id)
    else:
        raise HTTPException(status_code=422, detail="install_id or skill_id is required")

    result = await db.execute(query)
    inst_skill = result.scalar_one_or_none()
    if not inst_skill:
        raise HTTPException(status_code=404, detail="Installed skill not found")

    inst_skill.runtime_status = body.runtime_status
    inst_skill.last_error = body.last_error
    inst_skill.last_synced_at = body.synced_at or _now()
    if body.runtime_status == "synced":
        inst_skill.install_state = "installed"
    elif body.runtime_status == "failed":
        inst_skill.install_state = "failed"
    inst_skill.updated_at = _now()
    await db.flush()
    return _instance_skill_to_response(inst_skill)


@router.post("/instances/{instance_id}/env-report", status_code=status.HTTP_204_NO_CONTENT)
async def env_report(
    instance_id: uuid.UUID,
    body: EnvReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance.available_bins = body.available_bins
    instance.available_env = body.available_env
    instance.platform_os = body.platform_os
    await db.flush()


@router.post("/instances/{instance_id}/refresh-env", status_code=status.HTTP_204_NO_CONTENT)
async def refresh_env(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        await bridge_pool.send_to_instance(
            instance_id_str,
            {
                "type": "event",
                "event": "env.refresh",
            },
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )


class InstanceResourceStats(_BaseModel):
    instance_id: uuid.UUID
    bridge_connected: bool
    deploy_status: str
    soul_agent_status: str | None = None
    soul_agent_last_sync: datetime | None = None
    available_bins: list[str]
    available_env: list[str]
    platform_os: str
    skill_count: int
    enabled_skill_count: int
    model_provider: str | None = None
    model_name: str | None = None
    last_message_at: datetime | None = None
    message_count: int = 0
    collected_at: datetime


@router.get("/instances/{instance_id}/stats", response_model=InstanceResourceStats)
async def get_instance_stats(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    skills_result = await db.execute(
        select(InstanceSkill).where(InstanceSkill.instance_id == instance_id)
    )
    inst_skills = skills_result.scalars().all()

    chat_result = await db.execute(
        select(
            func.max(_ChatMessage.created_at),
            func.count(_ChatMessage.id),
        ).where(_ChatMessage.instance_id == instance_id)
    )
    last_message_at, message_count = chat_result.one()

    return InstanceResourceStats(
        instance_id=instance.id,
        bridge_connected=instance.bridge_connected,
        deploy_status=instance.deploy_status,
        soul_agent_status=instance.soul_agent_status,
        soul_agent_last_sync=instance.soul_agent_last_sync,
        available_bins=list(instance.available_bins or []),
        available_env=list(instance.available_env or []),
        platform_os=instance.platform_os,
        skill_count=len(inst_skills),
        enabled_skill_count=sum(1 for s in inst_skills if s.enabled),
        model_provider=instance.model_provider,
        model_name=instance.model_name,
        last_message_at=last_message_at,
        message_count=int(message_count or 0),
        collected_at=_now(),
    )

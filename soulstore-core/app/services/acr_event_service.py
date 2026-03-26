from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.openclaw_image import OpenClawImage
from app.schemas.openclaw_image import OpenClawImageCreate, OpenClawImageUpdate
from app.services import openclaw_image_service as image_svc
from app.utils.acr_registry import preferred_public_registry_host

logger = logging.getLogger(__name__)

SUPPORTED_EVENT_TYPES = {
    "cr:Artifact:BuildCompleted",
    "cr:Artifact:PushCompleted",
}
AUTO_NOTE_PREFIX = "[auto-managed:acr]"
OPENCLAW_RUNTIME_REPO_PATTERN = re.compile(r"^openclaw-runtime-[A-Za-z0-9._-]+$")


@dataclass(slots=True)
class ACRArtifactEvent:
    event_type: str
    namespace: str
    repo_name: str
    tag: str
    region_id: str | None
    build_status: str | None
    digest: str | None
    instance_id: str | None
    raw: dict[str, Any]


def ensure_acr_ingest_enabled() -> None:
    if not settings.acr_openclaw_registry_host.strip():
        raise RuntimeError("ACR OpenClaw registry host is not configured")


def parse_acr_artifact_event(payload: dict[str, Any]) -> ACRArtifactEvent | None:
    event_type = str(payload.get("type") or "").strip()
    if event_type not in SUPPORTED_EVENT_TYPES:
        return None

    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("ACR event payload missing data object")

    namespace = str(data.get("RepoNamespaceName") or "").strip()
    repo_name = str(data.get("RepoName") or "").strip()
    tag = str(data.get("Tag") or "").strip()
    if not namespace or not repo_name or not tag:
        raise ValueError("ACR event payload missing namespace, repo name or tag")

    return ACRArtifactEvent(
        event_type=event_type,
        namespace=namespace,
        repo_name=repo_name,
        tag=tag,
        region_id=_clean_optional(data.get("RegionId")),
        build_status=_clean_optional(data.get("BuildStatus") or data.get("Result")),
        digest=_clean_optional(data.get("Digest")),
        instance_id=_clean_optional(data.get("InstanceId")),
        raw=payload,
    )


async def ingest_event(
    db: AsyncSession,
    payload: dict[str, Any],
) -> dict[str, Any]:
    ensure_acr_ingest_enabled()
    event = parse_acr_artifact_event(payload)
    if event is None:
        return {"status": "ignored", "reason": "unsupported_event_type"}

    expected_namespace = settings.acr_openclaw_registry_namespace.strip()
    if expected_namespace and event.namespace != expected_namespace:
        return {
            "status": "ignored",
            "reason": "namespace_mismatch",
            "namespace": event.namespace,
        }

    if not OPENCLAW_RUNTIME_REPO_PATTERN.fullmatch(event.repo_name):
        return {
            "status": "ignored",
            "reason": "unsupported_repo",
            "repo_name": event.repo_name,
        }

    normalized_status = (event.build_status or "").strip().upper()
    if event.event_type == "cr:Artifact:BuildCompleted" and normalized_status != "SUCCESS":
        return {
            "status": "ignored",
            "reason": "build_not_success",
            "build_status": normalized_status or None,
        }

    image_name = f"{event.repo_name}:{event.tag}"
    image_ref = _build_image_ref(event)
    note = _build_note(event)

    result = await db.execute(
        select(OpenClawImage)
        .where(
            OpenClawImage.org_id.is_(None),
            OpenClawImage.name == image_name,
        )
        .limit(1)
    )
    existing = result.scalar_one_or_none()

    if existing is None:
        image = await image_svc.create_image(
            db,
            OpenClawImageCreate(
                name=image_name,
                source_type="registry",
                image_ref=image_ref,
                note=note,
                enabled=True,
            ),
            org_id=None,
            uploaded_by=None,
        )
        logger.info(
            "acr event registered openclaw image name=%s ref=%s type=%s",
            image.name,
            image.image_ref,
            event.event_type,
        )
        return {
            "status": "registered",
            "image_id": str(image.id),
            "name": image.name,
            "image_ref": image.image_ref,
        }

    updated = await image_svc.update_image(
        db,
        existing,
        OpenClawImageUpdate(
            source_type="registry",
            image_ref=image_ref,
            note=note,
            enabled=True,
        ),
        uploaded_by=None,
    )
    logger.info(
        "acr event updated openclaw image name=%s ref=%s type=%s",
        updated.name,
        updated.image_ref,
        event.event_type,
    )
    return {
        "status": "updated",
        "image_id": str(updated.id),
        "name": updated.name,
        "image_ref": updated.image_ref,
    }


def _build_image_ref(event: ACRArtifactEvent) -> str:
    registry_host = preferred_public_registry_host(settings.acr_openclaw_registry_host)
    repository = f"{registry_host}/{event.namespace}/{event.repo_name}"
    digest = _normalize_digest(event.digest)
    if event.event_type == "cr:Artifact:PushCompleted" and digest:
        return f"{repository}@{digest}"
    return f"{repository}:{event.tag}"


def _build_note(event: ACRArtifactEvent) -> str:
    parts = [
        AUTO_NOTE_PREFIX,
        f"event={event.event_type}",
        f"repo={event.namespace}/{event.repo_name}",
        f"tag={event.tag}",
    ]
    if event.digest:
        parts.append(f"digest={_normalize_digest(event.digest) or event.digest}")
    if event.build_status:
        parts.append(f"status={event.build_status}")
    if event.region_id:
        parts.append(f"region={event.region_id}")
    if event.instance_id:
        parts.append(f"instance={event.instance_id}")
    return " ".join(parts)


def _normalize_digest(value: str | None) -> str | None:
    digest = _clean_optional(value)
    if not digest:
        return None
    if digest.startswith("sha256:"):
        return digest
    return f"sha256:{digest}"


def _clean_optional(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None

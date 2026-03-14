import hashlib
import os
import tempfile
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.config import settings


@dataclass(slots=True)
class StoredSkillArtifact:
    storage_backend: str
    oss_bucket: str | None
    oss_key: str | None
    local_path: str | None
    sha256: str
    size: int
    compressed_size: int
    content_type: str | None


def _local_root() -> Path:
    root = Path(settings.skill_artifact_storage_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_local_artifact_path(stored_path: str) -> Path:
    root = _local_root()
    target = (root / stored_path).resolve()
    if target != root and root not in target.parents:
        raise ValueError("invalid skill artifact local path")
    return target


def _build_object_key(*, slug: str, version: str, artifact_type: str) -> str:
    suffix_map = {
        "main_bundle": "main-bundle.zip",
        "docs_pack": "docs-pack.zip",
    }
    suffix = suffix_map.get(artifact_type, f"{artifact_type}.zip")
    return f"skills/releases/{quote(slug, safe='-_.~')}/{quote(version, safe='-_.~')}/{suffix}"


def _create_oss_client(use_public_endpoint: bool = False):
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover - exercised only when OSS enabled
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    cfg = oss.config.load_default()
    cfg.region = settings.skill_oss_region
    cfg.signature_version = "v4"

    if settings.skill_oss_access_key_id and settings.skill_oss_access_key_secret:
        cfg.credentials_provider = oss.credentials.StaticCredentialsProvider(
            access_key_id=settings.skill_oss_access_key_id,
            access_key_secret=settings.skill_oss_access_key_secret,
        )

    if use_public_endpoint and settings.skill_oss_public_cname_endpoint:
        cfg.endpoint = settings.skill_oss_public_cname_endpoint
        cfg.use_cname = True
    elif settings.skill_oss_use_internal_endpoint and settings.skill_oss_internal_endpoint:
        cfg.endpoint = settings.skill_oss_internal_endpoint
    elif settings.skill_oss_public_cname_endpoint:
        cfg.endpoint = settings.skill_oss_public_cname_endpoint
        cfg.use_cname = True

    return oss.Client(cfg)


def _store_local_bytes(object_key: str, body: bytes, content_type: str | None) -> StoredSkillArtifact:
    root = _local_root()
    target = resolve_local_artifact_path(object_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return StoredSkillArtifact(
        storage_backend="local",
        oss_bucket=None,
        oss_key=None,
        local_path=str(target.relative_to(root)),
        sha256=hashlib.sha256(body).hexdigest(),
        size=len(body),
        compressed_size=len(body),
        content_type=content_type,
    )


def _store_oss_bytes(object_key: str, body: bytes, content_type: str | None) -> StoredSkillArtifact:
    bucket = settings.skill_oss_bucket_release
    if not (settings.skill_oss_enabled and settings.skill_oss_region and bucket):
        raise RuntimeError("OSS storage is not fully configured")

    client = _create_oss_client(use_public_endpoint=False)
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(body)
        tmp_path = tmp.name
    try:
        request = oss.PutObjectRequest(bucket=bucket, key=object_key)
        if content_type:
            request.content_type = content_type
        uploader = client.uploader(
            part_size=settings.skill_oss_upload_part_size_mb * 1024 * 1024,
            parallel_num=settings.skill_oss_upload_concurrency,
        )
        uploader.upload_file(request, tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass

    return StoredSkillArtifact(
        storage_backend="aliyun_oss",
        oss_bucket=bucket,
        oss_key=object_key,
        local_path=None,
        sha256=hashlib.sha256(body).hexdigest(),
        size=len(body),
        compressed_size=len(body),
        content_type=content_type,
    )


def store_skill_bundle(
    *,
    slug: str,
    version: str,
    artifact_type: str,
    body: bytes,
    content_type: str = "application/zip",
) -> tuple[str, StoredSkillArtifact]:
    object_key = _build_object_key(slug=slug, version=version, artifact_type=artifact_type)
    if settings.skill_oss_enabled:
        return object_key, _store_oss_bytes(object_key, body, content_type)
    return object_key, _store_local_bytes(object_key, body, content_type)


def generate_download_url(artifact) -> str | None:
    if artifact.storage_backend != "aliyun_oss" or not artifact.oss_key or not artifact.oss_bucket:
        return None

    client = _create_oss_client(use_public_endpoint=True)
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    request = oss.GetObjectRequest(bucket=artifact.oss_bucket, key=artifact.oss_key)
    result = client.presign(
        request,
        expires=timedelta(seconds=settings.skill_download_presign_ttl_seconds),
        method="GET",
    )
    return result.url


def open_local_artifact(artifact) -> Path:
    if artifact.storage_backend != "local" or not artifact.local_path:
        raise ValueError("artifact is not stored locally")
    return resolve_local_artifact_path(artifact.local_path)


def build_artifact_manifest(
    *,
    object_key: str,
    validation_summary: dict[str, Any],
    artifact_type: str,
) -> dict[str, Any]:
    return {
        "artifact_type": artifact_type,
        "object_key": object_key,
        "validation_summary": validation_summary,
    }

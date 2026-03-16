import hashlib
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import UploadFile

from app.config import settings

CHUNK_SIZE = 1024 * 1024


@dataclass(slots=True)
class StoredClientReleaseAsset:
    storage_backend: str
    oss_bucket: str | None
    oss_key: str | None
    local_path: str | None
    sha256: str
    size: int
    content_type: str | None
    original_file_name: str


def _storage_backend() -> str:
    backend = (settings.client_release_storage_backend or "oss").strip().lower()
    if backend not in {"oss", "local"}:
        raise RuntimeError("client release storage backend must be 'oss' or 'local'")
    return backend


def _local_root() -> Path:
    root = Path(settings.client_release_storage_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_local_asset_path(stored_path: str) -> Path:
    root = _local_root()
    target = (root / stored_path).resolve()
    if target != root and root not in target.parents:
        raise ValueError("invalid client release local path")
    return target


def _sanitize_filename(filename: str | None) -> str:
    raw_name = Path(filename or "client-release.bin").name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip(".-") or "client-release.bin"
    return safe_name


def sanitize_upload_filename(filename: str | None) -> str:
    return _sanitize_filename(filename)


def _build_object_key(
    *,
    product: str,
    version: str,
    platform: str,
    asset_id: uuid.UUID,
    filename: str,
) -> str:
    return (
        f"{quote(product, safe='-_.~')}/"
        f"{quote(version, safe='-_.~')}/"
        f"{quote(platform, safe='-_.~')}/"
        f"{asset_id.hex}-{quote(filename, safe='-_.~')}"
    )


def _resolve_region() -> str:
    return settings.client_release_oss_region or settings.skill_oss_region


def _resolve_bucket() -> str:
    return settings.client_release_oss_bucket_release or settings.skill_oss_bucket_release


def _resolve_internal_endpoint() -> str:
    return settings.client_release_oss_internal_endpoint or settings.skill_oss_internal_endpoint


def _resolve_public_endpoint() -> str:
    return settings.client_release_oss_public_cname_endpoint or settings.skill_oss_public_cname_endpoint


def _resolve_access_key_id() -> str:
    return settings.client_release_oss_access_key_id or settings.skill_oss_access_key_id


def _resolve_access_key_secret() -> str:
    return settings.client_release_oss_access_key_secret or settings.skill_oss_access_key_secret


def _resolve_use_internal_endpoint() -> bool:
    return settings.client_release_oss_use_internal_endpoint


def _resolve_part_size_mb() -> int:
    return settings.client_release_oss_upload_part_size_mb or settings.skill_oss_upload_part_size_mb


def _resolve_upload_concurrency() -> int:
    return settings.client_release_oss_upload_concurrency or settings.skill_oss_upload_concurrency


def _missing_oss_config_error(kind: str) -> RuntimeError:
    client_key = f"SOULSTORE_CLIENT_RELEASE_OSS_{kind}"
    skill_key = f"SOULSTORE_SKILL_OSS_{kind}"
    return RuntimeError(
        f"client release OSS {kind.lower()} is not configured; set {client_key} or reuse {skill_key}"
    )


def _create_oss_client(use_public_endpoint: bool = False):
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover - exercised only when OSS enabled
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    region = _resolve_region()
    if not region:
        raise _missing_oss_config_error("REGION")

    cfg = oss.config.load_default()
    cfg.region = region
    cfg.signature_version = "v4"

    access_key_id = _resolve_access_key_id()
    access_key_secret = _resolve_access_key_secret()
    if access_key_id and access_key_secret:
        cfg.credentials_provider = oss.credentials.StaticCredentialsProvider(
            access_key_id=access_key_id,
            access_key_secret=access_key_secret,
        )

    public_endpoint = _resolve_public_endpoint()
    internal_endpoint = _resolve_internal_endpoint()
    if use_public_endpoint and public_endpoint:
        cfg.endpoint = public_endpoint
        cfg.use_cname = True
    elif _resolve_use_internal_endpoint() and internal_endpoint:
        cfg.endpoint = internal_endpoint
    elif public_endpoint:
        cfg.endpoint = public_endpoint
        cfg.use_cname = True

    return oss.Client(cfg)


async def store_client_release_upload(
    *,
    asset_id: uuid.UUID,
    product: str,
    version: str,
    platform: str,
    upload: UploadFile,
) -> StoredClientReleaseAsset:
    safe_name = _sanitize_filename(upload.filename)
    content_type = upload.content_type
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp_path = Path(tmp.name)
    size = 0
    digest = hashlib.sha256()
    try:
        with tmp_path.open("wb") as handle:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > settings.client_release_max_upload_bytes:
                    raise ValueError("uploaded file exceeds configured size limit")
                digest.update(chunk)
                handle.write(chunk)
    except Exception:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        raise
    finally:
        await upload.close()

    object_key = _build_object_key(
        product=product,
        version=version,
        platform=platform,
        asset_id=asset_id,
        filename=safe_name,
    )

    try:
        if _storage_backend() == "oss":
            stored = _store_oss_file(object_key, tmp_path, size=size, sha256=digest.hexdigest(), content_type=content_type)
        else:
            stored = _store_local_file(object_key, tmp_path, size=size, sha256=digest.hexdigest(), content_type=content_type)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except FileNotFoundError:
                pass

    stored.original_file_name = safe_name
    return stored


def _store_local_file(
    object_key: str,
    tmp_path: Path,
    *,
    size: int,
    sha256: str,
    content_type: str | None,
) -> StoredClientReleaseAsset:
    root = _local_root()
    target = resolve_local_asset_path(object_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp_path), str(target))
    return StoredClientReleaseAsset(
        storage_backend="local",
        oss_bucket=None,
        oss_key=None,
        local_path=str(target.relative_to(root)),
        sha256=sha256,
        size=size,
        content_type=content_type,
        original_file_name=target.name,
    )


def _store_oss_file(
    object_key: str,
    tmp_path: Path,
    *,
    size: int,
    sha256: str,
    content_type: str | None,
) -> StoredClientReleaseAsset:
    bucket = _resolve_bucket()
    if not bucket:
        raise _missing_oss_config_error("BUCKET_RELEASE")

    object_key = f"client-releases/{object_key.lstrip('/')}"
    client = _create_oss_client(use_public_endpoint=False)
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    request = oss.PutObjectRequest(bucket=bucket, key=object_key)
    if content_type:
        request.content_type = content_type
    uploader = client.uploader(
        part_size=_resolve_part_size_mb() * 1024 * 1024,
        parallel_num=_resolve_upload_concurrency(),
    )
    uploader.upload_file(request, str(tmp_path))
    return StoredClientReleaseAsset(
        storage_backend="aliyun_oss",
        oss_bucket=bucket,
        oss_key=object_key,
        local_path=None,
        sha256=sha256,
        size=size,
        content_type=content_type,
        original_file_name=Path(object_key).name,
    )


def generate_download_url(asset) -> str | None:
    if asset.storage_backend != "aliyun_oss" or not asset.oss_bucket or not asset.oss_key:
        return None

    client = _create_oss_client(use_public_endpoint=True)
    try:
        import alibabacloud_oss_v2 as oss
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("alibabacloud-oss-v2 is required when OSS storage is enabled") from exc

    request = oss.GetObjectRequest(bucket=asset.oss_bucket, key=asset.oss_key)
    result = client.presign(
        request,
        expires=timedelta(seconds=settings.client_release_download_presign_ttl_seconds),
        method="GET",
    )
    return result.url


def open_local_asset(asset) -> Path:
    if asset.storage_backend != "local" or not asset.local_path:
        raise ValueError("asset is not stored locally")
    target = resolve_local_asset_path(asset.local_path)
    if not target.is_file():
        raise FileNotFoundError(f"client release local asset not found: {target}")
    return target


def delete_stored_asset(asset) -> None:
    if asset.storage_backend == "local" and asset.local_path:
        try:
            target = resolve_local_asset_path(asset.local_path)
        except ValueError:
            return
        try:
            if target.exists():
                target.unlink()
            parent = target.parent
            while parent != _local_root():
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent
        except FileNotFoundError:
            return
        return

    if asset.storage_backend == "aliyun_oss" and asset.oss_bucket and asset.oss_key:
        try:
            import alibabacloud_oss_v2 as oss
        except ImportError:  # pragma: no cover
            return
        client = _create_oss_client(use_public_endpoint=False)
        try:
            request = oss.DeleteObjectRequest(bucket=asset.oss_bucket, key=asset.oss_key)
            client.delete_object(request)
        except Exception:
            # 清理失败不阻塞主流程；对象存储清理可后续补离线治理
            return

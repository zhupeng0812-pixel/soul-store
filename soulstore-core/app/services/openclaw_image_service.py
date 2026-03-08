import hashlib
import re
import uuid
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.openclaw_image import OpenClawImage
from app.models.openclaw_instance import OpenClawInstance
from app.schemas.openclaw_image import OpenClawImageCreate, OpenClawImageUpdate

DEFAULT_IMAGE_NAME = "official-latest"
DEFAULT_IMAGE_REF = "ghcr.io/openclaw/openclaw:latest"
DEFAULT_IMAGE_NOTE = "官方 OpenClaw latest 镜像"

IMAGE_REF_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@:-]{0,254}$")
ALLOWED_ARCHIVE_SUFFIXES = (".tar", ".tar.gz", ".tgz")
CHUNK_SIZE = 1024 * 1024


def _storage_root() -> Path:
    root = Path(settings.openclaw_image_storage_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _validate_image_ref(value: str) -> str:
    image_ref = (value or "").strip()
    if not image_ref:
        raise ValueError("部署镜像名不能为空")
    if any(ch in image_ref for ch in ("\r", "\n", "\t", " ")):
        raise ValueError("部署镜像名包含非法空白字符")
    if not IMAGE_REF_PATTERN.fullmatch(image_ref):
        raise ValueError("部署镜像名格式不合法")
    return image_ref


def _validate_archive_url(value: str | None) -> str:
    url = (value or "").strip()
    if not url:
        raise ValueError("归档下载 URL 不能为空")
    if any(ch in url for ch in ("\r", "\n", "\t")):
        raise ValueError("归档下载 URL 包含非法控制字符")
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("归档下载 URL 仅支持 http/https")
    return url


def _normalize_name(value: str) -> str:
    name = (value or "").strip()
    if not name:
        raise ValueError("镜像名称不能为空")
    if len(name) > 128:
        raise ValueError("镜像名称过长")
    return name


def _normalize_note(value: str | None) -> str | None:
    note = (value or "").strip()
    return note or None


def _sanitize_archive_name(filename: str | None) -> str:
    raw_name = Path(filename or "openclaw-image.tar").name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip(".-") or "openclaw-image.tar"
    lowered = safe_name.lower()
    if not lowered.endswith(ALLOWED_ARCHIVE_SUFFIXES):
        raise ValueError("仅支持 .tar / .tar.gz / .tgz 镜像归档")
    return safe_name


def _resolve_storage_path(stored_path: str) -> Path:
    root = _storage_root()
    target = (root / stored_path).resolve()
    if root != target and root not in target.parents:
        raise ValueError("镜像文件路径非法")
    return target


def resolve_archive_path(stored_path: str) -> Path:
    return _resolve_storage_path(stored_path)


def delete_archive_file(stored_path: str | None) -> None:
    if not stored_path:
        return
    try:
        target = _resolve_storage_path(stored_path)
    except ValueError:
        return
    try:
        if target.exists():
            target.unlink()
        parent = target.parent
        while parent != _storage_root():
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent
    except FileNotFoundError:
        return


async def _ensure_unique_name(
    db: AsyncSession,
    name: str,
    org_id: uuid.UUID | None,
    exclude_id: uuid.UUID | None = None,
) -> None:
    q = select(OpenClawImage).where(OpenClawImage.name == name)
    if org_id is None:
        q = q.where(OpenClawImage.org_id.is_(None))
    else:
        q = q.where(OpenClawImage.org_id == org_id)
    if exclude_id is not None:
        q = q.where(OpenClawImage.id != exclude_id)
    result = await db.execute(q.limit(1))
    if result.scalar_one_or_none():
        raise ValueError("镜像名称已存在")


def _write_file_chunk(dst: BinaryIO, chunk: bytes) -> None:
    dst.write(chunk)


async def _store_uploaded_archive(
    image_id: uuid.UUID,
    org_id: uuid.UUID | None,
    upload: UploadFile,
) -> tuple[str, str, int, str]:
    file_name = _sanitize_archive_name(upload.filename)
    relative_path = (
        Path("global" if org_id is None else str(org_id))
        / image_id.hex
        / file_name
    )
    target = _resolve_storage_path(relative_path.as_posix())
    target.parent.mkdir(parents=True, exist_ok=True)

    size = 0
    digest = hashlib.sha256()
    try:
        with target.open("wb") as dst:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > settings.openclaw_image_max_upload_bytes:
                    raise ValueError("上传文件超过大小限制")
                digest.update(chunk)
                _write_file_chunk(dst, chunk)
    except Exception:
        if target.exists():
            target.unlink()
        raise
    finally:
        await upload.close()

    return relative_path.as_posix(), file_name, size, digest.hexdigest()


def _apply_source_constraints(
    source_type: str,
    image_ref: str,
    archive_url: str | None,
    upload: UploadFile | None,
    *,
    require_upload: bool,
) -> tuple[str | None, bool]:
    _validate_image_ref(image_ref)
    if source_type == "registry":
        if archive_url:
            raise ValueError("仓库镜像类型不允许设置归档下载 URL")
        if upload is not None:
            raise ValueError("仓库镜像类型不允许上传归档文件")
        return None, False
    if source_type == "remote_archive":
        if upload is not None:
            raise ValueError("远端归档类型不允许上传文件")
        return _validate_archive_url(archive_url), False
    if source_type == "uploaded_archive":
        if archive_url:
            raise ValueError("上传归档类型不允许设置归档下载 URL")
        if require_upload and upload is None:
            raise ValueError("上传归档类型必须上传镜像归档文件")
        return None, True
    raise ValueError(f"不支持的镜像来源类型: {source_type}")


async def ensure_builtin_image(db: AsyncSession) -> OpenClawImage:
    result = await db.execute(
        select(OpenClawImage)
        .where(
            OpenClawImage.is_builtin.is_(True),
            OpenClawImage.name == DEFAULT_IMAGE_NAME,
            OpenClawImage.org_id.is_(None),
        )
        .limit(1)
    )
    image = result.scalar_one_or_none()
    if image is None:
        image = OpenClawImage(
            org_id=None,
            name=DEFAULT_IMAGE_NAME,
            source_type="registry",
            image_ref=DEFAULT_IMAGE_REF,
            note=DEFAULT_IMAGE_NOTE,
            uploaded_by=None,
            is_builtin=True,
            enabled=True,
        )
        db.add(image)
        await db.flush()
        return image

    changed = False
    if image.source_type != "registry":
        image.source_type = "registry"
        changed = True
    if image.image_ref != DEFAULT_IMAGE_REF:
        image.image_ref = DEFAULT_IMAGE_REF
        changed = True
    if image.note != DEFAULT_IMAGE_NOTE:
        image.note = DEFAULT_IMAGE_NOTE
        changed = True
    if not image.is_builtin:
        image.is_builtin = True
        changed = True
    if not image.enabled:
        image.enabled = True
        changed = True
    if image.archive_url is not None:
        image.archive_url = None
        changed = True
    if image.stored_path is not None:
        delete_archive_file(image.stored_path)
        image.stored_path = None
        image.original_file_name = None
        image.file_size_bytes = None
        image.file_sha256 = None
        changed = True
    if changed:
        await db.flush()
    return image


async def get_default_image(db: AsyncSession) -> OpenClawImage:
    return await ensure_builtin_image(db)


async def list_images(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> list[OpenClawImage]:
    await ensure_builtin_image(db)
    q = (
        select(OpenClawImage)
        .options(selectinload(OpenClawImage.uploader))
        .order_by(OpenClawImage.is_builtin.desc(), OpenClawImage.name.asc())
    )
    if org_id is not None:
        q = q.where((OpenClawImage.org_id == org_id) | (OpenClawImage.org_id.is_(None)))
    if enabled_only:
        q = q.where(OpenClawImage.enabled.is_(True))
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_image(
    db: AsyncSession,
    image_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> OpenClawImage | None:
    await ensure_builtin_image(db)
    result = await db.execute(
        select(OpenClawImage)
        .options(selectinload(OpenClawImage.uploader))
        .where(OpenClawImage.id == image_id)
    )
    image = result.scalar_one_or_none()
    if image is None:
        return None
    if org_id is not None and image.org_id not in (None, org_id):
        return None
    if enabled_only and not image.enabled:
        return None
    return image


async def get_images_with_instance_counts(
    db: AsyncSession,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> list[tuple[OpenClawImage, int]]:
    images = await list_images(db, org_id=org_id, enabled_only=enabled_only)
    if not images:
        return []
    image_ids = [image.id for image in images]
    counts = await db.execute(
        select(OpenClawInstance.image_id, func.count())
        .where(OpenClawInstance.image_id.in_(image_ids))
        .group_by(OpenClawInstance.image_id)
    )
    count_map: dict[uuid.UUID, int] = {row[0]: row[1] for row in counts.all() if row[0] is not None}
    return [(image, count_map.get(image.id, 0)) for image in images]


async def get_image_with_instance_count(
    db: AsyncSession,
    image_id: uuid.UUID,
    org_id: uuid.UUID | None = None,
    enabled_only: bool = False,
) -> tuple[OpenClawImage | None, int]:
    image = await get_image(db, image_id, org_id=org_id, enabled_only=enabled_only)
    if image is None:
        return None, 0
    result = await db.execute(
        select(func.count())
        .select_from(OpenClawInstance)
        .where(OpenClawInstance.image_id == image_id)
    )
    return image, int(result.scalar() or 0)


async def create_image(
    db: AsyncSession,
    data: OpenClawImageCreate,
    *,
    org_id: uuid.UUID | None,
    uploaded_by: uuid.UUID | None,
    upload: UploadFile | None = None,
) -> OpenClawImage:
    name = _normalize_name(data.name)
    image_ref = _validate_image_ref(data.image_ref)
    note = _normalize_note(data.note)
    archive_url, _ = _apply_source_constraints(
        data.source_type,
        image_ref,
        data.archive_url,
        upload,
        require_upload=data.source_type == "uploaded_archive",
    )
    await _ensure_unique_name(db, name, org_id)

    image = OpenClawImage(
        org_id=org_id,
        name=name,
        source_type=data.source_type,
        image_ref=image_ref,
        archive_url=archive_url,
        note=note,
        uploaded_by=uploaded_by,
        is_builtin=False,
        enabled=data.enabled,
    )
    db.add(image)
    await db.flush()

    if data.source_type == "uploaded_archive" and upload is not None:
        stored_path, original_file_name, size, digest = await _store_uploaded_archive(
            image.id,
            org_id,
            upload,
        )
        image.stored_path = stored_path
        image.original_file_name = original_file_name
        image.file_size_bytes = size
        image.file_sha256 = digest

    await db.flush()
    await db.refresh(image, attribute_names=["uploader"])
    return image


async def update_image(
    db: AsyncSession,
    image: OpenClawImage,
    data: OpenClawImageUpdate,
    *,
    uploaded_by: uuid.UUID | None,
    upload: UploadFile | None = None,
) -> OpenClawImage:
    source_type = data.source_type or image.source_type
    name = _normalize_name(data.name if data.name is not None else image.name)
    image_ref = _validate_image_ref(data.image_ref if data.image_ref is not None else image.image_ref)
    archive_url_input = data.archive_url if data.archive_url is not None else image.archive_url
    note = _normalize_note(data.note if data.note is not None else image.note)
    archive_url, is_uploaded = _apply_source_constraints(
        source_type,
        image_ref,
        archive_url_input,
        upload,
        require_upload=(source_type == "uploaded_archive" and (image.source_type != "uploaded_archive" or not image.stored_path)),
    )
    await _ensure_unique_name(db, name, image.org_id, exclude_id=image.id)

    old_stored_path = image.stored_path
    image.name = name
    image.source_type = source_type
    image.image_ref = image_ref
    image.archive_url = archive_url
    image.note = note
    image.uploaded_by = uploaded_by
    if data.enabled is not None:
        image.enabled = data.enabled

    if is_uploaded:
        if upload is not None:
            stored_path, original_file_name, size, digest = await _store_uploaded_archive(
                image.id,
                image.org_id,
                upload,
            )
            image.stored_path = stored_path
            image.original_file_name = original_file_name
            image.file_size_bytes = size
            image.file_sha256 = digest
        elif not image.stored_path:
            raise ValueError("上传归档类型必须上传镜像文件")
    else:
        image.stored_path = None
        image.original_file_name = None
        image.file_size_bytes = None
        image.file_sha256 = None

    await db.flush()
    if old_stored_path and old_stored_path != image.stored_path:
        delete_archive_file(old_stored_path)
    await db.refresh(image, attribute_names=["uploader"])
    return image


async def delete_image(
    db: AsyncSession,
    image: OpenClawImage,
) -> None:
    if image.is_builtin:
        raise ValueError("不能删除内置镜像")
    result = await db.execute(
        select(func.count())
        .select_from(OpenClawInstance)
        .where(OpenClawInstance.image_id == image.id)
    )
    if int(result.scalar() or 0) > 0:
        raise ValueError("镜像正在被实例使用，不能删除")
    stored_path = image.stored_path
    await db.delete(image)
    await db.flush()
    if stored_path:
        delete_archive_file(stored_path)

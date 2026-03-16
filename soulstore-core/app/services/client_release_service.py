import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from packaging.version import InvalidVersion, Version
from sqlalchemy import Select, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models.client_release import ClientRelease
from app.models.client_release_asset import ClientReleaseAsset
from app.schemas.client_release import (
    ClientReleaseAssetCreate,
    ClientReleaseAssetRole,
    ClientReleaseAssetUpdate,
    ClientReleaseChannel,
    ClientReleaseCreate,
    ClientReleaseDeliveryType,
    ClientReleasePlatform,
    ClientReleaseProduct,
    ClientReleaseStatus,
    ClientReleaseUpdate,
    PublicDownloadStatus,
)
from app.services import client_release_storage_service as storage_svc

CLIENT_PRODUCTS: tuple[ClientReleaseProduct, ...] = ("desktop", "mobile")
CLIENT_CHANNELS: tuple[ClientReleaseChannel, ...] = ("stable", "beta", "internal")
CLIENT_STATUSES: tuple[ClientReleaseStatus, ...] = ("draft", "published", "archived")
CLIENT_PLATFORMS: tuple[ClientReleasePlatform, ...] = ("windows", "macos", "android", "ios")
CLIENT_ASSET_ROLES: tuple[ClientReleaseAssetRole, ...] = ("installer", "package", "store_link", "manifest", "blockmap")
CLIENT_DELIVERY_TYPES: tuple[ClientReleaseDeliveryType, ...] = ("uploaded_file", "external_url")
PRIMARY_ASSET_ROLES = {"installer", "package", "store_link"}
CHANNEL_STATUS_MAP: dict[str, PublicDownloadStatus] = {
    "stable": "ready",
    "beta": "beta",
    "internal": "beta",
}
PLATFORM_LABELS: dict[str, str] = {
    "windows": "Windows",
    "macos": "macOS",
    "android": "Android",
    "ios": "iOS",
}
DOWNLOAD_PAGE_URL = "/introduce#download"
URL_SCHEMES = {"http", "https"}

UPLOAD_SUFFIXES: dict[str, tuple[str, ...]] = {
    "installer": (".exe", ".msi", ".zip", ".dmg", ".pkg"),
    "package": (".apk", ".aab", ".ipa", ".zip"),
    "manifest": (".yml", ".yaml", ".plist"),
    "blockmap": (".blockmap",),
}
PLATFORM_SUFFIX_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "windows": (".exe", ".msi", ".zip", ".yml", ".yaml", ".blockmap"),
    "macos": (".dmg", ".pkg", ".zip", ".yml", ".yaml", ".blockmap", ".plist"),
    "android": (".apk", ".aab"),
    "ios": (".ipa", ".plist"),
}
KNOWN_UPLOAD_SUFFIXES: tuple[str, ...] = tuple(
    sorted(
        {suffix for suffixes in UPLOAD_SUFFIXES.values() for suffix in suffixes},
        key=len,
        reverse=True,
    )
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _base_query() -> Select[tuple[ClientRelease]]:
    return select(ClientRelease).options(
        selectinload(ClientRelease.assets),
        joinedload(ClientRelease.creator),
        joinedload(ClientRelease.updater),
    )


def _asset_query() -> Select[tuple[ClientReleaseAsset]]:
    return select(ClientReleaseAsset).options(
        joinedload(ClientReleaseAsset.release).joinedload(ClientRelease.creator),
        joinedload(ClientReleaseAsset.release).joinedload(ClientRelease.updater),
    )


def _normalize_text(value: str | None, *, field: str, required: bool = False, max_len: int | None = None) -> str | None:
    text = (value or "").strip()
    if not text:
        if required:
            raise ValueError(f"{field} is required")
        return None
    if max_len is not None and len(text) > max_len:
        raise ValueError(f"{field} is too long")
    return text


def _validate_product(value: str) -> str:
    if value not in CLIENT_PRODUCTS:
        raise ValueError(f"unsupported product: {value}")
    return value


def _validate_channel(value: str) -> str:
    if value not in CLIENT_CHANNELS:
        raise ValueError(f"unsupported channel: {value}")
    return value


def _validate_status(value: str) -> str:
    if value not in CLIENT_STATUSES:
        raise ValueError(f"unsupported status: {value}")
    return value


def _validate_platform(value: str) -> str:
    if value not in CLIENT_PLATFORMS:
        raise ValueError(f"unsupported platform: {value}")
    return value


def _validate_asset_role(value: str) -> str:
    if value not in CLIENT_ASSET_ROLES:
        raise ValueError(f"unsupported asset role: {value}")
    return value


def _validate_delivery_type(value: str) -> str:
    if value not in CLIENT_DELIVERY_TYPES:
        raise ValueError(f"unsupported delivery type: {value}")
    return value


def _validate_version(value: str) -> str:
    version = _normalize_text(value, field="version", required=True, max_len=64)
    if version is None:
        raise ValueError("version is required")
    return version


def _validate_build_number(value: int | None) -> int | None:
    if value is None:
        return None
    if value <= 0:
        raise ValueError("build_number must be positive")
    return int(value)


def _validate_release_body(
    product: str,
    version: str,
    build_number: int | None,
    channel: str,
    title: str | None,
    release_notes_markdown: str | None,
    upgrade_notes_markdown: str | None,
) -> dict[str, object]:
    return {
        "product": _validate_product(product),
        "version": _validate_version(version),
        "build_number": _validate_build_number(build_number),
        "channel": _validate_channel(channel),
        "title": _normalize_text(title, field="title", max_len=255),
        "release_notes_markdown": (release_notes_markdown or "").strip(),
        "upgrade_notes_markdown": (upgrade_notes_markdown or "").strip(),
    }


def _validate_external_url(value: str | None) -> str:
    url = _normalize_text(value, field="external_url", required=True)
    if url is None:
        raise ValueError("external_url is required")
    if any(ch in url for ch in ("\r", "\n", "\t")):
        raise ValueError("external_url contains invalid control characters")
    parsed = urlparse(url)
    if parsed.scheme not in URL_SCHEMES or not parsed.netloc:
        raise ValueError("external_url must use http/https")
    return url


def _validate_platform_for_product(product: str, platform: str) -> None:
    if product == "desktop" and platform not in {"windows", "macos"}:
        raise ValueError("desktop releases only support windows/macos platforms")
    if product == "mobile" and platform not in {"android", "ios"}:
        raise ValueError("mobile releases only support android/ios platforms")


def _detect_upload_suffix(filename: str) -> str:
    lower_name = filename.lower()
    for suffix in KNOWN_UPLOAD_SUFFIXES:
        if lower_name.endswith(suffix):
            return suffix
    return ""


def _validate_uploaded_filename(platform: str, asset_role: str, filename: str | None) -> str:
    safe_name = Path(storage_svc.sanitize_upload_filename(filename)).name
    suffixes = _detect_upload_suffix(safe_name)
    if asset_role not in UPLOAD_SUFFIXES:
        raise ValueError(f"asset role {asset_role} does not support uploaded files")
    if suffixes not in UPLOAD_SUFFIXES[asset_role]:
        raise ValueError(f"file type '{suffixes or 'unknown'}' is not allowed for asset role {asset_role}")
    if suffixes not in PLATFORM_SUFFIX_ALLOWLIST[platform]:
        raise ValueError(f"file type '{suffixes}' is not allowed for platform {platform}")
    return safe_name


def _validate_asset_payload(
    *,
    release: ClientRelease,
    platform: str,
    asset_role: str,
    delivery_type: str,
    is_primary: bool,
    external_url: str | None,
    filename: str | None,
) -> str | None:
    platform = _validate_platform(platform)
    _validate_platform_for_product(release.product, platform)
    asset_role = _validate_asset_role(asset_role)
    delivery_type = _validate_delivery_type(delivery_type)

    if is_primary and asset_role not in PRIMARY_ASSET_ROLES:
        raise ValueError("only installer/package/store_link assets can be primary")

    if delivery_type == "external_url":
        if asset_role not in {"store_link", "package"}:
            raise ValueError("external_url delivery only supports store_link or package assets")
        return _validate_external_url(external_url)

    if delivery_type == "uploaded_file":
        if filename is None:
            raise ValueError("uploaded file is required")
        _validate_uploaded_filename(platform, asset_role, filename)
        return None

    raise ValueError(f"unsupported delivery type: {delivery_type}")


async def list_releases(
    db: AsyncSession,
    *,
    product: str | None = None,
    channel: str | None = None,
    status: str | None = None,
    platform: str | None = None,
) -> list[ClientRelease]:
    query = _base_query().order_by(ClientRelease.updated_at.desc(), ClientRelease.created_at.desc())
    if product:
        query = query.where(ClientRelease.product == _validate_product(product))
    if channel:
        query = query.where(ClientRelease.channel == _validate_channel(channel))
    if status:
        query = query.where(ClientRelease.status == _validate_status(status))
    if platform:
        query = query.join(ClientRelease.assets).where(ClientReleaseAsset.platform == _validate_platform(platform)).distinct()
    result = await db.execute(query)
    return result.scalars().all()


async def get_release(db: AsyncSession, release_id: uuid.UUID) -> ClientRelease | None:
    result = await db.execute(_base_query().where(ClientRelease.id == release_id))
    return result.scalar_one_or_none()


async def get_asset(db: AsyncSession, asset_id: uuid.UUID) -> ClientReleaseAsset | None:
    result = await db.execute(_asset_query().where(ClientReleaseAsset.id == asset_id))
    return result.scalar_one_or_none()


async def _ensure_unique_release(
    db: AsyncSession,
    *,
    product: str,
    channel: str,
    version: str,
    exclude_release_id: uuid.UUID | None = None,
) -> None:
    query = select(ClientRelease.id).where(
        ClientRelease.product == product,
        ClientRelease.channel == channel,
        ClientRelease.version == version,
    )
    if exclude_release_id is not None:
        query = query.where(ClientRelease.id != exclude_release_id)
    result = await db.execute(query.limit(1))
    if result.scalar_one_or_none() is not None:
        raise ValueError("release version already exists for the selected product/channel")


async def create_release(db: AsyncSession, body: ClientReleaseCreate, *, actor_id: uuid.UUID) -> ClientRelease:
    validated = _validate_release_body(
        body.product,
        body.version,
        body.build_number,
        body.channel,
        body.title,
        body.release_notes_markdown,
        body.upgrade_notes_markdown,
    )
    await _ensure_unique_release(
        db,
        product=validated["product"],
        channel=validated["channel"],
        version=validated["version"],
    )
    release = ClientRelease(
        **validated,
        status="draft",
        force_update=bool(body.force_update),
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(release)
    await db.flush()
    await db.refresh(release)
    return (await get_release(db, release.id)) or release


def _ensure_release_editable(release: ClientRelease) -> None:
    if release.status != "draft":
        raise ValueError("only draft releases can be edited")


async def update_release(
    db: AsyncSession,
    release: ClientRelease,
    body: ClientReleaseUpdate,
    *,
    actor_id: uuid.UUID,
) -> ClientRelease:
    _ensure_release_editable(release)
    data = body.model_dump(exclude_unset=True)
    next_product = _validate_product(data["product"]) if "product" in data else release.product
    next_version = _validate_version(data["version"]) if "version" in data else release.version
    next_channel = _validate_channel(data["channel"]) if "channel" in data else release.channel
    if next_product != release.product and release.assets:
        for asset in release.assets:
            _validate_platform_for_product(next_product, asset.platform)
    await _ensure_unique_release(
        db,
        product=next_product,
        channel=next_channel,
        version=next_version,
        exclude_release_id=release.id,
    )
    release.product = next_product
    release.version = next_version
    release.channel = next_channel
    if "build_number" in data:
        release.build_number = _validate_build_number(data["build_number"])
    if "title" in data:
        release.title = _normalize_text(data["title"], field="title", max_len=255)
    if "release_notes_markdown" in data:
        release.release_notes_markdown = (data["release_notes_markdown"] or "").strip()
    if "upgrade_notes_markdown" in data:
        release.upgrade_notes_markdown = (data["upgrade_notes_markdown"] or "").strip()
    if "force_update" in data:
        release.force_update = bool(data["force_update"])
    release.updated_by = actor_id
    await db.flush()
    await db.refresh(release)
    return (await get_release(db, release.id)) or release


async def delete_release(db: AsyncSession, release: ClientRelease) -> None:
    _ensure_release_editable(release)
    await db.delete(release)


async def _clear_other_primary_assets(
    db: AsyncSession,
    *,
    release_id: uuid.UUID,
    platform: str,
    exclude_asset_id: uuid.UUID | None = None,
) -> None:
    stmt = update(ClientReleaseAsset).where(
        ClientReleaseAsset.release_id == release_id,
        ClientReleaseAsset.platform == platform,
        ClientReleaseAsset.is_primary.is_(True),
    )
    if exclude_asset_id is not None:
        stmt = stmt.where(ClientReleaseAsset.id != exclude_asset_id)
    stmt = stmt.values(is_primary=False)
    await db.execute(stmt)


async def add_asset(
    db: AsyncSession,
    release: ClientRelease,
    body: ClientReleaseAssetCreate,
    *,
    upload,
) -> ClientReleaseAsset:
    _ensure_release_editable(release)
    external_url = _validate_asset_payload(
        release=release,
        platform=body.platform,
        asset_role=body.asset_role,
        delivery_type=body.delivery_type,
        is_primary=body.is_primary,
        external_url=body.external_url,
        filename=getattr(upload, "filename", None),
    )
    if body.is_primary:
        await _clear_other_primary_assets(db, release_id=release.id, platform=body.platform)
    asset = ClientReleaseAsset(
        id=uuid.uuid4(),
        release_id=release.id,
        platform=body.platform,
        asset_role=body.asset_role,
        delivery_type=body.delivery_type,
        is_primary=bool(body.is_primary),
        is_public=bool(body.is_public),
        label=_normalize_text(body.label, field="label", max_len=255),
        sort_order=int(body.sort_order or 0),
        note=_normalize_text(body.note, field="note"),
    )
    db.add(asset)
    await db.flush()

    if asset.delivery_type == "external_url":
        asset.storage_backend = "external"
        asset.external_url = external_url
        asset.original_file_name = None
        asset.content_type = None
        asset.file_size_bytes = None
        asset.file_sha256 = None
    else:
        stored = await storage_svc.store_client_release_upload(
            asset_id=asset.id,
            product=release.product,
            version=release.version,
            platform=asset.platform,
            upload=upload,
        )
        asset.storage_backend = stored.storage_backend
        asset.oss_bucket = stored.oss_bucket
        asset.oss_key = stored.oss_key
        asset.local_path = stored.local_path
        asset.original_file_name = stored.original_file_name
        asset.content_type = stored.content_type
        asset.file_size_bytes = stored.size
        asset.file_sha256 = stored.sha256
        asset.external_url = None

    await db.flush()
    await db.refresh(asset)
    return (await get_asset(db, asset.id)) or asset


async def update_asset(
    db: AsyncSession,
    asset: ClientReleaseAsset,
    body: ClientReleaseAssetUpdate,
    *,
    upload,
) -> ClientReleaseAsset:
    release = asset.release
    _ensure_release_editable(release)
    data = body.model_dump(exclude_unset=True)

    next_platform = data.get("platform", asset.platform)
    next_asset_role = data.get("asset_role", asset.asset_role)
    next_delivery_type = data.get("delivery_type", asset.delivery_type)
    next_is_primary = data.get("is_primary", asset.is_primary)
    next_external_url = data.get("external_url", asset.external_url)

    external_url = _validate_asset_payload(
        release=release,
        platform=next_platform,
        asset_role=next_asset_role,
        delivery_type=next_delivery_type,
        is_primary=bool(next_is_primary),
        external_url=next_external_url,
        filename=getattr(upload, "filename", None) if upload is not None else asset.original_file_name,
    )

    old_storage = {
        "storage_backend": asset.storage_backend,
        "local_path": asset.local_path,
        "oss_bucket": asset.oss_bucket,
        "oss_key": asset.oss_key,
    }

    asset.platform = next_platform
    asset.asset_role = next_asset_role
    asset.delivery_type = next_delivery_type
    asset.is_primary = bool(next_is_primary)
    asset.is_public = bool(data.get("is_public", asset.is_public))
    asset.label = _normalize_text(data.get("label", asset.label), field="label", max_len=255)
    asset.sort_order = int(data.get("sort_order", asset.sort_order or 0))
    asset.note = _normalize_text(data.get("note", asset.note), field="note")

    if asset.is_primary:
        await _clear_other_primary_assets(db, release_id=release.id, platform=asset.platform, exclude_asset_id=asset.id)

    if asset.delivery_type == "external_url":
        asset.storage_backend = "external"
        asset.external_url = external_url
        asset.local_path = None
        asset.oss_bucket = None
        asset.oss_key = None
        asset.content_type = None
        asset.file_size_bytes = None
        asset.file_sha256 = None
        asset.original_file_name = None
    elif upload is not None:
        stored = await storage_svc.store_client_release_upload(
            asset_id=asset.id,
            product=release.product,
            version=release.version,
            platform=asset.platform,
            upload=upload,
        )
        asset.storage_backend = stored.storage_backend
        asset.oss_bucket = stored.oss_bucket
        asset.oss_key = stored.oss_key
        asset.local_path = stored.local_path
        asset.original_file_name = stored.original_file_name
        asset.content_type = stored.content_type
        asset.file_size_bytes = stored.size
        asset.file_sha256 = stored.sha256
        asset.external_url = None
    else:
        if asset.storage_backend == "external":
            raise ValueError("uploaded_file asset requires a file when switching from external_url")

    await db.flush()

    if old_storage["storage_backend"] != asset.storage_backend or old_storage["local_path"] != asset.local_path or old_storage["oss_key"] != asset.oss_key:
        storage_svc.delete_stored_asset(type("AssetRef", (), old_storage))

    await db.refresh(asset)
    return (await get_asset(db, asset.id)) or asset


async def delete_asset(db: AsyncSession, asset: ClientReleaseAsset) -> None:
    _ensure_release_editable(asset.release)
    old_asset = type(
        "AssetRef",
        (),
        {
            "storage_backend": asset.storage_backend,
            "local_path": asset.local_path,
            "oss_bucket": asset.oss_bucket,
            "oss_key": asset.oss_key,
        },
    )
    await db.delete(asset)
    await db.flush()
    storage_svc.delete_stored_asset(old_asset)


def _validate_publishable(release: ClientRelease) -> None:
    primary_assets = [
        asset
        for asset in release.assets
        if asset.is_primary and asset.is_public and (
            asset.external_url or asset.local_path or asset.oss_key
        )
    ]
    if not primary_assets:
        raise ValueError("release must include at least one public primary asset before publishing")


async def publish_release(db: AsyncSession, release: ClientRelease, *, actor_id: uuid.UUID) -> ClientRelease:
    _validate_publishable(release)
    release.status = "published"
    release.published_at = _now()
    release.updated_by = actor_id
    await db.flush()
    await db.refresh(release)
    return (await get_release(db, release.id)) or release


async def unpublish_release(db: AsyncSession, release: ClientRelease, *, actor_id: uuid.UUID) -> ClientRelease:
    release.status = "draft"
    release.updated_by = actor_id
    await db.flush()
    await db.refresh(release)
    return (await get_release(db, release.id)) or release


async def archive_release(db: AsyncSession, release: ClientRelease, *, actor_id: uuid.UUID) -> ClientRelease:
    release.status = "archived"
    release.updated_by = actor_id
    await db.flush()
    await db.refresh(release)
    return (await get_release(db, release.id)) or release


def public_download_path(asset_id: uuid.UUID) -> str:
    return f"/api/v1/public/client-release-assets/{asset_id}/download"


def _fallback_download_item(product: str, platform: str) -> dict[str, object]:
    return {
        "product": product,
        "platform": platform,
        "status": "coming_soon",
        "version": None,
        "build_number": None,
        "channel": None,
        "label": PLATFORM_LABELS[platform],
        "title": None,
        "note": f"{PLATFORM_LABELS[platform]} 客户端即将开放下载。",
        "download_url": None,
        "published_at": None,
        "force_update": False,
    }


async def _find_latest_public_asset(
    db: AsyncSession,
    *,
    product: str,
    platform: str,
    channel: str,
) -> tuple[ClientRelease, ClientReleaseAsset] | None:
    result = await db.execute(
        select(ClientRelease, ClientReleaseAsset)
        .join(ClientRelease.assets)
        .where(
            ClientRelease.product == product,
            ClientRelease.channel == channel,
            ClientRelease.status == "published",
            ClientReleaseAsset.platform == platform,
            ClientReleaseAsset.is_primary.is_(True),
            ClientReleaseAsset.is_public.is_(True),
        )
        .order_by(
            ClientRelease.published_at.desc().nullslast(),
            ClientRelease.updated_at.desc(),
            ClientRelease.created_at.desc(),
        )
        .limit(1)
    )
    row = result.first()
    if row is None:
        return None
    return row[0], row[1]


def build_public_download_item(
    release: ClientRelease | None,
    asset: ClientReleaseAsset | None,
    *,
    product: str,
    platform: str,
    channel: str | None = None,
) -> dict[str, object]:
    if release is None or asset is None:
        return _fallback_download_item(product, platform)
    status = CHANNEL_STATUS_MAP.get(release.channel, "beta")
    note = asset.note or release.upgrade_notes_markdown or release.title or f"{PLATFORM_LABELS[platform]} 下载入口已发布。"
    return {
        "product": product,
        "platform": platform,
        "status": status,
        "version": release.version,
        "build_number": release.build_number,
        "channel": release.channel if channel is None else channel,
        "label": asset.label or PLATFORM_LABELS[platform],
        "title": release.title,
        "note": note,
        "download_url": public_download_path(asset.id),
        "published_at": release.published_at,
        "force_update": release.force_update,
    }


async def build_public_catalog(db: AsyncSession) -> dict[str, dict[str, dict[str, object]]]:
    catalog: dict[str, dict[str, dict[str, object]]] = {
        "desktop": {},
        "mobile": {},
    }
    for product, platforms in {"desktop": ("windows", "macos"), "mobile": ("ios", "android")}.items():
        for platform in platforms:
            selected: tuple[ClientRelease, ClientReleaseAsset] | None = None
            for channel in ("stable", "beta", "internal"):
                selected = await _find_latest_public_asset(db, product=product, platform=platform, channel=channel)
                if selected is not None:
                    break
            if selected is None:
                catalog[product][platform] = _fallback_download_item(product, platform)
            else:
                release, asset = selected
                catalog[product][platform] = build_public_download_item(
                    release,
                    asset,
                    product=product,
                    platform=platform,
                )
    return catalog


async def get_latest_public_download(
    db: AsyncSession,
    *,
    product: str,
    platform: str,
    channel: str,
) -> dict[str, object]:
    selected = await _find_latest_public_asset(
        db,
        product=_validate_product(product),
        platform=_validate_platform(platform),
        channel=_validate_channel(channel),
    )
    if selected is None:
        return _fallback_download_item(product, platform)
    release, asset = selected
    return build_public_download_item(release, asset, product=product, platform=platform, channel=channel)


def _version_is_newer(*, latest_version: str | None, latest_build_number: int | None, current_version: str | None, current_build_number: int | None) -> bool:
    if latest_build_number is not None and current_build_number is not None:
        return latest_build_number > current_build_number
    if latest_version and current_version:
        try:
            return Version(latest_version) > Version(current_version)
        except InvalidVersion:
            return latest_version.strip() != current_version.strip()
    return bool(latest_version or latest_build_number)


async def check_update(
    db: AsyncSession,
    *,
    product: str,
    platform: str,
    channel: str,
    current_version: str | None = None,
    current_build_number: int | None = None,
) -> dict[str, object]:
    selected = await _find_latest_public_asset(
        db,
        product=_validate_product(product),
        platform=_validate_platform(platform),
        channel=_validate_channel(channel),
    )
    if selected is None:
        return {
            "product": product,
            "platform": platform,
            "channel": channel,
            "current_version": current_version,
            "current_build_number": current_build_number,
            "has_update": False,
            "latest_version": None,
            "latest_build_number": None,
            "published_at": None,
            "force_update": False,
            "upgrade_notes": None,
            "download_url": None,
            "download_page_url": DOWNLOAD_PAGE_URL,
        }
    release, asset = selected
    has_update = _version_is_newer(
        latest_version=release.version,
        latest_build_number=release.build_number,
        current_version=current_version,
        current_build_number=current_build_number,
    )
    return {
        "product": product,
        "platform": platform,
        "channel": channel,
        "current_version": current_version,
        "current_build_number": current_build_number,
        "has_update": has_update,
        "latest_version": release.version,
        "latest_build_number": release.build_number,
        "published_at": release.published_at,
        "force_update": release.force_update,
        "upgrade_notes": release.upgrade_notes_markdown or release.release_notes_markdown or release.title,
        "download_url": public_download_path(asset.id),
        "download_page_url": DOWNLOAD_PAGE_URL,
    }

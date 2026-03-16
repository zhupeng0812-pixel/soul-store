import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, status, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.client_release import (
    ClientReleaseAssetCreate,
    ClientReleaseAssetResponse,
    ClientReleaseAssetRole,
    ClientReleaseAssetUpdate,
    ClientReleaseChannel,
    ClientReleaseCreate,
    ClientReleaseDeliveryType,
    ClientReleasePlatform,
    ClientReleaseProduct,
    ClientReleaseResponse,
    ClientReleaseUpdate,
    ClientReleaseStatus,
    ClientUpdateCheckResponse,
    PublicClientDownloadCatalogResponse,
    PublicClientDownloadItemResponse,
)
from app.services import client_release_service as release_svc
from app.services.client_release_storage_service import generate_download_url, open_local_asset

router = APIRouter(tags=["client-releases"])


def _user_name(user: User | None) -> str | None:
    if not user:
        return None
    return user.display_name or user.username


def _to_asset_response(asset) -> ClientReleaseAssetResponse:
    return ClientReleaseAssetResponse(
        id=asset.id,
        release_id=asset.release_id,
        platform=asset.platform,
        asset_role=asset.asset_role,
        delivery_type=asset.delivery_type,
        is_primary=asset.is_primary,
        is_public=asset.is_public,
        label=asset.label,
        original_file_name=asset.original_file_name,
        storage_backend=asset.storage_backend,
        external_url=asset.external_url,
        content_type=asset.content_type,
        file_size_bytes=asset.file_size_bytes,
        file_sha256=asset.file_sha256,
        sort_order=asset.sort_order,
        note=asset.note,
        download_url=release_svc.public_download_path(asset.id),
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


def _to_release_response(release) -> ClientReleaseResponse:
    assets = sorted(
        release.assets,
        key=lambda item: (item.sort_order, item.created_at),
    )
    return ClientReleaseResponse(
        id=release.id,
        product=release.product,
        version=release.version,
        build_number=release.build_number,
        channel=release.channel,
        status=release.status,
        title=release.title,
        release_notes_markdown=release.release_notes_markdown or "",
        upgrade_notes_markdown=release.upgrade_notes_markdown or "",
        force_update=release.force_update,
        published_at=release.published_at,
        created_by=release.created_by,
        created_by_name=_user_name(release.creator),
        updated_by=release.updated_by,
        updated_by_name=_user_name(release.updater),
        asset_count=len(assets),
        assets=[_to_asset_response(asset) for asset in assets],
        created_at=release.created_at,
        updated_at=release.updated_at,
    )


@router.get("/client-releases", response_model=list[ClientReleaseResponse])
async def list_client_releases(
    product: ClientReleaseProduct | None = Query(None),
    channel: ClientReleaseChannel | None = Query(None),
    status_filter: ClientReleaseStatus | None = Query(None, alias="status"),
    platform: ClientReleasePlatform | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    releases = await release_svc.list_releases(
        db,
        product=product,
        channel=channel,
        status=status_filter,
        platform=platform,
    )
    return [_to_release_response(release) for release in releases]


@router.post("/client-releases", response_model=ClientReleaseResponse, status_code=status.HTTP_201_CREATED)
async def create_client_release(
    body: ClientReleaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    try:
        release = await release_svc.create_release(db, body, actor_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_release_response(release)


@router.get("/client-releases/{release_id}", response_model=ClientReleaseResponse)
async def get_client_release(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    return _to_release_response(release)


@router.put("/client-releases/{release_id}", response_model=ClientReleaseResponse)
async def update_client_release(
    release_id: uuid.UUID,
    body: ClientReleaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    try:
        release = await release_svc.update_release(db, release, body, actor_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_release_response(release)


@router.delete("/client-releases/{release_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client_release(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    try:
        await release_svc.delete_release(db, release)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return None


@router.post("/client-releases/{release_id}/assets", response_model=ClientReleaseAssetResponse, status_code=status.HTTP_201_CREATED)
async def add_client_release_asset(
    release_id: uuid.UUID,
    platform: ClientReleasePlatform = Form(...),
    asset_role: ClientReleaseAssetRole = Form(...),
    delivery_type: ClientReleaseDeliveryType = Form(...),
    is_primary: bool = Form(False),
    is_public: bool = Form(False),
    label: str | None = Form(None),
    external_url: str | None = Form(None),
    sort_order: int = Form(0),
    note: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    body = ClientReleaseAssetCreate(
        platform=platform,
        asset_role=asset_role,
        delivery_type=delivery_type,
        is_primary=is_primary,
        is_public=is_public,
        label=label,
        external_url=external_url,
        sort_order=sort_order,
        note=note,
    )
    try:
        asset = await release_svc.add_asset(db, release, body, upload=file)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_asset_response(asset)


@router.put("/client-release-assets/{asset_id}", response_model=ClientReleaseAssetResponse)
async def update_client_release_asset(
    asset_id: uuid.UUID,
    platform: ClientReleasePlatform | None = Form(None),
    asset_role: ClientReleaseAssetRole | None = Form(None),
    delivery_type: ClientReleaseDeliveryType | None = Form(None),
    is_primary: bool | None = Form(None),
    is_public: bool | None = Form(None),
    label: str | None = Form(None),
    external_url: str | None = Form(None),
    sort_order: int | None = Form(None),
    note: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    asset = await release_svc.get_asset(db, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release asset not found")
    body = ClientReleaseAssetUpdate(
        platform=platform,
        asset_role=asset_role,
        delivery_type=delivery_type,
        is_primary=is_primary,
        is_public=is_public,
        label=label,
        external_url=external_url,
        sort_order=sort_order,
        note=note,
    )
    try:
        asset = await release_svc.update_asset(db, asset, body, upload=file)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_asset_response(asset)


@router.delete("/client-release-assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client_release_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    del current_user
    asset = await release_svc.get_asset(db, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release asset not found")
    try:
        await release_svc.delete_asset(db, asset)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return None


@router.post("/client-releases/{release_id}/publish", response_model=ClientReleaseResponse)
async def publish_client_release(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    try:
        release = await release_svc.publish_release(db, release, actor_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_release_response(release)


@router.post("/client-releases/{release_id}/unpublish", response_model=ClientReleaseResponse)
async def unpublish_client_release(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    release = await release_svc.unpublish_release(db, release, actor_id=current_user.id)
    return _to_release_response(release)


@router.post("/client-releases/{release_id}/archive", response_model=ClientReleaseResponse)
async def archive_client_release(
    release_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    release = await release_svc.get_release(db, release_id)
    if release is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release not found")
    release = await release_svc.archive_release(db, release, actor_id=current_user.id)
    return _to_release_response(release)


@router.get("/public/client-downloads/catalog", response_model=PublicClientDownloadCatalogResponse)
async def get_public_client_download_catalog(
    db: AsyncSession = Depends(get_db),
):
    catalog = await release_svc.build_public_catalog(db)
    return PublicClientDownloadCatalogResponse(**catalog)


@router.get("/public/client-downloads/latest", response_model=PublicClientDownloadItemResponse)
async def get_public_client_download_latest(
    product: ClientReleaseProduct = Query(...),
    platform: ClientReleasePlatform = Query(...),
    channel: ClientReleaseChannel = Query("stable"),
    db: AsyncSession = Depends(get_db),
):
    item = await release_svc.get_latest_public_download(
        db,
        product=product,
        platform=platform,
        channel=channel,
    )
    return PublicClientDownloadItemResponse(**item)


@router.get("/public/client-updates/check", response_model=ClientUpdateCheckResponse)
async def check_client_update(
    product: ClientReleaseProduct = Query(...),
    platform: ClientReleasePlatform = Query(...),
    channel: ClientReleaseChannel = Query("stable"),
    current_version: str | None = Query(None),
    current_build_number: int | None = Query(None, ge=1),
    db: AsyncSession = Depends(get_db),
):
    payload = await release_svc.check_update(
        db,
        product=product,
        platform=platform,
        channel=channel,
        current_version=current_version,
        current_build_number=current_build_number,
    )
    return ClientUpdateCheckResponse(**payload)


@router.get("/public/client-release-assets/{asset_id}/download")
async def download_public_client_release_asset(
    asset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    asset = await release_svc.get_asset(db, asset_id)
    if asset is None or asset.release.status != "published" or not asset.is_public:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="client release asset not found")

    if asset.external_url:
        return RedirectResponse(asset.external_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    download_url = generate_download_url(asset)
    if download_url:
        return RedirectResponse(download_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    if asset.local_path:
        try:
            local_path = open_local_asset(asset)
        except (FileNotFoundError, ValueError):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="download source not found")
        return FileResponse(
            local_path,
            media_type=asset.content_type or "application/octet-stream",
            filename=asset.original_file_name or local_path.name,
        )

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="download source not found")

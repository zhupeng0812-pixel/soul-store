import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope
from app.auth.deps import get_current_user, require_admin_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.openclaw_image import (
    OpenClawImageCreate,
    OpenClawImageResponse,
    OpenClawImageSourceType,
    OpenClawImageUpdate,
)
from app.services import openclaw_image_service as image_svc

router = APIRouter(prefix="/openclaw-images", tags=["openclaw-images"])


def _uploaded_by_name(image) -> str | None:
    if not image.uploader:
        return None
    return image.uploader.display_name or image.uploader.username


def _to_response(image, instance_count: int = 0) -> OpenClawImageResponse:
    return OpenClawImageResponse(
        id=image.id,
        org_id=image.org_id,
        name=image.name,
        source_type=image.source_type,
        image_ref=image.image_ref,
        archive_url=image.archive_url,
        original_file_name=image.original_file_name,
        stored_path=image.stored_path,
        file_size_bytes=image.file_size_bytes,
        file_sha256=image.file_sha256,
        note=image.note,
        uploaded_by=image.uploaded_by,
        uploaded_by_name=_uploaded_by_name(image),
        is_builtin=image.is_builtin,
        enabled=image.enabled,
        instance_count=instance_count,
        created_at=image.created_at,
        updated_at=image.updated_at,
    )


@router.get("", response_model=list[OpenClawImageResponse])
async def list_openclaw_images(
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    pairs = await image_svc.get_images_with_instance_counts(
        db,
        org_id=org_scope(current_user),
        enabled_only=(enabled is True) if admin_user else True,
    )
    return [_to_response(image, count) for image, count in pairs]


@router.get("/{image_id}", response_model=OpenClawImageResponse)
async def get_openclaw_image(
    image_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    admin_user = is_admin(current_user)
    image, count = await image_svc.get_image_with_instance_count(
        db,
        image_id,
        org_id=org_scope(current_user),
        enabled_only=not admin_user,
    )
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw image not found")
    return _to_response(image, count)


@router.post("", response_model=OpenClawImageResponse, status_code=status.HTTP_201_CREATED)
async def create_openclaw_image(
    name: str = Form(...),
    source_type: OpenClawImageSourceType = Form(...),
    image_ref: str = Form(...),
    archive_url: str | None = Form(None),
    note: str | None = Form(None),
    enabled: bool = Form(True),
    file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    body = OpenClawImageCreate(
        name=name,
        source_type=source_type,
        image_ref=image_ref,
        archive_url=archive_url,
        note=note,
        enabled=enabled,
    )
    try:
        image = await image_svc.create_image(
            db,
            body,
            org_id=org_scope(current_user),
            uploaded_by=current_user.id,
            upload=file,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return _to_response(image)


@router.put("/{image_id}", response_model=OpenClawImageResponse)
async def update_openclaw_image(
    image_id: uuid.UUID,
    name: str | None = Form(None),
    source_type: OpenClawImageSourceType | None = Form(None),
    image_ref: str | None = Form(None),
    archive_url: str | None = Form(None),
    note: str | None = Form(None),
    enabled: bool | None = Form(None),
    file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    image = await image_svc.get_image(db, image_id, org_id=org_scope(current_user))
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw image not found")
    body = OpenClawImageUpdate(
        name=name,
        source_type=source_type,
        image_ref=image_ref,
        archive_url=archive_url,
        note=note,
        enabled=enabled,
    )
    try:
        image = await image_svc.update_image(
            db,
            image,
            body,
            uploaded_by=current_user.id,
            upload=file,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    current, count = await image_svc.get_image_with_instance_count(
        db,
        image.id,
        org_id=org_scope(current_user),
    )
    return _to_response(current or image, count)


@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_openclaw_image(
    image_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user("shell:update")),
):
    image = await image_svc.get_image(db, image_id, org_id=org_scope(current_user))
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OpenClaw image not found")
    try:
        await image_svc.delete_image(db, image)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return None


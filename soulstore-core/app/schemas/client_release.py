import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ClientReleaseProduct = Literal["desktop", "mobile"]
ClientReleaseChannel = Literal["stable", "beta", "internal"]
ClientReleaseStatus = Literal["draft", "published", "archived"]
ClientReleasePlatform = Literal["windows", "macos", "android", "ios"]
ClientReleaseAssetRole = Literal["installer", "package", "store_link", "manifest", "blockmap"]
ClientReleaseDeliveryType = Literal["uploaded_file", "external_url"]
ClientReleaseStorageBackend = Literal["local", "aliyun_oss", "external"]
PublicDownloadStatus = Literal["ready", "beta", "coming_soon"]


class ClientReleaseCreate(BaseModel):
    product: ClientReleaseProduct
    version: str
    build_number: int | None = Field(default=None, ge=1)
    channel: ClientReleaseChannel = "stable"
    title: str | None = None
    release_notes_markdown: str | None = ""
    upgrade_notes_markdown: str | None = ""
    force_update: bool = False


class ClientReleaseUpdate(BaseModel):
    product: ClientReleaseProduct | None = None
    version: str | None = None
    build_number: int | None = Field(default=None, ge=1)
    channel: ClientReleaseChannel | None = None
    title: str | None = None
    release_notes_markdown: str | None = None
    upgrade_notes_markdown: str | None = None
    force_update: bool | None = None


class ClientReleaseAssetCreate(BaseModel):
    platform: ClientReleasePlatform
    asset_role: ClientReleaseAssetRole
    delivery_type: ClientReleaseDeliveryType
    is_primary: bool = False
    is_public: bool = False
    label: str | None = None
    external_url: str | None = None
    sort_order: int = 0
    note: str | None = None


class ClientReleaseAssetUpdate(BaseModel):
    platform: ClientReleasePlatform | None = None
    asset_role: ClientReleaseAssetRole | None = None
    delivery_type: ClientReleaseDeliveryType | None = None
    is_primary: bool | None = None
    is_public: bool | None = None
    label: str | None = None
    external_url: str | None = None
    sort_order: int | None = None
    note: str | None = None


class ClientReleaseAssetResponse(BaseModel):
    id: uuid.UUID
    release_id: uuid.UUID
    platform: ClientReleasePlatform
    asset_role: ClientReleaseAssetRole
    delivery_type: ClientReleaseDeliveryType
    is_primary: bool
    is_public: bool
    label: str | None
    original_file_name: str | None
    storage_backend: ClientReleaseStorageBackend
    external_url: str | None
    content_type: str | None
    file_size_bytes: int | None
    file_sha256: str | None
    sort_order: int
    note: str | None
    download_url: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClientReleaseResponse(BaseModel):
    id: uuid.UUID
    product: ClientReleaseProduct
    version: str
    build_number: int | None
    channel: ClientReleaseChannel
    status: ClientReleaseStatus
    title: str | None
    release_notes_markdown: str
    upgrade_notes_markdown: str
    force_update: bool
    published_at: datetime | None
    created_by: uuid.UUID | None
    created_by_name: str | None = None
    updated_by: uuid.UUID | None
    updated_by_name: str | None = None
    asset_count: int = 0
    assets: list[ClientReleaseAssetResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PublicClientDownloadItemResponse(BaseModel):
    product: ClientReleaseProduct
    platform: ClientReleasePlatform
    status: PublicDownloadStatus
    version: str | None = None
    build_number: int | None = None
    channel: ClientReleaseChannel | None = None
    label: str
    title: str | None = None
    note: str | None = None
    download_url: str | None = None
    published_at: datetime | None = None
    force_update: bool = False


class PublicClientDownloadCatalogResponse(BaseModel):
    desktop: dict[str, PublicClientDownloadItemResponse]
    mobile: dict[str, PublicClientDownloadItemResponse]


class ClientUpdateCheckResponse(BaseModel):
    product: ClientReleaseProduct
    platform: ClientReleasePlatform
    channel: ClientReleaseChannel
    current_version: str | None = None
    current_build_number: int | None = None
    has_update: bool
    latest_version: str | None = None
    latest_build_number: int | None = None
    published_at: datetime | None = None
    force_update: bool = False
    upgrade_notes: str | None = None
    download_url: str | None = None
    download_page_url: str | None = None

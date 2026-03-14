import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DingtalkLoginPolicy = Literal["synced_only", "auto_create_within_org"]
DingtalkSyncStatus = Literal["active", "pending_sync", "removed"]


class DingtalkPublicLoginOptionResponse(BaseModel):
    org_id: uuid.UUID
    org_name: str


class DingtalkLoginOptionsResponse(BaseModel):
    organizations: list[DingtalkPublicLoginOptionResponse] = Field(default_factory=list)


class DingtalkPublicConfigResponse(BaseModel):
    enabled: bool
    org_id: uuid.UUID | None = None
    app_key: str = ""
    redirect_uri: str = ""


class DingtalkLoginRequest(BaseModel):
    auth_code: str
    org_id: uuid.UUID | None = None


class DingtalkBindRequest(BaseModel):
    auth_code: str
    org_id: uuid.UUID | None = None


class DingtalkDesktopLoginStartRequest(BaseModel):
    org_id: uuid.UUID | None = None
    redirect: str | None = "/desktop/workspaces"


class DingtalkDesktopLoginStartResponse(BaseModel):
    login_id: uuid.UUID
    org_id: uuid.UUID | None = None
    app_key: str
    redirect_uri: str
    state: str
    poll_token: str
    redirect: str
    auth_url: str | None = None
    expires_at: datetime


class DingtalkDesktopLoginCompleteRequest(BaseModel):
    auth_code: str
    state: str


class DingtalkDesktopLoginCompleteResponse(BaseModel):
    ok: bool = True
    login_id: uuid.UUID
    status: str
    redirect: str


class DingtalkDesktopLoginStatusResponse(BaseModel):
    login_id: uuid.UUID
    org_id: uuid.UUID | None = None
    status: str
    redirect: str
    expires_at: datetime
    authorized_at: datetime | None = None
    exchanged_at: datetime | None = None
    error_message: str | None = None


class DingtalkDesktopLoginExchangeRequest(BaseModel):
    login_id: uuid.UUID
    poll_token: str


class DingtalkMobileLoginStartRequest(BaseModel):
    org_id: uuid.UUID | None = None


class DingtalkMobileLoginStartResponse(BaseModel):
    login_id: uuid.UUID
    org_id: uuid.UUID | None = None
    app_key: str
    redirect_uri: str
    state: str
    redirect: str
    auth_url: str
    expires_at: datetime


class DingtalkMobileLoginExchangeRequest(BaseModel):
    auth_code: str
    state: str


class OrgDingtalkConfigUpsert(BaseModel):
    enabled: bool = False
    app_key: str = ""
    app_secret: str | None = None
    redirect_uri: str = ""
    login_policy: DingtalkLoginPolicy = "synced_only"
    corp_id: str | None = None


class OrgDingtalkConfigResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    enabled: bool
    app_key: str
    redirect_uri: str
    login_policy: DingtalkLoginPolicy
    corp_id: str | None
    has_secret: bool = False
    app_secret_masked: str = ""
    last_verified_at: datetime | None = None
    last_verified_result_json: dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DingtalkConfigVerifyResponse(BaseModel):
    ok: bool
    detail: str = ""
    corp_id: str | None = None
    checked_at: datetime


class DingtalkSyncJobResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    trigger_mode: str
    status: str
    started_by: uuid.UUID | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    summary_json: dict = Field(default_factory=dict)
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

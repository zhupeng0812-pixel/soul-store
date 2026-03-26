import uuid
from datetime import datetime
from typing import Any, Literal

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


class DingtalkDocsAuthorizationStartRequest(BaseModel):
    capability_set: list[str]


class DingtalkDocsFolderCreateRequest(BaseModel):
    workspace_id: str
    name: str
    parent_resource_id: str | None = None


class DingtalkDocsEditOperation(BaseModel):
    op: str
    sheet: str | None = None
    range: str | None = None
    header: list[str] | None = None
    rows: list[list[Any | None]] | None = None
    expected_values: list[list[Any | None]] | None = None
    values: list[list[Any | None]] | None = None
    selector: str | None = None
    description: str | None = None
    content: str | None = None


class DingtalkDocsEditSessionCreateRequest(BaseModel):
    resource_id: str
    workspace_id: str | None = None
    resource_name: str | None = None
    content_format: str | None = None
    source_version: str | None = None
    source_content_hash: str | None = None
    source_content: str
    change_request: str | None = None
    proposed_operations: list[DingtalkDocsEditOperation] = Field(default_factory=list)
    trace_id: str | None = None


class DingtalkDocsEditSessionResultRequest(BaseModel):
    status: str
    executor: str
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    applied_operations: list[DingtalkDocsEditOperation] = Field(default_factory=list)


class DingtalkDocsEditResultResource(BaseModel):
    resource_id: str | None = None
    resource_type: str | None = None
    workspace_id: str | None = None
    title: str | None = None
    url: str | None = None


class DingtalkDocsEditExecutionStartRequest(BaseModel):
    executor: str
    execution_mode: str = "external"
    executor_ref: str | None = None
    requested_operations: list[DingtalkDocsEditOperation] = Field(default_factory=list)
    trace_id: str | None = None


class DingtalkDocsEditExecutionHandoffRequest(BaseModel):
    handoff_mode: str = "dingtalk_cool_app"
    ttl_seconds: int | None = None


class DingtalkDocsEditExecutionEventRequest(BaseModel):
    event_type: str
    level: str = "info"
    message: str
    details: dict = Field(default_factory=dict)
    operations: list[DingtalkDocsEditOperation] = Field(default_factory=list)


class DingtalkDocsEditExecutionFinishRequest(BaseModel):
    status: str
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    applied_operations: list[DingtalkDocsEditOperation] = Field(default_factory=list)
    result_resource: DingtalkDocsEditResultResource | None = None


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

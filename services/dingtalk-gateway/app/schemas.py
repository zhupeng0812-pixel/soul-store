from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class UserRef(BaseModel):
    union_id: str | None = None
    staff_id: str | None = None
    open_id: str | None = None


class ConversationRef(BaseModel):
    chat_id: str | None = None
    thread_key: str | None = None
    message_id: str | None = None


class ResourceRef(BaseModel):
    resource_type: str
    resource_id: str | None = None


class AuditLog(BaseModel):
    action: str
    event_id: str | None = None
    message_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class EventEnvelope(BaseModel):
    event_id: str
    event_type: str
    source: str
    corp_id: str | None = None
    app_key: str | None = None
    tenant_key: str
    user_ref: UserRef = Field(default_factory=UserRef)
    conversation_ref: ConversationRef = Field(default_factory=ConversationRef)
    resource_ref: ResourceRef
    occurred_at: datetime
    dedupe_key: str
    trace_id: str | None = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)
    normalized_payload: dict[str, Any] = Field(default_factory=dict)
    status: str = "received"
    created_at: datetime
    updated_at: datetime


class EventDetail(EventEnvelope):
    audit_logs: list[AuditLog] = Field(default_factory=list)


class MessageContext(BaseModel):
    message_id: str
    direction: str
    conversation_ref: ConversationRef = Field(default_factory=ConversationRef)
    user_ref: UserRef = Field(default_factory=UserRef)
    body: dict[str, Any] = Field(default_factory=dict)
    delivery: dict[str, Any] = Field(default_factory=dict)
    in_reply_to: str | None = None
    trace_id: str | None = None
    created_at: datetime


class ApiEnvelope(BaseModel):
    ok: bool = True
    data: dict[str, Any] = Field(default_factory=dict)


class DocsPrincipalRef(BaseModel):
    soul_user_id: str
    union_id: str | None = None
    staff_id: str | None = None
    corp_id: str | None = None


class DocsAuthorizationStartRequest(BaseModel):
    principal_ref: DocsPrincipalRef
    capability_set: list[str]


class DocsAuthorizationStatusRecord(BaseModel):
    principal_ref: DocsPrincipalRef
    capability_set: list[str]
    scope_codes: list[str] = Field(default_factory=list)
    status: str
    auth_request_id: str | None = None
    authorization_id: str | None = None
    expires_at: datetime | None = None
    granted_at: datetime | None = None
    updated_at: datetime | None = None


class DocsAuthorizationCredentialRecord(BaseModel):
    authorization_id: str
    principal_ref: DocsPrincipalRef
    capability_set: list[str]
    scope_codes: list[str] = Field(default_factory=list)
    status: str
    access_token: str | None = None
    refresh_token: str | None = None
    expires_at: datetime | None = None
    granted_at: datetime | None = None
    updated_at: datetime | None = None


class DocsAuthorizationRequestRecord(BaseModel):
    auth_request_id: str
    principal_ref: DocsPrincipalRef
    capability_set: list[str]
    scope_codes: list[str]
    status: str
    auth_url: str
    expires_at: datetime
    requested_at: datetime
    completed_at: datetime | None = None
    authorization_id: str | None = None
    error_message: str | None = None


class DocsFolderCreateRequest(BaseModel):
    principal_ref: DocsPrincipalRef
    workspace_id: str
    name: str
    parent_resource_id: str | None = None


class DocsEditOperation(BaseModel):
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


class DocsEditResultResource(BaseModel):
    resource_id: str | None = None
    resource_type: str | None = None
    workspace_id: str | None = None
    title: str | None = None
    url: str | None = None


class DocsEditSessionCreateRequest(BaseModel):
    principal_ref: DocsPrincipalRef
    resource_id: str
    workspace_id: str | None = None
    resource_name: str | None = None
    content_format: str = "markdown"
    source_version: str | None = None
    source_content_hash: str | None = None
    source_content: str
    change_request: str | None = None
    proposed_operations: list[DocsEditOperation] = Field(default_factory=list)
    trace_id: str | None = None


class DocsEditSessionResultRequest(BaseModel):
    status: str
    executor: str
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    applied_operations: list[DocsEditOperation] = Field(default_factory=list)
    result_resource: DocsEditResultResource | None = None


class DocsEditExecutionStartRequest(BaseModel):
    executor: str
    execution_mode: str = "external"
    executor_ref: str | None = None
    requested_operations: list[DocsEditOperation] = Field(default_factory=list)
    trace_id: str | None = None


class DocsEditExecutionHandoffRequest(BaseModel):
    handoff_mode: str = "dingtalk_cool_app"
    ttl_seconds: int | None = None


class DocsEditExecutionEventAppendRequest(BaseModel):
    event_type: str
    level: str = "info"
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    operations: list[DocsEditOperation] = Field(default_factory=list)


class DocsEditExecutionFinishRequest(BaseModel):
    status: str
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    applied_operations: list[DocsEditOperation] = Field(default_factory=list)
    result_resource: DocsEditResultResource | None = None


class DocsEditExecutionEventRecord(BaseModel):
    execution_id: str
    edit_session_id: str
    sequence_no: int
    event_type: str
    level: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    operations: list[DocsEditOperation] = Field(default_factory=list)
    created_at: datetime


class DocsEditExecutionRecord(BaseModel):
    execution_id: str
    edit_session_id: str
    executor: str
    execution_mode: str
    executor_ref: str | None = None
    requested_operations: list[DocsEditOperation] = Field(default_factory=list)
    applied_operations: list[DocsEditOperation] = Field(default_factory=list)
    status: str
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    result_resource: DocsEditResultResource | None = None
    trace_id: str | None = None
    started_at: datetime
    updated_at: datetime
    finished_at: datetime | None = None


class DocsEditExecutionDetail(DocsEditExecutionRecord):
    events: list[DocsEditExecutionEventRecord] = Field(default_factory=list)


class DocsEditExecutionHandoffRecord(BaseModel):
    handoff_id: str
    edit_session_id: str
    execution_id: str
    executor: str
    handoff_mode: str
    status: str
    expires_at: datetime
    created_at: datetime
    last_used_at: datetime | None = None
    token: str | None = None


class DocsEditExecutionLaunchRecord(BaseModel):
    launch_id: str
    handoff_id: str
    execution_id: str
    status: str
    expires_at: datetime
    created_at: datetime
    last_used_at: datetime | None = None
    token: str | None = None


class DocsEditSessionRecord(BaseModel):
    edit_session_id: str
    principal_ref: DocsPrincipalRef
    resource_id: str
    workspace_id: str | None = None
    resource_name: str | None = None
    content_format: str = "markdown"
    source_version: str | None = None
    source_content_hash: str | None = None
    source_content: str
    change_request: str | None = None
    proposed_operations: list[DocsEditOperation] = Field(default_factory=list)
    applied_operations: list[DocsEditOperation] = Field(default_factory=list)
    status: str
    executor: str | None = None
    result_version: str | None = None
    result_content_hash: str | None = None
    result_content: str | None = None
    result_summary: str | None = None
    conflict_reason: str | None = None
    error_message: str | None = None
    result_resource: DocsEditResultResource | None = None
    trace_id: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class DocsEditTimelineRecord(BaseModel):
    session: DocsEditSessionRecord
    executions: list[DocsEditExecutionDetail] = Field(default_factory=list)


class DocsEditExecutionContext(BaseModel):
    handoff: DocsEditExecutionHandoffRecord
    session: DocsEditSessionRecord
    execution: DocsEditExecutionDetail


class DocsOverwriteRequest(BaseModel):
    principal_ref: DocsPrincipalRef
    content: str
    trace_id: str | None = None


class DocsCoolAppLaunchExchangeRequest(BaseModel):
    launch_token: str


class SendMessageRequest(BaseModel):
    conversation_ref: ConversationRef = Field(default_factory=ConversationRef)
    user_ref: UserRef = Field(default_factory=UserRef)
    text: str
    trace_id: str | None = None


class ReplyMessageRequest(BaseModel):
    in_reply_to: str
    text: str
    trace_id: str | None = None

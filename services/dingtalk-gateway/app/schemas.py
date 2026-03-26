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
    name: str
    parent_resource_id: str | None = None


class DocsOverwriteRequest(BaseModel):
    principal_ref: DocsPrincipalRef
    content: str
    trace_id: str | None = None


class SendMessageRequest(BaseModel):
    conversation_ref: ConversationRef = Field(default_factory=ConversationRef)
    user_ref: UserRef = Field(default_factory=UserRef)
    text: str
    trace_id: str | None = None


class ReplyMessageRequest(BaseModel):
    in_reply_to: str
    text: str
    trace_id: str | None = None

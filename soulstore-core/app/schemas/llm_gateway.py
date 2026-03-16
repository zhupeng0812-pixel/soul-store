import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.api.token_usage import UserQuotaSummaryResponse


class LLMClientKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    notes: str | None = None
    expires_at: datetime | None = None
    allowed_models: list[str] | None = None


class LLMClientKeyResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    org_id: uuid.UUID | None = None
    name: str
    key_prefix: str
    status: str
    is_default: bool
    source_type: str
    notes: str | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None
    allowed_endpoints: list[str]
    allowed_models: list[str]
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LLMClientKeyCreateResponse(LLMClientKeyResponse):
    key: str


class LLMClientKeyRotateResponse(LLMClientKeyResponse):
    key: str


class LLMGatewayPublishedModel(BaseModel):
    published_name: str
    litellm_model: str
    provider_name: str | None = None
    model_id: uuid.UUID | None = None
    display_name: str | None = None
    source: str


class LLMGatewayAccessInfoResponse(BaseModel):
    base_url: str
    default_key_id: uuid.UUID
    default_key_prefix: str
    supported_endpoints: list[str]
    models: list[LLMGatewayPublishedModel]
    quota_summary: UserQuotaSummaryResponse


class LLMModelRouteCreate(BaseModel):
    provider_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    published_name: str | None = Field(default=None, min_length=1, max_length=128)
    litellm_model: str | None = Field(default=None, min_length=1, max_length=256)
    enabled: bool = True
    notes: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class LLMModelRouteUpdate(BaseModel):
    published_name: str | None = Field(default=None, min_length=1, max_length=128)
    litellm_model: str | None = Field(default=None, min_length=1, max_length=256)
    enabled: bool | None = None
    notes: str | None = None
    config: dict[str, Any] | None = None


class LLMModelRouteResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None = None
    provider_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    published_name: str
    litellm_model: str
    provider_name_snapshot: str | None = None
    model_name_snapshot: str | None = None
    enabled: bool
    notes: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LLMGatewayRequestResponse(BaseModel):
    id: uuid.UUID
    request_id: str
    org_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    client_key_id: uuid.UUID | None = None
    route_id: uuid.UUID | None = None
    instance_id: uuid.UUID | None = None
    provider_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    session_key: str | None = None
    run_id: str | None = None
    source_type: str
    endpoint: str
    http_method: str
    model_requested: str | None = None
    model_published: str | None = None
    litellm_model: str | None = None
    provider_name: str | None = None
    stream: bool
    upstream_request_id: str | None = None
    response_status_code: int | None = None
    upstream_status_code: int | None = None
    latency_ms: int | None = None
    record_status: str
    error_type: str | None = None
    error_message: str | None = None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    usage_payload_raw: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

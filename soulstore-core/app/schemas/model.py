"""Phase 9 — Model Management Pydantic schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# ── Provider ────────────────────────────────────────────────────


class ModelProviderCreate(BaseModel):
    name: str
    display_name: str
    api_type: str = "openai-completions"
    base_url: str
    api_key: str | None = None
    enabled: bool = True
    config: dict = Field(default_factory=dict)


class ModelProviderUpdate(BaseModel):
    name: str | None = None
    display_name: str | None = None
    api_type: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    config: dict | None = None


class ProviderBrief(BaseModel):
    id: uuid.UUID
    name: str
    display_name: str

    model_config = {"from_attributes": True}


class ModelProviderResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    name: str
    display_name: str
    api_type: str
    base_url: str
    has_api_key: bool = False
    is_builtin: bool
    enabled: bool
    model_count: int = 0
    config: dict
    last_check_at: datetime | None = None
    last_check_ok: bool | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Model ───────────────────────────────────────────────────────


class ModelCreate(BaseModel):
    model_id: str
    display_name: str
    description: str | None = None
    reasoning: bool = False
    input_modalities: list[str] | None = None
    output_modalities: list[str] | None = None
    context_window: int | None = None
    max_tokens: int | None = None
    cost_input: float | None = None
    cost_output: float | None = None
    cost_cache_read: float | None = None
    cost_cache_write: float | None = None
    enabled: bool = True
    sort_order: int = 0
    config: dict = Field(default_factory=dict)


class ModelUpdate(BaseModel):
    model_id: str | None = None
    display_name: str | None = None
    description: str | None = None
    reasoning: bool | None = None
    input_modalities: list[str] | None = None
    output_modalities: list[str] | None = None
    context_window: int | None = None
    max_tokens: int | None = None
    cost_input: float | None = None
    cost_output: float | None = None
    cost_cache_read: float | None = None
    cost_cache_write: float | None = None
    enabled: bool | None = None
    sort_order: int | None = None
    config: dict | None = None


class ModelResponse(BaseModel):
    id: uuid.UUID
    provider_id: uuid.UUID
    provider: ProviderBrief | None = None
    model_id: str
    display_name: str
    description: str | None
    full_name: str = ""
    reasoning: bool
    input_modalities: list[str]
    output_modalities: list[str]
    context_window: int | None
    max_tokens: int | None
    cost_input: float | None
    cost_output: float | None
    cost_cache_read: float | None
    cost_cache_write: float | None
    enabled: bool
    sort_order: int
    config: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Instance Model ──────────────────────────────────────────────


class InstanceModelItem(BaseModel):
    model_id: uuid.UUID
    is_default: bool = False
    api_key: str | None = None
    config: dict = Field(default_factory=dict)


class InstanceModelsSet(BaseModel):
    models: list[InstanceModelItem]


class InstanceModelResponse(BaseModel):
    id: uuid.UUID
    model: ModelResponse | None = None
    is_default: bool
    has_api_key: bool = False
    config: dict
    sort_order: int

    model_config = {"from_attributes": True}


# ── Test / Connection ───────────────────────────────────────────


class ProviderTestConnectionRequest(BaseModel):
    api_type: str
    base_url: str
    api_key: str


class ModelTestCompletionRequest(BaseModel):
    provider_id: uuid.UUID | None = None
    api_type: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    model_id: str


class TestResult(BaseModel):
    success: bool
    latency_ms: int
    first_token_ms: int | None = None
    message: str
    response_preview: str | None = None
    error: dict | None = None
    tested_at: datetime


# ── Playground ──────────────────────────────────────────────────


class PlaygroundSessionCreate(BaseModel):
    model_id: uuid.UUID
    title: str | None = None
    params: dict = Field(default_factory=dict)


class PlaygroundSessionResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    model: ModelResponse | None = None
    title: str | None
    params: dict
    message_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PlaygroundSendRequest(BaseModel):
    message: str
    params_override: dict | None = None


class PlaygroundMessageResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str | None
    token_input: int | None
    token_output: int | None
    latency_ms: int | None
    first_token_ms: int | None
    error: str | None
    cost_usd: float | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Health Monitor ───────────────────────────────────────────────


class ProviderHealthLog(BaseModel):
    id: uuid.UUID
    provider_id: uuid.UUID
    success: bool
    latency_ms: int | None
    error: str | None
    checked_at: datetime

    model_config = {"from_attributes": True}


class ProbeAllResult(BaseModel):
    probed: int
    ok: int
    fail: int


# ── System Prompt Templates ──────────────────────────────────────


class SystemPromptTemplateCreate(BaseModel):
    name: str
    content: str


class SystemPromptTemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    content: str
    org_id: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

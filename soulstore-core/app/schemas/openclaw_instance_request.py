import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


REQUEST_VALID_TRANSITIONS: dict[str, list[str]] = {
    "pending_review": ["approved", "rejected", "failed", "cancelled"],
    "approved": ["provisioning", "failed", "cancelled"],
    "provisioning": ["fulfilled", "failed", "cancelled"],
    "rejected": [],
    "fulfilled": [],
    "failed": [],
    "cancelled": [],
}


def validate_request_transition(current: str, target: str) -> None:
    allowed = REQUEST_VALID_TRANSITIONS.get(current, [])
    if target not in allowed:
        raise ValueError(
            f"Cannot transition from '{current}' to '{target}'. Allowed: {allowed}"
        )


class OpenClawInstanceRequestCreate(BaseModel):
    class RequestedModelItem(BaseModel):
        model_id: uuid.UUID

    name: str = Field(..., min_length=1, max_length=255)
    reason: str | None = Field(None, max_length=2000)
    image_id: uuid.UUID | None = None
    soul_id: uuid.UUID | None = None
    models: list[RequestedModelItem] = Field(default_factory=list)
    default_model_id: uuid.UUID | None = None
    model_provider: str = "anthropic"
    model_name: str = "anthropic/claude-sonnet-4-20250514"
    model_base_url: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("name cannot be empty")
        return normalized

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_model_selection(self) -> "OpenClawInstanceRequestCreate":
        requested_ids = [item.model_id for item in self.models]
        if len(requested_ids) != len(set(requested_ids)):
            raise ValueError("models contains duplicate model_id values")
        if requested_ids and self.default_model_id is None:
            self.default_model_id = requested_ids[0]
        if self.default_model_id is not None and not requested_ids:
            raise ValueError("default_model_id requires at least one selected model")
        if self.default_model_id is not None and self.default_model_id not in requested_ids:
            raise ValueError("default_model_id must be included in models")
        return self


class OpenClawInstanceRequestResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID | None
    requester_id: uuid.UUID
    reviewed_by: uuid.UUID | None
    instance_id: uuid.UUID | None
    target_ecs_id: uuid.UUID | None
    image_id: uuid.UUID | None
    default_model_id: uuid.UUID | None
    soul_id: uuid.UUID | None
    name: str
    reason: str | None
    requested_model_ids: list[str]
    model_provider: str | None
    model_name: str | None
    model_base_url: str | None
    status: str
    approval_mode: str
    review_note: str | None
    failure_reason: str | None
    reviewed_at: datetime | None
    fulfilled_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

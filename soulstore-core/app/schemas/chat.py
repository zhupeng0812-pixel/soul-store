import uuid
from datetime import datetime
from pydantic import BaseModel


class ChatSendRequest(BaseModel):
    instance_id: uuid.UUID
    message: str
    session_key: str | None = None


class ChatSendResponse(BaseModel):
    message_id: uuid.UUID
    session_key: str


class ChatMessageResponse(BaseModel):
    id: uuid.UUID
    instance_id: uuid.UUID
    session_key: str
    role: str
    content: str | None
    metadata_json: dict | None = None
    run_id: str | None = None
    parent_message_id: uuid.UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionResponse(BaseModel):
    session_key: str
    instance_id: uuid.UUID
    message_count: int
    last_message_at: datetime | None = None

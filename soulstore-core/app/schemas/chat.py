<<<<<<< HEAD
import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, field_validator


class ChatAttachment(BaseModel):
    """聊天消息附件（图片或文件）。"""
    type: Literal["image", "file"]
    path: str          # workspace 相对路径，如 uploads/xxx.png
    name: str          # 原始文件名
    size: int = 0      # 字节数
    mime_type: str | None = None


=======
import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, field_validator


class ChatAttachment(BaseModel):
    """聊天消息附件（图片或文件）。"""
    type: Literal["image", "file"]
    path: str          # workspace 相对路径，如 uploads/xxx.png
    name: str          # 原始文件名
    size: int = 0      # 字节数
    mime_type: str | None = None


>>>>>>> 4c1dcd1 (Add model selection and soul config)
class ChatSendRequest(BaseModel):
    instance_id: uuid.UUID
    message: str
    session_key: str | None = None
<<<<<<< HEAD
    attachments: list[ChatAttachment] = []

    @field_validator("attachments")
    @classmethod
    def validate_attachments(cls, v: list[ChatAttachment]) -> list[ChatAttachment]:
        for att in v:
            if att.type == "image" and att.size > 5 * 1024 * 1024:
                raise ValueError(f"图片附件 {att.name} 超过 5MB 限制")
            if att.type == "file" and att.size > 20 * 1024 * 1024:
                raise ValueError(f"文件附件 {att.name} 超过 20MB 限制")
        return v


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
    attachments: list[ChatAttachment] = []

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_with_attachments(cls, msg: object) -> "ChatMessageResponse":
        obj = cls.model_validate(msg)
        meta = obj.metadata_json or {}
        raw_attachments = meta.get("attachments", [])
        obj.attachments = [ChatAttachment.model_validate(a) for a in raw_attachments]
        return obj


class ChatSessionResponse(BaseModel):
    session_key: str
    instance_id: uuid.UUID
    owner_id: uuid.UUID | None = None
    message_count: int
    last_message_at: datetime | None = None
    first_message: str | None = None
    title: str | None = None
    total_tokens: int = 0        # 基于消息字符数估算的 token 用量（chars/4），OpenClaw 不上报实际用量


class ChatSessionUpdateRequest(BaseModel):
    title: str
=======
    model: str | None = None
    attachments: list[ChatAttachment] = []

    @field_validator("attachments")
    @classmethod
    def validate_attachments(cls, v: list[ChatAttachment]) -> list[ChatAttachment]:
        for att in v:
            if att.type == "image" and att.size > 5 * 1024 * 1024:
                raise ValueError(f"图片附件 {att.name} 超过 5MB 限制")
            if att.type == "file" and att.size > 20 * 1024 * 1024:
                raise ValueError(f"文件附件 {att.name} 超过 20MB 限制")
        return v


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
    attachments: list[ChatAttachment] = []

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_with_attachments(cls, msg: object) -> "ChatMessageResponse":
        obj = cls.model_validate(msg)
        meta = obj.metadata_json or {}
        raw_attachments = meta.get("attachments", [])
        obj.attachments = [ChatAttachment.model_validate(a) for a in raw_attachments]
        return obj


class ChatSessionResponse(BaseModel):
    session_key: str
    instance_id: uuid.UUID
    owner_id: uuid.UUID | None = None
    message_count: int
    last_message_at: datetime | None = None
    first_message: str | None = None
    title: str | None = None
    total_tokens: int = 0        # 基于消息字符数估算的 token 用量（chars/4），OpenClaw 不上报实际用量


class ChatSessionUpdateRequest(BaseModel):
    title: str
>>>>>>> 4c1dcd1 (Add model selection and soul config)

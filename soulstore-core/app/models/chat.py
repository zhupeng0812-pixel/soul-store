"""聊天消息 & Agent 运行记录模型。"""
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ChatMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """一条聊天消息（用户发送 or AI 回复）。"""
    __tablename__ = "chat_messages"

    instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="CASCADE"), nullable=False
    )
    session_key: Mapped[str] = mapped_column(String, nullable=False, index=True)

    role: Mapped[str] = mapped_column(String, nullable=False)  # user / assistant / system / tool
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    run_id: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )


class AgentRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """一次 Agent 运行记录。"""
    __tablename__ = "agent_runs"

    instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="CASCADE"), nullable=False
    )
    session_key: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    run_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)

    model: Mapped[str | None] = mapped_column(String, nullable=True)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    assistant_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    success: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    usage_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SoulSyncEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Records every sync event between soul-agent sidecars and Core."""

    __tablename__ = "soul_sync_events"

    soul_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("souls.id", ondelete="CASCADE"), nullable=False
    )
    instance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="SET NULL"), nullable=True
    )

    # "push" | "pull" | "heartbeat"
    direction: Mapped[str] = mapped_column(String, nullable=False)

    # e.g. "MEMORY.md" or None for full sync
    field: Mapped[str | None] = mapped_column(String, nullable=True)

    content: Mapped[str | None] = mapped_column(Text, nullable=True)

    local_version: Mapped[int] = mapped_column(Integer, default=0)
    core_version: Mapped[int] = mapped_column(Integer, default=0)

    # "merged" | "pending_review" | "rejected" | "conflict" | "ok"
    status: Mapped[str] = mapped_column(String, nullable=False)

    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    change_summary: Mapped[str | None] = mapped_column(String, nullable=True)

import uuid

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Possession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "possessions"
    __table_args__ = (UniqueConstraint("soul_id", "shell_id", name="uq_possession_soul_shell"),)

    soul_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("souls.id"), nullable=False
    )
    shell_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id"), nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

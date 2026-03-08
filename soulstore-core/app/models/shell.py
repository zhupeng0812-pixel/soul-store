import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Shell(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "shells"

    name: Mapped[str] = mapped_column(String, nullable=False)
    shell_type: Mapped[str] = mapped_column(String, default="generic")
    agent_type: Mapped[str] = mapped_column(String, default="openclaw")
    source: Mapped[str] = mapped_column(String, default="manual")

    provision: Mapped[dict] = mapped_column(JSON, default=lambda: {})
    endpoints: Mapped[dict] = mapped_column(JSON, default=lambda: {})
    network: Mapped[dict] = mapped_column(JSON, default=lambda: {})
    capabilities: Mapped[dict] = mapped_column(JSON, default=lambda: {})
    hardware: Mapped[dict] = mapped_column(JSON, default=lambda: {})
    health: Mapped[dict] = mapped_column(JSON, default=lambda: {"status": "unknown"})

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    ecs_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ecs_instances.id", ondelete="SET NULL"), nullable=True
    )
    soul_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("souls.id"), nullable=True
    )

    __mapper_args__ = {
        "polymorphic_on": "shell_type",
        "polymorphic_identity": "generic",
    }

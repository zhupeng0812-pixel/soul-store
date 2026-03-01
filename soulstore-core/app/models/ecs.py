import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EcsInstance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ecs_instances"

    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)

    provider: Mapped[str] = mapped_column(String, nullable=False, default="aliyun")
    region: Mapped[str | None] = mapped_column(String, nullable=True)
    instance_id: Mapped[str | None] = mapped_column(String, nullable=True)
    instance_type: Mapped[str | None] = mapped_column(String, nullable=True)
    image_id: Mapped[str | None] = mapped_column(String, nullable=True)

    network: Mapped[dict] = mapped_column(JSON, default=lambda: {}, nullable=True)
    hardware: Mapped[dict] = mapped_column(JSON, default=lambda: {}, nullable=True)

    ssh_host: Mapped[str] = mapped_column(String, nullable=False)
    ssh_port: Mapped[int] = mapped_column(Integer, nullable=False, default=22)
    ssh_username: Mapped[str] = mapped_column(String, nullable=False)
    ssh_auth_type: Mapped[str] = mapped_column(String, nullable=False)  # password | key

    status: Mapped[str] = mapped_column(String, nullable=False, default="unknown")

    shell_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id"), nullable=True
    )
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    tags: Mapped[list] = mapped_column(ARRAY(String), default=lambda: [], nullable=True)


class EcsSshCredential(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ecs_ssh_credentials"

    ecs_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ecs_instances.id", ondelete="CASCADE"),
        nullable=False, unique=True
    )
    encrypted_password: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_private_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_passphrase: Mapped[str | None] = mapped_column(Text, nullable=True)

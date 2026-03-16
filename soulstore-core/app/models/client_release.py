import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.client_release_asset import ClientReleaseAsset
    from app.models.user import User


class ClientRelease(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "client_releases"
    __table_args__ = (
        UniqueConstraint(
            "product",
            "channel",
            "version",
            name="uq_client_releases_product_channel_version",
        ),
    )

    product: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    build_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="stable")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    release_notes_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    upgrade_notes_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    force_update: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    creator: Mapped["User | None"] = relationship("User", foreign_keys=[created_by], lazy="selectin")
    updater: Mapped["User | None"] = relationship("User", foreign_keys=[updated_by], lazy="selectin")
    assets: Mapped[list["ClientReleaseAsset"]] = relationship(
        "ClientReleaseAsset",
        back_populates="release",
        cascade="all, delete-orphan",
        order_by="ClientReleaseAsset.sort_order.asc(), ClientReleaseAsset.created_at.asc()",
        lazy="selectin",
    )

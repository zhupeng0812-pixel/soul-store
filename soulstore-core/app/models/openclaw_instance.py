import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.shell import Shell


class OpenClawInstance(Shell):
    """OpenClaw 实例 —— Shell 的子类（Joined Table Inheritance）。

    存储 OpenClaw 部署相关的专属字段，与 shells 表通过主键关联。
    """

    __tablename__ = "openclaw_instances"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="CASCADE"), primary_key=True
    )

    # Gateway 配置
    gateway_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    bridge_token: Mapped[str | None] = mapped_column(Text, nullable=True)

    # AI 模型
    model_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String, nullable=True)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 部署信息
    openclaw_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    docker_compose_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    deploy_status: Mapped[str] = mapped_column(String, default="pending")
    deployed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Bridge 连接状态（运行时，由 WS 连接池更新）
    bridge_connected: Mapped[bool] = mapped_column(Boolean, default=False)

    # Soul-Agent sidecar
    soul_agent_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    soul_agent_container_name: Mapped[str | None] = mapped_column(String, nullable=True)
    soul_agent_last_sync: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    soul_agent_status: Mapped[str | None] = mapped_column(String, nullable=True)

    # Shell 环境信息（Sidecar 采集上报）
    available_bins: Mapped[list[str]] = mapped_column(
        ARRAY(String(128)), nullable=False, default=list, server_default="{}"
    )
    available_env: Mapped[list[str]] = mapped_column(
        ARRAY(String(128)), nullable=False, default=list, server_default="{}"
    )
    platform_os: Mapped[str] = mapped_column(
        String(32), nullable=False, default="linux", server_default="linux"
    )

    __mapper_args__ = {
        "polymorphic_identity": "openclaw",
    }

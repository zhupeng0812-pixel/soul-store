"""
数据库模型 & 初始化
使用 SQLAlchemy async + aiosqlite（SQLite）
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional, Any

from sqlalchemy import (
    String, Text, Integer, Boolean, Float, DateTime, Index
)
from sqlalchemy.ext.asyncio import (
    AsyncSession, create_async_engine, async_sessionmaker
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import get_settings


settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=False,
    connect_args={"check_same_thread": False},
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


class MessageEvent(Base):
    """所有消息事件的持久化记录"""
    __tablename__ = "message_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    session_key: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    run_id: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    channel: Mapped[Optional[str]] = mapped_column(String(128))
    account_id: Mapped[Optional[str]] = mapped_column(String(256))
    conversation_id: Mapped[Optional[str]] = mapped_column(String(256))
    payload: Mapped[Optional[str]] = mapped_column(Text)  # JSON
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )

    def set_payload(self, data: Any) -> None:
        self.payload = json.dumps(data, ensure_ascii=False, default=str)

    def get_payload(self) -> Any:
        if self.payload:
            return json.loads(self.payload)
        return None


class AgentRun(Base):
    """Agent 运行记录（llm_output + agent_end 汇聚）"""
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[str]] = mapped_column(String(256), unique=True, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    session_key: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    agent_id: Mapped[Optional[str]] = mapped_column(String(256))
    provider: Mapped[Optional[str]] = mapped_column(String(128))
    model: Mapped[Optional[str]] = mapped_column(String(256))
    assistant_text: Mapped[Optional[str]] = mapped_column(Text)  # 完整输出文本
    usage: Mapped[Optional[str]] = mapped_column(Text)  # JSON
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    success: Mapped[Optional[bool]] = mapped_column(Boolean)
    stop_reason: Mapped[Optional[str]] = mapped_column(String(128))
    duration_ms: Mapped[Optional[float]] = mapped_column(Float)
    message_count: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class AgentEventChunk(Base):
    """Gateway WS 推送的流式 agent_event 记录"""
    __tablename__ = "agent_event_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    session_key: Mapped[Optional[str]] = mapped_column(String(256), index=True)
    stream: Mapped[Optional[str]] = mapped_column(String(128))
    seq: Mapped[Optional[int]] = mapped_column(Integer)
    data: Mapped[Optional[str]] = mapped_column(Text)  # JSON
    ts: Mapped[Optional[int]] = mapped_column(Integer)  # gateway timestamp
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_agent_event_chunks_run_seq", "run_id", "seq"),
    )


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

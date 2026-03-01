"""
bridge-server 配置管理
"""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenClaw Gateway
    openclaw_gateway_url: str = "ws://127.0.0.1:18789"
    openclaw_gateway_token: Optional[str] = None

    # Server
    host: str = "0.0.0.0"
    port: int = 8080

    # 泳道
    lane: str = ""

    # 数据库
    database_url: str = "sqlite+aiosqlite:///./bridge.db"

    # 日志
    log_level: str = "INFO"

    # 安审
    moderation_enabled: bool = True
    moderation_block_keywords: str = ""  # 逗号分隔

    # SSE
    sse_enabled: bool = True

    @property
    def block_keywords(self) -> list[str]:
        if not self.moderation_block_keywords:
            return []
        return [kw.strip() for kw in self.moderation_block_keywords.split(",") if kw.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

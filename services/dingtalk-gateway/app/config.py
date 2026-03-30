from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SERVICE_ROOT = Path(__file__).resolve().parent.parent
_REPO_ROOT = _SERVICE_ROOT.parent.parent


class GatewaySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DINGTALK_GATEWAY_",
        env_file=(_SERVICE_ROOT / ".env", _REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_name: str = "dingtalk-gateway"
    version: str = "0.1.0"
    database_path: str = Field(default="./data/dingtalk-gateway.sqlite3")
    internal_token: str = Field(default="dev-internal-token")
    base_url: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_BASE_URL",
            "SOULSTORE_DINGTALK_GATEWAY_BASE_URL",
        ),
    )
    callback_signing_secret: str = ""
    callback_signing_header: str = "X-Dingtalk-Signature"
    app_key: str = Field(
        default="",
        validation_alias=AliasChoices("DINGTALK_GATEWAY_APP_KEY", "SOULSTORE_DINGTALK_APP_KEY"),
    )
    app_secret: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_APP_SECRET",
            "SOULSTORE_DINGTALK_APP_SECRET",
        ),
    )
    agent_id: str = Field(
        default="",
        validation_alias=AliasChoices("DINGTALK_GATEWAY_AGENT_ID", "SOULSTORE_DINGTALK_AGENT_ID"),
    )
    stream_local_ip: str = Field(
        default="",
        validation_alias=AliasChoices("DINGTALK_GATEWAY_STREAM_LOCAL_IP", "SOULSTORE_DINGTALK_STREAM_LOCAL_IP"),
    )
    stream_reconnect_delay_seconds: float = 2.0

    @classmethod
    def from_overrides(cls, overrides: Mapping[str, Any] | None = None) -> "GatewaySettings":
        base = cls()
        if not overrides:
            return base
        return base.model_copy(update=dict(overrides))


class HealthPayload(BaseModel):
    ok: bool = True
    service: str
    version: str
    storage: str
    dingtalk: dict[str, Any]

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
    docs_auth_redirect_uri: str = ""
    docs_auth_request_ttl_seconds: int = 600
    docs_execution_handoff_ttl_seconds: int = 900
    docs_execution_launch_ttl_seconds: int = 300
    docs_cool_app_dist_path: str = ""
    docs_read_meta_scope: str = ""
    docs_create_folder_scope: str = ""
    docs_overwrite_scope: str = ""

    @classmethod
    def from_overrides(cls, overrides: Mapping[str, Any] | None = None) -> "GatewaySettings":
        base = cls()
        if not overrides:
            return base
        return base.model_copy(update=dict(overrides))

    def docs_scope_codes_for_capabilities(self, capability_set: list[str]) -> list[str]:
        mapping = {
            "docs.read_meta": self.docs_read_meta_scope.strip(),
            "docs.create_folder": self.docs_create_folder_scope.strip(),
            "docs.overwrite": self.docs_overwrite_scope.strip(),
        }
        missing = sorted(capability for capability in capability_set if capability not in mapping or not mapping[capability])
        if missing:
            raise ValueError(f"Missing DingTalk docs scope mapping for capabilities: {', '.join(missing)}")
        scope_codes = ["openid", "corpid"]
        for capability in sorted(set(capability_set)):
            scope_codes.append(mapping[capability])
        return list(dict.fromkeys(scope_codes))


class HealthPayload(BaseModel):
    ok: bool = True
    service: str
    version: str
    storage: str
    dingtalk: dict[str, Any]

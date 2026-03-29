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
    docs_auth_redirect_uri: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI",
            "SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI",
        ),
    )
    docs_auth_request_ttl_seconds: int = 600
    docs_execution_handoff_ttl_seconds: int = 900
    docs_execution_launch_ttl_seconds: int = 300
    docs_cool_app_dist_path: str = ""
    docs_read_meta_scope: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE",
            "SOULSTORE_DINGTALK_DOCS_READ_META_SCOPE",
        ),
    )
    docs_create_folder_scope: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE",
            "SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE",
        ),
    )
    docs_overwrite_scope: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE",
            "SOULSTORE_DINGTALK_DOCS_OVERWRITE_SCOPE",
        ),
    )
    docs_workbook_read_scope: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE",
            "SOULSTORE_DINGTALK_DOCS_WORKBOOK_READ_SCOPE",
        ),
    )
    docs_workbook_write_scope: str = Field(
        default="",
        validation_alias=AliasChoices(
            "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE",
            "SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE",
        ),
    )

    @classmethod
    def from_overrides(cls, overrides: Mapping[str, Any] | None = None) -> "GatewaySettings":
        base = cls()
        if not overrides:
            return base
        return base.model_copy(update=dict(overrides))

    def docs_authorization_readiness(self) -> dict[str, bool]:
        redirect_uri_present = bool(self.docs_auth_redirect_uri.strip())
        read_meta_scope_present = bool(self.docs_read_meta_scope.strip())
        create_folder_scope_present = bool(self.docs_create_folder_scope.strip())
        overwrite_scope_present = bool(self.docs_overwrite_scope.strip())
        workbook_read_scope_present = bool(self.docs_workbook_read_scope.strip())
        workbook_write_scope_present = bool(self.docs_workbook_write_scope.strip())
        return {
            "docs_auth_redirect_uri_present": redirect_uri_present,
            "docs_read_meta_scope_present": read_meta_scope_present,
            "docs_create_folder_scope_present": create_folder_scope_present,
            "docs_overwrite_scope_present": overwrite_scope_present,
            "docs_workbook_read_scope_present": workbook_read_scope_present,
            "docs_workbook_write_scope_present": workbook_write_scope_present,
            "docs_auth_ready": (
                redirect_uri_present
                and read_meta_scope_present
                and create_folder_scope_present
                and overwrite_scope_present
                and workbook_read_scope_present
                and workbook_write_scope_present
            ),
        }

    def require_docs_auth_redirect_uri(self) -> str:
        redirect_uri = self.docs_auth_redirect_uri.strip()
        if not redirect_uri:
            raise ValueError(
                "Missing DingTalk docs authorization redirect URI: "
                "set DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI "
                "(or SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI)"
            )
        return redirect_uri

    def docs_scope_codes_for_capabilities(self, capability_set: list[str]) -> list[str]:
        mapping = {
            "docs.read_meta": [self.docs_read_meta_scope.strip()],
            "docs.create_folder": [self.docs_create_folder_scope.strip()],
            "docs.overwrite": [
                self.docs_overwrite_scope.strip(),
                self.docs_workbook_read_scope.strip(),
                self.docs_workbook_write_scope.strip(),
            ],
        }
        env_names = {
            "docs.read_meta": ["DINGTALK_GATEWAY_DOCS_READ_META_SCOPE"],
            "docs.create_folder": ["DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE"],
            "docs.overwrite": [
                "DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE",
                "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE",
                "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE",
            ],
        }
        missing_settings: list[str] = []
        missing_capabilities: list[str] = []
        for capability in sorted(set(capability_set)):
            configured_codes = [code for code in mapping.get(capability, []) if code]
            expected_names = env_names.get(capability, ["unknown"])
            if not configured_codes or len(configured_codes) != len(expected_names):
                missing_capabilities.append(capability)
                for env_name, code in zip(expected_names, mapping.get(capability, []), strict=False):
                    if not code:
                        missing_settings.append(f"{capability} -> {env_name}")
                if capability not in mapping:
                    missing_settings.append(f"{capability} -> unknown")
        if missing_capabilities:
            raise ValueError(
                "Missing DingTalk docs scope mapping for capabilities: "
                f"{', '.join(missing_capabilities)}. Configure {', '.join(missing_settings)}"
            )
        scope_codes = ["openid", "corpid"]
        for capability in sorted(set(capability_set)):
            scope_codes.extend(mapping[capability])
        return list(dict.fromkeys(scope_codes))


class HealthPayload(BaseModel):
    ok: bool = True
    service: str
    version: str
    storage: str
    dingtalk: dict[str, Any]

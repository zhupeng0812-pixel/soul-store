"""OpenClaw 渠道配置与手工 openclaw.json 管理。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.models.openclaw_instance import OpenClawInstance
from app.utils.crypto import decrypt_credential

OPENCLAW_SETTINGS_KEY = "openclaw_settings"
MANUAL_SECRET_ENV_KEY = "manual_secret_env"
OPENCLAW_CHANNEL_KEYS = ("feishu", "dingtalk", "discord")

DINGTALK_CONNECTOR_NAME = "dingtalk-connector"
DINGTALK_CONNECTOR_PACKAGE = "@dingtalk-real-ai/dingtalk-connector"
DINGTALK_CONNECTOR_VERSION = "0.7.9"
DINGTALK_CONNECTOR_SPEC = f"{DINGTALK_CONNECTOR_PACKAGE}@{DINGTALK_CONNECTOR_VERSION}"
DINGTALK_CONNECTOR_PATH = "/home/node/.openclaw/extensions/dingtalk-connector"


def _copy_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return deepcopy(value)
    return {}


def _clean_string_list(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    return [str(item).strip() for item in items if str(item).strip()]


def _ensure_settings(instance: OpenClawInstance) -> tuple[dict[str, Any], dict[str, Any]]:
    provision = _copy_mapping(getattr(instance, "provision", None))
    settings = _copy_mapping(provision.get(OPENCLAW_SETTINGS_KEY))
    return provision, settings


def get_channel_settings(instance: OpenClawInstance) -> dict[str, dict[str, Any]]:
    _, settings = _ensure_settings(instance)
    channels = _copy_mapping(settings.get("channels"))
    return {
        "feishu": _copy_mapping(channels.get("feishu")),
        "dingtalk": _copy_mapping(channels.get("dingtalk")),
        "discord": _copy_mapping(channels.get("discord")),
    }


def save_channel_settings(instance: OpenClawInstance, channels: dict[str, dict[str, Any]]) -> None:
    provision, settings = _ensure_settings(instance)
    settings["channels"] = {
        "feishu": _copy_mapping(channels.get("feishu")),
        "dingtalk": _copy_mapping(channels.get("dingtalk")),
        "discord": _copy_mapping(channels.get("discord")),
    }
    provision[OPENCLAW_SETTINGS_KEY] = settings
    instance.provision = provision


def get_config_mode(instance: OpenClawInstance) -> str:
    _, settings = _ensure_settings(instance)
    if settings.get("config_mode") == "manual" and isinstance(settings.get("manual_config"), dict):
        return "manual"
    return "generated"


def get_manual_config(instance: OpenClawInstance) -> dict[str, Any] | None:
    _, settings = _ensure_settings(instance)
    manual = settings.get("manual_config")
    if isinstance(manual, dict):
        return deepcopy(manual)
    return None


def save_manual_config(
    instance: OpenClawInstance,
    mode: str,
    config: dict[str, Any] | None,
) -> None:
    provision, settings = _ensure_settings(instance)
    if mode == "manual" and isinstance(config, dict):
        settings["config_mode"] = "manual"
        settings["manual_config"] = deepcopy(config)
    else:
        settings["config_mode"] = "generated"
        settings.pop("manual_config", None)
        settings.pop(MANUAL_SECRET_ENV_KEY, None)
    provision[OPENCLAW_SETTINGS_KEY] = settings
    instance.provision = provision


def get_manual_secret_env(instance: OpenClawInstance) -> dict[str, str]:
    _, settings = _ensure_settings(instance)
    raw_env = settings.get(MANUAL_SECRET_ENV_KEY)
    if not isinstance(raw_env, dict):
        return {}

    env_map: dict[str, str] = {}
    for raw_key, raw_value in raw_env.items():
        key = str(raw_key or "").strip()
        value = str(raw_value or "")
        if key and value:
            env_map[key] = value
    return env_map


def save_manual_secret_env(
    instance: OpenClawInstance,
    env_map: dict[str, str] | None,
) -> None:
    provision, settings = _ensure_settings(instance)
    cleaned: dict[str, str] = {}
    for raw_key, raw_value in (env_map or {}).items():
        key = str(raw_key or "").strip()
        value = str(raw_value or "")
        if key and value:
            cleaned[key] = value

    if cleaned:
        settings[MANUAL_SECRET_ENV_KEY] = cleaned
    else:
        settings.pop(MANUAL_SECRET_ENV_KEY, None)
    provision[OPENCLAW_SETTINGS_KEY] = settings
    instance.provision = provision


def apply_saved_channel_settings(
    base_config: dict[str, Any],
    instance: OpenClawInstance,
    *,
    dingtalk_gateway_base_url: str | None = None,
    dingtalk_gateway_token: str | None = None,
) -> dict[str, Any]:
    config = deepcopy(base_config)
    saved = get_channel_settings(instance)
    runtime_channels: dict[str, Any] = {}

    feishu = _build_feishu_channel(saved.get("feishu") or {})
    if feishu:
        runtime_channels["feishu"] = feishu

    discord = _build_discord_channel(saved.get("discord") or {})
    if discord:
        runtime_channels["discord"] = discord

    dingtalk = _build_dingtalk_channel(
        saved.get("dingtalk") or {},
        instance,
        gateway_base_url=dingtalk_gateway_base_url,
        gateway_token=dingtalk_gateway_token,
    )
    if dingtalk:
        runtime_channels[DINGTALK_CONNECTOR_NAME] = dingtalk
        plugins = config.setdefault("plugins", {})
        allow = plugins.setdefault("allow", [])
        if isinstance(allow, list) and DINGTALK_CONNECTOR_NAME not in allow:
            allow.append(DINGTALK_CONNECTOR_NAME)
        entries = plugins.setdefault("entries", {})
        entries[DINGTALK_CONNECTOR_NAME] = {"enabled": True}
        installs = plugins.setdefault("installs", {})
        installs[DINGTALK_CONNECTOR_NAME] = {
            "source": "npm",
            "spec": DINGTALK_CONNECTOR_SPEC,
            "installPath": DINGTALK_CONNECTOR_PATH,
        }

    if runtime_channels:
        config["channels"] = runtime_channels
    else:
        config.pop("channels", None)

    return config


def _build_feishu_channel(raw: dict[str, Any]) -> dict[str, Any] | None:
    if not raw.get("enabled"):
        return None
    app_id = str(raw.get("app_id") or "").strip()
    app_secret = str(raw.get("app_secret") or "").strip()
    if not app_id or not app_secret:
        return None

    account: dict[str, Any] = {
        "appId": app_id,
        "appSecret": app_secret,
    }
    bot_name = str(raw.get("bot_name") or "").strip()
    if bot_name:
        account["botName"] = bot_name
    domain = str(raw.get("domain") or "").strip()
    if domain:
        account["domain"] = domain

    connection_mode = str(raw.get("connection_mode") or "websocket").strip() or "websocket"
    if connection_mode != "websocket":
        account["connectionMode"] = connection_mode
    verification_token = str(raw.get("verification_token") or "").strip()
    if verification_token:
        account["verificationToken"] = verification_token
    encrypt_key = str(raw.get("encrypt_key") or "").strip()
    if encrypt_key:
        account["encryptKey"] = encrypt_key

    channel: dict[str, Any] = {
        "enabled": True,
        "accounts": {"main": account},
    }

    dm_policy = str(raw.get("dm_policy") or "pairing").strip() or "pairing"
    dm: dict[str, Any] = {"policy": dm_policy}
    allow_from = _clean_string_list(raw.get("allow_from"))
    if allow_from:
        dm["allowFrom"] = allow_from
    if dm_policy != "pairing" or allow_from:
        channel["dm"] = dm

    group_policy = str(raw.get("group_policy") or "open").strip() or "open"
    if group_policy != "open":
        channel["groupPolicy"] = group_policy
    group_allow_from = _clean_string_list(raw.get("group_allow_from"))
    if group_allow_from:
        channel["groupAllowFrom"] = group_allow_from

    return channel


def _build_discord_channel(raw: dict[str, Any]) -> dict[str, Any] | None:
    if not raw.get("enabled"):
        return None
    token = str(raw.get("token") or "").strip()
    if not token:
        return None

    channel: dict[str, Any] = {
        "enabled": True,
        "token": token,
    }

    dm_policy = str(raw.get("dm_policy") or "open").strip() or "open"
    dm: dict[str, Any] = {"policy": dm_policy}
    allow_from = _clean_string_list(raw.get("allow_from"))
    if allow_from:
        dm["allowFrom"] = allow_from
    if dm_policy != "open" or allow_from:
        channel["dm"] = dm

    group_mode = str(raw.get("group_mode") or "open").strip() or "open"
    channel["groupPolicy"] = "open" if group_mode == "open" else "disabled"
    if group_mode == "open":
        channel["guilds"] = {
            "*": {
                "requireMention": bool(raw.get("require_mention", True)),
            }
        }

    return channel


def _build_dingtalk_channel(
    raw: dict[str, Any],
    instance: OpenClawInstance,
    *,
    gateway_base_url: str | None = None,
    gateway_token: str | None = None,
) -> dict[str, Any] | None:
    if not raw.get("enabled"):
        return None
    client_id = str(raw.get("client_id") or "").strip()
    client_secret = str(raw.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        return None

    resolved_gateway_token = gateway_token or decrypt_credential(instance.gateway_token or "")
    channel = {
        "enabled": True,
        "clientId": client_id,
        "clientSecret": client_secret,
        "gatewayToken": resolved_gateway_token,
        "sessionTimeout": int(raw.get("session_timeout_ms") or 1_800_000),
    }
    if gateway_base_url:
        channel["gatewayBaseUrl"] = gateway_base_url
    return channel

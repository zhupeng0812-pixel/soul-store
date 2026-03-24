"""OpenClaw 渠道配置与手工 openclaw.json 管理。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.models.openclaw_instance import OpenClawInstance
from app.utils.crypto import decrypt_credential

OPENCLAW_SETTINGS_KEY = "openclaw_settings"
INTERNAL_SETTINGS_KEY = "_internal"
FORCE_SOUL_FILE_OVERWRITE_KEY = "overwrite_soul_files_on_redeploy"
MANUAL_SECRET_ENV_KEY = "manual_secret_env"
BUNDLED_SKILLS_KEY = "bundled_skills"
OPENCLAW_CHANNEL_KEYS = ("feishu", "dingtalk", "discord")

FEISHU_PLUGIN_ID = "feishu"
FEISHU_DEFAULT_ACCOUNT_ID = "default"

DINGTALK_CONNECTOR_NAME = "dingtalk-connector"
DINGTALK_CONNECTOR_SPEC = "@dingtalk-real-ai/dingtalk-connector"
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


def _save_settings(
    instance: OpenClawInstance,
    provision: dict[str, Any],
    settings: dict[str, Any],
) -> None:
    if settings:
        provision[OPENCLAW_SETTINGS_KEY] = settings
    else:
        provision.pop(OPENCLAW_SETTINGS_KEY, None)
    instance.provision = provision


def _internal_settings(settings: dict[str, Any]) -> dict[str, Any]:
    return _copy_mapping(settings.get(INTERNAL_SETTINGS_KEY))


def should_force_workspace_soul_overwrite(instance: OpenClawInstance) -> bool:
    _, settings = _ensure_settings(instance)
    internal = _internal_settings(settings)
    return bool(internal.get(FORCE_SOUL_FILE_OVERWRITE_KEY))


def mark_workspace_soul_rebind_pending(instance: OpenClawInstance) -> None:
    provision, settings = _ensure_settings(instance)
    internal = _internal_settings(settings)
    internal[FORCE_SOUL_FILE_OVERWRITE_KEY] = True
    settings[INTERNAL_SETTINGS_KEY] = internal
    _save_settings(instance, provision, settings)


def clear_workspace_soul_rebind_pending(instance: OpenClawInstance) -> None:
    provision, settings = _ensure_settings(instance)
    internal = _internal_settings(settings)
    internal.pop(FORCE_SOUL_FILE_OVERWRITE_KEY, None)
    if internal:
        settings[INTERNAL_SETTINGS_KEY] = internal
    else:
        settings.pop(INTERNAL_SETTINGS_KEY, None)
    _save_settings(instance, provision, settings)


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
    _save_settings(instance, provision, settings)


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
    _save_settings(instance, provision, settings)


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
    _save_settings(instance, provision, settings)


def get_bundled_skill_entries(instance: OpenClawInstance) -> dict[str, dict[str, Any]]:
    _, settings = _ensure_settings(instance)
    raw_entries = settings.get(BUNDLED_SKILLS_KEY)
    if not isinstance(raw_entries, dict):
        return {}

    entries: dict[str, dict[str, Any]] = {}
    for raw_slug, raw_entry in raw_entries.items():
        slug = str(raw_slug or "").strip()
        if not slug or not isinstance(raw_entry, dict):
            continue
        entry: dict[str, Any] = {
            "enabled": bool(raw_entry.get("enabled")),
        }
        raw_config = raw_entry.get("config")
        if isinstance(raw_config, dict) and raw_config:
            entry["config"] = deepcopy(raw_config)
        entries[slug] = entry
    return entries


def get_bundled_skill_enabled(
    instance: OpenClawInstance,
    slug: str,
    *,
    default: bool = False,
) -> bool:
    entry = get_bundled_skill_entries(instance).get(str(slug or "").strip())
    if not isinstance(entry, dict):
        return default
    return bool(entry.get("enabled"))


def save_bundled_skill_entry(
    instance: OpenClawInstance,
    slug: str,
    *,
    enabled: bool,
    config: dict[str, Any] | None = None,
) -> None:
    normalized_slug = str(slug or "").strip()
    if not normalized_slug:
        return

    provision, settings = _ensure_settings(instance)
    bundled_skills = _copy_mapping(settings.get(BUNDLED_SKILLS_KEY))
    entry: dict[str, Any] = {"enabled": bool(enabled)}
    if isinstance(config, dict) and config:
        entry["config"] = deepcopy(config)
    bundled_skills[normalized_slug] = entry
    settings[BUNDLED_SKILLS_KEY] = bundled_skills
    _save_settings(instance, provision, settings)


def _ensure_plugin_runtime(
    config: dict[str, Any],
    *,
    plugin_id: str,
    install_spec: str | None = None,
    install_path: str | None = None,
) -> None:
    plugins = config.setdefault("plugins", {})
    allow = plugins.setdefault("allow", [])
    if plugin_id not in allow:
        allow.append(plugin_id)

    entries = plugins.setdefault("entries", {})
    entry = _copy_mapping(entries.get(plugin_id))
    entry["enabled"] = True
    entries[plugin_id] = entry

    if install_spec and install_path:
        installs = plugins.setdefault("installs", {})
        install = _copy_mapping(installs.get(plugin_id))
        install.update(
            {
                "source": "npm",
                "spec": install_spec,
                "installPath": install_path,
            }
        )
        installs[plugin_id] = install
    else:
        installs = plugins.get("installs")
        if isinstance(installs, dict):
            installs.pop(plugin_id, None)
            if not installs:
                plugins.pop("installs", None)


def _ensure_gateway_chat_completions_enabled(config: dict[str, Any]) -> None:
    gateway = config.setdefault("gateway", {})
    http_cfg = gateway.setdefault("http", {})
    endpoints = http_cfg.setdefault("endpoints", {})
    chat_completions = _copy_mapping(endpoints.get("chatCompletions"))
    chat_completions["enabled"] = True
    endpoints["chatCompletions"] = chat_completions
def apply_saved_channel_settings(
    base_config: dict[str, Any],
    instance: OpenClawInstance,
) -> dict[str, Any]:
    config = deepcopy(base_config)
    saved = get_channel_settings(instance)
    runtime_channels: dict[str, Any] = {}

    feishu = _build_feishu_channel(saved.get("feishu") or {})
    if feishu:
        runtime_channels["feishu"] = feishu
        _ensure_plugin_runtime(
            config,
            plugin_id=FEISHU_PLUGIN_ID,
        )

    discord = _build_discord_channel(saved.get("discord") or {})
    if discord:
        runtime_channels["discord"] = discord

    dingtalk = _build_dingtalk_channel(saved.get("dingtalk") or {}, instance)
    if dingtalk:
        runtime_channels[DINGTALK_CONNECTOR_NAME] = dingtalk
        _ensure_gateway_chat_completions_enabled(config)
        _ensure_plugin_runtime(
            config,
            plugin_id=DINGTALK_CONNECTOR_NAME,
            install_spec=DINGTALK_CONNECTOR_SPEC,
            install_path=DINGTALK_CONNECTOR_PATH,
        )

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

    dm_policy = str(raw.get("dm_policy") or "pairing").strip() or "pairing"
    group_policy = str(raw.get("group_policy") or "open").strip() or "open"
    channel: dict[str, Any] = {
        "enabled": True,
        "defaultAccount": FEISHU_DEFAULT_ACCOUNT_ID,
        "dmPolicy": dm_policy,
        "groupPolicy": group_policy,
        "accounts": {FEISHU_DEFAULT_ACCOUNT_ID: account},
    }

    allow_from = _clean_string_list(raw.get("allow_from"))
    if dm_policy == "open" and "*" not in allow_from:
        allow_from = [*allow_from, "*"] if allow_from else ["*"]
    if allow_from:
        channel["allowFrom"] = allow_from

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
    channel["dmPolicy"] = dm_policy
    allow_from = _clean_string_list(raw.get("allow_from"))
    if allow_from:
        channel["allowFrom"] = allow_from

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
) -> dict[str, Any] | None:
    if not raw.get("enabled"):
        return None
    client_id = str(raw.get("client_id") or "").strip()
    client_secret = str(raw.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        return None

    gateway_token = decrypt_credential(instance.gateway_token or "")
    dm_policy = str(raw.get("dm_policy") or "open").strip() or "open"
    channel: dict[str, Any] = {
        "enabled": True,
        "clientId": client_id,
        "clientSecret": client_secret,
        "gatewayToken": gateway_token,
        "dmPolicy": dm_policy,
        "groupPolicy": str(raw.get("group_policy") or "open").strip() or "open",
        "separateSessionByConversation": bool(raw.get("separate_session_by_conversation", True)),
        "sharedMemoryAcrossConversations": bool(raw.get("shared_memory_across_conversations", False)),
        "enableMediaUpload": bool(raw.get("enable_media_upload", True)),
        "asyncMode": bool(raw.get("async_mode", False)),
        "sessionTimeout": int(raw.get("session_timeout_ms") or 1_800_000),
    }
    allow_from = _clean_string_list(raw.get("allow_from"))
    if dm_policy == "open" and "*" not in allow_from:
        allow_from = [*allow_from, "*"] if allow_from else ["*"]
    if allow_from:
        channel["allowFrom"] = allow_from
    system_prompt = str(raw.get("system_prompt") or "").strip()
    if system_prompt:
        channel["systemPrompt"] = system_prompt
    ack_text = str(raw.get("ack_text") or "").strip()
    if ack_text:
        channel["ackText"] = ack_text
    return channel

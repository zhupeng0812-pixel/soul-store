"""OpenClaw 实例级 secret env 的加密存取服务。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.models.openclaw_instance import OpenClawInstance
from app.utils.crypto import decrypt_credential, encrypt_credential

OPENCLAW_SETTINGS_KEY = "openclaw_settings"
SECRET_ENV_KEY = "secret_env"
LEGACY_MANUAL_SECRET_ENV_KEY = "manual_secret_env"
MASKED_VALUE = "********"
SOURCE_INSTANCE = "instance"


def _copy_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return deepcopy(value)
    return {}


def _normalize_key(raw_key: object) -> str:
    return str(raw_key or "").strip()


def _normalize_value(raw_value: object) -> str:
    return "" if raw_value is None else str(raw_value)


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


def _read_secret_env_store(settings: dict[str, Any]) -> dict[str, str]:
    values: dict[str, str] = {}

    encrypted_store = _copy_mapping(settings.get(SECRET_ENV_KEY))
    if isinstance(encrypted_store, dict):
        for raw_key, raw_value in encrypted_store.items():
            key = _normalize_key(raw_key)
            cipher = _normalize_value(raw_value)
            if not key or not cipher:
                continue
            try:
                values[key] = decrypt_credential(cipher)
            except Exception:
                continue

    legacy_store = _copy_mapping(settings.get(LEGACY_MANUAL_SECRET_ENV_KEY))
    if isinstance(legacy_store, dict):
        for raw_key, raw_value in legacy_store.items():
            key = _normalize_key(raw_key)
            value = _normalize_value(raw_value)
            if key and value and key not in values:
                values[key] = value

    return values


def get_secret_env_values(
    instance: OpenClawInstance,
    requested_keys: list[str] | None = None,
) -> dict[str, str]:
    """读取实例 secret env 的明文值。

    仅供后端内部使用，不得直接回传给前端。
    """
    _, settings = _ensure_settings(instance)
    values = _read_secret_env_store(settings)

    if requested_keys is None:
        return dict(sorted(values.items()))

    result: dict[str, str] = {}
    for raw_key in requested_keys:
        key = _normalize_key(raw_key)
        if key and key in values:
            result[key] = values[key]
    return result


def build_secret_env_state(
    instance: OpenClawInstance,
    requested_keys: list[str] | None = None,
) -> list[dict[str, Any]]:
    values = get_secret_env_values(instance)
    if requested_keys is None:
        keys = list(values.keys())
    else:
        keys = []
        seen: set[str] = set()
        for raw_key in requested_keys:
            key = _normalize_key(raw_key)
            if key and key not in seen:
                seen.add(key)
                keys.append(key)

    items: list[dict[str, Any]] = []
    for key in keys:
        has_value = key in values
        items.append(
            {
                "key": key,
                "has_value": has_value,
                "masked": MASKED_VALUE if has_value else "",
                "source": SOURCE_INSTANCE,
            }
        )
    return items


def _write_secret_env_values(
    instance: OpenClawInstance,
    values: dict[str, str],
) -> dict[str, str]:
    provision, settings = _ensure_settings(instance)

    cleaned: dict[str, str] = {}
    for raw_key, raw_value in values.items():
        key = _normalize_key(raw_key)
        value = _normalize_value(raw_value)
        if key and value:
            cleaned[key] = value

    if cleaned:
        settings[SECRET_ENV_KEY] = {
            key: encrypt_credential(value)
            for key, value in sorted(cleaned.items())
        }
        settings.pop(LEGACY_MANUAL_SECRET_ENV_KEY, None)
    else:
        settings.pop(SECRET_ENV_KEY, None)
        settings.pop(LEGACY_MANUAL_SECRET_ENV_KEY, None)

    _save_settings(instance, provision, settings)
    return cleaned


def replace_secret_env_values(
    instance: OpenClawInstance,
    values: dict[str, str] | None,
) -> dict[str, str]:
    """用给定映射完整替换实例 secret env。"""
    return _write_secret_env_values(instance, values or {})


def save_secret_env_values(
    instance: OpenClawInstance,
    values: dict[str, str | None] | None,
    *,
    clear_keys: list[str] | None = None,
) -> dict[str, str]:
    """按键增量更新实例 secret env。"""
    _, settings = _ensure_settings(instance)
    current_values = _read_secret_env_store(settings)

    merged = dict(current_values)
    for raw_key in clear_keys or []:
        key = _normalize_key(raw_key)
        if key:
            merged.pop(key, None)

    for raw_key, raw_value in (values or {}).items():
        key = _normalize_key(raw_key)
        value = _normalize_value(raw_value)
        if not key:
            continue
        if value:
            merged[key] = value
        else:
            merged.pop(key, None)

    return _write_secret_env_values(instance, merged)


def clear_secret_env_values(
    instance: OpenClawInstance,
) -> None:
    """清空实例 secret env。"""
    _write_secret_env_values(instance, {})

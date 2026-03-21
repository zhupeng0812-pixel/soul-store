"""Helpers for deriving stable model identifiers across APIs and OpenClaw config."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

_PROVIDER_KEY_RE = re.compile(r"[^a-z0-9._-]+")
GATEWAY_RUNTIME_PROVIDER_ALIAS = "platform"


def build_model_full_name(provider_name: str | None, model_id: str | None) -> str:
    provider = (provider_name or "").strip()
    model = (model_id or "").strip()
    if not provider:
        return model
    if not model:
        return provider
    if model == provider or model.startswith(f"{provider}/"):
        return model
    return f"{provider}/{model}"


def _sanitize_provider_key(provider_name: str | None) -> str:
    sanitized = _PROVIDER_KEY_RE.sub("-", (provider_name or "").strip().lower()).strip("-")
    return sanitized or "provider"


@dataclass(frozen=True)
class OpenClawModelRef:
    provider_key: str
    model_id: str
    full_name: str


@dataclass(frozen=True)
class InstanceRuntimeModelRef:
    binding: Any
    provider_alias: str
    model_id: str
    full_name: str


def _normalize_access_mode(llm_access_mode: str | None) -> str:
    return str(llm_access_mode or "").strip().lower()


def _derive_gateway_published_name(binding: Any) -> str | None:
    config = getattr(binding, "config", None)
    if not isinstance(config, dict):
        return None
    published_name = str(config.get("gateway_published_name") or "").strip()
    return published_name or None


def derive_openclaw_model_ref(
    provider_name: str | None,
    model_id: str | None,
    *,
    provider_is_builtin: bool | None = None,
) -> OpenClawModelRef:
    raw_provider = (provider_name or "").strip()
    raw_model = (model_id or "").strip()

    provider_key = _sanitize_provider_key(raw_provider)
    config_model_id = raw_model

    if raw_provider and raw_model:
        if "/" not in raw_provider and raw_model.startswith(f"{raw_provider}/"):
            config_model_id = raw_model[len(raw_provider) + 1 :]
        elif raw_model == raw_provider and "/" in raw_model:
            inferred_provider, inferred_model = raw_model.split("/", 1)
            if inferred_provider and inferred_model:
                config_model_id = inferred_model
                provider_key = _sanitize_provider_key(inferred_provider)

    return OpenClawModelRef(
        provider_key=provider_key,
        model_id=config_model_id,
        full_name=build_model_full_name(provider_key, config_model_id),
    )


def derive_instance_runtime_model_refs(
    instance_models: Iterable[Any],
    *,
    llm_access_mode: str | None = None,
    gateway_provider_alias: str = GATEWAY_RUNTIME_PROVIDER_ALIAS,
) -> list[InstanceRuntimeModelRef]:
    gateway_mode = _normalize_access_mode(llm_access_mode) == "gateway"
    provider_aliases: dict[Any, str] = {}
    used_aliases: set[str] = set()
    refs: list[InstanceRuntimeModelRef] = []

    for binding in instance_models:
        model = getattr(binding, "model", None)
        provider = getattr(model, "provider", None)
        if not model or not provider:
            continue

        model_ref = derive_openclaw_model_ref(
            getattr(provider, "name", None),
            getattr(model, "model_id", None),
            provider_is_builtin=getattr(provider, "is_builtin", None),
        )

        if gateway_mode:
            published_name = _derive_gateway_published_name(binding) or model_ref.full_name
            if not published_name:
                continue
            refs.append(
                InstanceRuntimeModelRef(
                    binding=binding,
                    provider_alias=gateway_provider_alias,
                    model_id=published_name,
                    full_name=build_model_full_name(gateway_provider_alias, published_name),
                )
            )
            continue

        provider_lookup_key = getattr(provider, "id", None)
        if provider_lookup_key is None:
            provider_lookup_key = id(provider)

        provider_alias = provider_aliases.get(provider_lookup_key)
        if not provider_alias:
            preferred_alias = model_ref.provider_key
            provider_alias = preferred_alias
            suffix = 2
            while provider_alias in used_aliases:
                provider_alias = f"{preferred_alias}-{suffix}"
                suffix += 1
            provider_aliases[provider_lookup_key] = provider_alias
            used_aliases.add(provider_alias)

        refs.append(
            InstanceRuntimeModelRef(
                binding=binding,
                provider_alias=provider_alias,
                model_id=model_ref.model_id,
                full_name=build_model_full_name(provider_alias, model_ref.model_id),
            )
        )

    return refs


def _derive_instance_runtime_aliases(
    binding: Any,
    ref: InstanceRuntimeModelRef,
) -> tuple[str, ...]:
    model = getattr(binding, "model", None)
    provider = getattr(model, "provider", None)
    candidates = [
        ref.full_name,
        ref.model_id,
        build_model_full_name(getattr(provider, "name", None), getattr(model, "model_id", None)),
        str(getattr(model, "model_id", None) or "").strip(),
    ]
    aliases: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        normalized = str(candidate or "").strip()
        key = normalized.lower()
        if not normalized or key in seen:
            continue
        seen.add(key)
        aliases.append(normalized)
    return tuple(aliases)


def resolve_instance_runtime_model_name(
    requested_model: str | None,
    instance_models: Iterable[Any],
    *,
    llm_access_mode: str | None = None,
    gateway_provider_alias: str = GATEWAY_RUNTIME_PROVIDER_ALIAS,
) -> str | None:
    normalized_requested = str(requested_model or "").strip()
    if not normalized_requested:
        return None

    refs = derive_instance_runtime_model_refs(
        instance_models,
        llm_access_mode=llm_access_mode,
        gateway_provider_alias=gateway_provider_alias,
    )
    if not refs:
        return None

    requested_key = normalized_requested.lower()
    direct_match = next((ref.full_name for ref in refs if ref.full_name.lower() == requested_key), None)
    if direct_match:
        return direct_match

    alias_map: dict[str, str | None] = {}
    for ref in refs:
        for alias in _derive_instance_runtime_aliases(ref.binding, ref):
            alias_key = alias.lower()
            current = alias_map.get(alias_key)
            if current is None and alias_key in alias_map:
                continue
            if current and current != ref.full_name:
                alias_map[alias_key] = None
                continue
            alias_map[alias_key] = ref.full_name

    return alias_map.get(requested_key)

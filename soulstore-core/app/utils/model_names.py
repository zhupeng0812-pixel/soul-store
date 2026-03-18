"""Helpers for deriving stable model identifiers across APIs and OpenClaw config."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

_PROVIDER_KEY_RE = re.compile(r"[^a-z0-9._-]+")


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


def _derive_gateway_published_ref(binding: Any) -> tuple[str, str] | None:
    config = getattr(binding, "config", None)
    if not isinstance(config, dict):
        return None
    published_name = str(config.get("gateway_published_name") or "").strip()
    if not published_name or "/" not in published_name:
        return None
    provider_part, model_part = published_name.split("/", 1)
    provider_alias = _sanitize_provider_key(provider_part)
    if not provider_alias or not model_part:
        return None
    return provider_alias, model_part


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
) -> list[InstanceRuntimeModelRef]:
    provider_aliases: dict[Any, str] = {}
    used_aliases: set[str] = set()
    refs: list[InstanceRuntimeModelRef] = []

    for binding in instance_models:
        model = getattr(binding, "model", None)
        provider = getattr(model, "provider", None)
        if not model or not provider:
            continue

        gateway_ref = _derive_gateway_published_ref(binding)
        if gateway_ref is not None:
            provider_alias, model_id = gateway_ref
            provider_lookup_key = ("gateway", provider_alias)
            provider_aliases[provider_lookup_key] = provider_alias
            used_aliases.add(provider_alias)
            refs.append(
                InstanceRuntimeModelRef(
                    binding=binding,
                    provider_alias=provider_alias,
                    model_id=model_id,
                    full_name=build_model_full_name(provider_alias, model_id),
                )
            )
            continue

        model_ref = derive_openclaw_model_ref(
            getattr(provider, "name", None),
            getattr(model, "model_id", None),
            provider_is_builtin=getattr(provider, "is_builtin", None),
        )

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

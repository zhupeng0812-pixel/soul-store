"""Helpers for deriving stable model identifiers across APIs and OpenClaw config."""

from __future__ import annotations

import re
from dataclasses import dataclass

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

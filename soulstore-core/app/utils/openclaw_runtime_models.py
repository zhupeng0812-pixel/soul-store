"""Helpers for deriving instance runtime model catalogs from effective OpenClaw config."""

from __future__ import annotations

from typing import Any, Iterable

from app.utils.model_names import build_model_full_name

_PROVIDER_DISPLAY_NAMES = {
    "openrouter": "OpenRouter",
    "dashscope": "DashScope",
    "deepseek": "DeepSeek",
    "vertex": "Vertex AI",
    "step": "Step",
    "openai": "OpenAI",
    "anthropic": "Anthropic",
}


def _normalize_string(value: Any) -> str:
    return str(value or "").strip()


def _normalize_modalities(value: Any) -> list[str]:
    if not isinstance(value, list):
        return ["text"]
    normalized = [_normalize_string(item) for item in value if _normalize_string(item)]
    return normalized or ["text"]


def _binding_full_name(binding: Any) -> str:
    model = getattr(binding, "model", None)
    provider = getattr(model, "provider", None)
    return build_model_full_name(getattr(provider, "name", None), getattr(model, "model_id", None))


def _binding_gateway_published_name(binding: Any) -> str:
    config = getattr(binding, "config", None)
    if not isinstance(config, dict):
        return ""
    return _normalize_string(config.get("gateway_published_name"))


def _binding_provider_display_name(binding: Any) -> str | None:
    model = getattr(binding, "model", None)
    provider = getattr(model, "provider", None)
    display_name = _normalize_string(getattr(provider, "display_name", None))
    return display_name or None


def _binding_provider_name(binding: Any) -> str | None:
    model = getattr(binding, "model", None)
    provider = getattr(model, "provider", None)
    provider_name = _normalize_string(getattr(provider, "name", None))
    return provider_name or None


def _binding_model_id(binding: Any) -> str | None:
    model = getattr(binding, "model", None)
    model_id = _normalize_string(getattr(model, "model_id", None))
    return model_id or None


def _binding_model_uuid(binding: Any) -> str | None:
    model = getattr(binding, "model", None)
    model_uuid = getattr(model, "id", None)
    if model_uuid is None:
        return None
    return str(model_uuid)


def _binding_display_name(binding: Any) -> str | None:
    model = getattr(binding, "model", None)
    display_name = _normalize_string(getattr(model, "display_name", None))
    return display_name or None


def _match_binding_for_runtime_model(
    *,
    bindings: Iterable[Any],
    provider_alias: str,
    model_id: str,
) -> Any | None:
    normalized_model_id = _normalize_string(model_id).lower()
    normalized_full_name = build_model_full_name(provider_alias, model_id).lower()

    for binding in bindings:
        full_name = _binding_full_name(binding).lower()
        published_name = _binding_gateway_published_name(binding).lower()
        model_name = _binding_model_id(binding)
        normalized_binding_model_name = _normalize_string(model_name).lower()

        if normalized_full_name and full_name == normalized_full_name:
            return binding
        if normalized_model_id and published_name == normalized_model_id:
            return binding
        if normalized_model_id and normalized_binding_model_name == normalized_model_id:
            return binding

    return None


def _infer_provider_name(
    *,
    provider_alias: str,
    model_id: str,
    binding: Any | None,
) -> str | None:
    binding_provider_name = _binding_provider_name(binding)
    if binding_provider_name:
        return binding_provider_name
    if provider_alias and provider_alias != "platform":
        return provider_alias
    prefix, _, _ = model_id.partition("/")
    return prefix or None


def _infer_provider_display_name(
    *,
    provider_name: str | None,
    binding: Any | None,
) -> str | None:
    binding_display_name = _binding_provider_display_name(binding)
    if binding_display_name:
        return binding_display_name
    normalized_provider_name = _normalize_string(provider_name).lower()
    if not normalized_provider_name:
        return None
    return _PROVIDER_DISPLAY_NAMES.get(normalized_provider_name, None)


def _infer_model_name(
    *,
    provider_name: str | None,
    model_id: str,
    binding: Any | None,
) -> str:
    binding_model_name = _binding_model_id(binding)
    if binding_model_name:
        return binding_model_name
    normalized_provider_name = _normalize_string(provider_name)
    if normalized_provider_name and model_id.startswith(f"{normalized_provider_name}/"):
        return model_id[len(normalized_provider_name) + 1 :]
    return model_id


def _infer_display_name(
    *,
    raw_name: Any,
    model_name: str,
    model_id: str,
    binding: Any | None,
) -> str:
    binding_display_name = _binding_display_name(binding)
    if binding_display_name:
        return binding_display_name
    config_name = _normalize_string(raw_name)
    if config_name and config_name != model_id:
        return config_name
    return model_name or model_id


def _iter_effective_provider_models(effective_config: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    providers = (((effective_config.get("models") or {}).get("providers")) or {})
    if not isinstance(providers, dict):
        return []

    rows: list[tuple[str, dict[str, Any]]] = []
    for provider_alias, provider_config in providers.items():
        if not isinstance(provider_config, dict):
            continue
        models = provider_config.get("models")
        if not isinstance(models, list):
            continue
        for raw_item in models:
            if isinstance(raw_item, dict):
                rows.append((str(provider_alias), raw_item))
            elif isinstance(raw_item, str):
                rows.append((str(provider_alias), {"id": raw_item}))
    return rows


def _collect_referenced_runtime_full_names(effective_config: dict[str, Any]) -> list[str]:
    model_config = (((effective_config.get("agents") or {}).get("defaults") or {}).get("model")) or {}
    if not isinstance(model_config, dict):
        return []

    referenced: list[str] = []
    for raw_value in [model_config.get("primary"), *(model_config.get("fallbacks") or [])]:
        value = _normalize_string(raw_value)
        if value and value not in referenced:
            referenced.append(value)
    return referenced


def build_openclaw_runtime_model_catalog(
    effective_config: dict[str, Any] | None,
    *,
    instance_models: Iterable[Any] = (),
) -> dict[str, Any]:
    config = effective_config if isinstance(effective_config, dict) else {}
    bindings = list(instance_models or [])
    referenced_full_names = _collect_referenced_runtime_full_names(config)
    primary_model_full_name = referenced_full_names[0] if referenced_full_names else None

    models: list[dict[str, Any]] = []
    seen_full_names: set[str] = set()

    for index, (provider_alias, raw_item) in enumerate(_iter_effective_provider_models(config)):
        model_id = _normalize_string(raw_item.get("id"))
        if not model_id:
            continue
        full_name = build_model_full_name(provider_alias, model_id)
        if not full_name or full_name in seen_full_names:
            continue
        seen_full_names.add(full_name)

        binding = _match_binding_for_runtime_model(
            bindings=bindings,
            provider_alias=provider_alias,
            model_id=model_id,
        )
        provider_name = _infer_provider_name(
            provider_alias=provider_alias,
            model_id=model_id,
            binding=binding,
        )
        model_name = _infer_model_name(
            provider_name=provider_name,
            model_id=model_id,
            binding=binding,
        )
        display_name = _infer_display_name(
            raw_name=raw_item.get("name"),
            model_name=model_name,
            model_id=model_id,
            binding=binding,
        )
        config_view: dict[str, Any] = {}
        if provider_alias == "platform":
            config_view["gateway_published_name"] = model_id

        models.append(
            {
                "full_name": full_name,
                "model_id": _binding_model_uuid(binding),
                "provider_name": provider_name,
                "provider_display_name": _infer_provider_display_name(
                    provider_name=provider_name,
                    binding=binding,
                ),
                "model_name": model_name,
                "display_name": display_name,
                "input_modalities": _normalize_modalities(raw_item.get("input")),
                "reasoning": bool(raw_item.get("reasoning")),
                "is_default": full_name == primary_model_full_name,
                "sort_order": index,
                "config": config_view,
            }
        )

    for fallback_index, full_name in enumerate(referenced_full_names):
        if not full_name or full_name in seen_full_names:
            continue

        provider_alias, _, model_id = full_name.partition("/")
        if not provider_alias or not model_id:
            continue

        binding = _match_binding_for_runtime_model(
            bindings=bindings,
            provider_alias=provider_alias,
            model_id=model_id,
        )
        provider_name = _infer_provider_name(
            provider_alias=provider_alias,
            model_id=model_id,
            binding=binding,
        )
        model_name = _infer_model_name(
            provider_name=provider_name,
            model_id=model_id,
            binding=binding,
        )
        config_view: dict[str, Any] = {}
        if provider_alias == "platform":
            config_view["gateway_published_name"] = model_id
        models.append(
            {
                "full_name": full_name,
                "model_id": _binding_model_uuid(binding),
                "provider_name": provider_name,
                "provider_display_name": _infer_provider_display_name(
                    provider_name=provider_name,
                    binding=binding,
                ),
                "model_name": model_name,
                "display_name": _infer_display_name(
                    raw_name=None,
                    model_name=model_name,
                    model_id=model_id,
                    binding=binding,
                ),
                "input_modalities": ["text"],
                "reasoning": False,
                "is_default": full_name == primary_model_full_name,
                "sort_order": len(models) + fallback_index,
                "config": config_view,
            }
        )

    return {
        "primary_model_full_name": primary_model_full_name,
        "models": models,
    }

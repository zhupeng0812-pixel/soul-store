from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import litellm
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.model_provider import Model, ModelProvider
from app.services import llm_model_route_service as route_svc
from app.services import model_provider_service as provider_svc
from app.services import model_service as model_svc
from app.utils.crypto import decrypt_credential

_OPENAI_COMPATIBLE_API_TYPES = {"openai-completions", "openai-responses"}
_SUPPORTED_ENDPOINTS_BY_API_TYPE: dict[str, set[str]] = {
    "openai-completions": {"/v1/chat/completions", "/v1/responses", "/v1/embeddings"},
    "openai-responses": {"/v1/chat/completions", "/v1/responses", "/v1/embeddings"},
    "anthropic-messages": {"/v1/chat/completions"},
    "google-generative-ai": {"/v1/chat/completions"},
    "ollama": {"/v1/chat/completions", "/v1/embeddings"},
}
_RUNTIME_OVERRIDE_KEYS = {
    "custom_llm_provider",
    "api_base",
    "api_version",
    "timeout",
    "stream_timeout",
    "max_retries",
    "drop_params",
    "vertex_project",
    "vertex_location",
    "region_name",
    "aws_region_name",
}


@dataclass
class LiteLLMTarget:
    provider: ModelProvider
    model: Model | None
    route: route_svc.ResolvedLLMRoute
    model_name: str
    litellm_model: str
    api_key: str
    runtime_overrides: dict[str, Any]


@dataclass
class LiteLLMInvocationResult:
    body: dict[str, Any]
    status_code: int = 200
    media_type: str = "application/json"
    upstream_request_id: str | None = None


@dataclass
class LiteLLMStreamResult:
    iterator: AsyncIterator[bytes]
    status_code: int = 200
    media_type: str = "text/event-stream"
    upstream_request_id: str | None = None


class LiteLLMRuntimeError(Exception):
    def __init__(
        self,
        *,
        status_code: int,
        error_type: str,
        message: str,
        upstream_status_code: int | None = None,
        response_body: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type
        self.message = message
        self.upstream_status_code = upstream_status_code
        self.response_body = response_body


async def invoke_non_stream(
    db: AsyncSession,
    *,
    endpoint: str,
    route: route_svc.ResolvedLLMRoute,
    payload: dict[str, Any],
    request_id: str,
    org_id: uuid.UUID | None,
) -> LiteLLMInvocationResult:
    target = await _resolve_target(db, route=route, endpoint=endpoint, org_id=org_id)
    try:
        if endpoint == "/v1/chat/completions":
            result = await litellm.acompletion(
                **_build_chat_kwargs(
                    target,
                    payload,
                    request_id,
                    stream=False,
                )
            )
        elif endpoint == "/v1/responses":
            result = await litellm.aresponses(
                **_build_responses_kwargs(
                    target,
                    payload,
                    request_id,
                    stream=False,
                )
            )
        elif endpoint == "/v1/embeddings":
            result = await litellm.aembedding(
                **_build_embeddings_kwargs(target, payload, request_id)
            )
        else:
            raise LiteLLMRuntimeError(
                status_code=404,
                error_type="unsupported_endpoint",
                message=f"Unsupported gateway endpoint: {endpoint}",
            )
    except LiteLLMRuntimeError:
        raise
    except Exception as exc:  # pragma: no cover - exercised through API tests
        raise _map_runtime_exception(exc) from exc

    body = _jsonify(result)
    return LiteLLMInvocationResult(
        body=body,
        status_code=200,
        media_type="application/json",
        upstream_request_id=_extract_upstream_request_id(result),
    )


async def invoke_stream(
    db: AsyncSession,
    *,
    endpoint: str,
    route: route_svc.ResolvedLLMRoute,
    payload: dict[str, Any],
    request_id: str,
    org_id: uuid.UUID | None,
) -> LiteLLMStreamResult:
    target = await _resolve_target(db, route=route, endpoint=endpoint, org_id=org_id)
    try:
        if endpoint == "/v1/chat/completions":
            result = await litellm.acompletion(
                **_build_chat_kwargs(
                    target,
                    payload,
                    request_id,
                    stream=True,
                )
            )
        elif endpoint == "/v1/responses":
            result = await litellm.aresponses(
                **_build_responses_kwargs(
                    target,
                    payload,
                    request_id,
                    stream=True,
                )
            )
        else:
            raise LiteLLMRuntimeError(
                status_code=400,
                error_type="unsupported_stream_endpoint",
                message=f"Streaming is not supported for endpoint: {endpoint}",
            )
    except LiteLLMRuntimeError:
        raise
    except Exception as exc:  # pragma: no cover - exercised through API tests
        raise _map_runtime_exception(exc) from exc

    if not hasattr(result, "__aiter__"):
        raise LiteLLMRuntimeError(
            status_code=502,
            error_type="invalid_stream_response",
            message="LiteLLM returned a non-streaming response for a streaming request",
        )

    return LiteLLMStreamResult(
        iterator=_wrap_sse_stream(endpoint=endpoint, stream=result),
        status_code=200,
        media_type="text/event-stream",
        upstream_request_id=_extract_upstream_request_id(result),
    )


async def _resolve_target(
    db: AsyncSession,
    *,
    route: route_svc.ResolvedLLMRoute,
    endpoint: str,
    org_id: uuid.UUID | None,
) -> LiteLLMTarget:
    model: Model | None = None
    provider: ModelProvider | None = None

    if route.model_id is not None:
        model = await model_svc.get_model(db, route.model_id, org_id=org_id, enabled_only=False)
        if model is not None:
            provider = model.provider

    if model is None and route.litellm_model:
        model = await model_svc.get_model_by_full_name(
            db,
            full_name=route.litellm_model,
            org_id=org_id,
            enabled_only=False,
        )
        if model is not None:
            provider = model.provider

    if provider is None and route.provider_id is not None:
        provider = await provider_svc.get_provider(
            db,
            route.provider_id,
            org_id=org_id,
            enabled_only=False,
        )

    if provider is None and route.provider_name:
        provider = await _find_provider_by_name(db, route.provider_name, org_id=org_id)

    if provider is None and route.litellm_model:
        provider_name, _, _ = route.litellm_model.partition("/")
        if provider_name:
            provider = await _find_provider_by_name(db, provider_name, org_id=org_id)

    if provider is None:
        raise LiteLLMRuntimeError(
            status_code=503,
            error_type="runtime_config_error",
            message=f"Provider configuration not found for route '{route.published_name}'",
        )
    if not provider.enabled:
        raise LiteLLMRuntimeError(
            status_code=503,
            error_type="provider_disabled",
            message=f"Provider '{provider.name}' is disabled",
        )

    supported_endpoints = _SUPPORTED_ENDPOINTS_BY_API_TYPE.get(provider.api_type, set())
    if endpoint not in supported_endpoints:
        raise LiteLLMRuntimeError(
            status_code=400,
            error_type="endpoint_not_supported",
            message=(
                f"Provider api_type '{provider.api_type}' does not support endpoint '{endpoint}'"
            ),
        )

    model_name = (
        model.model_id
        if model is not None
        else _derive_model_name(route.litellm_model, provider.name)
    )
    if not model_name:
        raise LiteLLMRuntimeError(
            status_code=503,
            error_type="runtime_config_error",
            message=f"Model name could not be derived for route '{route.published_name}'",
        )

    runtime_overrides = _collect_runtime_overrides(
        provider.config,
        getattr(model, "config", None),
        route.config,
    )
    api_key = decrypt_credential(provider.api_key_encrypted) if provider.api_key_encrypted else ""
    litellm_model = _build_litellm_model(
        provider=provider,
        model_name=model_name,
        overrides=runtime_overrides,
    )

    return LiteLLMTarget(
        provider=provider,
        model=model,
        route=route,
        model_name=model_name,
        litellm_model=litellm_model,
        api_key=api_key,
        runtime_overrides=runtime_overrides,
    )


async def _find_provider_by_name(
    db: AsyncSession,
    provider_name: str,
    *,
    org_id: uuid.UUID | None,
) -> ModelProvider | None:
    providers = await provider_svc.list_providers(db, org_id=org_id, enabled_only=False)
    for provider in providers:
        if provider.name == provider_name:
            return provider
    return None


def _build_chat_kwargs(
    target: LiteLLMTarget,
    payload: dict[str, Any],
    request_id: str,
    *,
    stream: bool,
) -> dict[str, Any]:
    kwargs = _build_common_kwargs(target, request_id)
    kwargs.update({k: v for k, v in dict(payload).items() if k != "model"})
    kwargs["model"] = target.litellm_model
    kwargs["stream"] = stream
    if stream:
        stream_options = dict(kwargs.get("stream_options") or {})
        stream_options["include_usage"] = True
        kwargs["stream_options"] = stream_options
    return kwargs


def _build_responses_kwargs(
    target: LiteLLMTarget,
    payload: dict[str, Any],
    request_id: str,
    *,
    stream: bool,
) -> dict[str, Any]:
    kwargs = _build_common_kwargs(target, request_id)
    kwargs.update({k: v for k, v in dict(payload).items() if k != "model"})
    kwargs["model"] = target.model_name
    kwargs["stream"] = stream
    if target.provider.api_type in _OPENAI_COMPATIBLE_API_TYPES:
        kwargs.setdefault("custom_llm_provider", "openai")
    return kwargs


def _build_embeddings_kwargs(
    target: LiteLLMTarget,
    payload: dict[str, Any],
    request_id: str,
) -> dict[str, Any]:
    kwargs = _build_common_kwargs(target, request_id)
    kwargs.update({k: v for k, v in dict(payload).items() if k != "model"})
    kwargs["model"] = target.litellm_model
    return kwargs


def _build_common_kwargs(target: LiteLLMTarget, request_id: str) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "timeout": settings.litellm_timeout_seconds,
        "max_retries": int(target.runtime_overrides.get("max_retries") or 0),
        # OpenClaw and other agent runtimes can forward extra OpenAI-style params
        # (for example reasoning_effort) even when the upstream provider does not
        # accept them. Default to dropping unsupported params unless explicitly
        # disabled in provider/model/route overrides.
        "drop_params": True,
    }
    extra_headers = dict(target.runtime_overrides.get("extra_headers") or {})
    extra_headers.setdefault("X-Request-Id", request_id)
    kwargs["extra_headers"] = extra_headers

    api_base = str(
        target.runtime_overrides.get("api_base") or target.provider.base_url or ""
    ).strip()
    if api_base:
        kwargs["api_base"] = api_base
    if target.api_key:
        kwargs["api_key"] = target.api_key
    if "api_version" in target.runtime_overrides:
        kwargs["api_version"] = target.runtime_overrides["api_version"]
    if "timeout" in target.runtime_overrides:
        kwargs["timeout"] = target.runtime_overrides["timeout"]
    if "stream_timeout" in target.runtime_overrides:
        kwargs["stream_timeout"] = target.runtime_overrides["stream_timeout"]
    if "drop_params" in target.runtime_overrides:
        kwargs["drop_params"] = bool(target.runtime_overrides["drop_params"])
    if "vertex_project" in target.runtime_overrides:
        kwargs["vertex_project"] = target.runtime_overrides["vertex_project"]
    if "vertex_location" in target.runtime_overrides:
        kwargs["vertex_location"] = target.runtime_overrides["vertex_location"]
    if "region_name" in target.runtime_overrides:
        kwargs["region_name"] = target.runtime_overrides["region_name"]
    if "aws_region_name" in target.runtime_overrides:
        kwargs["aws_region_name"] = target.runtime_overrides["aws_region_name"]
    if "custom_llm_provider" in target.runtime_overrides:
        kwargs["custom_llm_provider"] = target.runtime_overrides["custom_llm_provider"]
    elif target.provider.api_type in _OPENAI_COMPATIBLE_API_TYPES:
        kwargs["custom_llm_provider"] = "openai"
    return kwargs


def _build_litellm_model(
    *,
    provider: ModelProvider,
    model_name: str,
    overrides: dict[str, Any],
) -> str:
    custom_llm_provider = overrides.get("custom_llm_provider")
    if isinstance(custom_llm_provider, str) and custom_llm_provider.strip():
        return f"{custom_llm_provider.strip()}/{model_name}"
    if provider.api_type in _OPENAI_COMPATIBLE_API_TYPES:
        return model_name
    if provider.api_type == "anthropic-messages":
        return f"anthropic/{model_name}"
    if provider.api_type == "google-generative-ai":
        return f"gemini/{model_name}"
    if provider.api_type == "ollama":
        return f"ollama/{model_name}"
    raise LiteLLMRuntimeError(
        status_code=503,
        error_type="unsupported_provider",
        message=f"Unsupported provider api_type: {provider.api_type}",
    )


def _collect_runtime_overrides(*configs: dict[str, Any] | None) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    merged_headers: dict[str, Any] = {}
    for config in configs:
        if not isinstance(config, dict):
            continue
        source = config.get("litellm") if isinstance(config.get("litellm"), dict) else config
        for key in _RUNTIME_OVERRIDE_KEYS:
            value = source.get(key)
            if value not in (None, ""):
                merged[key] = value
        extra_headers = source.get("extra_headers")
        if isinstance(extra_headers, dict):
            merged_headers.update(extra_headers)
    if merged_headers:
        merged["extra_headers"] = merged_headers
    return merged


def _derive_model_name(litellm_model: str, provider_name: str | None) -> str:
    raw = (litellm_model or "").strip()
    if not raw:
        return ""
    provider_prefix = (provider_name or "").strip()
    if provider_prefix and raw.startswith(f"{provider_prefix}/"):
        return raw[len(provider_prefix) + 1 :]
    if "/" in raw and not provider_prefix:
        return raw.partition("/")[2]
    return raw


def _jsonify(value: Any) -> dict[str, Any]:
    encoded = jsonable_encoder(value, exclude_none=True)
    if isinstance(encoded, dict):
        return encoded
    raise LiteLLMRuntimeError(
        status_code=502,
        error_type="invalid_upstream_payload",
        message="LiteLLM returned a non-object payload",
    )


def _extract_upstream_request_id(result: Any) -> str | None:
    hidden_params = getattr(result, "_hidden_params", None)
    if isinstance(hidden_params, dict):
        for key in ("request_id", "upstream_request_id", "litellm_call_id"):
            value = hidden_params.get(key)
            if value:
                return str(value)
    return None


async def _wrap_sse_stream(
    *,
    endpoint: str,
    stream: AsyncIterator[Any],
) -> AsyncIterator[bytes]:
    stream_failed = False
    try:
        async for chunk in stream:
            yield _serialize_sse_chunk(chunk)
    except Exception as exc:  # pragma: no cover - passthrough to API finalizer
        stream_failed = True
        raise _map_runtime_exception(exc) from exc
    finally:
        if not stream_failed and endpoint == "/v1/chat/completions":
            yield b"data: [DONE]\n\n"


def _serialize_sse_chunk(chunk: Any) -> bytes:
    if isinstance(chunk, bytes):
        return chunk
    if isinstance(chunk, str):
        text = chunk if chunk.startswith("data: ") else f"data: {chunk}\n\n"
        return text.encode("utf-8")
    payload = jsonable_encoder(chunk, exclude_none=True)
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def _map_runtime_exception(exc: Exception) -> LiteLLMRuntimeError:
    if isinstance(exc, LiteLLMRuntimeError):
        return exc

    status_code = getattr(exc, "status_code", None)
    upstream_status_code = status_code if isinstance(status_code, int) else None
    message = str(exc).strip() or exc.__class__.__name__

    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return LiteLLMRuntimeError(
            status_code=504,
            upstream_status_code=504,
            error_type="upstream_timeout",
            message=message,
        )
    if upstream_status_code == 429:
        return LiteLLMRuntimeError(
            status_code=429,
            upstream_status_code=429,
            error_type="upstream_rate_limited",
            message=message,
        )
    if upstream_status_code in {400, 401, 403, 404, 408, 409, 422}:
        return LiteLLMRuntimeError(
            status_code=upstream_status_code,
            upstream_status_code=upstream_status_code,
            error_type="upstream_error",
            message=message,
        )
    if upstream_status_code is not None and upstream_status_code >= 500:
        return LiteLLMRuntimeError(
            status_code=upstream_status_code,
            upstream_status_code=upstream_status_code,
            error_type="upstream_error",
            message=message,
        )
    return LiteLLMRuntimeError(
        status_code=502,
        upstream_status_code=upstream_status_code,
        error_type="runtime_error",
        message=message,
    )

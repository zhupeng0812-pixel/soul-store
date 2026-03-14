from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


USAGE_PROVIDER_KEYS = [
    "openclaw.provider",
    "provider",
    "llm.provider",
    "gen_ai.system",
]
USAGE_MODEL_KEYS = [
    "openclaw.model",
    "model",
    "llm.model",
    "gen_ai.request.model",
]
USAGE_SESSION_KEY_KEYS = [
    "openclaw.sessionKey",
    "sessionKey",
    "session_key",
]
USAGE_SESSION_ID_KEYS = [
    "openclaw.sessionId",
    "sessionId",
    "session_id",
]
USAGE_RUN_ID_KEYS = [
    "openclaw.runId",
    "runId",
    "run_id",
    "agent.run_id",
]
USAGE_REQUEST_ID_KEYS = [
    "soulstore.request_id",
    "source_request_id",
    "request_id",
]
USAGE_EVENT_ID_KEYS = [
    "openclaw.eventId",
    "eventId",
    "event_id",
    "id",
]
PROMPT_TOKEN_KEYS = [
    "openclaw.tokens.input",
    "openclaw.tokens.prompt",
    "llm.usage.prompt_tokens",
    "gen_ai.usage.input_tokens",
    "inputTokens",
    "promptTokens",
    "input_tokens",
    "prompt_tokens",
]
COMPLETION_TOKEN_KEYS = [
    "openclaw.tokens.output",
    "openclaw.tokens.completion",
    "llm.usage.completion_tokens",
    "gen_ai.usage.output_tokens",
    "outputTokens",
    "completionTokens",
    "output_tokens",
    "completion_tokens",
]
TOTAL_TOKEN_KEYS = [
    "openclaw.tokens.total",
    "llm.usage.total_tokens",
    "gen_ai.usage.total_tokens",
    "totalTokens",
    "total_tokens",
]
TIMESTAMP_KEYS = [
    "observed_at",
    "timestamp",
    "time",
]


def load_json_input(path: str | Path) -> Any:
    raw = Path(path).read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"empty json input: {path}")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        items = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
        if not items:
            raise
        return items


def normalize_usage_batch(payload: Any, *, default_instance_id: str | None = None) -> dict[str, list[dict]]:
    if isinstance(payload, dict) and "events" in payload:
        events = [_normalize_direct_usage_event(item) for item in payload["events"]]
        return {"events": events}
    if isinstance(payload, list):
        if payload and isinstance(payload[0], dict) and "event_id" in payload[0]:
            return {"events": [_normalize_direct_usage_event(item) for item in payload]}
        events: list[dict] = []
        for item in payload:
            events.extend(_collect_usage_events(item, default_instance_id=default_instance_id))
        return {"events": events}
    if isinstance(payload, dict):
        return {"events": _collect_usage_events(payload, default_instance_id=default_instance_id)}
    raise TypeError("unsupported usage payload type")


def normalize_snapshot_batch(payload: Any) -> dict[str, list[dict]]:
    if isinstance(payload, dict) and "snapshots" in payload:
        snapshots = [_normalize_snapshot(item) for item in payload["snapshots"]]
        return {"snapshots": snapshots}
    if isinstance(payload, list):
        return {"snapshots": [_normalize_snapshot(item) for item in payload]}
    raise TypeError("unsupported snapshot payload type")


def _collect_usage_events(payload: dict[str, Any], *, default_instance_id: str | None = None) -> list[dict]:
    events: list[dict] = []
    for resource_span in payload.get("resourceSpans", []):
        resource_attrs = _decode_kv_attributes(resource_span.get("resource", {}).get("attributes", []))
        instance_id = _resolve_instance_id(resource_attrs, default_instance_id)
        for scope_span in resource_span.get("scopeSpans", []):
            for span in scope_span.get("spans", []):
                span_attrs = _decode_kv_attributes(span.get("attributes", []))
                base_attrs = {**resource_attrs, **span_attrs}
                base_attrs["otel.span.name"] = span.get("name")
                event = _build_usage_event(
                    base_attrs,
                    instance_id=instance_id,
                    trace_id=span.get("traceId"),
                    span_id=span.get("spanId"),
                    observed_ns=span.get("endTimeUnixNano") or span.get("startTimeUnixNano"),
                )
                if event:
                    events.append(event)
                for span_event in span.get("events", []):
                    event_attrs = _decode_kv_attributes(span_event.get("attributes", []))
                    merged_attrs = {**base_attrs, **event_attrs, "otel.event.name": span_event.get("name")}
                    event = _build_usage_event(
                        merged_attrs,
                        instance_id=instance_id,
                        trace_id=span.get("traceId"),
                        span_id=span.get("spanId"),
                        observed_ns=span_event.get("timeUnixNano") or span.get("endTimeUnixNano"),
                    )
                    if event:
                        events.append(event)

    for resource_log in payload.get("resourceLogs", []):
        resource_attrs = _decode_kv_attributes(resource_log.get("resource", {}).get("attributes", []))
        instance_id = _resolve_instance_id(resource_attrs, default_instance_id)
        for scope_log in resource_log.get("scopeLogs", []):
            for record in scope_log.get("logRecords", []):
                log_attrs = _decode_kv_attributes(record.get("attributes", []))
                body = _decode_otlp_value(record.get("body"))
                body_attrs = body if isinstance(body, dict) else {}
                merged_attrs = {**resource_attrs, **log_attrs, **body_attrs}
                if isinstance(body, str):
                    merged_attrs["otel.log.body"] = body
                event = _build_usage_event(
                    merged_attrs,
                    instance_id=instance_id,
                    observed_ns=record.get("timeUnixNano") or record.get("observedTimeUnixNano"),
                )
                if event:
                    events.append(event)
    return _dedupe_events(events)


def _normalize_direct_usage_event(item: dict[str, Any]) -> dict[str, Any]:
    if not item.get("event_id"):
        raise ValueError("usage event missing event_id")
    instance_id = str(item.get("instance_id") or "").strip()
    if not instance_id:
        raise ValueError("usage event missing instance_id")
    prompt = _to_int(item.get("prompt_tokens"), default=0)
    completion = _to_int(item.get("completion_tokens"), default=0)
    total = _to_int(item.get("total_tokens"), default=prompt + completion)
    return {
        "event_id": str(item["event_id"]),
        "instance_id": instance_id,
        "session_key": _to_optional_str(item.get("session_key")),
        "session_id": _to_optional_str(item.get("session_id")),
        "run_id": _to_optional_str(item.get("run_id")),
        "source_request_id": _to_optional_str(item.get("source_request_id")),
        "trace_id": _to_optional_str(item.get("trace_id")),
        "span_id": _to_optional_str(item.get("span_id")),
        "provider": _to_optional_str(item.get("provider")),
        "model": str(item.get("model") or "unknown"),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
        "cost_usd_snapshot": _to_optional_float(item.get("cost_usd_snapshot")),
        "observed_at": _normalize_timestamp(item.get("observed_at")),
        "payload_json": item.get("payload_json") if isinstance(item.get("payload_json"), dict) else item,
    }


def _normalize_snapshot(item: dict[str, Any]) -> dict[str, Any]:
    instance_id = str(item.get("instance_id") or "").strip()
    session_key = _to_optional_str(item.get("session_key"))
    snapshot_id = _to_optional_str(item.get("snapshot_id"))
    if not instance_id or not session_key or not snapshot_id:
        raise ValueError("snapshot missing required fields")
    return {
        "snapshot_id": snapshot_id,
        "instance_id": instance_id,
        "session_key": session_key,
        "provider": _to_optional_str(item.get("provider")),
        "model": _to_optional_str(item.get("model")),
        "input_tokens": _to_int(item.get("input_tokens"), default=0),
        "output_tokens": _to_int(item.get("output_tokens"), default=0),
        "total_tokens": _to_int(item.get("total_tokens"), default=0),
        "context_tokens": _to_optional_int(item.get("context_tokens")),
        "observed_at": _normalize_timestamp(item.get("observed_at")),
        "payload_json": item.get("payload_json") if isinstance(item.get("payload_json"), dict) else item,
    }


def _build_usage_event(
    attrs: dict[str, Any],
    *,
    instance_id: str | None,
    trace_id: str | None = None,
    span_id: str | None = None,
    observed_ns: str | int | None = None,
) -> dict[str, Any] | None:
    if not instance_id:
        return None

    provider = _first_present(attrs, USAGE_PROVIDER_KEYS)
    model = _first_present(attrs, USAGE_MODEL_KEYS)
    session_key = _first_present(attrs, USAGE_SESSION_KEY_KEYS)
    session_id = _first_present(attrs, USAGE_SESSION_ID_KEYS)
    run_id = _first_present(attrs, USAGE_RUN_ID_KEYS)
    source_request_id = _first_present(attrs, USAGE_REQUEST_ID_KEYS)
    prompt_tokens = _first_present_int(attrs, PROMPT_TOKEN_KEYS, default=0)
    completion_tokens = _first_present_int(attrs, COMPLETION_TOKEN_KEYS, default=0)
    total_tokens = _first_present_int(
        attrs,
        TOTAL_TOKEN_KEYS,
        default=prompt_tokens + completion_tokens,
    )
    if total_tokens <= 0 and prompt_tokens <= 0 and completion_tokens <= 0:
        return None
    if not (provider or model or session_key or session_id):
        return None

    observed_at = (
        _normalize_timestamp(_first_present(attrs, TIMESTAMP_KEYS))
        if _first_present(attrs, TIMESTAMP_KEYS)
        else _normalize_unix_nano(observed_ns)
    )
    event_id = (
        _first_present(attrs, USAGE_EVENT_ID_KEYS)
        or (f"{trace_id}:{span_id}" if trace_id and span_id else None)
        or _stable_event_id(instance_id, session_key, run_id, provider, model, total_tokens, observed_at)
    )

    payload_json = {
        "attrs": attrs,
        "trace_id": trace_id,
        "span_id": span_id,
    }
    return {
        "event_id": event_id,
        "instance_id": instance_id,
        "session_key": session_key,
        "session_id": session_id,
        "run_id": run_id,
        "source_request_id": source_request_id,
        "trace_id": trace_id,
        "span_id": span_id,
        "provider": provider,
        "model": model or "unknown",
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "observed_at": observed_at,
        "payload_json": payload_json,
    }


def _dedupe_events(events: list[dict]) -> list[dict]:
    deduped: dict[str, dict] = {}
    for event in events:
        deduped[event["event_id"]] = event
    return list(deduped.values())


def _decode_kv_attributes(items: list[dict[str, Any]]) -> dict[str, Any]:
    attrs: dict[str, Any] = {}
    for item in items or []:
        key = item.get("key")
        if not key:
            continue
        attrs[str(key)] = _decode_otlp_value(item.get("value"))
    return attrs


def _decode_otlp_value(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    for key in ("stringValue", "boolValue", "intValue", "doubleValue", "bytesValue"):
        if key in value:
            return value[key]
    if "arrayValue" in value:
        return [_decode_otlp_value(item.get("value")) for item in value["arrayValue"].get("values", [])]
    if "kvlistValue" in value:
        return _decode_kv_attributes(value["kvlistValue"].get("values", []))
    return value


def _resolve_instance_id(attrs: dict[str, Any], default_instance_id: str | None) -> str | None:
    service_name = _to_optional_str(attrs.get("service.name") or attrs.get("serviceName"))
    if service_name and ":" in service_name:
        candidate = service_name.rsplit(":", 1)[-1]
        try:
            return str(uuid.UUID(candidate))
        except ValueError:
            pass
    explicit = _to_optional_str(
        attrs.get("openclaw.instance_id")
        or attrs.get("instance_id")
        or attrs.get("service.instance.id")
    )
    if explicit:
        try:
            return str(uuid.UUID(explicit))
        except ValueError:
            return explicit
    return _to_optional_str(default_instance_id)


def _first_present(attrs: dict[str, Any], keys: list[str]) -> str | None:
    for key in keys:
        value = attrs.get(key)
        normalized = _to_optional_str(value)
        if normalized:
            return normalized
    return None


def _first_present_int(attrs: dict[str, Any], keys: list[str], *, default: int = 0) -> int:
    for key in keys:
        if key not in attrs:
            continue
        return _to_int(attrs.get(key), default=default)
    return default


def _normalize_unix_nano(value: str | int | None) -> str | None:
    if value in (None, ""):
        return None
    ns = int(value)
    dt = datetime.fromtimestamp(ns / 1_000_000_000, tz=timezone.utc)
    return dt.isoformat()


def _normalize_timestamp(value: Any) -> str | None:
    text = _to_optional_str(value)
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _stable_event_id(
    instance_id: str,
    session_key: str | None,
    run_id: str | None,
    provider: str | None,
    model: str | None,
    total_tokens: int,
    observed_at: str | None,
) -> str:
    seed = "|".join(
        [
            instance_id,
            session_key or "",
            run_id or "",
            provider or "",
            model or "",
            str(total_tokens),
            observed_at or "",
        ]
    )
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:24]
    return f"otel-{digest}"


def _to_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _to_int(value: Any, *, default: int = 0) -> int:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    return int(str(value).strip())


def _to_optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return _to_int(value)


def _to_optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return float(str(value).strip())

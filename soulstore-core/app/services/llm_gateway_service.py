from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_gateway import LLMClientKey, LLMGatewayRequest
from app.models.user import User
from app.services import llm_model_route_service as route_svc
from app.services import token_governance_service as quota_svc


@dataclass
class GatewayAuthContext:
    user: User
    client_key: LLMClientKey
    source_type: str
    instance_id: uuid.UUID | None
    session_key: str | None
    run_id: str | None
    request_id: str


def normalize_gateway_model_name(value: str | None) -> str:
    model = (value or "").strip()
    if not model:
        return ""
    provider, sep, remainder = model.partition("/")
    if sep and provider.strip().lower() == "platform" and remainder.strip():
        return remainder.strip()
    return model


def parse_uuid_header(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


def extract_usage(endpoint: str, payload: dict | None) -> tuple[int, int, int]:
    payload = payload or {}
    usage = payload.get("usage") or {}
    if endpoint == "/v1/responses":
        prompt_tokens = int(usage.get("input_tokens") or 0)
        completion_tokens = int(usage.get("output_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
        response_obj = payload.get("response") or {}
        if not any((prompt_tokens, completion_tokens, total_tokens)) and isinstance(
            response_obj, dict
        ):
            response_usage = response_obj.get("usage") or {}
            prompt_tokens = int(response_usage.get("input_tokens") or 0)
            completion_tokens = int(response_usage.get("output_tokens") or 0)
            total_tokens = int(
                response_usage.get("total_tokens") or (prompt_tokens + completion_tokens)
            )
        return prompt_tokens, completion_tokens, total_tokens
    prompt_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
    return prompt_tokens, completion_tokens, total_tokens


def extract_requested_max_tokens(endpoint: str, payload: dict) -> int | None:
    if endpoint == "/v1/responses":
        value = payload.get("max_output_tokens")
    else:
        value = payload.get("max_tokens")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def parse_sse_usage_block(endpoint: str, data_block: str) -> tuple[int, int, int] | None:
    if not data_block or data_block == "[DONE]":
        return None
    try:
        payload = json.loads(data_block)
    except json.JSONDecodeError:
        return None
    usage_payload = payload
    if endpoint == "/v1/responses" and isinstance(payload.get("response"), dict):
        usage_payload = payload["response"]
    prompt_tokens, completion_tokens, total_tokens = extract_usage(endpoint, usage_payload)
    if total_tokens <= 0 and prompt_tokens <= 0 and completion_tokens <= 0:
        return None
    return prompt_tokens, completion_tokens, total_tokens


async def create_gateway_request(
    db: AsyncSession,
    *,
    context: GatewayAuthContext,
    endpoint: str,
    method: str,
    route: route_svc.ResolvedLLMRoute | None,
    model_requested: str | None,
    stream: bool,
) -> LLMGatewayRequest:
    request_row = LLMGatewayRequest(
        request_id=context.request_id,
        org_id=context.user.org_id,
        user_id=context.user.id,
        client_key_id=context.client_key.id,
        route_id=route.route_id if route else None,
        instance_id=context.instance_id,
        provider_id=route.provider_id if route else None,
        model_id=route.model_id if route else None,
        session_key=context.session_key,
        run_id=context.run_id,
        source_type=context.source_type,
        endpoint=endpoint,
        http_method=method,
        model_requested=model_requested,
        model_published=route.published_name if route else None,
        litellm_model=route.litellm_model if route else None,
        provider_name=route.provider_name if route else None,
        stream=stream,
        record_status="pending",
    )
    db.add(request_row)
    await db.flush()
    return request_row


async def finalize_gateway_request_success(
    db: AsyncSession,
    *,
    row: LLMGatewayRequest,
    response_status_code: int,
    upstream_status_code: int,
    latency_ms: int,
    usage_payload: dict | None,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    upstream_request_id: str | None = None,
) -> LLMGatewayRequest:
    row.response_status_code = response_status_code
    row.upstream_status_code = upstream_status_code
    row.latency_ms = latency_ms
    row.record_status = "recorded"
    row.usage_payload_raw = usage_payload
    row.prompt_tokens = prompt_tokens
    row.completion_tokens = completion_tokens
    row.total_tokens = total_tokens
    row.upstream_request_id = upstream_request_id
    await db.flush()
    return row


async def finalize_gateway_request_error(
    db: AsyncSession,
    *,
    row: LLMGatewayRequest,
    response_status_code: int | None,
    upstream_status_code: int | None,
    latency_ms: int,
    error_type: str,
    error_message: str,
) -> LLMGatewayRequest:
    row.response_status_code = response_status_code
    row.upstream_status_code = upstream_status_code
    row.latency_ms = latency_ms
    row.record_status = "error"
    row.error_type = error_type
    row.error_message = error_message[:2000]
    await db.flush()
    return row


async def enforce_quota(
    db: AsyncSession,
    *,
    context: GatewayAuthContext,
    endpoint: str,
    route: route_svc.ResolvedLLMRoute,
    payload: dict,
) -> None:
    try:
        await quota_svc.reserve_user_quota(
            db,
            user_id=context.user.id,
            org_id=context.user.org_id,
            source_type=context.source_type,
            source_request_id=context.request_id,
            instance_id=context.instance_id,
            session_key=context.session_key,
            run_id=context.run_id,
            model=route.published_name,
            requested_max_tokens=extract_requested_max_tokens(endpoint, payload),
        )
    except quota_svc.QuotaLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": "Token quota exceeded",
                "used": exc.summary.used_tokens,
                "budget": exc.summary.monthly_budget_tokens,
                "reset_at": exc.summary.period_end.isoformat(),
            },
        )


def ensure_endpoint_allowed(client_key: LLMClientKey, endpoint: str) -> None:
    allowed = list(client_key.allowed_endpoints or [])
    if allowed and endpoint not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Endpoint not allowed for this key",
        )


def ensure_model_allowed(client_key: LLMClientKey, published_name: str) -> None:
    allowed = [item for item in (client_key.allowed_models or []) if item]
    if allowed and published_name not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Model not allowed for this key",
        )


async def list_gateway_requests(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    client_key_id: uuid.UUID | None = None,
    source_type: str | None = None,
    instance_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[LLMGatewayRequest]:
    q = select(LLMGatewayRequest).order_by(LLMGatewayRequest.created_at.desc()).limit(limit)
    if org_id is not None:
        q = q.where(LLMGatewayRequest.org_id == org_id)
    if user_id is not None:
        q = q.where(LLMGatewayRequest.user_id == user_id)
    if client_key_id is not None:
        q = q.where(LLMGatewayRequest.client_key_id == client_key_id)
    if source_type:
        q = q.where(LLMGatewayRequest.source_type == source_type)
    if instance_id is not None:
        q = q.where(LLMGatewayRequest.instance_id == instance_id)
    rows = (await db.execute(q)).scalars().all()
    return list(rows)


async def get_gateway_request_summary(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None = None,
    instance_id: uuid.UUID | None = None,
    limit: int = 20,
) -> list[LLMGatewayRequest]:
    return await list_gateway_requests(
        db,
        user_id=user_id,
        instance_id=instance_id,
        limit=limit,
    )


async def resolve_gateway_route_or_404(
    db: AsyncSession,
    *,
    published_name: str,
    org_id: uuid.UUID | None,
) -> route_svc.ResolvedLLMRoute:
    route = await route_svc.resolve_route_for_model(
        db, published_name=published_name, org_id=org_id
    )
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model route not found",
        )
    return route


async def record_usage_from_gateway(
    db: AsyncSession,
    *,
    row: LLMGatewayRequest,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    usage_payload: dict | None,
) -> None:
    from app.services import token_governance_service as quota_svc

    await quota_svc.create_token_usage_record(
        db,
        org_id=row.org_id,
        instance_id=row.instance_id,
        user_id=row.user_id,
        client_key_id=row.client_key_id,
        gateway_request_id=row.id,
        session_key=row.session_key,
        run_id=row.run_id,
        source_request_id=row.request_id,
        provider=row.provider_name,
        provider_id=row.provider_id,
        model=row.model_published or row.model_requested or "unknown",
        model_id=row.model_id,
        source_type=row.source_type,
        record_status="recorded",
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        charged_tokens=total_tokens,
        usage_payload_raw=usage_payload,
    )


async def release_quota_for_failed_request(
    db: AsyncSession,
    *,
    request_id: str,
) -> None:
    await quota_svc.release_reservation_by_request_id(
        db,
        source_request_id=request_id,
        reason="llm_gateway_failed",
    )


def start_timer() -> float:
    return time.monotonic()


def elapsed_ms(started_at: float) -> int:
    return int((time.monotonic() - started_at) * 1000)

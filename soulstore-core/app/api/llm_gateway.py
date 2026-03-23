from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope
from app.auth.deps import get_current_user
from app.db.database import async_session, get_db
from app.models.llm_gateway import LLMGatewayRequest
from app.models.user import User
from app.schemas.llm_gateway import LLMGatewayPublishedModel, LLMGatewayRequestResponse
from app.services import litellm_runtime_service as runtime_svc
from app.services import llm_client_key_service as key_svc
from app.services import llm_gateway_service as gateway_svc
from app.services import llm_model_route_service as route_svc

router = APIRouter(prefix="/llm-gateway", tags=["llm-gateway"])


def _extract_gateway_token(request: Request) -> str:
    auth = request.headers.get("authorization", "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("x-api-key", "").strip()


def _validate_source_context(
    context: gateway_svc.GatewayAuthContext,
    request: Request,
) -> gateway_svc.GatewayAuthContext:
    if context.client_key.source_type != "openclaw_managed":
        return context

    metadata = dict(context.client_key.metadata_json or {})
    instance_id = context.instance_id
    managed_instance_id = metadata.get("instance_id")
    if not instance_id or str(instance_id) != str(managed_instance_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managed OpenClaw key must be used with its bound instance id",
        )
    context.source_type = "openclaw"
    if request.headers.get("x-soulstore-source-type", "").strip() not in {"", "openclaw"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managed OpenClaw key cannot impersonate another source type",
        )
    return context


async def _get_gateway_context(
    request: Request,
    db: AsyncSession,
) -> gateway_svc.GatewayAuthContext:
    raw_key = _extract_gateway_token(request)
    client_key = await key_svc.verify_llm_client_key(db, raw_key=raw_key)
    if not client_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid LLM client key",
        )
    user = await db.get(User, client_key.user_id)
    if not user or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LLM key owner is inactive",
        )
    source_type = (
        request.headers.get("x-soulstore-source-type", "external_app").strip() or "external_app"
    )
    instance_id = gateway_svc.parse_uuid_header(request.headers.get("x-soulstore-instance-id"))
    request_id = request.headers.get("x-request-id") or f"gw-{uuid.uuid4().hex[:20]}"
    context = gateway_svc.GatewayAuthContext(
        user=user,
        client_key=client_key,
        source_type=source_type,
        instance_id=instance_id,
        session_key=request.headers.get("x-soulstore-session-key"),
        run_id=request.headers.get("x-soulstore-run-id"),
        request_id=request_id,
    )
    return _validate_source_context(context, request)


@router.get("/requests", response_model=list[LLMGatewayRequestResponse])
async def list_gateway_requests(
    limit: int = 50,
    user_id: uuid.UUID | None = None,
    client_key_id: uuid.UUID | None = None,
    source_type: str | None = None,
    instance_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_user_id = user_id
    scoped_org_id = None
    if current_user.type not in {"superadmin", "admin"}:
        scoped_user_id = current_user.id
    elif current_user.type != "superadmin":
        scoped_org_id = org_scope(current_user)
    rows = await gateway_svc.list_gateway_requests(
        db,
        org_id=scoped_org_id,
        user_id=scoped_user_id,
        client_key_id=client_key_id,
        source_type=source_type,
        instance_id=instance_id,
        limit=min(limit, 200),
    )
    return rows


@router.get("/v1/models", response_model=dict[str, list[LLMGatewayPublishedModel]])
async def list_models(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    context = await _get_gateway_context(request, db)
    gateway_svc.ensure_endpoint_allowed(context.client_key, "/v1/models")
    models = await route_svc.list_published_models(
        db,
        org_id=context.user.org_id,
        allowed_models=list(context.client_key.allowed_models or []),
    )
    return {"data": [LLMGatewayPublishedModel(**item) for item in models]}


async def _proxy_non_stream_request(
    request: Request,
    db: AsyncSession,
    *,
    endpoint: str,
) -> Response:
    context = await _get_gateway_context(request, db)
    gateway_svc.ensure_endpoint_allowed(context.client_key, endpoint)
    payload = await request.json()
    requested_model_raw = payload.get("model")
    if not isinstance(requested_model_raw, str) or not requested_model_raw.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="model is required")
    requested_model = gateway_svc.normalize_gateway_model_name(requested_model_raw)
    route = await gateway_svc.resolve_gateway_route_or_404(
        db,
        published_name=requested_model,
        org_id=context.user.org_id,
    )
    gateway_svc.ensure_model_allowed(context.client_key, route.published_name)
    await gateway_svc.enforce_quota(
        db,
        context=context,
        endpoint=endpoint,
        route=route,
        payload=payload,
    )

    payload = dict(payload)
    payload["model"] = route.litellm_model
    stream = bool(payload.get("stream"))
    request_row = await gateway_svc.create_gateway_request(
        db,
        context=context,
        endpoint=endpoint,
        method=request.method.upper(),
        route=route,
        model_requested=requested_model_raw,
        stream=stream,
    )
    started_at = gateway_svc.start_timer()
    try:
        result = await runtime_svc.invoke_non_stream(
            db,
            endpoint=endpoint,
            route=route,
            payload=payload,
            request_id=context.request_id,
            org_id=context.user.org_id,
        )
    except runtime_svc.LiteLLMRuntimeError as exc:
        await gateway_svc.finalize_gateway_request_error(
            db,
            row=request_row,
            response_status_code=exc.status_code,
            upstream_status_code=exc.upstream_status_code,
            latency_ms=gateway_svc.elapsed_ms(started_at),
            error_type=exc.error_type,
            error_message=exc.message,
        )
        await gateway_svc.release_quota_for_failed_request(db, request_id=context.request_id)
        if isinstance(exc.response_body, dict):
            return JSONResponse(status_code=exc.status_code, content=exc.response_body)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    latency_ms = gateway_svc.elapsed_ms(started_at)
    body = result.body

    prompt_tokens, completion_tokens, total_tokens = gateway_svc.extract_usage(endpoint, body)
    await gateway_svc.finalize_gateway_request_success(
        db,
        row=request_row,
        response_status_code=result.status_code,
        upstream_status_code=result.status_code,
        latency_ms=latency_ms,
        usage_payload=body.get("usage") if isinstance(body, dict) else None,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        upstream_request_id=result.upstream_request_id,
    )
    await gateway_svc.record_usage_from_gateway(
        db,
        row=request_row,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        usage_payload=body.get("usage") if isinstance(body, dict) else None,
    )
    return JSONResponse(content=body, status_code=result.status_code, media_type=result.media_type)


async def _proxy_stream_request(
    request: Request,
    *,
    endpoint: str,
) -> Response:
    async with async_session() as db:
        context = await _get_gateway_context(request, db)
        gateway_svc.ensure_endpoint_allowed(context.client_key, endpoint)
        payload = await request.json()
        requested_model_raw = payload.get("model")
        if not isinstance(requested_model_raw, str) or not requested_model_raw.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="model is required")
        requested_model = gateway_svc.normalize_gateway_model_name(requested_model_raw)
        route = await gateway_svc.resolve_gateway_route_or_404(
            db,
            published_name=requested_model,
            org_id=context.user.org_id,
        )
        gateway_svc.ensure_model_allowed(context.client_key, route.published_name)
        await gateway_svc.enforce_quota(
            db,
            context=context,
            endpoint=endpoint,
            route=route,
            payload=payload,
        )

        payload = dict(payload)
        payload["model"] = route.litellm_model
        payload["stream"] = True
        if endpoint == "/v1/chat/completions":
            stream_options = dict(payload.get("stream_options") or {})
            stream_options["include_usage"] = True
            payload["stream_options"] = stream_options

        request_row = await gateway_svc.create_gateway_request(
            db,
            context=context,
            endpoint=endpoint,
            method=request.method.upper(),
            route=route,
            model_requested=requested_model_raw,
            stream=True,
        )
        request_row_id = request_row.id
        request_id = context.request_id
        started_at = gateway_svc.start_timer()
        try:
            stream_result = await runtime_svc.invoke_stream(
                db,
                endpoint=endpoint,
                route=route,
                payload=payload,
                request_id=context.request_id,
                org_id=context.user.org_id,
            )
        except runtime_svc.LiteLLMRuntimeError as exc:
            await gateway_svc.finalize_gateway_request_error(
                db,
                row=request_row,
                response_status_code=exc.status_code,
                upstream_status_code=exc.upstream_status_code,
                latency_ms=gateway_svc.elapsed_ms(started_at),
                error_type=exc.error_type,
                error_message=exc.message,
            )
            await gateway_svc.release_quota_for_failed_request(db, request_id=context.request_id)
            await db.commit()
            if isinstance(exc.response_body, dict):
                return JSONResponse(status_code=exc.status_code, content=exc.response_body)
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})
        await db.commit()

    async def event_stream():
        buffer = ""
        usage_prompt = 0
        usage_completion = 0
        usage_total = 0
        stream_failed = False
        stream_error_message = ""
        stream_error_type = "stream_error"
        stream_response_status = 502
        stream_upstream_status = stream_result.status_code
        try:
            async for chunk in stream_result.iterator:
                buffer += chunk.decode("utf-8", errors="ignore")
                while "\n\n" in buffer:
                    block, buffer = buffer.split("\n\n", 1)
                    data_lines = [
                        line[5:].strip() for line in block.splitlines() if line.startswith("data:")
                    ]
                    if data_lines:
                        usage = gateway_svc.parse_sse_usage_block(endpoint, "\n".join(data_lines))
                        if usage:
                            usage_prompt, usage_completion, usage_total = usage
                yield chunk
            if buffer:
                data_lines = [
                    line[5:].strip() for line in buffer.splitlines() if line.startswith("data:")
                ]
                if data_lines:
                    usage = gateway_svc.parse_sse_usage_block(endpoint, "\n".join(data_lines))
                    if usage:
                        usage_prompt, usage_completion, usage_total = usage
        except Exception as exc:
            stream_failed = True
            stream_error_message = str(exc)
            if isinstance(exc, runtime_svc.LiteLLMRuntimeError):
                stream_error_type = exc.error_type
                stream_response_status = exc.status_code
                stream_upstream_status = exc.upstream_status_code or exc.status_code
            raise
        finally:
            latency_ms = gateway_svc.elapsed_ms(started_at)
            async with async_session() as db:
                row = await db.get(LLMGatewayRequest, request_row_id)
                if row is None:
                    return
                if stream_failed:
                    await gateway_svc.finalize_gateway_request_error(
                        db,
                        row=row,
                        response_status_code=stream_response_status,
                        upstream_status_code=stream_upstream_status,
                        latency_ms=latency_ms,
                        error_type=stream_error_type,
                        error_message=stream_error_message or "stream interrupted",
                    )
                    await gateway_svc.release_quota_for_failed_request(
                        db,
                        request_id=request_id,
                    )
                else:
                    await gateway_svc.finalize_gateway_request_success(
                        db,
                        row=row,
                        response_status_code=stream_result.status_code,
                        upstream_status_code=stream_result.status_code,
                        latency_ms=latency_ms,
                        usage_payload={
                            "prompt_tokens": usage_prompt,
                            "completion_tokens": usage_completion,
                            "total_tokens": usage_total,
                        },
                        prompt_tokens=usage_prompt,
                        completion_tokens=usage_completion,
                        total_tokens=usage_total,
                        upstream_request_id=stream_result.upstream_request_id,
                    )
                    await gateway_svc.record_usage_from_gateway(
                        db,
                        row=row,
                        prompt_tokens=usage_prompt,
                        completion_tokens=usage_completion,
                        total_tokens=usage_total,
                        usage_payload={
                            "prompt_tokens": usage_prompt,
                            "completion_tokens": usage_completion,
                            "total_tokens": usage_total,
                        },
                    )
                await db.commit()

    return StreamingResponse(
        event_stream(),
        status_code=stream_result.status_code,
        media_type=stream_result.media_type,
    )


@router.post("/v1/chat/completions")
async def proxy_chat_completions(
    request: Request,
):
    payload = await request.json()
    if payload.get("stream"):
        return await _proxy_stream_request(request, endpoint="/v1/chat/completions")
    async with async_session() as db:
        response = await _proxy_non_stream_request(request, db, endpoint="/v1/chat/completions")
        await db.commit()
        return response


@router.post("/v1/responses")
async def proxy_responses(
    request: Request,
):
    payload = await request.json()
    if payload.get("stream"):
        return await _proxy_stream_request(request, endpoint="/v1/responses")
    async with async_session() as db:
        response = await _proxy_non_stream_request(request, db, endpoint="/v1/responses")
        await db.commit()
        return response


@router.post("/v1/embeddings")
async def proxy_embeddings(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await _proxy_non_stream_request(request, db, endpoint="/v1/embeddings")

"""Playground API endpoints — chat with models for testing."""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import is_admin, org_scope
from app.auth.deps import get_current_user, get_current_user_stream
from app.db.database import get_db, async_session
from app.models.user import User
from app.schemas.model import (
    ModelResponse,
    PlaygroundMessageResponse,
    PlaygroundSendRequest,
    PlaygroundSessionCreate,
    PlaygroundSessionResponse,
    ProviderBrief,
)
from app.services import playground_sse
from app.services import model_service as model_svc
from app.services import playground_service as pg_svc
from app.services import token_governance_service as quota_svc
from app.services.llm_adapter import llm_adapter
from app.utils.crypto import decrypt_credential
from app.utils.model_names import build_model_full_name

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/playground", tags=["playground"])


def _quota_limit_http_exception(exc: quota_svc.QuotaLimitExceededError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={
            "message": "Token quota exceeded",
            "used": exc.summary.used_tokens,
            "budget": exc.summary.monthly_budget_tokens,
            "reset_at": exc.summary.period_end.isoformat(),
        },
    )


def _model_to_response(model) -> ModelResponse | None:
    if not model:
        return None
    provider_brief = None
    if model.provider:
        provider_brief = ProviderBrief(
            id=model.provider.id,
            name=model.provider.name,
            display_name=model.provider.display_name,
        )
    full_name = (
        build_model_full_name(model.provider.name, model.model_id)
        if model.provider
        else model.model_id
    )
    return ModelResponse(
        id=model.id,
        provider_id=model.provider_id,
        provider=provider_brief,
        model_id=model.model_id,
        display_name=model.display_name,
        description=model.description,
        full_name=full_name,
        reasoning=model.reasoning,
        input_modalities=model.input_modalities or ["text"],
        output_modalities=model.output_modalities or ["text"],
        context_window=model.context_window,
        max_tokens=model.max_tokens,
        cost_input=float(model.cost_input) if model.cost_input is not None else None,
        cost_output=float(model.cost_output) if model.cost_output is not None else None,
        cost_cache_read=(
            float(model.cost_cache_read) if model.cost_cache_read is not None else None
        ),
        cost_cache_write=(
            float(model.cost_cache_write) if model.cost_cache_write is not None else None
        ),
        enabled=model.enabled,
        sort_order=model.sort_order,
        config=model.config or {},
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _session_to_response(session) -> PlaygroundSessionResponse:
    model_resp = _model_to_response(session.model_record) if session.model_record else None
    return PlaygroundSessionResponse(
        id=session.id,
        user_id=session.user_id,
        model=model_resp,
        title=session.title,
        params=session.params or {},
        message_count=session.message_count,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


# ── Sessions ────────────────────────────────────────────────────


@router.post("/sessions", response_model=PlaygroundSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    body: PlaygroundSessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model = await model_svc.get_model(
        db,
        body.model_id,
        org_id=org_scope(current_user),
        enabled_only=not is_admin(current_user),
    )
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    session = await pg_svc.create_session(db, current_user.id, body)
    # Reload with relationships
    session = await pg_svc.get_session(db, session.id)
    return _session_to_response(session)


@router.get("/sessions", response_model=list[PlaygroundSessionResponse])
async def list_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sessions = await pg_svc.list_sessions(db, current_user.id)
    return [_session_to_response(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=PlaygroundSessionResponse)
async def get_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = await pg_svc.get_session(db, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    if session.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session deleted")
    return _session_to_response(session)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = await pg_svc.get_session(db, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await pg_svc.delete_session(db, session)
    return None


# ── Messages ────────────────────────────────────────────────────


@router.get("/sessions/{session_id}/messages", response_model=list[PlaygroundMessageResponse])
async def get_messages(
    session_id: uuid.UUID,
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = await pg_svc.get_session(db, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    messages = await pg_svc.get_messages(db, session_id, limit=limit, offset=offset)
    return messages


# ── Send + Stream ───────────────────────────────────────────────


@router.post("/sessions/{session_id}/send", response_model=PlaygroundMessageResponse)
async def send_message(
    session_id: uuid.UUID,
    body: PlaygroundSendRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save user message and start LLM call as background task."""
    session = await pg_svc.get_session(db, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    if session.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Session deleted")

    # Resolve model + provider for the background task
    model_record = session.model_record
    if not model_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session has no model assigned",
        )
    provider = model_record.provider
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Model has no provider",
        )

    api_key = ""
    if provider.api_key_encrypted:
        api_key = decrypt_credential(provider.api_key_encrypted)

    # Merge params
    params = session.params or {}
    if body.params_override:
        params = {**params, **body.params_override}

    request_id = f"playground-{uuid.uuid4().hex[:8]}"
    try:
        await quota_svc.reserve_user_quota(
            db,
            user_id=current_user.id,
            org_id=current_user.org_id,
            source_type="playground",
            source_request_id=request_id,
            session_key=str(session_id),
            model=build_model_full_name(provider.name, model_record.model_id),
            requested_max_tokens=params.get("max_tokens"),
            model_max_tokens=model_record.max_tokens,
        )
    except quota_svc.QuotaLimitExceededError as exc:
        raise _quota_limit_http_exception(exc) from exc

    # Save user message and commit immediately so the background task (which
    # opens its own DB session) can read the message from a fresh connection.
    user_msg = await pg_svc.create_message(db, session_id, role="user", content=body.message)
    await db.commit()

    # Start background LLM streaming task (skip in test mode to avoid DB lock contention)
    if not os.environ.get("SOULSTORE_TEST"):
        cost_in = float(model_record.cost_input) if model_record.cost_input is not None else None
        cost_out = float(model_record.cost_output) if model_record.cost_output is not None else None
        background_tasks.add_task(
            _run_llm_stream,
            session_id=session_id,
            api_type=provider.api_type,
            base_url=provider.base_url,
            api_key=api_key,
            provider_name=provider.name,
            model_id=model_record.model_id,
            source_request_id=request_id,
            system_prompt=params.get("system_prompt"),
            temperature=params.get("temperature", 0.7),
            max_tokens=params.get("max_tokens", 4096),
            top_p=params.get("top_p", 1.0),
            cost_input_per_m=cost_in,
            cost_output_per_m=cost_out,
        )

    return user_msg


async def _run_llm_stream(
    session_id: uuid.UUID,
    api_type: str,
    base_url: str,
    api_key: str,
    provider_name: str,
    model_id: str,
    source_request_id: str | None,
    system_prompt: str | None,
    temperature: float,
    max_tokens: int,
    top_p: float,
    cost_input_per_m: float | None = None,
    cost_output_per_m: float | None = None,
) -> None:
    """Background task: call LLM, stream tokens via SSE, save assistant message."""
    sid = str(session_id)
    # Small delay to ensure the SSE subscriber (GET /stream) is registered before
    # we start publishing tokens. The client opens the SSE connection immediately
    # after receiving the POST /send response; this gap covers network round-trip.
    await asyncio.sleep(0.15)

    start = time.monotonic()
    first_token_ms: int | None = None
    full_content = ""
    usage: dict | None = None
    error_msg: str | None = None

    try:
        # Build messages from a fresh DB session
        async with async_session() as db:
            messages = await pg_svc.build_messages_for_llm(db, session_id, system_prompt)

        await playground_sse.publish(sid, "start", {"session_id": sid, "model_id": model_id})

        # In test mode, skip actual LLM calls to avoid network timeouts
        if os.environ.get("SOULSTORE_TEST"):
            full_content = "[test mode: LLM call skipped]"
            first_token_ms = 1
            await playground_sse.publish(sid, "token", {"delta": full_content})
        else:
            async for delta, token_usage in llm_adapter.chat_completion_stream(
                api_type=api_type,
                base_url=base_url,
                api_key=api_key,
                model_id=model_id,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
            ):
                if delta:
                    if first_token_ms is None:
                        first_token_ms = int((time.monotonic() - start) * 1000)
                    full_content += delta
                    await playground_sse.publish(sid, "token", {"delta": delta})
                if token_usage is not None:
                    usage = token_usage

    except Exception as exc:
        logger.exception(f"[playground] LLM stream error for session {session_id}")
        error_msg = str(exc)
        await playground_sse.publish(sid, "error", {"error": error_msg})

    latency_ms = int((time.monotonic() - start) * 1000)

    # Calculate cost
    cost_usd: float | None = None
    if usage and cost_input_per_m is not None and cost_output_per_m is not None:
        inp = usage.get("input_tokens", 0) or 0
        out = usage.get("output_tokens", 0) or 0
        cost_usd = inp * cost_input_per_m / 1_000_000 + out * cost_output_per_m / 1_000_000

    # Save assistant message
    try:
        async with async_session() as db:
            session = await pg_svc.get_session(db, session_id)
            await pg_svc.create_message(
                db,
                session_id,
                role="assistant",
                content=full_content if full_content else None,
                token_input=usage.get("input_tokens") if usage else None,
                token_output=usage.get("output_tokens") if usage else None,
                latency_ms=latency_ms,
                first_token_ms=first_token_ms,
                error=error_msg,
                cost_usd=cost_usd,
            )
            if usage and session:
                prompt_tokens = int(usage.get("input_tokens") or 0)
                completion_tokens = int(usage.get("output_tokens") or 0)
                total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
                await quota_svc.create_token_usage_record(
                    db,
                    user_id=session.user_id,
                    session_key=str(session_id),
                    source_request_id=source_request_id,
                    provider=provider_name,
                    model=model_id,
                    source_type="playground",
                    record_status="recorded",
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    charged_tokens=total_tokens,
                    usage_payload_raw=usage,
                )
            elif source_request_id:
                await quota_svc.release_reservation_by_request_id(
                    db,
                    source_request_id=source_request_id,
                    reason="playground_no_usage" if not error_msg else "playground_error",
                )
            await db.commit()
    except Exception:
        logger.exception(f"[playground] Failed to save assistant message for session {session_id}")
        if source_request_id:
            try:
                async with async_session() as db:
                    await quota_svc.release_reservation_by_request_id(
                        db,
                        source_request_id=source_request_id,
                        reason="playground_persist_failed",
                    )
                    await db.commit()
            except Exception:
                logger.exception(
                    f"[playground] Failed to release reservation for session {session_id}"
                )

    await playground_sse.publish(
        sid,
        "done",
        {
            "latency_ms": latency_ms,
            "first_token_ms": first_token_ms,
            "usage": usage,
            "error": error_msg,
        },
    )
    await playground_sse.close(sid)


@router.get("/sessions/{session_id}/stream")
async def stream_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user_stream),
):
    """SSE endpoint for receiving streaming tokens from the playground session."""
    sid = str(session_id)
    return StreamingResponse(
        playground_sse.subscribe(sid),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

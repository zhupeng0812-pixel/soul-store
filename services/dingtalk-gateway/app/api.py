from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.auth import require_internal_token, verify_callback_signature
from app.config import GatewaySettings, HealthPayload
from app.dingtalk_client import DingtalkClient
from app.ingest import ingest_generic_event_payload, ingest_message_payload
from app.schemas import (
    ReplyMessageRequest,
    SendMessageRequest,
)
from app.store import GatewayStore

router = APIRouter()


def get_settings(request: Request) -> GatewaySettings:
    return request.app.state.settings


def get_store(request: Request) -> GatewayStore:
    return request.app.state.store


def get_dingtalk_client(request: Request) -> DingtalkClient | None:
    return request.app.state.dingtalk_client


def build_dingtalk_readiness(
    settings: GatewaySettings,
    dingtalk_client: DingtalkClient | None,
) -> dict[str, object]:
    app_key_present = bool((settings.app_key or "").strip())
    app_secret_present = bool((settings.app_secret or "").strip())
    agent_id_present = bool((settings.agent_id or "").strip())
    token_probe_ok = False
    work_notice_ready = False
    error_message: str | None = None
    if app_key_present and app_secret_present and dingtalk_client is not None:
        try:
            token = dingtalk_client.get_app_access_token()
            token_probe_ok = bool(token)
        except Exception as exc:  # pragma: no cover - exercised by integration path
            error_message = str(exc)
    work_notice_ready = app_key_present and app_secret_present and agent_id_present
    readiness = {
        "credentials_present": app_key_present and app_secret_present,
        "app_key_present": app_key_present,
        "app_secret_present": app_secret_present,
        "agent_id_present": agent_id_present,
        "token_probe_ok": token_probe_ok,
        "work_notice_ready": work_notice_ready,
        "error_message": error_message,
    }
    return readiness


def require_internal(
    authorization: Annotated[str | None, Header()] = None,
    settings: GatewaySettings = Depends(get_settings),
) -> None:
    require_internal_token(authorization, settings)


def _is_session_webhook_expired_error(message: str) -> bool:
    lowered = message.lower()
    return "300001" in lowered or "session 已过期" in message or "session expired" in lowered


@router.get("/healthz")
def healthz(
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    _ = store
    return HealthPayload(
        service=settings.service_name,
        version=settings.version,
        storage="ready",
        dingtalk=build_dingtalk_readiness(settings, dingtalk_client),
    )


@router.post("/api/v1/dingtalk/callbacks/messages", status_code=status.HTTP_202_ACCEPTED)
async def ingest_message_callback(
    request: Request,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
):
    raw_body = await verify_callback_signature(request, settings)
    payload = json.loads(raw_body or b"{}")
    stored, _, duplicate = ingest_message_payload(store, payload)
    return {"ok": True, "data": {"duplicate": duplicate, "event": stored.model_dump(mode="json")}}


@router.post("/api/v1/dingtalk/callbacks/events", status_code=status.HTTP_202_ACCEPTED)
async def ingest_generic_event_callback(
    request: Request,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
):
    raw_body = await verify_callback_signature(request, settings)
    payload = json.loads(raw_body or b"{}")
    stored, duplicate = ingest_generic_event_payload(store, payload)
    return {"ok": True, "data": {"duplicate": duplicate, "event": stored.model_dump(mode="json")}}


@router.get("/api/v1/internal/events", dependencies=[Depends(require_internal)])
def list_internal_events(
    store: GatewayStore = Depends(get_store),
    status_filter: str | None = None,
    event_type: str | None = None,
    source: str | None = None,
    limit: int = 20,
):
    items = store.list_events(status=status_filter, event_type=event_type, source=source, limit=limit)
    return {"ok": True, "data": {"items": [item.model_dump(mode="json") for item in items]}}


@router.get("/api/v1/internal/dingtalk/verify-config", dependencies=[Depends(require_internal)])
def verify_internal_dingtalk_config(
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    readiness = build_dingtalk_readiness(settings, dingtalk_client)
    return {
        "ok": True,
        "data": {
            "app_key_present": readiness["app_key_present"],
            "app_secret_present": readiness["app_secret_present"],
            "agent_id_present": readiness["agent_id_present"],
            "token_probe_ok": readiness["token_probe_ok"],
            "work_notice_ready": readiness["work_notice_ready"],
            "error_message": readiness["error_message"],
        },
    }


@router.get("/api/v1/internal/events/{event_id}", dependencies=[Depends(require_internal)])
def get_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": event.model_dump(mode="json")}


@router.post("/api/v1/internal/events/{event_id}/ack", dependencies=[Depends(require_internal)])
def ack_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.update_event_status(event_id, "acknowledged", "event_acknowledged")
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": {"event_id": event.event_id, "status": event.status}}


@router.post("/api/v1/internal/events/{event_id}/replay", dependencies=[Depends(require_internal)])
def replay_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.update_event_status(event_id, "received", "event_replayed")
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": {"event_id": event.event_id, "status": event.status}}


@router.get("/api/v1/internal/messages/{message_id}/context", dependencies=[Depends(require_internal)])
def get_internal_message_context(message_id: str, store: GatewayStore = Depends(get_store)):
    message = store.get_message_context(message_id)
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="message not found")
    return {"ok": True, "data": message.model_dump(mode="json")}


@router.post("/api/v1/internal/messages/send", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def send_internal_message(
    body: SendMessageRequest,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    delivery: dict[str, object] = {"mode": "local_stub"}
    if body.user_ref.staff_id and (settings.agent_id or "").strip() and dingtalk_client is not None:
        delivery_result = dingtalk_client.send_work_notice(
            user_ids=[body.user_ref.staff_id],
            text=body.text,
        )
        delivery = {
            "mode": "work_notice",
            "user_ids": [body.user_ref.staff_id],
            "result": delivery_result,
        }
    message = store.create_outbound_message(
        conversation_ref=body.conversation_ref,
        text=body.text,
        trace_id=body.trace_id,
        inherited_user_ref=body.user_ref,
        delivery=delivery,
    )
    return {"ok": True, "data": message.model_dump(mode="json")}


@router.post("/api/v1/internal/messages/reply", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def reply_internal_message(
    body: ReplyMessageRequest,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    parent = store.get_message_context(body.in_reply_to)
    if parent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="parent message not found")
    raw_parent = parent.body.get("raw") if isinstance(parent.body.get("raw"), dict) else {}
    session_webhook = raw_parent.get("sessionWebhook") or raw_parent.get("session_webhook")
    delivery: dict[str, object] = {"mode": "local_stub"}
    if session_webhook and dingtalk_client is not None:
        try:
            delivery_result = dingtalk_client.reply_via_session_webhook(
                session_webhook=str(session_webhook),
                text=body.text,
                staff_id=parent.user_ref.staff_id,
            )
            delivery = {
                "mode": "session_webhook",
                "session_webhook_present": True,
                "result": delivery_result,
            }
        except ValueError as exc:
            if (
                _is_session_webhook_expired_error(str(exc))
                and parent.user_ref.staff_id
                and (settings.agent_id or "").strip()
            ):
                try:
                    delivery_result = dingtalk_client.send_work_notice(
                        user_ids=[parent.user_ref.staff_id],
                        text=body.text,
                    )
                except ValueError as send_exc:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=str(send_exc),
                    ) from send_exc
                delivery = {
                    "mode": "work_notice_fallback",
                    "session_webhook_present": True,
                    "fallback_from": "session_webhook",
                    "fallback_reason": str(exc),
                    "user_ids": [parent.user_ref.staff_id],
                    "result": delivery_result,
                }
            else:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(exc),
                ) from exc
    message = store.create_outbound_message(
        conversation_ref=parent.conversation_ref,
        text=body.text,
        trace_id=body.trace_id,
        in_reply_to=body.in_reply_to,
        inherited_user_ref=parent.user_ref,
        delivery=delivery,
    )
    return {"ok": True, "data": message.model_dump(mode="json")}

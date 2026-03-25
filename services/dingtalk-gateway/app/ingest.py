from __future__ import annotations

from app.normalizer import normalize_generic_event, normalize_message_callback
from app.schemas import EventDetail, MessageContext
from app.store import GatewayStore


def ingest_message_payload(
    store: GatewayStore,
    payload: dict,
) -> tuple[EventDetail, MessageContext, bool]:
    event, message_context = normalize_message_callback(payload)
    stored, duplicate = store.ingest_event(event, message_context=message_context)
    return stored, message_context, duplicate


def ingest_generic_event_payload(
    store: GatewayStore,
    payload: dict,
) -> tuple[EventDetail, bool]:
    event = normalize_generic_event(payload)
    stored, duplicate = store.ingest_event(event)
    return stored, duplicate

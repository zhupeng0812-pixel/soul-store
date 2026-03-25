from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from uuid import uuid4

from app.schemas import ConversationRef, EventEnvelope, MessageContext, ResourceRef, UserRef


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _parse_timestamp(value: object) -> datetime:
    if isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000.0
        return datetime.fromtimestamp(timestamp, tz=UTC)
    if isinstance(value, str) and value.strip():
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
        except ValueError:
            return _utcnow()
    return _utcnow()


def _hash_payload(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def normalize_message_callback(payload: dict) -> tuple[EventEnvelope, MessageContext]:
    now = _utcnow()
    message_id = (
        payload.get("msgId")
        or payload.get("messageId")
        or payload.get("message_id")
        or f"msg-{uuid4().hex}"
    )
    chat_id = payload.get("chatId") or payload.get("chat_id") or payload.get("conversationId")
    text = payload.get("text")
    if isinstance(text, dict):
        text_content = text.get("content") or ""
    else:
        text_content = str(text or "")
    user_ref = UserRef(
        union_id=_optional_str(payload.get("senderId") or payload.get("unionId")),
        staff_id=_optional_str(payload.get("senderStaffId") or payload.get("userId") or payload.get("staffId")),
        open_id=_optional_str(payload.get("openId")),
    )
    conversation_ref = ConversationRef(
        chat_id=_optional_str(chat_id),
        thread_key=_optional_str(payload.get("threadKey") or payload.get("sessionWebhookExpiredTime")),
        message_id=_optional_str(message_id),
    )
    corp_id = _optional_str(
        payload.get("corpId") or payload.get("corp_id") or payload.get("chatbotCorpId") or payload.get("senderCorpId")
    )
    event = EventEnvelope(
        event_id=_optional_str(payload.get("eventId")) or f"evt-msg-{message_id}",
        event_type="message.received",
        source="message",
        corp_id=corp_id,
        app_key=_optional_str(payload.get("appKey") or payload.get("app_key")),
        tenant_key=f"corp:{corp_id or 'default'}",
        user_ref=user_ref,
        conversation_ref=conversation_ref,
        resource_ref=ResourceRef(resource_type="message", resource_id=_optional_str(message_id)),
        occurred_at=_parse_timestamp(payload.get("createAt") or payload.get("createdAt") or payload.get("createA")),
        dedupe_key=f"message:{message_id}",
        trace_id=payload.get("traceId"),
        raw_payload=payload,
        normalized_payload={
            "message_id": _optional_str(message_id),
            "chat_id": _optional_str(chat_id),
            "text": text_content,
            "sender_nick": payload.get("senderNick"),
            "conversation_title": payload.get("conversationTitle"),
        },
        created_at=now,
        updated_at=now,
    )
    message = MessageContext(
        message_id=_optional_str(message_id) or f"msg-{uuid4().hex}",
        direction="inbound",
        conversation_ref=conversation_ref,
        user_ref=user_ref,
        body={"text": text_content, "raw": payload},
        created_at=now,
    )
    return event, message


def normalize_generic_event(payload: dict) -> EventEnvelope:
    now = _utcnow()
    event_id = str(payload.get("eventId") or payload.get("event_id") or f"evt-{uuid4().hex}")
    event_type = str(payload.get("eventType") or payload.get("event_type") or "event.received")
    source = event_type.split(".", 1)[0] if "." in event_type else "system"
    corp_id = payload.get("corpId") or payload.get("corp_id")
    resource_id = (
        payload.get("resourceId")
        or payload.get("calendarId")
        or payload.get("docId")
        or payload.get("fileId")
        or event_id
    )
    dedupe_key = str(payload.get("dedupeKey") or payload.get("dedupe_key") or f"{event_type}:{resource_id}")
    if not dedupe_key:
        dedupe_key = _hash_payload(payload)
    return EventEnvelope(
        event_id=event_id,
        event_type=event_type,
        source=source,
        corp_id=corp_id,
        app_key=payload.get("appKey") or payload.get("app_key"),
        tenant_key=f"corp:{corp_id or 'default'}",
        user_ref=UserRef(
            union_id=payload.get("unionId"),
            staff_id=payload.get("userId") or payload.get("staffId"),
            open_id=payload.get("openId"),
        ),
        conversation_ref=ConversationRef(),
        resource_ref=ResourceRef(resource_type=source, resource_id=str(resource_id)),
        occurred_at=_parse_timestamp(payload.get("eventTime") or payload.get("occurredAt")),
        dedupe_key=dedupe_key,
        trace_id=payload.get("traceId"),
        raw_payload=payload,
        normalized_payload=payload.get("bizData") if isinstance(payload.get("bizData"), dict) else payload,
        created_at=now,
        updated_at=now,
    )

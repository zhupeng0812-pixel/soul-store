from __future__ import annotations

import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.schemas import (
    AuditLog,
    ConversationRef,
    EventDetail,
    EventEnvelope,
    MessageContext,
    ResourceRef,
    UserRef,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class GatewayStore:
    def __init__(self, database_path: str):
        self.database_path = database_path
        db_path = Path(database_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    source TEXT NOT NULL,
                    corp_id TEXT,
                    app_key TEXT,
                    tenant_key TEXT NOT NULL,
                    user_ref_json TEXT NOT NULL,
                    conversation_ref_json TEXT NOT NULL,
                    resource_ref_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    dedupe_key TEXT NOT NULL UNIQUE,
                    trace_id TEXT,
                    raw_payload_json TEXT NOT NULL,
                    normalized_payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    direction TEXT NOT NULL,
                    conversation_ref_json TEXT NOT NULL,
                    user_ref_json TEXT NOT NULL,
                    body_json TEXT NOT NULL,
                    delivery_json TEXT NOT NULL DEFAULT '{}',
                    in_reply_to TEXT,
                    trace_id TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT,
                    message_id TEXT,
                    action TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
        self._ensure_column("messages", "delivery_json", "TEXT NOT NULL DEFAULT '{}'")

    def _ensure_column(self, table_name: str, column_name: str, column_sql: str) -> None:
        columns = {
            str(row["name"])
            for row in self._conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        if column_name in columns:
            return
        with self._conn:
            self._conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}")

    def _append_audit(
        self,
        *,
        action: str,
        event_id: str | None = None,
        message_id: str | None = None,
        details: dict | None = None,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO audit_logs (event_id, message_id, action, details_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    message_id,
                    action,
                    json.dumps(details or {}, ensure_ascii=True, sort_keys=True),
                    _utcnow().isoformat(),
                ),
            )

    def append_audit(
        self,
        *,
        action: str,
        details: dict | None = None,
        event_id: str | None = None,
        message_id: str | None = None,
    ) -> None:
        self._append_audit(
            action=action,
            details=details or {},
            event_id=event_id,
            message_id=message_id,
        )

    def ingest_event(
        self,
        event: EventEnvelope,
        *,
        message_context: MessageContext | None = None,
    ) -> tuple[EventDetail, bool]:
        with self._lock:
            existing = self._conn.execute(
                "SELECT event_id FROM events WHERE dedupe_key = ?",
                (event.dedupe_key,),
            ).fetchone()
            if existing:
                self._append_audit(
                    action="event_duplicate_ignored",
                    event_id=str(existing["event_id"]),
                    message_id=message_context.message_id if message_context else None,
                    details={"dedupe_key": event.dedupe_key},
                )
                return self.get_event(str(existing["event_id"])), True

            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO events (
                        event_id, event_type, source, corp_id, app_key, tenant_key,
                        user_ref_json, conversation_ref_json, resource_ref_json,
                        occurred_at, dedupe_key, trace_id, raw_payload_json,
                        normalized_payload_json, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event.event_id,
                        event.event_type,
                        event.source,
                        event.corp_id,
                        event.app_key,
                        event.tenant_key,
                        event.user_ref.model_dump_json(),
                        event.conversation_ref.model_dump_json(),
                        event.resource_ref.model_dump_json(),
                        event.occurred_at.isoformat(),
                        event.dedupe_key,
                        event.trace_id,
                        json.dumps(event.raw_payload, ensure_ascii=True, sort_keys=True),
                        json.dumps(event.normalized_payload, ensure_ascii=True, sort_keys=True),
                        event.status,
                        event.created_at.isoformat(),
                        event.updated_at.isoformat(),
                    ),
                )
                if message_context:
                    self._conn.execute(
                        """
                        INSERT OR REPLACE INTO messages (
                            message_id, direction, conversation_ref_json, user_ref_json,
                            body_json, delivery_json, in_reply_to, trace_id, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            message_context.message_id,
                            message_context.direction,
                            message_context.conversation_ref.model_dump_json(),
                            message_context.user_ref.model_dump_json(),
                            json.dumps(message_context.body, ensure_ascii=True, sort_keys=True),
                            json.dumps(message_context.delivery, ensure_ascii=True, sort_keys=True),
                            message_context.in_reply_to,
                            message_context.trace_id,
                            message_context.created_at.isoformat(),
                        ),
                    )
            self._append_audit(
                action="event_received",
                event_id=event.event_id,
                message_id=message_context.message_id if message_context else None,
                details={"event_type": event.event_type},
            )
            return self.get_event(event.event_id), False

    def list_events(
        self,
        *,
        status: str | None = None,
        event_type: str | None = None,
        source: str | None = None,
        limit: int = 20,
    ) -> list[EventDetail]:
        query = "SELECT event_id FROM events WHERE 1=1"
        params: list[str | int] = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)
        if source:
            query += " AND source = ?"
            params.append(source)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self._conn.execute(query, params).fetchall()
        return [self.get_event(str(row["event_id"])) for row in rows]

    def get_event(self, event_id: str) -> EventDetail | None:
        row = self._conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            return None
        audits = self._conn.execute(
            """
            SELECT event_id, message_id, action, details_json, created_at
            FROM audit_logs
            WHERE event_id = ?
            ORDER BY id ASC
            """,
            (event_id,),
        ).fetchall()
        return EventDetail(
            event_id=str(row["event_id"]),
            event_type=str(row["event_type"]),
            source=str(row["source"]),
            corp_id=row["corp_id"],
            app_key=row["app_key"],
            tenant_key=str(row["tenant_key"]),
            user_ref=UserRef.model_validate_json(str(row["user_ref_json"])),
            conversation_ref=ConversationRef.model_validate_json(str(row["conversation_ref_json"])),
            resource_ref=ResourceRef.model_validate_json(str(row["resource_ref_json"])),
            occurred_at=datetime.fromisoformat(str(row["occurred_at"])),
            dedupe_key=str(row["dedupe_key"]),
            trace_id=row["trace_id"],
            raw_payload=json.loads(str(row["raw_payload_json"])),
            normalized_payload=json.loads(str(row["normalized_payload_json"])),
            status=str(row["status"]),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            updated_at=datetime.fromisoformat(str(row["updated_at"])),
            audit_logs=[
                AuditLog(
                    action=str(audit["action"]),
                    event_id=audit["event_id"],
                    message_id=audit["message_id"],
                    details=json.loads(str(audit["details_json"])),
                    created_at=datetime.fromisoformat(str(audit["created_at"])),
                )
                for audit in audits
            ],
        )

    def update_event_status(self, event_id: str, status: str, action: str) -> EventDetail | None:
        with self._lock:
            now = _utcnow().isoformat()
            with self._conn:
                cursor = self._conn.execute(
                    "UPDATE events SET status = ?, updated_at = ? WHERE event_id = ?",
                    (status, now, event_id),
                )
            if cursor.rowcount == 0:
                return None
            self._append_audit(action=action, event_id=event_id, details={"status": status})
            return self.get_event(event_id)

    def get_message_context(self, message_id: str) -> MessageContext | None:
        row = self._conn.execute("SELECT * FROM messages WHERE message_id = ?", (message_id,)).fetchone()
        if row is None:
            return None
        return MessageContext(
            message_id=str(row["message_id"]),
            direction=str(row["direction"]),
            conversation_ref=ConversationRef.model_validate_json(str(row["conversation_ref_json"])),
            user_ref=UserRef.model_validate_json(str(row["user_ref_json"])),
            body=json.loads(str(row["body_json"])),
            delivery=json.loads(str(row["delivery_json"] or "{}")),
            in_reply_to=row["in_reply_to"],
            trace_id=row["trace_id"],
            created_at=datetime.fromisoformat(str(row["created_at"])),
        )

    def create_outbound_message(
        self,
        *,
        conversation_ref: ConversationRef,
        text: str,
        trace_id: str | None = None,
        in_reply_to: str | None = None,
        inherited_user_ref: UserRef | None = None,
        delivery: dict | None = None,
    ) -> MessageContext:
        message = MessageContext(
            message_id=f"out-{uuid4().hex}",
            direction="outbound",
            conversation_ref=conversation_ref,
            user_ref=inherited_user_ref or UserRef(),
            body={"text": text},
            delivery=delivery or {"mode": "local_stub"},
            in_reply_to=in_reply_to,
            trace_id=trace_id,
            created_at=_utcnow(),
        )
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO messages (
                        message_id, direction, conversation_ref_json, user_ref_json,
                        body_json, delivery_json, in_reply_to, trace_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        message.message_id,
                        message.direction,
                        message.conversation_ref.model_dump_json(),
                        message.user_ref.model_dump_json(),
                        json.dumps(message.body, ensure_ascii=True, sort_keys=True),
                        json.dumps(message.delivery, ensure_ascii=True, sort_keys=True),
                        message.in_reply_to,
                        message.trace_id,
                        message.created_at.isoformat(),
                    ),
                )
            self._append_audit(
                action="message_sent",
                message_id=message.message_id,
                details={
                    "direction": message.direction,
                    "in_reply_to": in_reply_to,
                    "delivery_mode": message.delivery.get("mode"),
                },
            )
        return message

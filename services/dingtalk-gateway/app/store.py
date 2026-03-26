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
    DocsAuthorizationRequestRecord,
    DocsAuthorizationStatusRecord,
    DocsPrincipalRef,
    EventDetail,
    EventEnvelope,
    MessageContext,
    UserRef,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _normalize_capability_set(capability_set: list[str]) -> list[str]:
    normalized = sorted({str(item).strip() for item in capability_set if str(item).strip()})
    if not normalized:
        raise ValueError("capability_set must not be empty")
    return normalized


def _principal_key(principal_ref: DocsPrincipalRef) -> str:
    return f"soul:{principal_ref.soul_user_id}"


def _capability_key(capability_set: list[str]) -> str:
    return ",".join(_normalize_capability_set(capability_set))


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
                CREATE TABLE IF NOT EXISTS docs_authorizations (
                    authorization_id TEXT PRIMARY KEY,
                    principal_key TEXT NOT NULL,
                    soul_user_id TEXT NOT NULL,
                    union_id TEXT,
                    staff_id TEXT,
                    corp_id TEXT,
                    capability_key TEXT NOT NULL,
                    capability_set_json TEXT NOT NULL,
                    scope_codes_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    access_token TEXT,
                    refresh_token TEXT,
                    expires_at TEXT,
                    granted_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(principal_key, capability_key)
                );
                CREATE TABLE IF NOT EXISTS docs_authorization_requests (
                    auth_request_id TEXT PRIMARY KEY,
                    state_token TEXT NOT NULL UNIQUE,
                    principal_key TEXT NOT NULL,
                    soul_user_id TEXT NOT NULL,
                    union_id TEXT,
                    staff_id TEXT,
                    corp_id TEXT,
                    capability_key TEXT NOT NULL,
                    capability_set_json TEXT NOT NULL,
                    scope_codes_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    auth_url TEXT NOT NULL,
                    error_message TEXT,
                    requested_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    completed_at TEXT,
                    authorization_id TEXT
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
            resource_ref=json.loads(str(row["resource_ref_json"])),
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

    def create_docs_authorization_request(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        capability_set: list[str],
        scope_codes: list[str],
        auth_url: str,
        state_token: str,
        expires_at: datetime,
    ) -> DocsAuthorizationRequestRecord:
        requested_at = _utcnow()
        auth_request_id = f"docauthreq-{uuid4().hex}"
        normalized_capability_set = _normalize_capability_set(capability_set)
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_authorization_requests (
                        auth_request_id, state_token, principal_key, soul_user_id, union_id, staff_id, corp_id,
                        capability_key, capability_set_json, scope_codes_json, status, auth_url,
                        error_message, requested_at, expires_at, completed_at, authorization_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        auth_request_id,
                        state_token,
                        _principal_key(principal_ref),
                        principal_ref.soul_user_id,
                        principal_ref.union_id,
                        principal_ref.staff_id,
                        principal_ref.corp_id,
                        _capability_key(normalized_capability_set),
                        json.dumps(normalized_capability_set, ensure_ascii=True, sort_keys=True),
                        json.dumps(scope_codes, ensure_ascii=True, sort_keys=True),
                        "pending",
                        auth_url,
                        None,
                        requested_at.isoformat(),
                        expires_at.isoformat(),
                        None,
                        None,
                    ),
                )
            self._append_audit(
                action="docs_authorization_requested",
                details={
                    "auth_request_id": auth_request_id,
                    "soul_user_id": principal_ref.soul_user_id,
                    "capability_set": normalized_capability_set,
                },
            )
        return self.get_docs_authorization_request(auth_request_id)

    def get_docs_authorization_request(self, auth_request_id: str) -> DocsAuthorizationRequestRecord | None:
        row = self._conn.execute(
            "SELECT * FROM docs_authorization_requests WHERE auth_request_id = ?",
            (auth_request_id,),
        ).fetchone()
        if row is None:
            return None
        return DocsAuthorizationRequestRecord(
            auth_request_id=str(row["auth_request_id"]),
            principal_ref=DocsPrincipalRef(
                soul_user_id=str(row["soul_user_id"]),
                union_id=row["union_id"],
                staff_id=row["staff_id"],
                corp_id=row["corp_id"],
            ),
            capability_set=json.loads(str(row["capability_set_json"])),
            scope_codes=json.loads(str(row["scope_codes_json"])),
            status=str(row["status"]),
            auth_url=str(row["auth_url"]),
            expires_at=datetime.fromisoformat(str(row["expires_at"])),
            requested_at=datetime.fromisoformat(str(row["requested_at"])),
            completed_at=datetime.fromisoformat(str(row["completed_at"])) if row["completed_at"] else None,
            authorization_id=row["authorization_id"],
            error_message=row["error_message"],
        )

    def get_docs_authorization_request_by_state(self, state_token: str) -> DocsAuthorizationRequestRecord | None:
        row = self._conn.execute(
            "SELECT auth_request_id FROM docs_authorization_requests WHERE state_token = ?",
            (state_token,),
        ).fetchone()
        if row is None:
            return None
        return self.get_docs_authorization_request(str(row["auth_request_id"]))

    def upsert_docs_authorization(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        capability_set: list[str],
        scope_codes: list[str],
        access_token: str | None = None,
        refresh_token: str | None = None,
        expires_at: datetime | None = None,
        corp_id: str | None = None,
        status: str = "granted",
    ) -> DocsAuthorizationStatusRecord:
        normalized_capability_set = _normalize_capability_set(capability_set)
        principal_key = _principal_key(principal_ref)
        capability_key = _capability_key(normalized_capability_set)
        now = _utcnow()
        existing = self._conn.execute(
            """
            SELECT authorization_id
            FROM docs_authorizations
            WHERE principal_key = ? AND capability_key = ?
            """,
            (principal_key, capability_key),
        ).fetchone()
        authorization_id = str(existing["authorization_id"]) if existing else f"docauth-{uuid4().hex}"
        granted_at = now.isoformat() if status == "granted" else None
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_authorizations (
                        authorization_id, principal_key, soul_user_id, union_id, staff_id, corp_id,
                        capability_key, capability_set_json, scope_codes_json, status, access_token,
                        refresh_token, expires_at, granted_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(principal_key, capability_key) DO UPDATE SET
                        union_id = excluded.union_id,
                        staff_id = excluded.staff_id,
                        corp_id = excluded.corp_id,
                        scope_codes_json = excluded.scope_codes_json,
                        status = excluded.status,
                        access_token = excluded.access_token,
                        refresh_token = excluded.refresh_token,
                        expires_at = excluded.expires_at,
                        granted_at = excluded.granted_at,
                        updated_at = excluded.updated_at
                    """,
                    (
                        authorization_id,
                        principal_key,
                        principal_ref.soul_user_id,
                        principal_ref.union_id,
                        principal_ref.staff_id,
                        corp_id or principal_ref.corp_id,
                        capability_key,
                        json.dumps(normalized_capability_set, ensure_ascii=True, sort_keys=True),
                        json.dumps(scope_codes, ensure_ascii=True, sort_keys=True),
                        status,
                        access_token,
                        refresh_token,
                        expires_at.isoformat() if expires_at else None,
                        granted_at,
                        now.isoformat(),
                        now.isoformat(),
                    ),
                )
            self._append_audit(
                action="docs_authorization_updated",
                details={
                    "authorization_id": authorization_id,
                    "soul_user_id": principal_ref.soul_user_id,
                    "capability_set": normalized_capability_set,
                    "status": status,
                },
            )
        return self.get_docs_authorization_status(principal_ref=principal_ref, capability_set=normalized_capability_set)

    def complete_docs_authorization_request(
        self,
        *,
        auth_request_id: str,
        status: str,
        authorization_id: str | None = None,
        error_message: str | None = None,
    ) -> DocsAuthorizationRequestRecord | None:
        completed_at = _utcnow().isoformat()
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    """
                    UPDATE docs_authorization_requests
                    SET status = ?, authorization_id = ?, error_message = ?, completed_at = ?
                    WHERE auth_request_id = ?
                    """,
                    (status, authorization_id, error_message, completed_at, auth_request_id),
                )
            if cursor.rowcount == 0:
                return None
            self._append_audit(
                action="docs_authorization_request_completed",
                details={
                    "auth_request_id": auth_request_id,
                    "status": status,
                    "authorization_id": authorization_id,
                },
            )
        return self.get_docs_authorization_request(auth_request_id)

    def get_docs_authorization_status(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        capability_set: list[str],
    ) -> DocsAuthorizationStatusRecord:
        normalized_capability_set = _normalize_capability_set(capability_set)
        principal_key = _principal_key(principal_ref)
        requested = set(normalized_capability_set)
        auth_rows = self._conn.execute(
            """
            SELECT *
            FROM docs_authorizations
            WHERE principal_key = ?
            ORDER BY updated_at DESC
            """,
            (principal_key,),
        ).fetchall()
        auth_row = None
        for row in auth_rows:
            stored = set(json.loads(str(row["capability_set_json"])))
            if requested.issubset(stored):
                auth_row = row
                break
        if auth_row is not None:
            status = str(auth_row["status"])
            expires_at = datetime.fromisoformat(str(auth_row["expires_at"])) if auth_row["expires_at"] else None
            if status == "granted" and expires_at and expires_at <= _utcnow():
                status = "expired"
            return DocsAuthorizationStatusRecord(
                principal_ref=DocsPrincipalRef(
                    soul_user_id=str(auth_row["soul_user_id"]),
                    union_id=auth_row["union_id"],
                    staff_id=auth_row["staff_id"],
                    corp_id=auth_row["corp_id"],
                ),
                capability_set=json.loads(str(auth_row["capability_set_json"])),
                scope_codes=json.loads(str(auth_row["scope_codes_json"])),
                status=status,
                authorization_id=str(auth_row["authorization_id"]),
                expires_at=expires_at,
                granted_at=datetime.fromisoformat(str(auth_row["granted_at"])) if auth_row["granted_at"] else None,
                updated_at=datetime.fromisoformat(str(auth_row["updated_at"])),
            )

        request_rows = self._conn.execute(
            """
            SELECT auth_request_id, capability_set_json
            FROM docs_authorization_requests
            WHERE principal_key = ?
            ORDER BY requested_at DESC
            """,
            (principal_key,),
        ).fetchall()
        request_row = None
        for row in request_rows:
            stored = set(json.loads(str(row["capability_set_json"])))
            if requested.issubset(stored):
                request_row = row
                break
        if request_row is not None:
            request = self.get_docs_authorization_request(str(request_row["auth_request_id"]))
            status = request.status
            if status == "pending" and request.expires_at <= _utcnow():
                status = "expired"
            return DocsAuthorizationStatusRecord(
                principal_ref=request.principal_ref,
                capability_set=request.capability_set,
                scope_codes=request.scope_codes,
                status=status,
                auth_request_id=request.auth_request_id,
                authorization_id=request.authorization_id,
                expires_at=request.expires_at,
                updated_at=request.completed_at or request.requested_at,
            )

        return DocsAuthorizationStatusRecord(
            principal_ref=principal_ref,
            capability_set=normalized_capability_set,
            scope_codes=[],
            status="missing",
        )

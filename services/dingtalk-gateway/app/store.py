from __future__ import annotations

import json
import hashlib
import sqlite3
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.schemas import (
    AuditLog,
    DocsAuthorizationCredentialRecord,
    ConversationRef,
    DocsEditExecutionDetail,
    DocsEditExecutionLaunchRecord,
    DocsEditExecutionHandoffRecord,
    DocsEditExecutionEventRecord,
    DocsEditExecutionRecord,
    DocsEditExecutionContext,
    DocsAuthorizationRequestRecord,
    DocsAuthorizationStatusRecord,
    DocsEditOperation,
    DocsEditResultResource,
    DocsEditSessionRecord,
    DocsEditTimelineRecord,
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


def _docs_principal_ref_from_row(row: sqlite3.Row) -> DocsPrincipalRef:
    return DocsPrincipalRef(
        soul_user_id=str(row["soul_user_id"]),
        union_id=row["union_id"],
        staff_id=row["staff_id"],
        corp_id=row["corp_id"],
    )


def _docs_edit_operations_from_json(raw_value: str | None) -> list[DocsEditOperation]:
    payload = json.loads(str(raw_value or "[]"))
    return [DocsEditOperation.model_validate(item) for item in payload]


def _docs_result_resource_from_json(raw_value: str | None) -> DocsEditResultResource | None:
    payload = json.loads(str(raw_value or "{}"))
    if not isinstance(payload, dict) or not payload:
        return None
    return DocsEditResultResource.model_validate(payload)


def _token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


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
                CREATE TABLE IF NOT EXISTS docs_edit_sessions (
                    edit_session_id TEXT PRIMARY KEY,
                    principal_key TEXT NOT NULL,
                    soul_user_id TEXT NOT NULL,
                    union_id TEXT,
                    staff_id TEXT,
                    corp_id TEXT,
                    resource_id TEXT NOT NULL,
                    workspace_id TEXT,
                    resource_name TEXT,
                    content_format TEXT NOT NULL,
                    source_version TEXT,
                    source_content_hash TEXT,
                    source_content TEXT NOT NULL,
                    change_request TEXT,
                    proposed_operations_json TEXT NOT NULL,
                    applied_operations_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    executor TEXT,
                    result_version TEXT,
                    result_content_hash TEXT,
                    result_content TEXT,
                    result_summary TEXT,
                    conflict_reason TEXT,
                    error_message TEXT,
                    result_resource_json TEXT NOT NULL DEFAULT '{}',
                    trace_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS docs_edit_executions (
                    execution_id TEXT PRIMARY KEY,
                    edit_session_id TEXT NOT NULL,
                    executor TEXT NOT NULL,
                    execution_mode TEXT NOT NULL,
                    executor_ref TEXT,
                    requested_operations_json TEXT NOT NULL,
                    applied_operations_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_version TEXT,
                    result_content_hash TEXT,
                    result_content TEXT,
                    result_summary TEXT,
                    conflict_reason TEXT,
                    error_message TEXT,
                    result_resource_json TEXT NOT NULL DEFAULT '{}',
                    trace_id TEXT,
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS docs_edit_execution_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    execution_id TEXT NOT NULL,
                    edit_session_id TEXT NOT NULL,
                    sequence_no INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    operations_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(execution_id, sequence_no)
                );
                CREATE TABLE IF NOT EXISTS docs_edit_execution_handoffs (
                    handoff_id TEXT PRIMARY KEY,
                    edit_session_id TEXT NOT NULL,
                    execution_id TEXT NOT NULL,
                    executor TEXT NOT NULL,
                    handoff_mode TEXT NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_used_at TEXT
                );
                CREATE TABLE IF NOT EXISTS docs_edit_execution_launches (
                    launch_id TEXT PRIMARY KEY,
                    handoff_id TEXT NOT NULL,
                    execution_id TEXT NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_used_at TEXT
                );
                """
            )
        self._ensure_column("messages", "delivery_json", "TEXT NOT NULL DEFAULT '{}'")
        self._ensure_column("docs_edit_sessions", "result_resource_json", "TEXT NOT NULL DEFAULT '{}'")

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
        auth_row = self._find_docs_authorization_row(
            principal_ref=principal_ref,
            capability_set=normalized_capability_set,
        )
        if auth_row is not None:
            status = str(auth_row["status"])
            expires_at = datetime.fromisoformat(str(auth_row["expires_at"])) if auth_row["expires_at"] else None
            if status == "granted" and expires_at and expires_at <= _utcnow():
                status = "expired"
            return DocsAuthorizationStatusRecord(
                principal_ref=_docs_principal_ref_from_row(auth_row),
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

    def get_docs_authorization_credential(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        capability_set: list[str],
    ) -> DocsAuthorizationCredentialRecord | None:
        normalized_capability_set = _normalize_capability_set(capability_set)
        auth_row = self._find_docs_authorization_row(
            principal_ref=principal_ref,
            capability_set=normalized_capability_set,
        )
        if auth_row is None:
            return None

        status = str(auth_row["status"])
        expires_at = datetime.fromisoformat(str(auth_row["expires_at"])) if auth_row["expires_at"] else None
        if status == "granted" and expires_at and expires_at <= _utcnow():
            status = "expired"
        return DocsAuthorizationCredentialRecord(
            authorization_id=str(auth_row["authorization_id"]),
            principal_ref=_docs_principal_ref_from_row(auth_row),
            capability_set=json.loads(str(auth_row["capability_set_json"])),
            scope_codes=json.loads(str(auth_row["scope_codes_json"])),
            status=status,
            access_token=auth_row["access_token"],
            refresh_token=auth_row["refresh_token"],
            expires_at=expires_at,
            granted_at=datetime.fromisoformat(str(auth_row["granted_at"])) if auth_row["granted_at"] else None,
            updated_at=datetime.fromisoformat(str(auth_row["updated_at"])),
        )

    def _find_docs_authorization_row(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        capability_set: list[str],
    ) -> sqlite3.Row | None:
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
        for row in auth_rows:
            stored = set(json.loads(str(row["capability_set_json"])))
            if requested.issubset(stored):
                return row
        return None

    def create_docs_edit_session(
        self,
        *,
        principal_ref: DocsPrincipalRef,
        resource_id: str,
        workspace_id: str | None,
        resource_name: str | None,
        content_format: str,
        source_version: str | None,
        source_content_hash: str | None,
        source_content: str,
        change_request: str | None,
        proposed_operations: list[DocsEditOperation],
        trace_id: str | None = None,
    ) -> DocsEditSessionRecord:
        edit_session_id = f"docedit-{uuid4().hex}"
        now = _utcnow()
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_edit_sessions (
                        edit_session_id, principal_key, soul_user_id, union_id, staff_id, corp_id,
                        resource_id, workspace_id, resource_name, content_format, source_version,
                        source_content_hash, source_content, change_request, proposed_operations_json,
                        applied_operations_json, status, executor, result_version, result_content_hash,
                        result_content, result_summary, conflict_reason, error_message, result_resource_json,
                        trace_id, created_at, updated_at, completed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        edit_session_id,
                        _principal_key(principal_ref),
                        principal_ref.soul_user_id,
                        principal_ref.union_id,
                        principal_ref.staff_id,
                        principal_ref.corp_id,
                        resource_id,
                        workspace_id,
                        resource_name,
                        content_format,
                        source_version,
                        source_content_hash,
                        source_content,
                        change_request,
                        json.dumps([item.model_dump(mode="json") for item in proposed_operations], ensure_ascii=True, sort_keys=True),
                        json.dumps([], ensure_ascii=True),
                        "open",
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        json.dumps({}, ensure_ascii=True, sort_keys=True),
                        trace_id,
                        now.isoformat(),
                        now.isoformat(),
                        None,
                    ),
                )
            self._append_audit(
                action="docs_edit_session_created",
                details={
                    "edit_session_id": edit_session_id,
                    "soul_user_id": principal_ref.soul_user_id,
                    "resource_id": resource_id,
                    "status": "open",
                },
            )
        return self.get_docs_edit_session(edit_session_id)

    def get_docs_edit_session(self, edit_session_id: str) -> DocsEditSessionRecord | None:
        row = self._conn.execute(
            "SELECT * FROM docs_edit_sessions WHERE edit_session_id = ?",
            (edit_session_id,),
        ).fetchone()
        if row is None:
            return None
        return DocsEditSessionRecord(
            edit_session_id=str(row["edit_session_id"]),
            principal_ref=_docs_principal_ref_from_row(row),
            resource_id=str(row["resource_id"]),
            workspace_id=row["workspace_id"],
            resource_name=row["resource_name"],
            content_format=str(row["content_format"]),
            source_version=row["source_version"],
            source_content_hash=row["source_content_hash"],
            source_content=str(row["source_content"]),
            change_request=row["change_request"],
            proposed_operations=_docs_edit_operations_from_json(row["proposed_operations_json"]),
            applied_operations=_docs_edit_operations_from_json(row["applied_operations_json"]),
            status=str(row["status"]),
            executor=row["executor"],
            result_version=row["result_version"],
            result_content_hash=row["result_content_hash"],
            result_content=row["result_content"],
            result_summary=row["result_summary"],
            conflict_reason=row["conflict_reason"],
            error_message=row["error_message"],
            result_resource=_docs_result_resource_from_json(row["result_resource_json"]),
            trace_id=row["trace_id"],
            created_at=datetime.fromisoformat(str(row["created_at"])),
            updated_at=datetime.fromisoformat(str(row["updated_at"])),
            completed_at=datetime.fromisoformat(str(row["completed_at"])) if row["completed_at"] else None,
        )

    def complete_docs_edit_session(
        self,
        *,
        edit_session_id: str,
        status: str,
        executor: str,
        result_version: str | None = None,
        result_content_hash: str | None = None,
        result_content: str | None = None,
        result_summary: str | None = None,
        conflict_reason: str | None = None,
        error_message: str | None = None,
        applied_operations: list[DocsEditOperation] | None = None,
        result_resource: DocsEditResultResource | None = None,
    ) -> DocsEditSessionRecord | None:
        now = _utcnow().isoformat()
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    """
                    UPDATE docs_edit_sessions
                    SET status = ?, executor = ?, result_version = ?, result_content_hash = ?,
                        result_content = ?, result_summary = ?, conflict_reason = ?, error_message = ?,
                        applied_operations_json = ?, result_resource_json = ?, updated_at = ?, completed_at = ?
                    WHERE edit_session_id = ?
                    """,
                    (
                        status,
                        executor,
                        result_version,
                        result_content_hash,
                        result_content,
                        result_summary,
                        conflict_reason,
                        error_message,
                        json.dumps(
                            [item.model_dump(mode="json") for item in (applied_operations or [])],
                            ensure_ascii=True,
                            sort_keys=True,
                        ),
                        json.dumps(
                            result_resource.model_dump(mode="json", exclude_none=True) if result_resource else {},
                            ensure_ascii=True,
                            sort_keys=True,
                        ),
                        now,
                        now,
                        edit_session_id,
                    ),
                )
            if cursor.rowcount == 0:
                return None
            self._append_audit(
                action="docs_edit_session_completed",
                details={
                    "edit_session_id": edit_session_id,
                    "status": status,
                    "executor": executor,
                    "conflict_reason": conflict_reason,
                },
            )
        return self.get_docs_edit_session(edit_session_id)

    def _docs_edit_execution_from_row(self, row: sqlite3.Row) -> DocsEditExecutionRecord:
        return DocsEditExecutionRecord(
            execution_id=str(row["execution_id"]),
            edit_session_id=str(row["edit_session_id"]),
            executor=str(row["executor"]),
            execution_mode=str(row["execution_mode"]),
            executor_ref=row["executor_ref"],
            requested_operations=_docs_edit_operations_from_json(row["requested_operations_json"]),
            applied_operations=_docs_edit_operations_from_json(row["applied_operations_json"]),
            status=str(row["status"]),
            result_version=row["result_version"],
            result_content_hash=row["result_content_hash"],
            result_content=row["result_content"],
            result_summary=row["result_summary"],
            conflict_reason=row["conflict_reason"],
            error_message=row["error_message"],
            result_resource=_docs_result_resource_from_json(row["result_resource_json"]),
            trace_id=row["trace_id"],
            started_at=datetime.fromisoformat(str(row["started_at"])),
            updated_at=datetime.fromisoformat(str(row["updated_at"])),
            finished_at=datetime.fromisoformat(str(row["finished_at"])) if row["finished_at"] else None,
        )

    def _docs_edit_execution_event_from_row(self, row: sqlite3.Row) -> DocsEditExecutionEventRecord:
        return DocsEditExecutionEventRecord(
            execution_id=str(row["execution_id"]),
            edit_session_id=str(row["edit_session_id"]),
            sequence_no=int(row["sequence_no"]),
            event_type=str(row["event_type"]),
            level=str(row["level"]),
            message=str(row["message"]),
            details=json.loads(str(row["details_json"] or "{}")),
            operations=_docs_edit_operations_from_json(row["operations_json"]),
            created_at=datetime.fromisoformat(str(row["created_at"])),
        )

    def _docs_edit_execution_handoff_from_row(self, row: sqlite3.Row) -> DocsEditExecutionHandoffRecord:
        return DocsEditExecutionHandoffRecord(
            handoff_id=str(row["handoff_id"]),
            edit_session_id=str(row["edit_session_id"]),
            execution_id=str(row["execution_id"]),
            executor=str(row["executor"]),
            handoff_mode=str(row["handoff_mode"]),
            status=str(row["status"]),
            expires_at=datetime.fromisoformat(str(row["expires_at"])),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            last_used_at=datetime.fromisoformat(str(row["last_used_at"])) if row["last_used_at"] else None,
        )

    def _docs_edit_execution_launch_from_row(self, row: sqlite3.Row) -> DocsEditExecutionLaunchRecord:
        return DocsEditExecutionLaunchRecord(
            launch_id=str(row["launch_id"]),
            handoff_id=str(row["handoff_id"]),
            execution_id=str(row["execution_id"]),
            status=str(row["status"]),
            expires_at=datetime.fromisoformat(str(row["expires_at"])),
            created_at=datetime.fromisoformat(str(row["created_at"])),
            last_used_at=datetime.fromisoformat(str(row["last_used_at"])) if row["last_used_at"] else None,
        )

    def start_docs_edit_execution(
        self,
        *,
        edit_session_id: str,
        executor: str,
        execution_mode: str,
        executor_ref: str | None = None,
        requested_operations: list[DocsEditOperation] | None = None,
        trace_id: str | None = None,
    ) -> DocsEditExecutionRecord | None:
        execution_id = f"docexec-{uuid4().hex}"
        now = _utcnow().isoformat()
        with self._lock:
            session_row = self._conn.execute(
                "SELECT trace_id FROM docs_edit_sessions WHERE edit_session_id = ?",
                (edit_session_id,),
            ).fetchone()
            if session_row is None:
                return None
            next_trace_id = trace_id or session_row["trace_id"]
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_edit_executions (
                        execution_id, edit_session_id, executor, execution_mode, executor_ref,
                        requested_operations_json, applied_operations_json, status,
                        result_version, result_content_hash, result_content, result_summary,
                        conflict_reason, error_message, result_resource_json, trace_id,
                        started_at, updated_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        execution_id,
                        edit_session_id,
                        executor,
                        execution_mode,
                        executor_ref,
                        json.dumps(
                            [item.model_dump(mode="json") for item in (requested_operations or [])],
                            ensure_ascii=True,
                            sort_keys=True,
                        ),
                        json.dumps([], ensure_ascii=True),
                        "running",
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        json.dumps({}, ensure_ascii=True, sort_keys=True),
                        next_trace_id,
                        now,
                        now,
                        None,
                    ),
                )
                self._conn.execute(
                    """
                    UPDATE docs_edit_sessions
                    SET status = ?, executor = ?, applied_operations_json = ?, result_version = ?,
                        result_content_hash = ?, result_content = ?, result_summary = ?,
                        conflict_reason = ?, error_message = ?, result_resource_json = ?,
                        trace_id = ?, updated_at = ?, completed_at = ?
                    WHERE edit_session_id = ?
                    """,
                    (
                        "running",
                        executor,
                        json.dumps([], ensure_ascii=True),
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        json.dumps({}, ensure_ascii=True, sort_keys=True),
                        next_trace_id,
                        now,
                        None,
                        edit_session_id,
                    ),
                )
            self._append_audit(
                action="docs_edit_execution_started",
                details={
                    "edit_session_id": edit_session_id,
                    "execution_id": execution_id,
                    "executor": executor,
                    "execution_mode": execution_mode,
                },
            )
        return self.get_docs_edit_execution(execution_id)

    def get_docs_edit_execution(self, execution_id: str) -> DocsEditExecutionRecord | None:
        row = self._conn.execute(
            "SELECT * FROM docs_edit_executions WHERE execution_id = ?",
            (execution_id,),
        ).fetchone()
        if row is None:
            return None
        return self._docs_edit_execution_from_row(row)

    def _list_docs_edit_execution_events(self, execution_id: str) -> list[DocsEditExecutionEventRecord]:
        rows = self._conn.execute(
            """
            SELECT *
            FROM docs_edit_execution_events
            WHERE execution_id = ?
            ORDER BY sequence_no ASC
            """,
            (execution_id,),
        ).fetchall()
        return [self._docs_edit_execution_event_from_row(row) for row in rows]

    def append_docs_edit_execution_event(
        self,
        *,
        edit_session_id: str,
        execution_id: str,
        event_type: str,
        level: str,
        message: str,
        details: dict | None = None,
        operations: list[DocsEditOperation] | None = None,
    ) -> DocsEditExecutionEventRecord | None:
        created_at = _utcnow().isoformat()
        with self._lock:
            execution_row = self._conn.execute(
                """
                SELECT execution_id
                FROM docs_edit_executions
                WHERE execution_id = ? AND edit_session_id = ?
                """,
                (execution_id, edit_session_id),
            ).fetchone()
            if execution_row is None:
                return None
            existing = self._conn.execute(
                "SELECT COALESCE(MAX(sequence_no), 0) AS max_sequence FROM docs_edit_execution_events WHERE execution_id = ?",
                (execution_id,),
            ).fetchone()
            sequence_no = int(existing["max_sequence"]) + 1 if existing else 1
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_edit_execution_events (
                        execution_id, edit_session_id, sequence_no, event_type, level, message,
                        details_json, operations_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        execution_id,
                        edit_session_id,
                        sequence_no,
                        event_type,
                        level,
                        message,
                        json.dumps(details or {}, ensure_ascii=True, sort_keys=True),
                        json.dumps(
                            [item.model_dump(mode="json") for item in (operations or [])],
                            ensure_ascii=True,
                            sort_keys=True,
                        ),
                        created_at,
                    ),
                )
            self._append_audit(
                action="docs_edit_execution_event_appended",
                details={
                    "edit_session_id": edit_session_id,
                    "execution_id": execution_id,
                    "sequence_no": sequence_no,
                    "event_type": event_type,
                    "level": level,
                },
            )
        return self._docs_edit_execution_event_from_row(
            self._conn.execute(
                """
                SELECT *
                FROM docs_edit_execution_events
                WHERE execution_id = ? AND sequence_no = ?
                """,
                (execution_id, sequence_no),
            ).fetchone()
        )

    def finish_docs_edit_execution(
        self,
        *,
        edit_session_id: str,
        execution_id: str,
        status: str,
        result_version: str | None = None,
        result_content_hash: str | None = None,
        result_content: str | None = None,
        result_summary: str | None = None,
        conflict_reason: str | None = None,
        error_message: str | None = None,
        applied_operations: list[DocsEditOperation] | None = None,
        result_resource: DocsEditResultResource | None = None,
    ) -> tuple[DocsEditSessionRecord, DocsEditExecutionDetail] | None:
        now = _utcnow().isoformat()
        with self._lock:
            execution_row = self._conn.execute(
                """
                SELECT executor
                FROM docs_edit_executions
                WHERE execution_id = ? AND edit_session_id = ?
                """,
                (execution_id, edit_session_id),
            ).fetchone()
            if execution_row is None:
                return None
            executor = str(execution_row["executor"])
            result_resource_json = json.dumps(
                result_resource.model_dump(mode="json", exclude_none=True) if result_resource else {},
                ensure_ascii=True,
                sort_keys=True,
            )
            applied_operations_json = json.dumps(
                [item.model_dump(mode="json") for item in (applied_operations or [])],
                ensure_ascii=True,
                sort_keys=True,
            )
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE docs_edit_executions
                    SET status = ?, result_version = ?, result_content_hash = ?, result_content = ?,
                        result_summary = ?, conflict_reason = ?, error_message = ?,
                        applied_operations_json = ?, result_resource_json = ?, updated_at = ?, finished_at = ?
                    WHERE execution_id = ? AND edit_session_id = ?
                    """,
                    (
                        status,
                        result_version,
                        result_content_hash,
                        result_content,
                        result_summary,
                        conflict_reason,
                        error_message,
                        applied_operations_json,
                        result_resource_json,
                        now,
                        now,
                        execution_id,
                        edit_session_id,
                    ),
                )
                self._conn.execute(
                    """
                    UPDATE docs_edit_sessions
                    SET status = ?, executor = ?, result_version = ?, result_content_hash = ?,
                        result_content = ?, result_summary = ?, conflict_reason = ?, error_message = ?,
                        applied_operations_json = ?, result_resource_json = ?, updated_at = ?, completed_at = ?
                    WHERE edit_session_id = ?
                    """,
                    (
                        status,
                        executor,
                        result_version,
                        result_content_hash,
                        result_content,
                        result_summary,
                        conflict_reason,
                        error_message,
                        applied_operations_json,
                        result_resource_json,
                        now,
                        now,
                        edit_session_id,
                    ),
                )
            self._append_audit(
                action="docs_edit_execution_finished",
                details={
                    "edit_session_id": edit_session_id,
                    "execution_id": execution_id,
                    "status": status,
                    "executor": executor,
                    "conflict_reason": conflict_reason,
                },
            )
            self._append_audit(
                action="docs_edit_session_completed",
                details={
                    "edit_session_id": edit_session_id,
                    "status": status,
                    "executor": executor,
                    "conflict_reason": conflict_reason,
                },
            )
        session = self.get_docs_edit_session(edit_session_id)
        execution = self.get_docs_edit_execution_detail(execution_id)
        if session is None or execution is None:
            return None
        return session, execution

    def get_docs_edit_execution_detail(self, execution_id: str) -> DocsEditExecutionDetail | None:
        record = self.get_docs_edit_execution(execution_id)
        if record is None:
            return None
        return DocsEditExecutionDetail(
            **record.model_dump(mode="python"),
            events=self._list_docs_edit_execution_events(execution_id),
        )

    def get_docs_edit_timeline(self, edit_session_id: str) -> DocsEditTimelineRecord | None:
        session = self.get_docs_edit_session(edit_session_id)
        if session is None:
            return None
        execution_rows = self._conn.execute(
            """
            SELECT execution_id
            FROM docs_edit_executions
            WHERE edit_session_id = ?
            ORDER BY started_at ASC
            """,
            (edit_session_id,),
        ).fetchall()
        executions = [
            detail
            for row in execution_rows
            if (detail := self.get_docs_edit_execution_detail(str(row["execution_id"]))) is not None
        ]
        return DocsEditTimelineRecord(session=session, executions=executions)

    def create_docs_edit_execution_handoff(
        self,
        *,
        edit_session_id: str,
        execution_id: str,
        handoff_mode: str,
        ttl_seconds: int,
    ) -> DocsEditExecutionHandoffRecord | None:
        now = _utcnow()
        raw_token = secrets.token_urlsafe(24)
        handoff_id = f"dochandoff-{uuid4().hex}"
        with self._lock:
            execution_row = self._conn.execute(
                """
                SELECT executor
                FROM docs_edit_executions
                WHERE execution_id = ? AND edit_session_id = ?
                """,
                (execution_id, edit_session_id),
            ).fetchone()
            if execution_row is None:
                return None
            executor = str(execution_row["executor"])
            expires_at = now.timestamp() + max(int(ttl_seconds), 60)
            expires_at_iso = datetime.fromtimestamp(expires_at, UTC).isoformat()
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_edit_execution_handoffs (
                        handoff_id, edit_session_id, execution_id, executor, handoff_mode,
                        token_hash, status, expires_at, created_at, last_used_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        handoff_id,
                        edit_session_id,
                        execution_id,
                        executor,
                        handoff_mode,
                        _token_hash(raw_token),
                        "active",
                        expires_at_iso,
                        now.isoformat(),
                        None,
                    ),
                )
            self._append_audit(
                action="docs_edit_execution_handoff_created",
                details={
                    "edit_session_id": edit_session_id,
                    "execution_id": execution_id,
                    "handoff_id": handoff_id,
                    "handoff_mode": handoff_mode,
                },
            )
        record = self.get_docs_edit_execution_handoff(handoff_id)
        if record is None:
            return None
        return record.model_copy(update={"token": raw_token})

    def get_docs_edit_execution_handoff(self, handoff_id: str) -> DocsEditExecutionHandoffRecord | None:
        row = self._conn.execute(
            "SELECT * FROM docs_edit_execution_handoffs WHERE handoff_id = ?",
            (handoff_id,),
        ).fetchone()
        if row is None:
            return None
        return self._docs_edit_execution_handoff_from_row(row)

    def get_active_docs_edit_execution_handoff(
        self,
        *,
        execution_id: str,
        raw_token: str,
    ) -> DocsEditExecutionHandoffRecord | None:
        now = _utcnow()
        with self._lock:
            row = self._conn.execute(
                """
                SELECT *
                FROM docs_edit_execution_handoffs
                WHERE execution_id = ? AND token_hash = ? AND status = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (execution_id, _token_hash(raw_token), "active"),
            ).fetchone()
            if row is None:
                return None
            record = self._docs_edit_execution_handoff_from_row(row)
            if record.expires_at <= now:
                with self._conn:
                    self._conn.execute(
                        """
                        UPDATE docs_edit_execution_handoffs
                        SET status = ?
                        WHERE handoff_id = ?
                        """,
                        ("expired", record.handoff_id),
                    )
                return None
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE docs_edit_execution_handoffs
                    SET last_used_at = ?
                    WHERE handoff_id = ?
                    """,
                    (now.isoformat(), record.handoff_id),
                )
        return self.get_docs_edit_execution_handoff(record.handoff_id)

    def complete_docs_edit_execution_handoff(self, handoff_id: str) -> DocsEditExecutionHandoffRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT handoff_id FROM docs_edit_execution_handoffs WHERE handoff_id = ?",
                (handoff_id,),
            ).fetchone()
            if row is None:
                return None
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE docs_edit_execution_handoffs
                    SET status = ?, last_used_at = ?
                    WHERE handoff_id = ?
                    """,
                    ("completed", _utcnow().isoformat(), handoff_id),
                )
        return self.get_docs_edit_execution_handoff(handoff_id)

    def create_docs_edit_execution_launch(
        self,
        *,
        handoff_id: str,
        execution_id: str,
        payload: dict,
        ttl_seconds: int,
    ) -> DocsEditExecutionLaunchRecord | None:
        now = _utcnow()
        raw_token = secrets.token_urlsafe(24)
        launch_id = f"doclaunch-{uuid4().hex}"
        with self._lock:
            handoff_row = self._conn.execute(
                """
                SELECT handoff_id, execution_id, status, expires_at
                FROM docs_edit_execution_handoffs
                WHERE handoff_id = ?
                """,
                (handoff_id,),
            ).fetchone()
            if handoff_row is None:
                return None
            if str(handoff_row["execution_id"]) != execution_id:
                return None
            handoff_expires_at = datetime.fromisoformat(str(handoff_row["expires_at"]))
            if str(handoff_row["status"]) != "active" or handoff_expires_at <= now:
                return None
            expires_at = min(
                handoff_expires_at,
                datetime.fromtimestamp(now.timestamp() + max(int(ttl_seconds), 60), UTC),
            )
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO docs_edit_execution_launches (
                        launch_id, handoff_id, execution_id, token_hash, payload_json,
                        status, expires_at, created_at, last_used_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        launch_id,
                        handoff_id,
                        execution_id,
                        _token_hash(raw_token),
                        json.dumps(payload or {}, ensure_ascii=True, sort_keys=True),
                        "active",
                        expires_at.isoformat(),
                        now.isoformat(),
                        None,
                    ),
                )
            self._append_audit(
                action="docs_edit_execution_launch_created",
                details={
                    "launch_id": launch_id,
                    "handoff_id": handoff_id,
                    "execution_id": execution_id,
                },
            )
        record = self.get_docs_edit_execution_launch(launch_id)
        if record is None:
            return None
        return record.model_copy(update={"token": raw_token})

    def get_docs_edit_execution_launch(self, launch_id: str) -> DocsEditExecutionLaunchRecord | None:
        row = self._conn.execute(
            "SELECT * FROM docs_edit_execution_launches WHERE launch_id = ?",
            (launch_id,),
        ).fetchone()
        if row is None:
            return None
        return self._docs_edit_execution_launch_from_row(row)

    def exchange_docs_edit_execution_launch(self, raw_token: str) -> tuple[DocsEditExecutionLaunchRecord, dict] | None:
        now = _utcnow()
        with self._lock:
            row = self._conn.execute(
                """
                SELECT *
                FROM docs_edit_execution_launches
                WHERE token_hash = ? AND status = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (_token_hash(raw_token), "active"),
            ).fetchone()
            if row is None:
                return None
            record = self._docs_edit_execution_launch_from_row(row)
            if record.expires_at <= now:
                with self._conn:
                    self._conn.execute(
                        """
                        UPDATE docs_edit_execution_launches
                        SET status = ?
                        WHERE launch_id = ?
                        """,
                        ("expired", record.launch_id),
                    )
                return None
            handoff_row = self._conn.execute(
                """
                SELECT status, expires_at
                FROM docs_edit_execution_handoffs
                WHERE handoff_id = ?
                """,
                (record.handoff_id,),
            ).fetchone()
            if handoff_row is None:
                return None
            handoff_expires_at = datetime.fromisoformat(str(handoff_row["expires_at"]))
            if str(handoff_row["status"]) != "active" or handoff_expires_at <= now:
                with self._conn:
                    self._conn.execute(
                        """
                        UPDATE docs_edit_execution_launches
                        SET status = ?
                        WHERE launch_id = ?
                        """,
                        ("expired", record.launch_id),
                    )
                return None
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE docs_edit_execution_launches
                    SET last_used_at = ?
                    WHERE launch_id = ?
                    """,
                    (now.isoformat(), record.launch_id),
                )
            payload = json.loads(str(row["payload_json"] or "{}"))
        launch = self.get_docs_edit_execution_launch(record.launch_id)
        if launch is None:
            return None
        return launch, payload

    def get_docs_edit_execution_context(
        self,
        *,
        execution_id: str,
    ) -> DocsEditExecutionContext | None:
        execution = self.get_docs_edit_execution_detail(execution_id)
        if execution is None:
            return None
        session = self.get_docs_edit_session(execution.edit_session_id)
        if session is None:
            return None
        handoff_row = self._conn.execute(
            """
            SELECT *
            FROM docs_edit_execution_handoffs
            WHERE execution_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (execution_id,),
        ).fetchone()
        if handoff_row is None:
            return None
        handoff = self._docs_edit_execution_handoff_from_row(handoff_row)
        return DocsEditExecutionContext(
            handoff=handoff,
            session=session,
            execution=execution,
        )

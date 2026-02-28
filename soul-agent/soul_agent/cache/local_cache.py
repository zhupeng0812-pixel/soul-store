"""SQLite cache: soul snapshots, shell_id, bindings. Sync API is sync (no aiosqlite for CLI simplicity)."""
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any


class LocalCache:
    def __init__(self, db_path: Path):
        self._path = db_path.expanduser().resolve()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def _init_schema(self) -> None:
        with self._conn() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS souls (
                    soul_id TEXT PRIMARY KEY,
                    version INTEGER NOT NULL,
                    name TEXT,
                    soul TEXT, identity TEXT, user TEXT, agents TEXT,
                    bootstrap TEXT, tools TEXT, heartbeat TEXT, memory TEXT,
                    updated_at TEXT
                )
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS shell (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    shell_id TEXT NOT NULL,
                    updated_at TEXT
                )
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS soul_bindings (
                    soul_id TEXT NOT NULL,
                    local_path TEXT NOT NULL,
                    adapter TEXT NOT NULL,
                    PRIMARY KEY (soul_id)
                )
            """)

    def get_soul(self, soul_id: uuid.UUID) -> dict[str, Any] | None:
        with self._conn() as c:
            row = c.execute(
                "SELECT version, name, soul, identity, user, agents, bootstrap, tools, heartbeat, memory FROM souls WHERE soul_id = ?",
                (str(soul_id),),
            ).fetchone()
        if not row:
            return None
        return {
            "id": str(soul_id),
            "version": row[0],
            "name": row[1] or "",
            "soul": row[2] or "",
            "identity": row[3] or "",
            "user": row[4] or "",
            "agents": row[5] or "",
            "bootstrap": row[6] or "",
            "tools": row[7] or "",
            "heartbeat": row[8] or "",
            "memory": row[9] or "",
        }

    def set_soul(self, soul_id: uuid.UUID, version: int, name: str, **fields: str) -> None:
        import time
        with self._conn() as c:
            c.execute(
                """
                INSERT INTO souls (soul_id, version, name, soul, identity, user, agents, bootstrap, tools, heartbeat, memory, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(soul_id) DO UPDATE SET
                    version = excluded.version, name = excluded.name,
                    soul = excluded.soul, identity = excluded.identity, user = excluded.user,
                    agents = excluded.agents, bootstrap = excluded.bootstrap,
                    tools = excluded.tools, heartbeat = excluded.heartbeat, memory = excluded.memory,
                    updated_at = excluded.updated_at
                """,
                (
                    str(soul_id),
                    version,
                    name,
                    fields.get("soul", ""),
                    fields.get("identity", ""),
                    fields.get("user", ""),
                    fields.get("agents", ""),
                    fields.get("bootstrap", ""),
                    fields.get("tools", ""),
                    fields.get("heartbeat", ""),
                    fields.get("memory", ""),
                    str(int(time.time())),
                ),
            )

    def get_shell_id(self) -> uuid.UUID | None:
        with self._conn() as c:
            row = c.execute("SELECT shell_id FROM shell WHERE id = 1").fetchone()
        if not row:
            return None
        return uuid.UUID(row[0])

    def set_shell_id(self, shell_id: uuid.UUID) -> None:
        import time
        with self._conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO shell (id, shell_id, updated_at) VALUES (1, ?, ?)",
                (str(shell_id), str(int(time.time()))),
            )

    def bind_soul_path(self, soul_id: uuid.UUID, local_path: str, adapter: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO soul_bindings (soul_id, local_path, adapter) VALUES (?, ?, ?)",
                (str(soul_id), local_path, adapter),
            )

    def get_binding(self, soul_id: uuid.UUID) -> tuple[str, str] | None:
        with self._conn() as c:
            row = c.execute(
                "SELECT local_path, adapter FROM soul_bindings WHERE soul_id = ?",
                (str(soul_id),),
            ).fetchone()
        return (row[0], row[1]) if row else None

    def list_bindings(self) -> list[tuple[str, str, str]]:
        with self._conn() as c:
            rows = c.execute("SELECT soul_id, local_path, adapter FROM soul_bindings").fetchall()
        return [(r[0], r[1], r[2]) for r in rows]

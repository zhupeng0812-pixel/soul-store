import pytest
from fastapi.routing import APIRoute

from app.main import app
from app.services import db_guard_service as svc


class _DummyPool:
    def __init__(self, *, size: int, checked_in: int, checked_out: int, overflow: int) -> None:
        self._size = size
        self._checked_in = checked_in
        self._checked_out = checked_out
        self._overflow = overflow

    def size(self) -> int:
        return self._size

    def checkedin(self) -> int:
        return self._checked_in

    def checkedout(self) -> int:
        return self._checked_out

    def overflow(self) -> int:
        return self._overflow

    def status(self) -> str:
        return (
            f"Pool size: {self._size}  Connections in pool: {self._checked_in} "
            f"Current Overflow: {self._overflow} Current Checked out connections: {self._checked_out}"
        )


class _DummyResult:
    def __init__(self, row: dict) -> None:
        self._row = row

    def mappings(self) -> "_DummyResult":
        return self

    def one(self) -> dict:
        return self._row


class _DummySession:
    def __init__(self, row: dict) -> None:
        self._row = row

    async def execute(self, _query):
        return _DummyResult(self._row)


def test_capture_pool_snapshot_reads_queue_pool_metrics():
    snapshot = svc.capture_pool_snapshot(
        _DummyPool(size=5, checked_in=2, checked_out=3, overflow=1)
    )

    assert snapshot.implementation == "_DummyPool"
    assert snapshot.size == 5
    assert snapshot.checked_in == 2
    assert snapshot.checked_out == 3
    assert snapshot.overflow == 1
    assert "Current Checked out connections: 3" in snapshot.raw_status


@pytest.mark.asyncio
async def test_collect_runtime_health_snapshot_warns_when_idle_transactions_exist():
    snapshot = await svc.collect_runtime_health_snapshot(
        _DummySession(
            {
                "idle_in_transaction": 2,
                "oldest_idle_in_transaction_seconds": 91.5,
                "idle_in_transaction_session_timeout": "60s",
            }
        ),
        pool=_DummyPool(size=5, checked_in=4, checked_out=1, overflow=0),
    )

    assert snapshot.status == "warning"
    assert snapshot.transactions.idle_in_transaction == 2
    assert snapshot.transactions.oldest_idle_in_transaction_seconds == 91.5
    assert snapshot.transactions.idle_in_transaction_session_timeout == "60s"
    assert any("idle in transaction" in issue for issue in snapshot.issues)


@pytest.mark.asyncio
async def test_collect_runtime_health_snapshot_warns_when_pool_usage_is_high():
    snapshot = await svc.collect_runtime_health_snapshot(
        _DummySession(
            {
                "idle_in_transaction": 0,
                "oldest_idle_in_transaction_seconds": None,
                "idle_in_transaction_session_timeout": "60s",
            }
        ),
        pool=_DummyPool(size=5, checked_in=1, checked_out=4, overflow=0),
    )

    assert snapshot.status == "warning"
    assert snapshot.pool.checked_out == 4
    assert any("checked_out" in issue for issue in snapshot.issues)


def test_runtime_health_database_route_exists():
    paths = {
        route.path
        for route in app.routes
        if isinstance(route, APIRoute)
    }

    assert "/api/v1/runtime-health/database" in paths

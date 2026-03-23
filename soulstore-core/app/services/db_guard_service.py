from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.database import async_session, engine
from app.schemas.runtime_health import (
    DatabasePoolSnapshot,
    DatabaseRuntimeHealthResponse,
    DatabaseTransactionSnapshot,
)

logger = logging.getLogger(__name__)

_DATABASE_RUNTIME_QUERY = text(
    """
    SELECT
      COUNT(*) FILTER (WHERE state = 'idle in transaction')::int AS idle_in_transaction,
      MAX(EXTRACT(EPOCH FROM (clock_timestamp() - xact_start)))
        FILTER (WHERE state = 'idle in transaction' AND xact_start IS NOT NULL)
        AS oldest_idle_in_transaction_seconds,
      current_setting('idle_in_transaction_session_timeout') AS idle_in_transaction_session_timeout
    FROM pg_stat_activity
    WHERE datname = current_database()
      AND usename = current_user
    """
)


def _pool_metric(pool: object, method_name: str) -> int:
    method = getattr(pool, method_name, None)
    if not callable(method):
        return 0
    value = method()
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def capture_pool_snapshot(pool: object | None = None) -> DatabasePoolSnapshot:
    pool = pool or engine.sync_engine.pool
    status_fn = getattr(pool, "status", None)
    raw_status = status_fn() if callable(status_fn) else pool.__class__.__name__
    return DatabasePoolSnapshot(
        implementation=pool.__class__.__name__,
        size=_pool_metric(pool, "size"),
        checked_in=_pool_metric(pool, "checkedin"),
        checked_out=_pool_metric(pool, "checkedout"),
        overflow=_pool_metric(pool, "overflow"),
        raw_status=raw_status,
    )


def _checked_out_warn_threshold(pool_size: int) -> int:
    if pool_size <= 0:
        return 0
    ratio = float(settings.db_guard_checked_out_warn_ratio)
    return max(1, math.ceil(pool_size * ratio))


async def collect_runtime_health_snapshot(
    db: AsyncSession,
    *,
    pool: object | None = None,
) -> DatabaseRuntimeHealthResponse:
    row = (await db.execute(_DATABASE_RUNTIME_QUERY)).mappings().one()
    pool_snapshot = capture_pool_snapshot(pool)
    idle_in_transaction = int(row["idle_in_transaction"] or 0)
    oldest_idle_seconds = row["oldest_idle_in_transaction_seconds"]
    timeout_value = str(row["idle_in_transaction_session_timeout"] or "0")

    issues: list[str] = []
    if idle_in_transaction >= int(settings.db_guard_idle_in_tx_warn_threshold):
        issues.append(
            f"idle in transaction count={idle_in_transaction} oldest={oldest_idle_seconds or 0:.1f}s"
        )

    checked_out_threshold = _checked_out_warn_threshold(pool_snapshot.size)
    if checked_out_threshold and pool_snapshot.checked_out >= checked_out_threshold:
        issues.append(
            "checked_out connections="
            f"{pool_snapshot.checked_out} threshold={checked_out_threshold}"
        )

    status = "warning" if issues else "ok"
    return DatabaseRuntimeHealthResponse(
        status=status,
        checked_at=datetime.now(timezone.utc),
        issues=issues,
        pool=pool_snapshot,
        transactions=DatabaseTransactionSnapshot(
            idle_in_transaction=idle_in_transaction,
            oldest_idle_in_transaction_seconds=(
                float(oldest_idle_seconds) if oldest_idle_seconds is not None else None
            ),
            idle_in_transaction_session_timeout=timeout_value,
        ),
    )


async def db_guard_loop() -> None:
    if not settings.db_guard_enabled:
        return

    interval = int(settings.db_guard_interval_seconds)
    if interval <= 0:
        return

    while True:
        try:
            async with async_session() as db:
                snapshot = await collect_runtime_health_snapshot(db)
            if snapshot.status != "ok":
                logger.warning(
                    "[db-guard] status=%s issues=%s idle_in_transaction=%s checked_out=%s pool_size=%s timeout=%s",
                    snapshot.status,
                    "; ".join(snapshot.issues),
                    snapshot.transactions.idle_in_transaction,
                    snapshot.pool.checked_out,
                    snapshot.pool.size,
                    snapshot.transactions.idle_in_transaction_session_timeout,
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[db-guard] runtime health loop failed")
        await asyncio.sleep(interval)

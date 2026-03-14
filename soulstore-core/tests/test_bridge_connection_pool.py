import asyncio

import pytest

from app.services.bridge_connection_pool import BridgeConnectionPool


class FakeWebSocket:
    def __init__(self) -> None:
        self.close_calls: list[tuple[int, str]] = []

    async def close(self, code: int, reason: str) -> None:
        self.close_calls.append((code, reason))


@pytest.mark.asyncio
async def test_unregister_ignores_stale_connection() -> None:
    pool = BridgeConnectionPool()
    old_ws = FakeWebSocket()
    new_ws = FakeWebSocket()

    await pool.register("instance-1", old_ws)
    await pool.register("instance-1", new_ws)

    await pool.unregister("instance-1", old_ws)
    assert pool.is_connected("instance-1") is True

    await pool.unregister("instance-1", new_ws)
    assert pool.is_connected("instance-1") is False
    assert old_ws.close_calls == [(1008, "replaced by new connection")]


@pytest.mark.asyncio
async def test_close_all_closes_connections_and_cancels_waiters() -> None:
    pool = BridgeConnectionPool()
    ws1 = FakeWebSocket()
    ws2 = FakeWebSocket()
    await pool.register("instance-1", ws1)
    await pool.register("instance-2", ws2)

    future: asyncio.Future[dict] = asyncio.get_running_loop().create_future()
    pool._pending_responses["req-1"] = future

    await pool.close_all("core shutdown")

    assert pool.list_connected() == []
    assert future.cancelled() is True
    assert ws1.close_calls == [(1012, "core shutdown")]
    assert ws2.close_calls == [(1012, "core shutdown")]

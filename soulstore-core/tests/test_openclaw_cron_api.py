from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.services import openclaw_service as oc_svc
from app.services.bridge_connection_pool import bridge_pool


pytestmark = pytest.mark.asyncio


INSTANCE_ID = uuid.uuid4()


async def _fake_get_instance(*args, **kwargs):
    return SimpleNamespace(id=INSTANCE_ID)


def _ok_result(payload):
    return {
        "type": "res",
        "id": "req-test",
        "ok": True,
        "payload": {"result": payload},
    }


async def test_list_openclaw_cron_jobs_normalizes_and_enriches(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        assert instance_id == str(INSTANCE_ID)
        if frame["method"] == "cron.list":
            assert frame["params"] == {}
            return _ok_result(
                {
                    "jobs": [
                        {
                            "id": "job-daily-summary",
                            "name": "每日汇总",
                            "enabled": True,
                            "schedule": {"kind": "cron", "expr": "0 9 * * *", "tz": "Asia/Shanghai"},
                            "nextRunAt": "2026-03-15T01:00:00Z",
                            "lastRun": {
                                "finishedAt": "2026-03-14T01:00:00Z",
                                "status": "success",
                            },
                            "sourceSessionKey": "session-alpha",
                            "agentId": "agent-main",
                        }
                    ]
                }
            )
        raise AssertionError(f"unexpected method {frame['method']}")

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    response = await client_with_auth.get(f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "job-daily-summary"
    assert data[0]["name"] == "每日汇总"
    assert data[0]["schedule_type"] == "cron"
    assert data[0]["schedule_value"] == "0 9 * * *"
    assert data[0]["timezone"] == "Asia/Shanghai"
    assert data[0]["next_run_at"].startswith("2026-03-15T01:00:00")
    assert data[0]["last_run_status"] == "success"
    assert data[0]["source_session_key"] == "session-alpha"
    assert data[0]["agent_id"] == "agent-main"


async def test_list_openclaw_cron_jobs_treats_paused_false_as_enabled(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        assert instance_id == str(INSTANCE_ID)
        if frame["method"] == "cron.list":
            assert frame["params"] == {}
            return _ok_result(
                {
                    "jobs": [
                        {
                            "id": "job-paused-flag",
                            "name": "状态探测",
                            "paused": False,
                            "schedule": {"type": "every", "value": "1h"},
                        }
                    ]
                }
            )
        if frame["method"] == "cron.runs":
            assert frame["params"] == {"limit": 20}
            return _ok_result({"runs": []})
        raise AssertionError(f"unexpected method {frame['method']}")

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    response = await client_with_auth.get(f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data) == 1
    assert data[0]["enabled"] is True


async def test_get_openclaw_cron_job_reads_from_list_all(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        assert instance_id == str(INSTANCE_ID)
        if frame["method"] == "cron.list":
            assert frame["params"] == {}
            return _ok_result(
                {
                    "jobs": [
                        {
                            "id": "job-paused-daily",
                            "name": "暂停日报",
                            "paused": True,
                            "schedule": {"type": "cron", "value": "0 9 * * *"},
                        }
                    ]
                }
            )
        if frame["method"] == "cron.runs":
            assert frame["params"] == {"limit": 20}
            return _ok_result({"runs": []})
        raise AssertionError(f"unexpected method {frame['method']}")

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    response = await client_with_auth.get(
        f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs/job-paused-daily"
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == "job-paused-daily"
    assert data["name"] == "暂停日报"
    assert data["enabled"] is False


async def test_list_openclaw_cron_jobs_backfills_recent_result_and_next_run(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        assert instance_id == str(INSTANCE_ID)
        if frame["method"] == "cron.list":
            assert frame["params"] == {}
            return _ok_result(
                {
                    "jobs": [
                        {
                            "id": "job-water-reminder",
                            "name": "喝水提醒",
                            "enabled": True,
                            "schedule": {"kind": "cron", "expr": "18 15 * * *", "tz": "UTC"},
                        }
                    ]
                }
            )
        if frame["method"] == "cron.runs":
            assert frame["params"] == {"limit": 20}
            return _ok_result(
                {
                    "runs": [
                        {
                            "id": "run-water-001",
                            "jobId": "job-water-reminder",
                            "status": "success",
                            "finishedAt": "2026-03-15T15:18:07Z",
                            "durationMs": 7400,
                        }
                    ]
                }
            )
        raise AssertionError(f"unexpected method {frame['method']}")

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    response = await client_with_auth.get(f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs")
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data) == 1
    assert data[0]["last_run_status"] == "success"
    assert data[0]["last_run_at"].startswith("2026-03-15T15:18:07")
    assert data[0]["next_run_at"] is not None



async def test_update_openclaw_cron_job_forwards_patch_payload(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)
    captured: dict = {}

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        captured.update(frame)
        assert instance_id == str(INSTANCE_ID)
        return _ok_result(
            {
                "id": "job-daily-summary",
                "name": "新的日报",
                "enabled": False,
                "schedule": {"kind": "every", "everyMs": 1800000, "tz": "Asia/Shanghai"},
                "sessionTarget": "main",
            }
        )

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    response = await client_with_auth.patch(
        f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs/job-daily-summary",
        json={
            "name": "新的日报",
            "enabled": False,
            "schedule_type": "every",
            "schedule_value": "30m",
            "timezone": "Asia/Shanghai",
            "session_target": "main",
            "raw_patch": {"customFlag": True},
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert captured["method"] == "cron.update"
    assert captured["params"] == {
        "jobId": "job-daily-summary",
        "patch": {
            "name": "新的日报",
            "enabled": False,
            "sessionTarget": "main",
            "schedule": {
                "kind": "every",
                "everyMs": 1800000,
                "tz": "Asia/Shanghai",
            },
            "customFlag": True,
        },
    }
    assert captured["params"]["patch"]["name"] == "新的日报"
    assert captured["params"]["patch"]["enabled"] is False
    assert captured["params"]["patch"]["sessionTarget"] == "main"
    assert captured["params"]["patch"]["schedule"]["kind"] == "every"
    assert captured["params"]["patch"]["schedule"]["everyMs"] == 1800000
    assert captured["params"]["patch"]["schedule"]["tz"] == "Asia/Shanghai"
    assert captured["params"]["patch"]["customFlag"] is True
    assert data["name"] == "新的日报"
    assert data["enabled"] is False
    assert data["schedule_type"] == "every"
    assert data["schedule_value"] == "30m"
    assert data["timezone"] == "Asia/Shanghai"


async def test_run_and_list_openclaw_cron_runs(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: True)

    async def fake_send_and_wait(instance_id: str, frame: dict, timeout: float = 60.0):
        assert instance_id == str(INSTANCE_ID)
        if frame["method"] == "cron.run":
            assert frame["params"] == {"jobId": "job-daily-summary", "mode": "force"}
            return _ok_result({"runId": "run-001", "message": "queued"})
        if frame["method"] == "cron.runs":
            assert frame["params"] == {"limit": 5, "jobId": "job-daily-summary"}
            return _ok_result(
                {
                    "runs": [
                        {
                            "id": "run-001",
                            "jobId": "job-daily-summary",
                            "jobName": "每日汇总",
                            "triggeredAt": "2026-03-14T09:00:00Z",
                            "startedAt": "2026-03-14T09:00:01Z",
                            "finishedAt": "2026-03-14T09:00:03Z",
                            "status": "success",
                            "durationMs": 2000,
                        }
                    ]
                }
            )
        raise AssertionError(f"unexpected method {frame['method']}")

    monkeypatch.setattr(bridge_pool, "send_and_wait", fake_send_and_wait)

    run_response = await client_with_auth.post(
        f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs/job-daily-summary/run"
    )
    assert run_response.status_code == 200, run_response.text
    run_data = run_response.json()
    assert run_data["ok"] is True
    assert run_data["run_id"] == "run-001"

    list_response = await client_with_auth.get(
        f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs/job-daily-summary/runs?limit=5"
    )
    assert list_response.status_code == 200, list_response.text
    runs = list_response.json()
    assert len(runs) == 1
    assert runs[0]["id"] == "run-001"
    assert runs[0]["job_id"] == "job-daily-summary"
    assert runs[0]["status"] == "success"
    assert runs[0]["duration_ms"] == 2000


async def test_openclaw_cron_requires_bridge_connection(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(oc_svc, "get_openclaw_instance", _fake_get_instance)
    monkeypatch.setattr(bridge_pool, "is_connected", lambda instance_id: False)

    response = await client_with_auth.get(f"/api/v1/openclaw/{INSTANCE_ID}/cron/jobs")
    assert response.status_code == 503
    assert response.json()["detail"] == "Instance bridge is offline"

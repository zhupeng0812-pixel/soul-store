import uuid

from app.utils.token_governance_validation import normalize_snapshot_batch, normalize_usage_batch


def test_normalize_usage_batch_extracts_otel_span_event():
    instance_id = str(uuid.uuid4())
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": f"openclaw-gateway:{instance_id}"}}
                    ]
                },
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": "abc123",
                                "spanId": "def456",
                                "name": "openclaw.model.usage",
                                "endTimeUnixNano": "1741526400000000000",
                                "attributes": [
                                    {"key": "openclaw.provider", "value": {"stringValue": "openai"}},
                                    {"key": "openclaw.model", "value": {"stringValue": "gpt-4o-mini"}},
                                    {"key": "openclaw.sessionKey", "value": {"stringValue": "session-001"}},
                                    {"key": "openclaw.runId", "value": {"stringValue": "run-001"}},
                                    {"key": "openclaw.tokens.input", "value": {"intValue": "12"}},
                                    {"key": "openclaw.tokens.output", "value": {"intValue": "34"}},
                                    {"key": "openclaw.tokens.total", "value": {"intValue": "46"}},
                                ],
                            }
                        ]
                    }
                ],
            }
        ]
    }

    batch = normalize_usage_batch(payload)
    assert len(batch["events"]) == 1
    event = batch["events"][0]
    assert event["instance_id"] == instance_id
    assert event["provider"] == "openai"
    assert event["model"] == "gpt-4o-mini"
    assert event["session_key"] == "session-001"
    assert event["run_id"] == "run-001"
    assert event["prompt_tokens"] == 12
    assert event["completion_tokens"] == 34
    assert event["total_tokens"] == 46
    assert event["event_id"] == "abc123:def456"


def test_normalize_snapshot_batch_accepts_plain_list():
    instance_id = str(uuid.uuid4())
    batch = normalize_snapshot_batch(
        [
            {
                "snapshot_id": "snap-001",
                "instance_id": instance_id,
                "session_key": "session-001",
                "provider": "openai",
                "model": "gpt-4o-mini",
                "input_tokens": 12,
                "output_tokens": 34,
                "total_tokens": 46,
                "observed_at": "2026-03-09T14:00:00Z",
            }
        ]
    )
    assert batch["snapshots"][0]["instance_id"] == instance_id
    assert batch["snapshots"][0]["total_tokens"] == 46

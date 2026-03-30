---
name: dingtalk-ops
version: 0.1.0
description: Governance and recovery skill for the DingTalk gateway service.
metadata:
  openclaw:
    requires:
      env:
        - DINGTALK_GATEWAY_INTERNAL_BASE_URL
        - DINGTALK_GATEWAY_INTERNAL_TOKEN
      bins:
        - python3
---

# DingTalk Ops

Use this skill for operational visibility and recovery, not for end-user chat.

Responsibilities:

- inspect gateway event inbox
- inspect a single event with audit logs
- acknowledge or replay events
- support controlled admin workflows

## Commands

List recent events:

```bash
python3 /app/skills/dingtalk-ops/tools/gateway_client.py list-events --limit 20
```

Inspect one event:

```bash
python3 /app/skills/dingtalk-ops/tools/gateway_client.py get-event --event-id <event-id>
```

Verify DingTalk gateway credentials:

```bash
python3 /app/skills/dingtalk-ops/tools/gateway_client.py verify-config
```

Replay one event:

```bash
python3 /app/skills/dingtalk-ops/tools/gateway_client.py replay-event --event-id <event-id>
```

## Notes

- Do not send user-facing messages from this skill unless an ops workflow explicitly requires it.
- Prefer `ack-event` only when the upstream workflow has actually consumed the event.
- The helper resolves gateway config in this order: explicit args, `DINGTALK_GATEWAY_INTERNAL_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL`, then `DINGTALK_GATEWAY_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_BASE_URL`, then local `.env` files at repo root and `services/dingtalk-gateway/.env`.

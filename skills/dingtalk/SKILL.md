---
name: dingtalk
version: 0.1.0
description: Entry skill for DingTalk chat workflows backed by the internal DingTalk gateway service.
metadata:
  openclaw:
    requires:
      env:
        - DINGTALK_GATEWAY_INTERNAL_BASE_URL
        - DINGTALK_GATEWAY_INTERNAL_TOKEN
      bins:
        - python3
---

# DingTalk

Use this skill as the primary DingTalk entrypoint.

Responsibilities:

- handle DingTalk chat-oriented workflows
- load message context from the gateway service
- send new outbound messages
- reply to inbound DingTalk messages
- escalate to docs, calendar, or ops flows when needed

Do not:

- implement webhook receivers here
- refresh DingTalk tokens here
- validate callback signatures here
- build your own raw DingTalk OpenAPI requests when the gateway already has a stable internal API

## Commands

Get message context:

```bash
python3 /app/skills/dingtalk/tools/gateway_client.py get-message-context --message-id <message-id>
```

Send a new outbound message:

```bash
python3 /app/skills/dingtalk/tools/gateway_client.py send-message --chat-id <chat-id> --text "hello"
```

Send a proactive work notice to a user:

```bash
python3 /app/skills/dingtalk/tools/gateway_client.py send-message --staff-id <staff-id> --text "hello"
```

Reply to an inbound message:

```bash
python3 /app/skills/dingtalk/tools/gateway_client.py reply-message --in-reply-to <message-id> --text "reply"
```

## Notes

- Prefer replying inside the original conversation when there is a clear parent message.
- `send-message --staff-id` is the preferred proactive path when the gateway is configured with `AppKey` / `AppSecret` / `AgentId`; it maps to DingTalk work notice delivery.
- If a request becomes a document or calendar workflow, switch to `dingtalk-docs` or `dingtalk-calendar` semantics rather than overloading this skill.
- If you need audit, replay, or event inspection, use `dingtalk-ops`.
- The helper resolves gateway config in this order: explicit args, `DINGTALK_GATEWAY_INTERNAL_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL`, then `DINGTALK_GATEWAY_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_BASE_URL`, then local `.env` files at repo root and `services/dingtalk-gateway/.env`.

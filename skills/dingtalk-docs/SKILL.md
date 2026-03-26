---
name: dingtalk-docs
version: 0.1.0
description: DingTalk document and file workflow skill.
metadata:
  openclaw:
    requires:
      env:
        - DINGTALK_GATEWAY_BASE_URL
        - DINGTALK_GATEWAY_INTERNAL_TOKEN
      bins:
        - python3
---

# DingTalk Docs

This skill now exposes the phase 2A gateway-facing helpers.

Current responsibilities:

- load document metadata from the gateway
- inspect docs authorization status
- start docs authorization upgrade
- load authorization request status

Example commands:

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-auth-status --soul-user-id <user-id> --capability docs.read_meta
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py start-auth --soul-user-id <user-id> --capability docs.read_meta --capability docs.overwrite
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-auth-request --auth-request-id <auth-request-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-resource --resource-id <resource-id> --soul-user-id <user-id>
```

Do not use this skill as a direct webhook receiver or token holder.

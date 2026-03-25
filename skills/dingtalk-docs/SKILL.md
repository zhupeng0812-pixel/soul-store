---
name: dingtalk-docs
version: 0.1.0
description: Future DingTalk document and file workflow skill.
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

This skill is reserved for phase 2.

Planned responsibilities:

- load document metadata from the gateway
- create files and folders
- overwrite documents through controlled workflows
- react to document change events after gateway normalization

Do not use this skill as a direct webhook receiver or token holder.

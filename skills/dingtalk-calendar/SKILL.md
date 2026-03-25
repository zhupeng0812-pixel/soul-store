---
name: dingtalk-calendar
version: 0.1.0
description: Future DingTalk calendar workflow skill.
metadata:
  openclaw:
    requires:
      env:
        - DINGTALK_GATEWAY_BASE_URL
        - DINGTALK_GATEWAY_INTERNAL_TOKEN
      bins:
        - python3
---

# DingTalk Calendar

This skill is reserved for phase 3.

Planned responsibilities:

- create and update calendar events
- load calendar event details
- consume normalized calendar change events
- escalate to user authorization for high-sensitivity actions

Do not perform direct DingTalk OAuth handling here.

# DingTalk Docs Cool App Executor

Minimal cool-app executor shell for the OpenClaw DingTalk docs workflow.

Current scope:

- accepts a gateway handoff package
- loads execution context from the gateway
- reports progress events back to the gateway
- supports workbook execution for:
  - `append_rows`
  - `replace_range_values`
- can submit final `applied` / `conflicted` results back to the gateway
- does **not** mutate rich-text DingTalk doc body content yet

## Files

- `script-service.html`: script-service page entry
- `view.html`: executor UI page entry
- `manifest.template.json`: manifest template with URL placeholders
- `src/lib/handoff-client.mjs`: gateway handoff HTTP client
- `src/lib/script-service-registry.mjs`: registers OpenClaw script functions on `DingdocsScript`
- `src/lib/view-runtime.mjs`: simple executor UI runtime
- `src/lib/workbook-operation-schema.mjs`: workbook operation normalize / validate
- `src/lib/workbook-helpers.mjs`: workbook / sheet / range helpers
- `src/lib/workbook-operation-executor.mjs`: workbook operation executor
- `src/lib/workbook-execution-runner.mjs`: execution runner that reports timeline + finish

## Commands

```bash
cd services/dingtalk-docs-cool-app
npm install
npm test
npm run build
```

## Handoff Input

The current debug shell accepts handoff data either as:

- query params: `token`, `fetch_url`, `append_event_url`, `finish_url`
- or one `handoff` query param containing base64url-encoded JSON

This is a temporary launch mechanism for the shell. The next slice should bind a real DingTalk docs launch path to the gateway-issued handoff package.

## Current Workbook Semantics

Supported operation examples:

```json
{
  "op": "append_rows",
  "sheet": "需求清单",
  "header": ["任务", "负责人", "状态"],
  "rows": [
    ["整理接口文档", "张三", "待开始"]
  ]
}
```

```json
{
  "op": "replace_range_values",
  "sheet": "需求清单",
  "range": "B2:C3",
  "expected_values": [
    ["张三", "待开始"],
    ["李四", "待确认"]
  ],
  "values": [
    ["张三", "已完成"],
    ["李四", "进行中"]
  ]
}
```

Conflict policy:

- `append_rows`:
  - checks sheet exists and header still matches
- `replace_range_values`:
  - only writes when current range value still equals `expected_values`
  - otherwise returns `conflicted` with `stale_values`

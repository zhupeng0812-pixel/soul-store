# DingTalk Docs Cool App Executor

Minimal cool-app executor shell for the OpenClaw DingTalk docs workflow.

Current scope:

- accepts a gateway handoff package or a short-lived `launch_token`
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

The current shell accepts bootstrap data in three forms:

- `launch_token` in the query string
- direct query params: `token`, `fetch_url`, `append_event_url`, `finish_url`
- one `handoff` query param containing base64url-encoded JSON
- pasted `launch_url` or bare `launch_token` inside the sidebar UI

Recommended path now:

1. gateway issues `launch_token` and `launch_url`
2. `view.html` reads `launch_token`
3. `view.html` calls `POST /api/v1/dingtalk/docs/cool-app/launches/exchange`
4. gateway returns the real handoff package
5. view/script-service use that handoff package for `fetch / events / finish`

The older `?handoff=` launch style remains only as a compatibility fallback.

If the DingTalk workbook menu opens the static `view.html` without any query parameters, paste the
`launch_url` or `launch_token` into the sidebar, click `Apply Launch Bootstrap`, then continue with
`Load Context`, `Prepare Execution`, or `Run Workbook Execution`.

## Manifest Shape

The manifest template now targets DingTalk docs workbook manifest format:

- top-level `workbook`
- `workbook.scriptService.url`
- one sidebar menu using `action.type = open-side-bar`

This matches the workbook cool-app structure expected by DingTalk docs integration.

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

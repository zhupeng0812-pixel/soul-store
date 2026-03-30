# DingTalk Gateway

Independent gateway service for DingTalk callbacks, internal event APIs, and skill-facing message workflows.

Phase 1 goals:

- accept inbound DingTalk-style callbacks
- normalize to a stable internal event envelope
- persist events with idempotency
- expose internal event inbox APIs for `dingtalk` and `dingtalk-ops`
- provide minimal message send and reply APIs for skill orchestration
- deliver proactive outbound messages through DingTalk work notices when `AppKey` / `AppSecret` / `AgentId` are configured
- receive inbound bot messages and app events through DingTalk Stream mode

Reply behavior:

- prefer `sessionWebhook` when the inbound message carries one
- if DingTalk returns `errcode=300001` (`session 已过期`) and the inbound message has `staff_id`, fall back to work notice delivery

## Quick Start

```bash
cd services/dingtalk-gateway
uv run uvicorn app.main:app --host 0.0.0.0 --port 8096
```

Start the Stream worker in a second process:

```bash
cd services/dingtalk-gateway
uv run python -m app.stream_worker
```

Configure the service with environment variables from `.env.example`.

## Runtime Environment

- `DINGTALK_GATEWAY_DATABASE_PATH`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`
- `DINGTALK_GATEWAY_CALLBACK_SIGNING_SECRET`
- `DINGTALK_GATEWAY_APP_KEY` or `SOULSTORE_DINGTALK_APP_KEY`
- `DINGTALK_GATEWAY_APP_SECRET` or `SOULSTORE_DINGTALK_APP_SECRET`
- `DINGTALK_GATEWAY_AGENT_ID` or `SOULSTORE_DINGTALK_AGENT_ID` for proactive work-notice delivery
- `DINGTALK_GATEWAY_STREAM_LOCAL_IP` (optional) for Stream registration diagnostics
- `DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI` or `SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI` for docs delegated-authorization callback
- `DINGTALK_GATEWAY_DOCS_EXECUTION_LAUNCH_TTL_SECONDS` for short-lived cool-app `launch_token`
- `DINGTALK_GATEWAY_DOCS_READ_META_SCOPE` or `SOULSTORE_DINGTALK_DOCS_READ_META_SCOPE`
- `DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE` or `SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE`
- `DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE` or `SOULSTORE_DINGTALK_DOCS_OVERWRITE_SCOPE`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE` or `SOULSTORE_DINGTALK_DOCS_WORKBOOK_READ_SCOPE`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE` or `SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE`

For container deployments, set `DINGTALK_GATEWAY_DATABASE_PATH=/data/dingtalk-gateway.sqlite3`.
The vertex deploy script normalizes this automatically and persists it on the host at `/opt/dingtalk-gateway/data`.

Docs authorization behavior:

- desktop login still proves identity only
- docs resource access uses a separate delegated-authorization upgrade
- gateway owns docs authorization state and stores `user_app_token`
- current recommended DingTalk delegated scopes are:
  - `docs.read_meta -> Wiki.Node.Read`
  - `docs.create_folder -> Document.WorkspaceDocument.Write`
  - `docs.overwrite -> Document.Document.Write`
  - `workbook read -> Document.Workbook.Read`
  - `workbook write -> Document.Workbook.Write`
- phase 2A exposes:
  - `POST /api/v1/internal/docs/authorizations/start`
  - `GET /api/v1/internal/docs/authorizations/status`
  - `GET /api/v1/internal/docs/authorizations/{auth_request_id}`
  - `GET /api/v1/dingtalk/docs/authorizations/callback`
  - `GET /api/v1/internal/docs/resources/{resource_id}`
  - `POST /api/v1/internal/docs/folders`

Current docs adapter behavior:

- `resources/{resource_id}` now queries DingTalk knowledge-base node metadata with the delegated `user_app_token`
- `POST /api/v1/internal/docs/folders` now creates a knowledge-base folder inside a workspace
- the current scope mapping follows the concrete APIs in use:
  - `resources/{resource_id}` uses the wiki node API, so `Wiki.Node.Read` is the matching delegated scope
  - `POST /api/v1/internal/docs/folders` uses `POST /v1.0/doc/workspaces/{workspaceId}/docs` with `docType=folder`, so `Document.WorkspaceDocument.Write` is the matching delegated scope
  - rich-text `docs.overwrite` still reserves `Document.Document.Write`
  - workbook execution also needs delegated workbook scopes because the server-side executor calls workbook sheet/range OpenAPI directly:
    - `Document.Workbook.Read`
    - `Document.Workbook.Write`
- both operations require `principal_ref.union_id`, because DingTalk currently uses `operatorId=UnionId`
- docs write execution now has a first real cool-app workbook path:
  - `append_rows`
  - `replace_range_values`
- rich-text knowledge-doc body rewrite remains a later slice

Cool-app assets now served by the gateway:

- `GET /api/v1/dingtalk/docs/cool-app/manifest.json`
- `POST /api/v1/dingtalk/docs/cool-app/launches/exchange`
- `GET /api/v1/dingtalk/docs/cool-app/view.html`
- `GET /api/v1/dingtalk/docs/cool-app/script-service.html`
- `GET /api/v1/dingtalk/docs/cool-app/assets/{asset}`

The served `manifest.json` now follows DingTalk docs workbook manifest shape:

- top-level `workbook`
- `workbook.scriptService.url`
- `workbook.menus[0].action.type = open-side-bar`
- `workbook.menus[0].action.url = view.html`

When a docs execution handoff is issued, the response now also includes:

- `manifest_url`
- `view_url`
- `script_service_url`
- `launch_token`
- `launch_url`
- `debug_view_url`

Current launch behavior:

- `launch_token` is a short-lived bootstrap token intended for URL transport
- `launch_url` points to `view.html?launch_token=...`
- the cool-app view exchanges `launch_token` at `POST /api/v1/dingtalk/docs/cool-app/launches/exchange`
- the exchange response returns the real handoff package used by script-service and public executor routes
- `debug_view_url` now aliases `launch_url`
- legacy `?handoff=` URLs still work for local/manual fallback, but no longer need to be the default path

OpenClaw runtime skills should receive:

- `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`

The helper clients now prefer `DINGTALK_GATEWAY_INTERNAL_BASE_URL` and only fall back to
`DINGTALK_GATEWAY_BASE_URL`. This matters when your public HTTPS domain only proxies
`/api/v1/dingtalk/*` but the helper needs `/api/v1/internal/*`.

Gateway service itself should also set `DINGTALK_GATEWAY_BASE_URL` when it sits behind a reverse proxy.
Example: if nginx exposes the gateway through `https://soulstore.ciqtek.com`, set
`DINGTALK_GATEWAY_BASE_URL=https://soulstore.ciqtek.com` so manifest, cool-app and executor URLs stay on HTTPS.

## Readiness

Use either of these checks after wiring secrets:

- `GET /healthz`
- `GET /api/v1/internal/dingtalk/verify-config`

When proactive work notices are ready, the payload will report:

- `app_key_present = true`
- `app_secret_present = true`
- `agent_id_present = true`
- `token_probe_ok = true`
- `work_notice_ready = true`

When docs delegated authorization is ready, the payload will also report:

- `docs_auth_redirect_uri_present = true`
- `docs_read_meta_scope_present = true`
- `docs_create_folder_scope_present = true`
- `docs_overwrite_scope_present = true`
- `docs_workbook_read_scope_present = true`
- `docs_workbook_write_scope_present = true`
- `docs_auth_ready = true`

If `POST /api/v1/internal/docs/authorizations/start` returns `409`, check `verify-config` first. The response now tells you whether the blocker is the docs redirect URI or one of the docs scope mappings.

## Vertex Deploy

Use the one-click wrapper from the repo root:

```bash
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh dry-run
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh remote-check
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh deploy --note "manual deploy"
```

Current fixed target:

- server profile: `vertex阿里云转发`
- remote root: `/opt/dingtalk-gateway`
- port: `8096`
- runtime image: `core-soulstore-core:latest`
- compose services: `dingtalk-gateway-api` + `dingtalk-gateway-stream`
- deployment records: `docs/skills/dingtalk/deployment-records.md`

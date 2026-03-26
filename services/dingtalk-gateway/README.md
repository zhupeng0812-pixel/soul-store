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
- `DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI` for docs delegated-authorization callback
- `DINGTALK_GATEWAY_DOCS_READ_META_SCOPE`
- `DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE`
- `DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE`

For container deployments, set `DINGTALK_GATEWAY_DATABASE_PATH=/data/dingtalk-gateway.sqlite3`.
The vertex deploy script normalizes this automatically and persists it on the host at `/opt/dingtalk-gateway/data`.

Docs authorization behavior:

- desktop login still proves identity only
- docs resource access uses a separate delegated-authorization upgrade
- gateway owns docs authorization state and stores `user_app_token`
- phase 2A exposes:
  - `POST /api/v1/internal/docs/authorizations/start`
  - `GET /api/v1/internal/docs/authorizations/status`
  - `GET /api/v1/internal/docs/authorizations/{auth_request_id}`
  - `GET /api/v1/dingtalk/docs/authorizations/callback`
  - `GET /api/v1/internal/docs/resources/{resource_id}`

OpenClaw runtime skills should receive:

- `DINGTALK_GATEWAY_BASE_URL`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`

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

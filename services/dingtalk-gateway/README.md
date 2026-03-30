# DingTalk Gateway

独立网关服务，负责：

- 接收 DingTalk 消息 / 事件回调
- 统一入箱、幂等、审计
- 提供内部事件查询、ack、replay
- 提供最小消息发送与 reply 能力
- 通过 Stream mode 常驻接收消息与事件

当前它**不再承担**自研的 docs / cool-app / workbook 执行链。  
后续文档与盘相关能力按“官方 CLI 优先”收敛，等待官方 `dws` 覆盖对应能力后再接入。

## Quick Start

```bash
cd services/dingtalk-gateway
uv run uvicorn app.main:app --host 0.0.0.0 --port 8096
```

第二个进程启动 Stream worker：

```bash
cd services/dingtalk-gateway
uv run python -m app.stream_worker
```

## Runtime Environment

- `DINGTALK_GATEWAY_DATABASE_PATH`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`
- `DINGTALK_GATEWAY_CALLBACK_SIGNING_SECRET`
- `DINGTALK_GATEWAY_APP_KEY` or `SOULSTORE_DINGTALK_APP_KEY`
- `DINGTALK_GATEWAY_APP_SECRET` or `SOULSTORE_DINGTALK_APP_SECRET`
- `DINGTALK_GATEWAY_AGENT_ID` or `SOULSTORE_DINGTALK_AGENT_ID`
- `DINGTALK_GATEWAY_STREAM_LOCAL_IP` (optional)
- `DINGTALK_GATEWAY_BASE_URL` when the service sits behind a reverse proxy

OpenClaw runtime skills should use:

- `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`

这样 helper 会直连 gateway 的内部入口访问 `/api/v1/internal/*`，避免把内部 API 打到只公开 `/api/v1/dingtalk/*` 的域名上。

## API Surface

保留中的公开/内部契约：

- `GET /healthz`
- `POST /api/v1/dingtalk/callbacks/messages`
- `POST /api/v1/dingtalk/callbacks/events`
- `GET /api/v1/internal/events`
- `GET /api/v1/internal/events/{event_id}`
- `POST /api/v1/internal/events/{event_id}/ack`
- `POST /api/v1/internal/events/{event_id}/replay`
- `GET /api/v1/internal/dingtalk/verify-config`
- `GET /api/v1/internal/messages/{message_id}/context`
- `POST /api/v1/internal/messages/send`
- `POST /api/v1/internal/messages/reply`

Reply 行为：

- 优先走入站消息里的 `sessionWebhook`
- 如果 DingTalk 返回 `errcode=300001`（会话已过期），且 gateway 拿得到 `staff_id + AgentId`，则自动降级到企业工作通知

## Readiness

验证方式：

- `GET /healthz`
- `GET /api/v1/internal/dingtalk/verify-config`

当主动工作通知能力就绪时，返回会包含：

- `app_key_present = true`
- `app_secret_present = true`
- `agent_id_present = true`
- `token_probe_ok = true`
- `work_notice_ready = true`

## Vertex Deploy

```bash
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh dry-run
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh remote-check
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh deploy --note "manual deploy"
```

当前固定目标：

- server profile: `vertex阿里云转发`
- remote root: `/opt/dingtalk-gateway`
- port: `8096`
- runtime image: `core-soulstore-core:latest`
- compose services: `dingtalk-gateway-api` + `dingtalk-gateway-stream`
- deployment records: `docs/skills/dingtalk/deployment-records.md`

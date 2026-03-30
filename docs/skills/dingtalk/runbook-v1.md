# DingTalk Runbook V1

## Purpose

本文仅覆盖当前仍保留的 DingTalk gateway 主链路：

- 消息回调
- 事件回调
- Stream mode 接入
- 内部事件/消息 API
- 企业工作通知发送

文档、盘、cool-app、workbook 自研执行链已停止维护。后续如需接入，按“官方 CLI 优先”处理，等待官方 `dws` 覆盖对应能力。

## Gateway URLs

假设 gateway 外部域名为 `https://ding-gateway.example.com`：

- 消息接收入口：`https://ding-gateway.example.com/api/v1/dingtalk/callbacks/messages`
- 事件接收入口：`https://ding-gateway.example.com/api/v1/dingtalk/callbacks/events`
- 健康检查：`https://ding-gateway.example.com/healthz`

如果钉钉后台使用 `Stream` 模式，则不需要填写消息/事件回调地址，但 `stream worker` 仍需常驻运行。

## Gateway Env Checklist

在 gateway 部署环境中配置：

- `DINGTALK_GATEWAY_DATABASE_PATH`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`
- `DINGTALK_GATEWAY_CALLBACK_SIGNING_SECRET`
- `DINGTALK_GATEWAY_APP_KEY`
- `DINGTALK_GATEWAY_APP_SECRET`
- `DINGTALK_GATEWAY_AGENT_ID`

在 OpenClaw runtime 环境中配置：

- `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`

说明：

- helper 优先读取 `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- 只有当它缺失时，才回退到 `DINGTALK_GATEWAY_BASE_URL`
- 如果公开域名只反代 `/api/v1/dingtalk/*`，不要把 helper 指到公开域名，否则 `/api/v1/internal/*` 会返回 `404`

## Smoke Test

至少做这 6 个验证：

1. `GET /healthz` 返回 `ok=true`
2. `GET /api/v1/internal/dingtalk/verify-config` 返回 `token_probe_ok=true`
3. `GET /healthz` 中 `work_notice_ready=true`
4. 给机器人发送一条测试消息，gateway 生成一条 `message.received`
5. 通过 `GET /api/v1/internal/events` 能看到该事件
6. `POST /api/v1/internal/messages/reply` 优先走 `sessionWebhook`；如果会话已过期，应能看到 `work_notice_fallback`

# DingTalk Skill API Contract V1

## 1. Scope

本文定义 `services/dingtalk-gateway` 对内暴露给 OpenClaw skill 的最小契约，首版以 phase 1 为主，同时为 docs 和 calendar 预留稳定扩展点。

## 2. Internal HTTP API

### 2.1 Health

- `GET /healthz`
- 返回服务状态、版本、存储状态

### 2.2 Event Inbox

- `POST /api/v1/dingtalk/callbacks/messages`
- `POST /api/v1/dingtalk/callbacks/events`

职责：

- 接收外部消息或事件回调
- 做来源认证
- 生成统一事件信封
- 做幂等写入

说明：

- 当钉钉后台使用 `HTTP/Webhook` 模式时，上述两个入口直接承接入站回调
- 当钉钉后台使用 `Stream` 模式时，`app.stream_worker` 会把 Stream 帧转成同一套内部信封，再写入相同的 inbox/store

### 2.3 Skill Event Read API

- `GET /api/v1/internal/events`
- 支持按 `status`、`event_type`、`source`、`limit` 查询

- `GET /api/v1/internal/events/{event_id}`
- 查询单个事件明细

- `POST /api/v1/internal/events/{event_id}/ack`
- skill 消费后确认事件

- `POST /api/v1/internal/events/{event_id}/replay`
- 管理员重放事件

- `GET /api/v1/internal/dingtalk/verify-config`
- 检查 `AppKey` / `AppSecret` / `AgentId` 是否就绪，并实际探测应用 token 换取结果

### 2.4 Message API

- `POST /api/v1/internal/messages/send`
- `POST /api/v1/internal/messages/reply`
- `GET /api/v1/internal/messages/{message_id}/context`

`POST /api/v1/internal/messages/send` 当前支持两种最小投递语义：

- `conversation_ref.chat_id`：记录对话上下文，未命中真实适配器时走本地 stub
- `user_ref.staff_id`：在 gateway 已配置 `AppKey` / `AppSecret` / `AgentId` 时，走 DingTalk 企业工作通知真实投递

`POST /api/v1/internal/messages/reply` 当前语义：

- 优先走入站消息里携带的 `sessionWebhook`
- 如果钉钉返回 `errcode=300001` / `session 已过期`，且 gateway 拿得到 `staff_id + AgentId`，则自动降级到企业工作通知
- 如果 `sessionWebhook` 失败且不满足降级条件，则返回上游投递失败

### 2.5 Authorization API

- `POST /api/v1/internal/authorizations/request`
- `GET /api/v1/internal/authorizations/{auth_request_id}`

### 2.6 Docs API

- `POST /api/v1/internal/docs/authorizations/start`
- `GET /api/v1/internal/docs/authorizations/status`
- `GET /api/v1/internal/docs/authorizations/{auth_request_id}`
- `GET /api/v1/dingtalk/docs/authorizations/callback`
- `GET /api/v1/internal/docs/resources/{resource_id}`

当前 phase 2A 语义：

- docs 授权升级复用现有桌面端钉钉身份，但不复用 `openid` 登录结果作为最终资源权限
- gateway 保存 docs 授权状态和 `user_app_token`
- `resources/{resource_id}` 当前先提供授权门控和稳定 stub，真实 docs adapter 在下一切片继续接入

### 2.7 Future Calendar API

- `POST /api/v1/internal/calendar/events`
- `PATCH /api/v1/internal/calendar/events/{event_id}`
- `GET /api/v1/internal/calendar/events/{event_id}`

## 3. Shared Headers

所有内部 API 统一要求：

- `Authorization: Bearer <gateway internal token>`
- `X-Request-Id: <optional trace id>`

## 4. Shared Response Shape

成功响应示例：

```json
{
  "ok": true,
  "data": {
    "id": "evt_01"
  }
}
```

失败响应示例：

```json
{
  "ok": false,
  "error": {
    "code": "event_not_found",
    "message": "event was not found"
  }
}
```

## 5. Event Status Model

- `received`
- `dispatched`
- `acknowledged`
- `failed`
- `dead_letter`

## 6. Dedupe Model

幂等键优先级：

1. 外部显式消息 ID 或事件 ID
2. 外部业务对象 ID + 事件类型
3. SHA256(`source + normalized core payload`)

相同 `dedupe_key` 在 TTL 窗口内重复到达时：

- 不重复创建新事件
- 返回首次创建事件的状态
- 审计中记录 `duplicate=true`

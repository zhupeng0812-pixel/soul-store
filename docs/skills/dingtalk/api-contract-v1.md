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
- `POST /api/v1/internal/docs/folders`
- `POST /api/v1/internal/docs/edit-sessions`
- `GET /api/v1/internal/docs/edit-sessions/{edit_session_id}`
- `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/result`
- `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions`
- `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff`
- `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events`
- `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish`
- `GET /api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline`
- `POST /api/v1/dingtalk/docs/cool-app/launches/exchange`
- `GET /api/v1/dingtalk/docs/executor/executions/{execution_id}`
- `POST /api/v1/dingtalk/docs/executor/executions/{execution_id}/events`
- `POST /api/v1/dingtalk/docs/executor/executions/{execution_id}/finish`

当前 phase 2A 语义：

- docs 授权升级复用现有桌面端钉钉身份，但不复用 `openid` 登录结果作为最终资源权限
- gateway 保存 docs 授权状态和 `user_app_token`
- `resources/{resource_id}` 当前走知识库节点元信息查询，`resource_id` 解释为 DingTalk knowledge-base `nodeId`
- `POST /api/v1/internal/docs/folders` 当前走知识库目录树创建能力，需要 `workspace_id + principal_ref.union_id`
- `edit-sessions` 是当前受控写入入口：先保存读取快照、变更请求和结构化操作，再等待执行器回传结果
- `executions` 是 edit session 下面的实际执行层：一次 OpenClaw/桌面端/酷应用写入尝试对应一个 execution
- `handoff` 用来给真实执行器签发短时 token；执行器只拿到这枚短时 token，不接触 gateway internal token
- `launch_token` 是面向 URL 入口的更短时 bootstrap token；cool-app view 先用它交换出真正的 handoff，再开始 execution
- `POST /api/v1/dingtalk/docs/cool-app/launches/exchange` 不需要 internal token，但要求有效的 `launch_token`
- `events` 用来持续回报执行过程，例如“开始读取文档”“应用第 2 个操作”“检测到版本冲突”
- `timeline` 返回 session + executions + events，给桌面端或运维侧做服务器可视化记录
- `GET /api/v1/dingtalk/docs/executor/executions/{execution_id}` 返回执行器上下文，包含当前 handoff、session 快照和 execution 快照
- 当前 workbook 主执行面已切到 gateway 直连 DingTalk workbook OpenAPI，支持 `append_rows` 与 `replace_range_values`
- 当 `execution_mode=dingtalk_workbook_openapi` 时，gateway 会在 `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions` 内同步完成一次 server-side 执行，返回状态可以直接是 `applied / conflicted / failed`
- 当前 cool-app workbook 执行器保留为可选执行模式，不再是 workbook 改写的必经链路
- 富文本知识文档正文改写仍未接到稳定执行器；后续会在同一套 session / execution / timeline 结构上继续扩展
- 多人协作冲突首版通过 `source_version / source_content_hash` 与执行结果对比来显式落库，不做静默覆盖

当前 workbook operation 形态：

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

当前 workbook 冲突语义：

- `append_rows`
  - 表头漂移时返回 `header_mismatch`
  - 行宽与表头不一致时返回 `column_count_mismatch`
  - sheet 不存在时返回 `sheet_not_found`
- `replace_range_values`
  - 当前范围值与 `expected_values` 不一致时返回 `stale_values`

当前 workbook server-side 执行事件：

- `execution_context_loaded`
- `sheet_resolved`
- `operation_applied`
- `conflict_detected`
- `execution_failed`

当前 handoff / launch 返回补充字段：

- `manifest_url`
- `view_url`
- `script_service_url`
- `launch_token`
- `launch_url`
- `debug_view_url`

约定：

- `launch_url` 默认形如 `.../view.html?launch_token=...`
- `debug_view_url` 当前与 `launch_url` 等价
- 旧的 `?handoff=` base64url 方式仅保留为兼容回退，不再作为默认挂载入口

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

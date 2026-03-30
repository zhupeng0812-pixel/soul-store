# DingTalk App And Bot Runbook V1

## 1. Purpose

本文用于钉钉侧第三层配置落地，确保 `services/dingtalk-gateway` 与 OpenClaw runtime skill 的 phase 1 主链路可以接通。

## 2. Phase 1 Required Components

在钉钉侧至少准备：

- 一个企业内部应用
- 该应用下的机器人消息入口
- 事件推送配置
- 如果采用 HTTP 模式：对接 `services/dingtalk-gateway` 的公网 HTTPS 地址
- 如果采用 Stream 模式：保持 `stream worker` 常驻在线

## 3. Gateway URLs

假设 gateway 外部域名为 `https://ding-gateway.example.com`，则首版至少要用到：

- 消息接收入口：`https://ding-gateway.example.com/api/v1/dingtalk/callbacks/messages`
- 事件接收入口：`https://ding-gateway.example.com/api/v1/dingtalk/callbacks/events`
- 健康检查：`https://ding-gateway.example.com/healthz`

如果你在钉钉后台使用 `Stream` 模式，则不需要填写上述消息/事件回调地址，但 gateway API 本身仍需保留：

- 内部健康检查与运维仍使用 `healthz`
- `stream worker` 会通过应用凭证主动连到钉钉 Stream 通道

当前 workbook cool-app 入口：

- manifest：`https://ding-gateway.example.com/api/v1/dingtalk/docs/cool-app/manifest.json`
- view：`https://ding-gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html`
- script service：`https://ding-gateway.example.com/api/v1/dingtalk/docs/cool-app/script-service.html`

当前 manifest 形态已经对齐 DingTalk 文档 workbook cool-app 要求：

- 顶层为 `workbook`
- `workbook.scriptService.url` 指向 script-service 页面
- `workbook.menus[0].action.type` 为 `open-side-bar`
- `workbook.menus[0].action.url` 指向 view 页面

当前 workbook 主执行面：

- 主线改为 gateway 直连 DingTalk workbook OpenAPI
- cool-app 对 workbook 改写已降为可选增强路径
- 因此即使文档 cool-app 入口暂时不可见，workbook 读写仍可继续开发和验证

## 4. Gateway Env Checklist

在 gateway 部署环境中配置：

- `DINGTALK_GATEWAY_DATABASE_PATH`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`
- `DINGTALK_GATEWAY_CALLBACK_SIGNING_SECRET`
- `DINGTALK_GATEWAY_APP_KEY`
- `DINGTALK_GATEWAY_APP_SECRET`
- `DINGTALK_GATEWAY_AGENT_ID`
- `DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI`
- `DINGTALK_GATEWAY_DOCS_READ_META_SCOPE`
- `DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE`
- `DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE`

当前建议直接填写：

- `DINGTALK_GATEWAY_DOCS_READ_META_SCOPE=Wiki.Node.Read`
- `DINGTALK_GATEWAY_DOCS_CREATE_FOLDER_SCOPE=Document.WorkspaceDocument.Write`
- `DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE=Document.Document.Write`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE=Document.Workbook.Read`
- `DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE=Document.Workbook.Write`

原因：

- `docs.read_meta` 当前实际走的是 wiki node 查询接口
- `docs.create_folder` 当前实际走的是 `POST /v1.0/doc/workspaces/{workspaceId}/docs` 且 `docType=folder`
- `docs.overwrite` 当前仍保留为“以委托权限方式覆写全文”的预留授权
- workbook OpenAPI 主执行面还会直接读写工作表，所以还要额外配置 `Document.Workbook.Read / Document.Workbook.Write`

容器化部署注意：

- gateway 进程内数据库路径应为 `/data/dingtalk-gateway.sqlite3`
- vertex 宿主机持久化目录为 `/opt/dingtalk-gateway/data`

在 OpenClaw runtime 环境中配置：

- `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- `DINGTALK_GATEWAY_INTERNAL_TOKEN`

说明：

- runtime helper 现在优先读取 `DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- 只有当它缺失时，才会回退到 `DINGTALK_GATEWAY_BASE_URL`
- 如果公开域名只反代 `/api/v1/dingtalk/*`，不要把 helper 指到公开域名，否则 `/api/v1/internal/*` 会返回 `404`

在 `soulstore-core` 环境中配置：

- `SOULSTORE_DINGTALK_GATEWAY_BASE_URL`
- `SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL`
- `SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN`

在 gateway 服务自身环境中也建议配置：

- `DINGTALK_GATEWAY_BASE_URL`
  例如：`https://soulstore.ciqtek.com`
  这样 manifest、cool-app 和 executor handoff 返回的绝对 URL 会直接使用外部 HTTPS 域名。

Workbook OpenAPI 补充注意：

- server-side workbook 执行需要一个可用的 `operatorId`
- 当前 gateway 会优先使用 `principal_ref.staff_id`
- 如果它不是 DingTalk workbook 接受的真实用户 ID，gateway 会尝试用 `union_id -> userId` 解析
- 这一步依赖钉钉应用权限 `qyapi_get_member`
- 如果没有该权限，执行会明确失败，并提示：
  - 授予 `qyapi_get_member`
  - 或在会话上下文里提供真实的 `dingtalk_user_id`

如果你把 docs 授权相关配置统一放在 repo root `.env`，gateway 现在也支持这些别名：

- `SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI`
- `SOULSTORE_DINGTALK_DOCS_READ_META_SCOPE`
- `SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE`
- `SOULSTORE_DINGTALK_DOCS_OVERWRITE_SCOPE`
- `SOULSTORE_DINGTALK_DOCS_WORKBOOK_READ_SCOPE`
- `SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE`

原因：desktop phase 2A 的 docs 授权升级不直接调用 gateway internal API，而是走：

- `desktop -> soulstore-core -> dingtalk-gateway`

这样内部 token 只保留在服务端。

## 5. Skill Install Checklist

phase 1 建议至少启用：

- `dingtalk`
- `dingtalk-ops`

`dingtalk-docs` 与 `dingtalk-calendar` 可以先安装为占位 skill，也可以等 phase 2/3 再启用。

## 6. App Config Checklist

### 6.1 机器人 / 消息

- 如果是 HTTP 模式：将消息回调指向 gateway 的消息接收入口
- 如果是 Stream 模式：确保 `stream worker` 常驻运行
- 确认应用可接收企业内部消息
- 用一个测试账号给机器人发送消息，确认 gateway 能收到并入箱

### 6.2 事件

- 如果是 HTTP 模式：将事件推送指向 gateway 的事件接收入口
- 如果是 Stream 模式：在后台勾选事件订阅主题，由 `stream worker` 接收
- 首版先订阅最小必要事件
- 确认重复事件不会重复写入

### 6.3 文档与日程

phase 1 只做配置预留：

- 先在应用权限里预留文档与日程所需能力
- 不要求现在就把所有回调都放开
- 等 phase 2/3 再逐步启用对应事件

## 7. Smoke Test

完成配置后至少做这 8 个验证：

1. `GET /healthz` 返回 `ok=true`
2. `GET /api/v1/internal/dingtalk/verify-config` 返回 `token_probe_ok=true`
3. `GET /healthz` 中 `work_notice_ready=true`
4. 如果要走 docs 授权，`verify-config` 中还要看到：
   - `docs_auth_redirect_uri_present=true`
   - `docs_read_meta_scope_present=true`
   - `docs_create_folder_scope_present=true`
   - `docs_overwrite_scope_present=true`
   - `docs_workbook_read_scope_present=true`
   - `docs_workbook_write_scope_present=true`
   - `docs_auth_ready=true`
5. 给机器人发送一条测试消息，gateway 生成一条 `message.received`
6. 通过内部 API `GET /api/v1/internal/events` 能看到该事件
7. 通过内部 API `POST /api/v1/internal/events/{event_id}/ack` 能正常更新状态
8. `POST /api/v1/internal/messages/reply` 优先走 `sessionWebhook`；如果会话已过期，应能看到 `work_notice_fallback`

### 7.1 Workbook Cool-App Smoke

当需要验证 cool-app 执行器时，再补这 4 个验证：

1. 创建一个 docs edit session，`content_format=dingtalk_workbook`
2. 创建 execution 并调用 handoff，确认响应里有：
   - `manifest_url`
   - `view_url`
   - `script_service_url`
   - `launch_token`
   - `launch_url`
   - `debug_view_url`
3. 优先打开 `launch_url`，确认页面能加载 execution context
4. 如需只读验证 bootstrap，可先调用：
   - `POST /api/v1/dingtalk/docs/cool-app/launches/exchange`
   - body: `{ "launch_token": "..." }`
   - 预期：返回真正的 handoff package，其中包含 `token / fetch_url / append_event_url / finish_url`
5. 执行 workbook operation 后，`timeline` 中能看到：
   - `execution_context_loaded`
   - `operation_applied`
   - 或 `conflict_detected`

### 7.2 Workbook OpenAPI Smoke

当前 workbook 推荐先做这条主线验证：

1. 创建一个 docs edit session，`content_format=dingtalk_workbook`
2. 调 `POST /api/v1/internal/docs/edit-sessions/{edit_session_id}/executions`
   - `executor=dingtalk_gateway`
   - `execution_mode=dingtalk_workbook_openapi`
3. 预期该请求返回的 execution 状态直接落为：
   - `applied`
   - 或 `conflicted`
   - 或 `failed`
4. 再查 `GET /api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline`
5. 预期 timeline 至少出现：
   - `execution_context_loaded`
   - `sheet_resolved`
   - `operation_applied`
   - 或 `conflict_detected`

这条 smoke 不依赖文档 cool-app 入口是否在钉钉客户端中显示。

## 8. Vertex Server Deploy

当前独立部署目标固定为：

- 服务器别名：`vertex阿里云转发`
- 服务器 IP：`116.62.87.16`
- 远端目录：`/opt/dingtalk-gateway`
- 服务端口：`8096`
- 运行镜像：`core-soulstore-core:latest`
- compose 服务：`dingtalk-gateway-api` + `dingtalk-gateway-stream`
- 一键脚本：`bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh`

推荐执行顺序：

1. `bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh dry-run`
2. `bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh remote-check`
3. `bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh deploy --note "manual deploy"`

部署成功后，记录文档写入：

- `docs/skills/dingtalk/deployment-records.md`

## 9. Residual Risks

- 钉钉生产侧的真实签名算法、加密模式和事件字段仍需要在企业应用配置时对照官方文档做最终对齐
- 文档与日程的高敏感操作授权升级链路仍在后续 phase 中
- 主动发送已经接到企业工作通知链路，但真实 smoke 仍需要一个可用的 `staff_id` 作为接收目标

## 10. Desktop Docs Auth Slice

当前 desktop 已新增一个最小 docs 授权入口，位置是：

- `设置 -> 账号与云端 -> 钉钉文档权限`

当前动作：

1. 点击“授权钉钉文档”
2. desktop 调 `soulstore-core` 的 docs 授权代理接口
3. core 再调用 `dingtalk-gateway` 内部 docs 授权接口
4. desktop 用系统浏览器打开钉钉授权页
5. desktop 轮询授权状态，直到 `granted / expired / revoked`

phase 2A 当前一次性申请的 capability set 为：

- `docs.read_meta`
- `docs.create_folder`
- `docs.overwrite`

当前已接实的 docs 执行面：

- `docs.read_meta`
  gateway 会用已授权用户的 `user_app_token` 调 DingTalk knowledge-base 节点查询接口，对应推荐 scope 为 `Wiki.Node.Read`
- `docs.create_folder`
  gateway 会在指定 `workspace_id` 下创建知识库文件夹，对应推荐 scope 为 `Document.WorkspaceDocument.Write`
- workbook `docs.overwrite`
  gateway 已可直接用 DingTalk workbook OpenAPI 执行 `append_rows / replace_range_values`；对应还需要 `Document.Workbook.Read / Document.Workbook.Write`，富文本覆写预留 `Document.Document.Write`
- 两个动作都依赖 `union_id`，因为服务端 API 需要 `operatorId`

当前已经打通到 desktop bridge 的接口：

- `GET /api/v1/auth/dingtalk/docs/resources/{resource_id}`
- `POST /api/v1/auth/dingtalk/docs/folders`

因此后续真正的 docs UI 或工作流入口，不需要直接接 gateway internal token，只需要复用：

- `desktop -> soul-desktop cloud bridge -> soulstore-core -> dingtalk-gateway`

当前尚未接实：

- 富文本知识文档 `docs.overwrite`
  服务端 / cool-app 的富文本正文执行器仍在下一切片

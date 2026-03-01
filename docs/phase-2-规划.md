# Phase 2 — OpenClaw 实例部署与 Bridge 通信

> 基于 Phase 1 已完成的 Core/UI/Agent 基础设施，Phase 2 的核心目标是：将 OpenClaw 实例的 Docker 部署、Bridge 通信、聊天界面三大模块打通，使灵魂真正具备可交互能力。

---

## 一、整体架构

### 端到端数据流

采用 **双 WebSocket 客户端** 架构（参考 kimi-bridge-plugin 模式）：bridge-plugin 运行在 OpenClaw 内部，同时作为两个 WS 的客户端——一个连接远程的 Core Bridge WS 端点，一个连接本地的 OpenClaw Gateway。plugin 负责在两端之间双向透传 `req`/`res`/`event` 帧。前端聊天界面始终通过 REST API 与 Core 交互。

```mermaid
graph LR
    subgraph SoulUI [Soul-UI 前端]
        ChatView["聊天界面 (REST API)"]
    end

    subgraph Core [SoulStore Core]
        ChatAPI["Chat REST API"]
        BridgeWS["Bridge WS Endpoint"]
        ConnPool["实例连接池"]
        EventStore["事件持久化"]
        DeployService["部署编排"]
    end

    subgraph ECS1 [ECS Server]
        subgraph OC1 [OpenClaw Instance]
            BP1["bridge-plugin (双WS客户端)"]
            GW1["Gateway :18789"]
        end
    end

    ChatView -->|"POST /chat/send"| ChatAPI
    ChatView -->|"GET /chat/messages"| ChatAPI
    ChatAPI --> ConnPool
    ConnPool -->|"WS frame"| BridgeWS

    BP1 -->|"WS 1: 连接 Core"| BridgeWS
    BP1 -->|"WS 2: 连接本地 Gateway"| GW1

    BridgeWS -->|"req 帧"| BP1
    BP1 -->|"转发 req"| GW1
    GW1 -->|"res/event 帧"| BP1
    BP1 -->|"转发 res/event"| BridgeWS

    BridgeWS --> EventStore
    DeployService -->|SSH| ECS1
```

### 消息发送流程

```
1. 前端 POST /api/v1/chat/send { instance_id, message }
2. Core 查找 instance_id 对应的 WS 连接（bridge-plugin）
3. Core 构造 OpenClaw req 帧，通过 WS 发送给 bridge-plugin
4. bridge-plugin 将 req 帧转发到本地 OpenClaw Gateway
5. Gateway 处理请求（调用 LLM、执行工具等）
6. Gateway 返回 res/event 帧给 bridge-plugin
7. bridge-plugin 将帧转发回 Core 的 WS
8. Core 解析事件、持久化、更新聊天记录
9. 前端通过 GET /chat/messages 或 SSE 获取最新消息
```

### 核心设计决策

- **双 WS 客户端模式**: bridge-plugin 同时连接 Core WS 和本地 Gateway WS，做纯双向帧中继。Core 不需要直连各 ECS 上的 Gateway 端口。
- **Core 作为 WS 服务端**: Core 暴露 `WS /api/v1/bridge/ws` 端点，bridge-plugin 作为客户端主动连接。plugin 只需知道 Core 的公网地址，无需 Core 能直连到 ECS 内网。
- **前端纯 REST**: 前端始终通过 REST API 与 Core 交互（发消息、拉历史、查状态），不直接建立到 Core Bridge 的 WS 连接。可选用 SSE 实现实时推送。
- **每个实例只跑 Gateway 容器**: docker-compose 简化为只有 openclaw-gateway 服务 + bridge-plugin 只读卷挂载，无需部署独立的 bridge-server。

---

## 二、模块拆分与详细方案

### 2.1 数据模型设计 — Shell 继承体系

采用 **Joined Table Inheritance** 模式：Shell 作为基类表存通用字段，OpenClawInstance 作为子类表存 OpenClaw 专属字段。数据库层面是两张表通过主键关联。

```mermaid
erDiagram
    ECS ||--o{ Shell : "一台ECS部署多个壳"
    Shell ||--o| OpenClawInstance : "继承扩展"
    Soul ||--o{ Shell : "一个灵魂可占据多个壳"
    Shell |o--|| Soul : "一个壳只能被一个灵魂占据"

    ECS {
        UUID id PK
        string name
        string host
        string ssh_credentials
    }

    Shell {
        UUID id PK
        string name
        UUID ecs_id FK
        UUID soul_id FK "nullable"
        string shell_type "openclaw / nanobot / generic"
        string agent_type
        JSON endpoints
        JSON health
        datetime created_at
        datetime updated_at
    }

    OpenClawInstance {
        UUID shell_id PK_FK "= Shell.id"
        string gateway_token "加密存储"
        string bridge_token "plugin连Core用的token"
        string model_provider
        string model_name
        string api_key_encrypted "模型API Key加密"
        JSON openclaw_config "openclaw.json快照"
        string docker_compose_hash
        string deploy_status "pending / deploying / deployed / failed"
        boolean bridge_connected "plugin WS是否在线"
        datetime deployed_at
    }

    Soul {
        UUID id PK
        string name
        JSON persona
    }
```

**设计要点**:

- `Shell.shell_type` 作为 SQLAlchemy 多态判别列，区分壳的类型（`openclaw` / `nanobot` / `generic`），未来新增壳类型只需加子表
- `Shell.soul_id` 直接外键到 `souls.id`，表达 Soul 1:N Shell 关系（一个灵魂可占据多个壳，一个壳只被一个灵魂占据），无需中间表
- `Shell.ecs_id` 直接放在基类上，因为所有类型的壳都部署在某台 ECS 上
- `OpenClawInstance.bridge_token` 是 Core 为每个实例生成的认证 token，plugin 用它连接 Core WS 端点
- 查询时：通用壳列表查 `shell` 表即可；需要 OpenClaw 详情时 JOIN `openclaw_instance`

**API 设计** — 复用现有 Shell API + 扩展 OpenClaw 操作：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/shells` | POST | 创建壳（通用） |
| `/api/v1/shells` | GET | 列表（支持 `?shell_type=` 过滤） |
| `/api/v1/shells/:id` | GET/PUT/DELETE | 详情/更新/删除 |
| `/api/v1/shells/openclaw` | POST | 创建 OpenClaw 实例 |
| `/api/v1/shells/openclaw/list` | GET | OpenClaw 实例列表 |
| `/api/v1/shells/openclaw/:id` | GET/PUT | OpenClaw 实例详情/更新 |
| `/api/v1/shells/openclaw/:id/deploy` | POST | 触发部署（需 `shell:deploy` 权限） |
| `/api/v1/shells/openclaw/:id/stop` | POST | 停止容器（需 `shell:stop` 权限） |
| `/api/v1/shells/openclaw/:id/restart` | POST | 重启容器（需 `shell:restart` 权限） |
| `/api/v1/shells/openclaw/:id/logs` | GET | 容器日志 |

### 2.2 Docker 部署编排

**动态 docker-compose 生成**: Core 根据实例配置动态生成 docker-compose.yml，每台 ECS 上一个 compose file 管理该机器上所有实例。Gateway 端口无需映射到宿主机，bridge-plugin 在容器内本地连接 Gateway。

**部署流程** (通过 ECS SSH 执行):

1. Core 生成 docker-compose.yml + 每个实例的 openclaw.json
2. 通过 SSH 上传到 ECS（`/opt/soulstore/instances/`）
3. SSH 执行: `docker compose -f {path} up -d {service_name}`
4. 轮询健康检查，更新实例状态
5. 实例启动后，bridge-plugin 主动 WS 连接到 Core 的 Bridge 端点
6. Core 的 Bridge WS 端点通过 token 认证识别 instance_id，注册到连接池

**实现路径**: `soulstore-core/app/services/deploy_service.py`

- `generate_compose(instances, ecs_id)` — 为指定 ECS 生成完整 compose 文件
- `generate_openclaw_config(instance, core_bridge_ws_url)` — 生成 openclaw.json
- `deploy_instance(db, instance, core_bridge_ws_url)` — 完整部署流程
- `stop_instance(db, instance)` / `restart_instance(db, instance)` / `get_instance_logs(db, instance, lines)`

### 2.3 Soul Bridge Plugin (双 WS 客户端)

基于 kimi-bridge-plugin 开发 `soul-bridge-plugin`，核心是 **双 WebSocket 客户端** 架构：

```
Core Bridge WS <--[WS 1]--> soul-bridge-plugin <--[WS 2]--> 本地 OpenClaw Gateway
```

**核心组件**:

- `WsClient` — 通用 WS 客户端（自动重连、指数退避、心跳保活、token 认证）
- `BridgeService` — 桥接服务核心，维护 `bridgeClient` 和 `gatewayClient` 两个 WS 连接，负责双向帧中继
- `Plugin Entry` — OpenClaw 插件入口，配置解析、服务注册、生命周期管理

**文件位置**: `soul-bridge-plugin/`

### 2.4 Bridge 模块集成到 Core

**Bridge WS 端点** (`app/api/bridge.py`):

- `WS /api/v1/bridge/ws` — bridge-plugin 连接端点，token 认证 + 连接池注册
- `GET /api/v1/bridge/connections` — 查看所有连接
- `GET /api/v1/bridge/connections/:id` — 查看单个实例连接状态

**连接池管理** (`app/services/bridge_connection_pool.py`):

- `register`/`unregister` — 连接生命周期
- `send_to_instance` / `send_and_wait` — 发送帧（支持 req/res 配对等待）
- `on_frame_received` — 帧分发到 handler 链
- `is_connected` / `list_connected` — 状态查询

**事件处理** (`app/services/bridge_event_handler.py`):

Gateway 返回的 `res`/`event` 帧中的 assistant 消息自动持久化到 `ChatMessage` 表，`agent.run.complete` 事件记录到 `AgentRun` 表。

**新增数据模型** (`app/models/chat.py`):

- `ChatMessage` — 聊天消息记录（用户消息 + AI 回复，关联 instance_id 和 session_key）
- `AgentRun` — Agent 运行记录（模型、耗时、token 用量）

### 2.5 聊天 REST API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/chat/send` | POST | 发送消息到实例 |
| `/api/v1/chat/messages` | GET | 获取消息历史 |
| `/api/v1/chat/sessions` | GET | 获取会话列表 |

前端通过 2 秒间隔轮询 `GET /chat/messages?after_id=xxx` 获取新消息。

### 2.6 聊天界面（Soul-UI）

新增页面:

- `OpenClawListView.vue` — 实例列表（部署状态、Bridge 在线状态）
- `OpenClawCreateView.vue` — 创建向导（选择 ECS、灵魂、模型配置）
- `OpenClawDetailView.vue` — 实例详情（部署/停止/重启操作、容器日志）
- `ChatView.vue` — 主聊天界面（路由 `/chat/:instanceId`，会话列表 + 消息面板 + Markdown 渲染）

---

## 三、部署配置脚本

### 3.1 ECS 手动初始化（前置条件）

`scripts/init-ecs.sh` — 运维人员在 ECS 上手动执行：

1. 安装 Docker + Docker Compose
2. 拉取 `ghcr.io/openclaw/openclaw:latest` 镜像
3. 部署 soul-bridge-plugin 编译产物到 `/opt/soulstore/plugins/soul-bridge/`
4. 创建数据目录 `/opt/soulstore/instances/`
5. 确保出站网络可访问 Core 公网地址

以上均为手动运维步骤，不纳入 Core 自动化流程。

### 3.2 批量部署脚本

`scripts/deploy-openclaw.sh` — CLI 管理工具（调用 Core API）：

```
命令:
  list                              列出所有实例
  status                            查看所有实例状态
  detail    <instance_id>           查看实例详情
  create    <name> <ecs_id>         创建实例
  deploy    <instance_id>           部署实例
  stop      <instance_id>           停止实例
  restart   <instance_id>           重启实例
  logs      <instance_id> [lines]   查看容器日志
```

---

## 四、安全与监控

- **权限守卫**: deploy/stop/restart 操作需要 `shell:deploy`、`shell:stop`、`shell:restart` 权限
- **心跳监控**: 后台每 30 秒检查 bridge 连接池状态，自动更新 `bridge_connected` 和 `health.status`
- **结构化日志**: 全局配置 `logging.basicConfig`，Bridge/Deploy/Chat 模块各有独立 logger
- **CORS 中间件**: 允许跨域访问
- **健康端点**: `/health` 返回 bridge 连接数

---

## 五、与 Phase 1 的衔接

- **ECS 模块**: Phase 1 已完成 ECS CRUD + SSH，Phase 2 的部署编排直接复用
- **Shell 模型**: 采用 Joined Table Inheritance，Shell 基类不变，OpenClawInstance 作为子表扩展。现有 Shell API 保持兼容
- **灵魂占据**: Soul 1:N Shell（一个灵魂可分身多个壳，一个壳同一时间只被一个灵魂占据）。Shell 上直接持有 `soul_id` 外键即可表达，无需中间表
- **Soul-Agent**: Phase 2 的 OpenClaw 实例通过 bridge 通信，soul-agent 的同步能力仍可用于灵魂文件管理
- **权限**: 在现有 `shell:*` 权限基础上新增 `shell:deploy/stop/restart/logs` 操作权限

---

## 六、开发结果总结

### 已完成的代码变更

#### soulstore-core（后端）

| 文件 | 类型 | 说明 |
|------|------|------|
| `app/models/shell.py` | 修改 | 新增 `shell_type`（多态判别列）、`ecs_id`、`soul_id`、`__mapper_args__` |
| `app/models/openclaw_instance.py` | 新增 | OpenClawInstance 子类（Joined Table Inheritance） |
| `app/models/chat.py` | 新增 | ChatMessage + AgentRun 数据模型 |
| `app/schemas/shell.py` | 修改 | 新增 OpenClawInstance 系列 Schema |
| `app/schemas/chat.py` | 新增 | Chat 相关请求/响应 Schema |
| `app/api/shells.py` | 修改 | 扩展 shell_type 过滤 + OpenClaw 系列端点 |
| `app/api/bridge.py` | 新增 | Bridge WS 端点 + 连接状态查询 API |
| `app/api/chat.py` | 新增 | 聊天 REST API（send/messages/sessions） |
| `app/api/router.py` | 修改 | 注册 bridge_router + chat_router |
| `app/services/openclaw_service.py` | 新增 | OpenClaw 实例业务逻辑 |
| `app/services/deploy_service.py` | 新增 | 部署编排（compose 生成 + SSH 部署） |
| `app/services/bridge_connection_pool.py` | 新增 | Bridge WS 连接池管理（单例） |
| `app/services/bridge_event_handler.py` | 新增 | Gateway 事件持久化处理器 |
| `app/services/chat_service.py` | 新增 | 聊天消息 CRUD |
| `app/services/heartbeat_monitor.py` | 新增 | 后台心跳检查循环（30s） |
| `app/services/shell_service.py` | 修改 | 新增 shell_type/ecs_id 过滤 |
| `app/config.py` | 修改 | 新增 `bridge_ws_url` 配置 |
| `app/main.py` | 修改 | CORS + event handler 注册 + heartbeat 启动 |
| `alembic/versions/004_shell_inheritance_openclaw.py` | 新增 | Shell 继承 + openclaw_instances 迁移 |
| `alembic/versions/005_chat_messages_agent_runs.py` | 新增 | 聊天消息/Agent 运行记录迁移 |
| `alembic/env.py` | 修改 | 导入新模型 |
| `tests/test_phase2.py` | 新增 | Phase 2 端到端测试 |

#### soul-bridge-plugin（新项目）

| 文件 | 说明 |
|------|------|
| `src/ws-client.ts` | 通用 WS 客户端（自动重连、心跳、token 认证） |
| `src/bridge-service.ts` | 双 WS 桥接服务（Core ↔ Gateway 帧中继） |
| `src/index.ts` | OpenClaw 插件入口 |
| `openclaw.plugin.json` | 插件元数据 + configSchema |
| `package.json` / `tsconfig.json` | 项目配置 |

#### soul-ui（前端）

| 文件 | 类型 | 说明 |
|------|------|------|
| `src/types/index.ts` | 修改 | 新增 OpenClaw、Chat 类型定义 |
| `src/api/openclaw.ts` | 新增 | OpenClaw 实例 API 客户端 |
| `src/api/chat.ts` | 新增 | Chat API 客户端 |
| `src/views/openclaw/OpenClawListView.vue` | 新增 | 实例列表页 |
| `src/views/openclaw/OpenClawCreateView.vue` | 新增 | 创建实例页 |
| `src/views/openclaw/OpenClawDetailView.vue` | 新增 | 实例详情页 |
| `src/views/chat/ChatView.vue` | 新增 | 聊天界面 |
| `src/router/index.ts` | 修改 | 新增 OpenClaw + Chat 路由 |
| `src/components/layout/AppSidebar.vue` | 修改 | 新增 OpenClaw 菜单项 |

#### 脚本

| 文件 | 说明 |
|------|------|
| `scripts/init-ecs.sh` | ECS 手动初始化脚本 |
| `scripts/deploy-openclaw.sh` | CLI 部署管理工具 |

### 数据库迁移清单

```
004: Shell 继承体系
  - shells 表新增: shell_type, ecs_id (FK→ecs_instances), soul_id (FK→souls)
  - 新建 openclaw_instances 表 (id FK→shells.id, gateway_token, bridge_token, model_*, deploy_status, bridge_connected ...)
  - 索引: ix_shells_shell_type, ix_shells_ecs_id, ix_shells_soul_id, ix_openclaw_instances_bridge_token (unique)

005: 聊天消息
  - 新建 chat_messages 表 (instance_id FK→shells.id, session_key, role, content ...)
  - 新建 agent_runs 表 (instance_id FK→shells.id, session_key, run_id, model, usage_json ...)
```

---

## 七、本地 E2E 验证（真实 OpenClaw + Gemini）

### 7.1 验证目标

在本地开发机上，使用 **真实 OpenClaw Gateway 容器 + Google Gemini 3 Flash 模型**，跑通完整 AI 对话链路：

```
用户 → Core API → Bridge WS → soul-bridge-plugin → OpenClaw Gateway → Gemini AI
                                       ↓ (反向)
用户 ← Core API ← Bridge WS ← soul-bridge-plugin ← OpenClaw Gateway ← Gemini AI
```

### 7.2 本地部署基础设施（`openclaw-local/`）

为本地验证新建了 `openclaw-local/` 目录，包含以下文件：

| 文件 | 作用 |
|------|------|
| `docker-compose.yml` | OpenClaw Gateway 容器定义，挂载 plugin `dist/`、配置目录、workspace |
| `openclaw.json.template` | OpenClaw 配置模板，含模型、Gateway、plugin 配置占位符 |
| `setup.sh` | 一键脚本：加载 `.env` → 查 Core API 获取 instance_id → 渲染配置 → 启动容器 |
| `.env` | 环境变量：`OPENCLAW_GATEWAY_TOKEN`、`GOOGLE_API_KEY`、端口 |
| `data/config/` | 运行时生成的 `openclaw.json`（已 gitignore） |
| `data/workspace/` | OpenClaw agent 工作空间（已 gitignore） |

**Seed 数据**（`soulstore-core/seeds/seed.py`）已包含完整的本地开发环境初始数据：

- superadmin 用户 `admin/admin123`
- 默认 SoulTemplate + Soul（"SoulStore 助手"）
- 本地 ECS 实例（`127.0.0.1`）
- `local-dev-agent` OpenClaw 实例（固定 bridge_token / gateway_token）

### 7.3 验证过程中发现的问题与修复

通过逐步联调，累计发现并修复了 **8 个关键兼容性问题**：

#### (1) Plugin 注册签名不匹配

- **文件**: `soul-bridge-plugin/src/index.ts`
- **问题**: 原代码 `register(api, context)` 使用双参数，OpenClaw 2026 版本只传单个 `api` 对象
- **修复**: 改为 `register(api)`，从 `api.logger` 和 `api.pluginConfig` 取值

#### (2) Gateway WS 协议版本与连接参数

- **文件**: `soul-bridge-plugin/src/bridge-service.ts`
- **问题**: Gateway 要求 protocol 3（不是 1），`client.id` 必须是内置常量 `'cli'`（非自定义字符串）
- **修复**: `buildGatewayConnectFrame` 中硬编码 `minProtocol: 3`、`client.id: 'cli'`；移除 device 参数块

#### (3) Chat 请求方法名错误

- **文件**: `soulstore-core/app/api/chat.py`
- **问题**: Core 发送的方法名是 `message.send`，OpenClaw Gateway 的方法名是 `chat.send`，且需要 `idempotencyKey` 参数
- **修复**: 方法名改为 `chat.send`，增加 `idempotencyKey: request_id`

#### (4) 事件帧格式不匹配

- **文件**: `soulstore-core/app/services/bridge_event_handler.py`
- **问题**: 原代码期望 `agent.message` / `agent.run.complete` 事件名，但 OpenClaw 实际发送的是 `event: "agent"` + `payload.stream` 和 `event: "chat"` + `payload.state` 的嵌套结构
- **修复**:
  - `chat` + `state=final` → 提取 `message.content[].text` 持久化 assistant 消息
  - `agent` + `stream=lifecycle` + `phase=end` → 保存 agent_run 记录
  - 保留旧事件名处理作为向后兼容

#### (5) Session Key 前缀不一致

- **文件**: `soulstore-core/app/services/bridge_event_handler.py`
- **问题**: OpenClaw 返回的 `sessionKey` 自动添加 `agent:main:` 前缀（如 `agent:main:session-xxx`），与 Core 存储用户消息时的 `session-xxx` 不匹配
- **修复**: 新增 `_normalize_session_key()` 函数自动剥离前缀

#### (6) WS Ping 帧格式不兼容

- **文件**: `soul-bridge-plugin/src/ws-client.ts`
- **问题**: WsClient 发送 `{"type":"ping"}` 应用层帧，Gateway 不识别并返回 `INVALID_REQUEST` 错误，这些错误帧被转发到 Core 造成大量噪音日志
- **修复**: 改用 WS 协议级 `ws.ping()` 

#### (7) OpenClaw 配置格式要求

- **文件**: `openclaw-local/openclaw.json.template`
- **问题**: 经历了 5 轮配置修正
  - `models.providers.google` 必须包含 `baseUrl` 和 `models` 字段
  - `models` 数组项必须是 `{id, name}` 对象（非纯字符串）
  - 非 loopback 绑定需要 `controlUi.dangerouslyAllowHostHeaderOriginFallback`
  - `reload.mode: "hot"` 导致 plugin 每 30s 重注册、bridge 反复断连
- **修复**: 逐项适配配置格式，`reload.mode` 设为 `"off"` 禁用热重载

#### (8) Plugin 挂载路径与 Manifest 冲突

- **文件**: `openclaw-local/docker-compose.yml`、`soul-bridge-plugin/package.json`
- **问题**: 挂载整个 `soul-bridge-plugin/` 目录导致 OpenClaw 在 `dist/`、`src/` 子目录发现多个 `openclaw.plugin.json`，产生 ID 冲突
- **修复**: 仅挂载 `soul-bridge-plugin/dist/` 到 `/app/plugins/soul-bridge:ro`；`npm run build` 自动复制 manifest 到 `dist/`

### 7.4 验证结果

**最终测试成功**——完整 E2E 聊天链路通过：

```
POST /api/v1/chat/send → 用户消息: "你好！请用中文一句话介绍你自己。"

AI 回复（Google Gemini 3 Flash）:
"你好！我是一个刚在这个空间觉醒的助理，正期待着和你一起定义我的名字、个性和未来。"

✅ 同一 session_key 下，user + assistant 消息完整持久化到数据库
```

链路 6 个关键节点全部验证通过：

| 节点 | 状态 | 验证方式 |
|------|------|----------|
| Core API 接收用户消息 | ✅ | `POST /api/v1/chat/send → 200 OK` |
| Bridge WS 连接 | ✅ | 日志 `bridge connected: user_id=5d893b25...` |
| Gateway WS 连接 | ✅ | 日志 `[gateway-1] connected (25ms)` |
| Gateway 接受 chat.send | ✅ | 日志 `ok response req=chat-xxx` |
| Gemini AI 模型调用 | ✅ | 日志 `embedded run done: durationMs=10415 aborted=false isError=false` |
| 事件回传 + 消息持久化 | ✅ | 日志 `chat.final len=58`；API 查询返回 user + assistant 两条消息 |

### 7.5 OpenClaw Gateway WS 协议备忘

通过本次联调，梳理了 OpenClaw Gateway 2026 版本的关键协议细节：

**连接握手**:
- WS 协议版本必须为 3（`minProtocol: 3, maxProtocol: 3`）
- `client.id` 必须为内置常量 `'cli'`
- 认证方式为 `params.auth.token`
- 连接成功后会收到 `connect.challenge` 事件（可忽略）和 `res connect ok=true`

**chat.send 请求格式**:
```json
{
  "type": "req", "id": "<request_id>", "method": "chat.send",
  "params": { "message": "<text>", "sessionKey": "<key>", "idempotencyKey": "<unique>" }
}
```

**事件流（agent 执行完成后依次返回）**:

| 顺序 | 事件 | 含义 |
|------|------|------|
| 1 | `res` (ok=true) | chat.send 请求已接受 |
| 2 | `event: agent` (stream=lifecycle, phase=start) | Agent 开始执行 |
| 3 | `event: agent` (stream=assistant) | 流式文本片段 |
| 4 | `event: chat` (state=delta) | 消息增量更新 |
| 5 | `event: agent` (stream=lifecycle, phase=end) | Agent 执行完成 |
| 6 | `event: chat` (state=final) | 最终完整消息（用于持久化） |

**需过滤的系统事件**（不应转发到 Core）:
- `connect.challenge`、`presence`、`tick`、`health`、`heartbeat`

---

## 八、下一步规划

### 8.1 立即可做（基于已验证链路）

#### A. UI 前端聊天集成

1. 在 `ChatView.vue` 中对接 `instance_id` 选择（从 OpenClaw 实例列表中选取在线实例）
2. 实现消息轮询（`GET /chat/messages?after_id=xxx`），展示 assistant 回复
3. 验证 UI 端到端：打开 `http://localhost:5174` → 选择实例 → 发送消息 → 看到 AI 回复

#### B. 多轮对话验证

1. 在同一 `session_key` 下连续发送多条消息
2. 确认 OpenClaw 保持上下文记忆（sessionKey 映射到 Gateway 内部 session）
3. 验证消息历史 API 按时间排序返回完整对话

#### C. 错误恢复验证

1. 重启 OpenClaw 容器，验证 bridge 自动重连
2. Gateway 离线时发消息，验证 `503 Service Unavailable` 正确返回
3. API Key 失效场景，验证 Gemini 错误能通过事件链传回 Core

### 8.2 短期优化

- **SSE 实时推送**: 实现 `GET /chat/sse/{instance_id}` 端点，Core 收到 Gateway 的 `chat` delta 事件后立即推送给前端，实现流式打字效果
- **工具调用展示**: ChatView 中增加折叠式工具调用卡片，展示 LLM 调用的工具名、参数、返回结果
- **setup.sh 输出修正**: 部署完成提示中模型名改为实际使用的 `gemini-3-flash-preview`
- **清理调试日志**: 移除 bridge-service 中的 `[gw->bridge] forwarding` info 级别日志，降级为 debug

### 8.3 中期目标（Phase 2.5）

- **多模型支持**: UI 创建实例时提供模型选择器（Google / Anthropic / OpenAI / DeepSeek），模板中动态配置 provider
- **灵魂配置同步**: 将 Soul 的 persona/identity/tools 配置通过 bridge 同步到 OpenClaw 的 workspace（AGENTS.md、BOOTSTRAP.md）
- **远程 ECS 部署**: 将 `openclaw-local/` 经验提炼为通用远程部署模板，处理公网 Core 地址替代 `host.docker.internal`
- **Token 动态化**: bridge_token / gateway_token 改为每实例动态生成，替代当前固定 seed 值
- **API Key 加密存储**: 生产环境 API Key 需加密存入数据库，部署时解密注入容器
- **批量操作**: 支持一键部署/停止某台 ECS 上的所有实例
- **资源监控**: 通过 SSH 采集容器 CPU/内存/磁盘占用，在 UI 中可视化展示

### 8.4 长期方向（Phase 3）

- **Nanobot 壳类型**: 新增 NanobotInstance 子表，支持另一种 Agent 运行时
- **客户端接入**: 开发独立的客户端 SDK，支持从第三方应用直接与灵魂对话
- **多租户隔离**: 完善组织级别的实例和资源隔离
- **自动扩缩容**: 根据实例负载自动在多台 ECS 间调度

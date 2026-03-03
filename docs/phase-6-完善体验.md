# Phase 6 需求规划：完善体验

> 版本：v0.1
> 日期：2026-03-02
> 阶段定位：在 Phase 1-5 已完成核心功能（ECS 管理、灵魂同步、sidecar 部署、文件管理）的基础上，系统性打磨产品体验，消除关键痛点，为公测做好准备。

---

## 一、背景与现状

### 已完成（Phase 1-5）

| 能力 | 状态 |
|------|------|
| ECS / Shell 注册管理 | ✅ |
| 灵魂（Soul）CRUD、版本管理 | ✅ |
| OpenClaw 实例部署（docker-compose via SSH） | ✅ |
| soul-agent sidecar 自动伴随部署 | ✅ |
| soul-agent 双向同步（Core↔Shell） | ✅ |
| 文件管理 UI（浏览 + 读写） | ✅ |
| soul-agent 镜像自动重建与传输 | ✅ |
| 用户认证（JWT + API Key） | ✅ |

### 当前主要痛点

1. **聊天体验差**：Bridge 聊天消息通过客户端轮询获取，消息有延迟、刷新频繁、体验割裂
2. **实例管理粗糙**：实例名称/Soul 绑定修改无后端支撑；部署过程是黑盒，无日志可看
3. **文件管理局限**：只能查看文本文件、读写；无法新建、删除、上传二进制文件
4. **同步实时性弱**：Core 修改灵魂后，soul-agent 需等待轮询周期（默认 30s）才能同步到 Shell
5. **运维可观测性差**：部署日志不持久化，无法回溯历史；soul-agent 更新时旧实例不自动跟进
6. **用户账户功能缺失**：无头像、无个人信息编辑、无密码修改入口

---

## 二、Phase 6 目标

> **主题**：从"能用"到"好用"

1. 聊天体验接近实时（SSE 推送 < 500ms 延迟）
2. 灵魂同步从轮询切换为事件驱动（Core 改动秒级到达 Shell）
3. 实例管理形成完整闭环（PATCH、部署日志、批量 sidecar 更新）
4. 文件管理支持完整的文件操作（新建、删除、上传）
5. 用户账户可自助管理

---

## 三、需求详细说明

### P0：必须完成

---

#### 需求 F6-01：SSE 实时推送（聊天消息）

**背景**：目前 UI 通过短轮询（每 2-5 秒请求一次）获取新的 Bridge 聊天消息。这导致：
- 消息最多延迟 5 秒才出现
- 浏览器与服务端持续建立 HTTP 请求，资源浪费
- 流式输出（streaming token）无法实现

**需求描述**：
- Core 提供 SSE（Server-Sent Events）端点，替代轮询
- 客户端建立 SSE 连接后，Core 实时推送新消息到 UI
- 支持 Bridge 消息的流式 token 逐字出现（streaming）
- 断线后自动重连，重连后补发断线期间的消息

**验收标准**：
- 发送消息后，AI 回复首个 token 出现时间 < 500ms
- 连接断开后 3 秒内自动重连
- 重连后消息历史不丢失

**SSE 技术说明与应用（F6-01 附录）**

- **SSE 是什么**  
  SSE（Server-Sent Events）是 HTML5 标准中的一种「服务端 → 客户端」单向推送协议，基于 HTTP。客户端用 `EventSource` 发起一个 GET 请求并保持长连接，服务端通过同一连接持续发送文本流（`text/event-stream`），每条事件由 `event:`、`data:`、可选 `id:`/`retry:` 等行组成，用空行分隔。  
  特点：仅服务端推、自动重连（含 Last-Event-ID）、协议简单、天然适合浏览器、可穿透多数代理/防火墙。

- **常见应用场景**  
  - 实时通知：站内消息、告警、审批状态  
  - 流式输出：AI 对话逐 token、日志流、进度条  
  - 行情/仪表盘：股价、监控指标、大屏数据  
  - 协同编辑：他人光标/选区（配合其他通道做双向）  
  与 WebSocket 对比：SSE 无需双向时更简单、易部署、易重连；需要客户端高频上行时用 WebSocket 更合适。

- **本项目方案概要**  
  - **端点**：Core 提供 `GET /api/v1/chat/stream?instance_id=...&session_key=...`，返回 `text/event-stream`，需登录（JWT）。  
  - **订阅模型**：按 `(instance_id, session_key)` 维护订阅；`sse_manager.subscribe()` 为每个客户端建一个 asyncio 队列，入队 SSE 格式字符串；25 秒无数据时发送 `: keepalive\n\n` 防止超时断连。  
  - **推送来源**：Bridge 收到 OpenClaw 的 chat 事件后，由 `bridge_event_handler` 调用 `sse_manager.publish()`：  
    - `state=delta` → 推送 `event: chat.token`，实现流式 token 逐字；  
    - `state=final`（或兼容的 agent 完成事件）→ 持久化后推送 `event: chat.message`，并可选 `event: chat.error`。  
  - **事件类型**：`connected`（建连确认）、`chat.token`（流式 delta）、`chat.message`（完整 assistant 消息）、`chat.error`（错误）。  
  - **断线与重连**：浏览器 `EventSource` 断线会自动重连（可配合 `retry:`）；重连后通过 `GET /chat/messages` 拉取历史，保证「重连后消息历史不丢失」。  
  - **实现位置**：`soulstore-core/app/services/sse_manager.py`（订阅/发布）、`app/api/chat.py`（/stream 端点）、`app/services/bridge_event_handler.py`（收到 Bridge 帧后 publish）。

---

#### 需求 F6-02：OpenClaw 实例 PATCH 端点

**背景**：UI 已实现实例名称、绑定 Soul 的编辑交互（`patchOpenClawInstance`），但后端 `PATCH /api/v1/shells/openclaw/{id}` 端点尚未确认完整实现。

**需求描述**：
- `PATCH /api/v1/shells/openclaw/{id}` 支持更新：`name`、`soul_id`
- `soul_id` 修改后，标记实例需要重新部署（前端提示用户）
- 修改 `soul_id` 为 null 时，清除 soul_agent_token，下次部署不再生成 sidecar

**验收标准**：
- UI 修改实例名称保存成功，刷新页面持久化
- UI 修改绑定 Soul 后出现"需重新部署"提示
- 解绑 Soul 后重新部署，ECS 上 sidecar 容器被停止

---

#### 需求 F6-03：SSH 连接池

**背景**：`ssh_service.proxy_file_request` 每次文件请求都新建一条 SSH 连接，耗时约 200ms，在文件管理界面展开目录树时体验明显卡顿。

**需求描述**：
- 按 `ecs_id` 维护 SSH 连接池，连接复用
- 连接 TTL：5 分钟无请求后自动关闭
- 连接存活检测：请求前探测连接是否有效，失效则重建
- 并发安全：多个并发文件请求共享同一连接

**验收标准**：
- 文件树展开操作响应时间 < 100ms（连接建立后）
- 首次连接仍需 ~200ms，后续请求 < 50ms

---

#### 需求 F6-04：完善个人用户信息管理

**背景**：当前用户注册后无法修改任何个人信息。缺少头像、昵称、密码修改等基本账户功能。

**需求描述**：
- 用户个人中心页面：展示当前账户信息
- 支持修改：昵称（display_name）、头像（上传图片或填写 URL）
- 支持修改密码：需验证旧密码
- 支持查看和管理 API Keys（已有列表，补充「创建新 key」「删除 key」操作）

**验收标准**：
- 修改昵称保存后，导航栏显示新昵称
- 上传头像后，头像展示正常
- 旧密码错误时修改密码请求被拒绝
- 创建/删除 API Key 操作有效

---

### P1：核心功能

---

#### 需求 F6-05：Bridge soul.sync 实时推送

**背景**：Core 修改灵魂内容后，soul-agent 需等待下一次轮询周期（默认 30 秒）才会 pull 新版本，同步延迟长。

**需求描述**：
- Core 在 Soul 内容更新后，通过 Bridge WebSocket 向已连接的 OpenClaw 实例发送 `soul.sync` 指令
- soul-agent 收到指令后立即触发 pull，无需等待定时器
- Bridge 推送仅作为触发信号，soul-agent 仍通过 Core REST API 拉取实际内容（而非 Bridge 传输数据）
- soul-agent 断线期间的变更，重连后由定时轮询兜底补齐

**触发条件**：
- UI 保存 Soul 任意字段（patchSoul）
- Core 批量同步（syncSoulToInstances）执行后

**验收标准**：
- Core 修改 Soul 后，已连接 Shell 的 workspace 文件 3 秒内更新
- soul-agent 日志出现 `Received soul.sync, pulling…`
- soul-agent 离线时，Core 修改的内容在重连后定时轮询内补齐

---

#### 需求 F6-06：部署日志持久化

**背景**：目前 `deploy_instance` 执行过程中的日志仅打印到 Core stdout，部署失败时用户看不到详细信息，无法回溯历史部署记录。

**需求描述**：
- 每次部署（deploy/stop/restart）生成一条部署记录，存入 DB
- 部署记录包含：操作类型、操作时间、执行状态（running/success/failed）、操作日志文本
- OpenClaw 实例详情页"部署历史"区域展示最近 N 条记录
- 部署进行中，前端可轮询（或 SSE）获取实时日志追加

**部署记录数据结构**：
```
deploy_id, instance_id, action, status, started_at, finished_at, log_text
```

**验收标准**：
- 部署成功 / 失败后，实例详情页可查看本次完整日志
- 历史列表显示最近 10 条部署记录
- 部署进行中，日志实时追加显示

---

#### 需求 F6-07：soul-agent 批量更新策略

**背景**：当某个实例触发 deploy 导致新 soul-agent 镜像传输到 ECS 后，同一 ECS 上其他实例的 sidecar 仍运行旧镜像，形成新旧混跑状态（参见 Phase 5 §4.4）。

**需求描述**：
- 新增「批量更新 soul-agent」操作，对象为指定 ECS
- 操作逻辑：对该 ECS compose 文件中所有 `soul-agent-*` 服务执行 `docker compose up -d`，使其使用最新镜像
- 触发时机（两种方案，选择其一）：
  - **方案 A（自动）**：检测到 ECS 上镜像 ID 发生变化时，自动重启所有 sidecar
  - **方案 B（手动）**：在 ECS 详情页提供"更新所有 soul-agent"按钮，用户主动触发
- 更新过程按顺序逐个重启，避免全部同时中断

**验收标准**：
- 执行批量更新后，ECS 上所有 soul-agent 容器使用新镜像
- 各 sidecar 重启间隔 ≥ 2 秒（避免同时断开造成 Soul 同步异常）
- 操作结果以部署日志形式记录

---

### P2（文件管理增强）

---

#### 需求 F6-08：文件管理完整操作

**背景**：现有文件管理只支持查看和编辑文本文件，缺少基础的文件系统操作。

**需求描述**：

| 操作 | 说明 |
|------|------|
| 新建文件 | 在当前目录下输入文件名创建空文件 |
| 新建目录 | 在当前目录下创建子目录 |
| 删除文件/目录 | 删除前需二次确认 |
| 上传文件 | 支持上传二进制文件（图片、zip 等），大小限制 50MB |
| 下载文件 | 点击下载按钮直接下载到本地 |
| 重命名 | 文件/目录重命名（后端 MOVE 语义） |

**验收标准**：
- 新建/删除操作后文件树自动刷新
- 上传文件后可在树中看到新文件
- 删除目录时若非空，提示"目录非空，确认删除所有内容？"

---

## 四、不在本期开发的功能（Phase 7）

以下功能已明确推迟到 Phase 7，不在 Phase 6 范围内：

| 功能 | 推迟原因 |
|------|---------|
| Soul 变更审核 UI（diff 对比） | 需要完善审核交互设计，工作量较大 |
| ECS 资源监控（CPU/内存仪表盘） | 依赖监控采集基础设施 |
| Model Provider 配置 API | 当前手动配置可满足需求 |
| OpenClaw 实例批量管理（批量启停） | 使用频率低 |
| Soul 导入/导出标准化格式 | 涉及格式规范定义 |
| RBAC 用户权限细粒度控制 | 当前单用户场景无需细化 |

---

## 五、需求优先级汇总

| ID | 需求 | 优先级 | 估计复杂度 | 依赖 | 开发状态 |
|----|------|--------|-----------|------|---------|
| F6-01 | SSE 实时推送（聊天） | P0 | 高 | — | ✅ 已完成 |
| F6-02 | OpenClaw 实例 PATCH 端点 | P0 | 低 | — | ✅ 已完成 |
| F6-03 | SSH 连接池 | P0 | 中 | — | ✅ 已完成 |
| F6-04 | 个人用户信息管理 | P0 | 中 | — | ✅ 已完成 |
| F6-05 | Bridge soul.sync 实时推送 | P1 | 中 | F6-01（SSE 基础设施） | ✅ 已完成 |
| F6-06 | 部署日志持久化 | P1 | 中 | — | ✅ 已完成 |
| F6-07 | soul-agent 批量更新 | P1 | 低 | — | ✅ 已完成 |
| F6-08 | 文件管理完整操作 | P2 | 中 | — | ✅ 已完成 |

---

## 六、关键技术决策点

### SSE vs WebSocket（F6-01）

| 维度 | SSE | WebSocket |
|------|-----|-----------|
| 方向 | 单向（Server→Client） | 双向 |
| 协议 | HTTP/1.1 | WS |
| 断线重连 | 浏览器原生支持 | 需手动实现 |
| 代理/防火墙 | 兼容性好 | 部分环境受限 |
| 适合场景 | 消息推送、日志流 | 需要客户端频繁发送 |

**建议**：聊天消息推送使用 SSE（单向足够，浏览器重连内置），后续如需双向交互再升级 WebSocket。

### soul.sync 推送时机（F6-05）

Core 修改 Soul 时，并非每个实例都在线。推送策略需考虑：
- 仅推送给**当前在线**（有活跃 Bridge WebSocket 连接）的实例
- 离线实例由 soul-agent 定时轮询兜底，不需要持久化推送消息
- 推送失败（Bridge 连接断开）时静默忽略，不影响主流程

### 部署日志存储方案（F6-06）

两种方案：
- **方案 A（简单）**：日志存 DB 文本字段，最大 64KB，超限截断
- **方案 B（扩展）**：日志存文件系统或对象存储，DB 只存元数据和文件路径

当前阶段建议方案 A，实现简单，能满足需求。

---

## 七、与产品路线图的对应关系

参照《产品规划报告》的发布路线图：

| 产品阶段 | 对应开发 Phase | 关键里程碑 |
|---------|--------------|-----------|
| Phase 0：预研 | Phase 0-1 | 架构设计、技术选型 |
| Phase 1：MVP（8周） | Phase 1-3 | 灵魂 CRUD、Shell 注册、基础同步 |
| Phase 2：公测版（12周） | Phase 4-6 | 自动同步、文件管理、体验完善 ← **当前** |
| Phase 3：正式发布 v1.0（8周） | Phase 7-8 | RBAC、监控、高可用、文档完整 |
| Phase 4：生态扩展 | Phase 9+ | 能力市场、灵魂市场、第三方壳 |

Phase 6 完成后，产品将达到「公测版」所需的核心体验标准：
- 聊天实时（SSE）
- 同步可靠（soul.sync 实时 + 轮询兜底）
- 可观测（部署日志）
- 账户完整（个人信息管理）

---

## 八、Phase 6 开发总结（2026-03-03 完成）

### 完成情况

所有 8 个需求全部实现，自动化测试 191 项通过（80 新增 + 111 回归）。

### 关键变更文件

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `soulstore-core/app/api/shells.py` | 修改 | 新增 PATCH、deploy-logs、batch-update-soul-agents 端点 |
| `soulstore-core/app/api/users.py` | 修改 | 新增 /me GET/PATCH/password 端点 |
| `soulstore-core/app/api/chat.py` | 修改 | 新增 /stream SSE 端点 |
| `soulstore-core/app/api/souls.py` | 修改 | 添加 soul.sync 推送 |
| `soulstore-core/app/api/openclaw_files.py` | 修改 | 新增 POST/PATCH 代理，重构公共辅助函数 |
| `soulstore-core/app/services/ssh_service.py` | 修改 | 重构为连接池架构 |
| `soulstore-core/app/services/sse_manager.py` | 新增 | SSE 订阅管理器 |
| `soulstore-core/app/services/bridge_event_handler.py` | 修改 | 添加 SSE 推送 |
| `soulstore-core/app/services/openclaw_service.py` | 修改 | 新增 patch、list_by_soul_id 函数 |
| `soulstore-core/app/services/deploy_service.py` | 修改 | 集成部署日志，新增批量更新函数 |
| `soulstore-core/app/models/deploy_log.py` | 新增 | DeployLog 模型 |
| `soulstore-core/app/schemas/user.py` | 修改 | 新增 UserSelfUpdate、UserPasswordChange、avatar 字段 |
| `soulstore-core/alembic/versions/009_deploy_logs.py` | 新增 | deploy_logs 表迁移 |
| `soulstore-core/alembic/env.py` | 修改 | 注册 DeployLog 模型 |
| `soul-agent/soul_agent/fileserver/routes.py` | 修改 | 新增 PATCH 重命名端点 |
| `soulstore-core/tests/test_phase6.py` | 新增 | 80 项 Phase 6 自动化测试 |

### Phase 7 建议（下一阶段）

参见「四、不在本期开发的功能」章节，优先级建议：
1. **Soul 变更审核 UI**（diff 对比）—— 对灵魂质量管理价值高
2. **ECS 资源监控**（CPU/内存）—— 提升运维可观测性
3. **RBAC 权限细粒度控制**—— 为多租户/团队场景必要基础设施

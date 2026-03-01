# Phase 3 — Soul-UI 全链路：从注册到聊天

> 基于 Phase 2 已验证的 OpenClaw Bridge 通信和 Gemini E2E 聊天链路，Phase 3 的核心目标是：在 Soul-UI 中完成从用户注册到与 AI 聊天的全流程闭环，使任何操作者通过浏览器即可完成全部配置并开始对话。

---

## 一、全链路总览

### 1.1 用户视角的完整流程

```
┌─────────────────────────────────────────────────────────────┐
│                    Soul-UI 全链路流程                         │
│                                                             │
│  ① 登录/注册 ─→ ② 注册 ECS ─→ ③ 创建灵魂 ─→ ④ 创建实例   │
│                                                             │
│       ④ 创建 OpenClaw 实例                                   │
│          ├── 选择 ECS                                        │
│          ├── 选择/创建灵魂                                    │
│          ├── 配置模型（provider / model / API Key）           │
│          └── 提交创建                                        │
│                    ↓                                        │
│       ⑤ 部署实例（Docker 启动 + Bridge 自动连接）             │
│                    ↓                                        │
│       ⑥ 进入聊天（选择实例 → 发消息 → AI 回复）              │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 当前状态与差距分析

| 步骤 | 后端 API | 前端 UI | 状态 | 差距 |
|------|----------|---------|------|------|
| ① 用户登录 | ✅ `/auth/login` | ✅ `LoginView.vue` | **可用** | 无自助注册 |
| ① 用户管理 | ✅ `/users` CRUD | ✅ `UserListView.vue` | **可用** | 仅 admin 可操作 |
| ② ECS 注册 | ✅ `/ecs` CRUD + SSH | ✅ `EcsCreateView.vue` | **可用** | 需增加连通性检测指引 |
| ③ 灵魂创建 | ✅ `/souls` CRUD | ✅ `SoulCreateView.vue` | **可用** | 缺少快速模板选择 |
| ④ 创建实例 | ✅ `/shells/openclaw` POST | ✅ `OpenClawCreateView.vue` | **基本可用** | 模型选择器需完善；缺少部署前配置校验 |
| ⑤ 部署实例 | ✅ `/shells/openclaw/:id/deploy` | ✅ `OpenClawDetailView.vue` | **需验证** | 部署流程依赖 SSH + Docker，本地验证用 setup.sh 手动触发 |
| ⑥ 聊天 | ✅ `/chat/send` + `/chat/messages` | ✅ `ChatView.vue` | **基本可用** | 缺少入口导航；轮询而非实时；无实例选择器 |

### 1.3 Phase 3 目标

将上述 6 个步骤在 Soul-UI 中形成**无断点的连贯用户体验**：

1. 每个步骤之间有明确的引导和跳转
2. 关键状态实时反馈（部署进度、Bridge 连接状态）
3. 错误场景有清晰提示和修复指引
4. 最终用户能在 5 分钟内完成全部配置并开始聊天

---

## 二、各步骤详细设计

### 2.1 用户管理（步骤 ①）

**现状**: admin 通过 `设置 → 用户管理` 创建用户，用户使用账号密码登录。

**Phase 3 改进**:

| 改进项 | 说明 | 优先级 |
|--------|------|--------|
| 快速创建用户向导 | 在 Dashboard 提供"添加团队成员"快捷入口 | P1 |
| 登录后引导 | 新用户首次登录检测是否有可用实例，无则引导创建 | P1 |
| 角色预设 | 提供"管理员"/"普通用户"/"只读"三个预设角色 | P2 |

**不做**: 自助注册（安全考虑，保持邀请制）

### 2.2 ECS 注册（步骤 ②）

**现状**: `ECS 管理 → 添加 ECS` 填写名称/地址/SSH 配置，支持连通性测试。

**Phase 3 改进**:

| 改进项 | 说明 | 优先级 |
|--------|------|--------|
| 前置检查清单 | 创建表单旁显示 ECS 准备清单（Docker 已装、镜像已拉、网络可达） | P1 |
| SSH 连通性 + Docker 检测 | "测试连接"按钮同时检测 SSH 和 `docker --version` 输出 | P1 |
| 本地 SSH 一致化 | 本地开发也配置 `127.0.0.1` + SSH 账号密码，走与远程完全相同的部署路径（macOS 开启"远程登录"即可） | P1 |
| 环境初始化脚本下载 | 提供一键复制的 `init-ecs.sh` 命令 | P2 |

**ECS 准备清单**（UI 中展示）:

```
□ SSH 可连接 (ssh user@host)
□ Docker 已安装 (docker --version)
□ Docker Compose 已安装 (docker compose version)
□ OpenClaw 镜像已拉取 (docker pull ghcr.io/openclaw/openclaw:latest)
□ soul-bridge-plugin 已部署到 /opt/soulstore/plugins/soul-bridge/
□ 出站网络可访问 Core 地址
```

> **本地开发统一走 SSH**: 本地 `127.0.0.1` 不做特殊处理，和远程 ECS 走完全相同的 SSH → Docker 部署路径。macOS 在 `系统设置 → 通用 → 共享 → 远程登录` 开启 SSH 即可。这样本地开发就能完整验证 SSH 部署流程，提前暴露远程部署会遇到的问题。

### 2.3 灵魂创建（步骤 ③）

**现状**: `灵魂 → 创建灵魂` 从模板 fork 或空白创建，编辑 persona 等字段。

**Phase 3 改进**:

| 改进项 | 说明 | 优先级 |
|--------|------|--------|
| 模板快速选择 | 创建时顶部展示 3-5 个推荐模板卡片，一键 fork | P1 |
| 最小化创建 | 只需填写名称 + 选模板即可创建，详细配置后续编辑 | P1 |
| 灵魂绑定提示 | 创建完成后提示"下一步：创建 OpenClaw 实例来激活这个灵魂" | P1 |

### 2.4 创建 OpenClaw 实例（步骤 ④）—— 核心步骤

**现状**: `OpenClawCreateView.vue` 提供表单：名称、ECS 选择、Soul 选择、模型配置。

**Phase 3 重点改造**:

#### 2.4.1 分步向导（Stepper）替代单页表单

```
Step 1: 基本信息          Step 2: 模型配置          Step 3: 确认部署
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ 实例名称 [      ] │    │ 模型提供商 [选择] │    │ 配置摘要:         │
│                  │    │   ○ Google        │    │   名称: xxx       │
│ 选择 ECS [选择 ▾] │    │   ○ Anthropic    │    │   ECS: xxx        │
│   (无 ECS? 去创建) │    │   ○ OpenAI       │    │   灵魂: xxx       │
│                  │    │   ○ DeepSeek      │    │   模型: xxx       │
│ 选择灵魂 [选择 ▾] │    │   ○ 自定义...     │    │   Base URL: xxx   │
│   (无灵魂? 去创建) │    │                  │    │                  │
│                  │    │ Base URL [自动/手填]│    │ [创建并部署]      │
│          [下一步] │    │ 模型 ID [自动/手填]│    │ [仅创建不部署]     │
│                  │    │ API Key  [      ] │    │                  │
│                  │    │          [下一步] │    │                  │
└──────────────────┘    └──────────────────┘    └──────────────────┘
```

#### 2.4.2 模型提供商配置

后端 `OpenClawInstanceCreate` Schema 已支持 `model_provider` / `model_name` / `api_key`。前端需要提供结构化选择，同时支持完全自定义的供应商：

**预设供应商**（选择后自动填充 baseUrl 和推荐模型，用户仍可修改）:

| Provider | 模型示例 | baseUrl |
|----------|----------|---------|
| `google` | `gemini-3-flash-preview`、`gemini-2.5-flash`、`gemini-2.5-pro` | `https://generativelanguage.googleapis.com/v1beta` |
| `anthropic` | `claude-sonnet-4-20250514`、`claude-haiku-3-20250506` | `https://api.anthropic.com` |
| `openai` | `gpt-4o`、`gpt-4o-mini` | `https://api.openai.com/v1` |
| `deepseek` | `deepseek-chat`、`deepseek-reasoner` | `https://api.deepseek.com` |

**自定义供应商**（选择"自定义"后，所有字段均为手动填写）:

| 字段 | 说明 | 示例 |
|------|------|------|
| Provider ID | 自定义标识符，用于 OpenClaw 配置中的 provider key | `moonshot`、`qwen`、`ollama` |
| Base URL | API 端点地址 | `https://api.moonshot.cn/v1`、`http://localhost:11434/v1` |
| Model ID | 模型标识符 | `moonshot-v1-8k`、`qwen-plus`、`llama3:8b` |
| API Key | 鉴权密钥（本地模型如 Ollama 可留空） | `sk-xxx` |

> 自定义供应商适用于：国产大模型（通义千问、Kimi、智谱等）、本地模型（Ollama、vLLM）、兼容 OpenAI 协议的第三方代理等。只要 API 兼容 OpenAI Chat Completions 格式，OpenClaw 均可对接。

**前端交互逻辑**:
1. 选择预设供应商 → baseUrl / 模型列表自动填充，用户可微调
2. 选择"自定义" → 所有字段清空，展开完整输入表单
3. API Key 为必填项（本地模型供应商如 Ollama 可选填）
4. 提交前校验 baseUrl 格式合法性

#### 2.4.3 "创建并部署" vs "仅创建"

- **创建并部署**: 调用 `POST /shells/openclaw` 创建后自动调用 `POST /shells/openclaw/:id/deploy`，页面跳转到详情页显示部署进度
- **仅创建**: 仅创建记录，用户后续手动点击"部署"按钮

### 2.5 部署与 Bridge 连接（步骤 ⑤）

**现状**: `OpenClawDetailView.vue` 有部署/停止/重启按钮，调用 `deploy_service.py` 通过 SSH 执行 Docker 命令。

**Phase 3 改进**:

#### 2.5.1 部署进度可视化

```
部署状态:
  ✅ 实例已创建
  ✅ 配置文件已生成 (openclaw.json)
  ⏳ Docker 容器启动中...
  ○ Bridge 连接建立
  ○ 就绪
```

后端需在 `deploy_service.py` 的各阶段更新 `deploy_status`:

| deploy_status 值 | 含义 |
|-------------------|------|
| `pending` | 已创建，未部署 |
| `configuring` | 正在生成配置 |
| `deploying` | Docker compose up 执行中 |
| `deployed` | 容器已启动 |
| `connecting` | 等待 Bridge 连接 |
| `online` | Bridge 已连接，可以聊天 |
| `failed` | 部署失败 |
| `stopped` | 已手动停止 |

前端通过 **3 秒轮询** `GET /shells/openclaw/:id` 刷新状态，直到状态变为 `online` 或 `failed`。

#### 2.5.2 Bridge 连接状态实时显示

`OpenClawDetailView.vue` 的描述信息中已有 `bridge_connected` 字段展示。改进：

- `bridge_connected: true` → 绿色标签 "在线"
- `bridge_connected: false` && `deploy_status: deployed` → 黄色标签 "连接中…"
- `bridge_connected: false` && `deploy_status: pending` → 灰色标签 "未部署"

#### 2.5.3 本地与远程统一部署路径

本地开发和远程 ECS 走**完全相同**的 SSH → Docker 部署路径，不做 `127.0.0.1` 特殊分支：

1. 本地 ECS 配置 `host: 127.0.0.1` + SSH 用户名/密码（macOS 系统账号）
2. `deploy_service.py` 通过 SSH 连接到 `127.0.0.1`，执行与远程完全相同的命令
3. 好处：本地能完整验证 SSH 通道、配置下发、Docker 启动的全流程，不遗漏任何远程部署才会暴露的问题

### 2.6 聊天（步骤 ⑥）—— 最终目标

**现状**: `ChatView.vue` 已实现：
- 加载实例信息
- 会话列表 + 消息面板
- 发送消息（调用 `POST /chat/send`）
- 2 秒轮询获取新消息
- Markdown 渲染

**Phase 3 改进**:

#### 2.6.1 聊天入口多样化

| 入口 | 位置 | 实现 |
|------|------|------|
| 实例详情页 | `OpenClawDetailView.vue` "聊天"按钮 | **已有** |
| 侧边栏 | `AppSidebar.vue` 新增"聊天"菜单项 | **新增** |
| Dashboard | 快捷入口"开始聊天" | **新增** |
| 实例列表 | 每行实例的"聊天"操作按钮 | **新增** |

#### 2.6.2 聊天实例选择器

当前 `ChatView.vue` 固定从路由 `/:instanceId` 取值。改进：

- 新增 `/chat` 路由（无 instanceId），展示**实例选择页面**
- 列出所有 `bridge_connected: true` 的在线实例
- 选择后跳转到 `/chat/:instanceId`
- 聊天页面顶部显示当前实例名和灵魂名，支持切换

#### 2.6.3 消息体验优化

| 优化项 | 说明 | 优先级 |
|--------|------|--------|
| 发送中状态 | 发送后显示 "等待回复…" 动画，收到回复后消失 | P1 |
| 新会话 / 历史会话 | 左侧会话列表，支持新建和切换 | P1 |
| 空状态引导 | 无消息时显示"发送第一条消息开始对话" | P1 |
| 错误提示 | Bridge 离线时显示横幅 "实例离线，请检查部署状态" | P1 |
| Markdown 渲染增强 | 代码块高亮、表格、列表渲染 | P2 |
| SSE 实时推送 | 替代轮询，实现流式打字效果 | P2 |

---

## 三、数据流与 API 调用序列

### 3.1 完整创建流程的 API 调用

```
用户操作                            API 调用                                 后端行为
────────                            ────────                                ────────
1. 管理员登录                       POST /auth/login                        返回 JWT token
                                    GET  /auth/me                           返回用户信息

2. 创建 ECS                         POST /api/v1/ecs                        保存 ECS + SSH 凭证
   测试连接                          POST /api/v1/ecs/:id/ssh/test           SSH 连通性验证

3. 创建灵魂                         POST /api/v1/souls                      保存灵魂配置
   (或从模板 fork)                   GET  /api/v1/templates                  列出可用模板

4. 创建 OpenClaw 实例                POST /api/v1/shells/openclaw            创建 Shell + OpenClawInstance
                                                                            自动生成 bridge_token/gateway_token

5. 部署实例                          POST /api/v1/shells/openclaw/:id/deploy
                                      → SSH 生成 openclaw.json
                                      → SSH docker compose up -d
                                      → 更新 deploy_status

6. Bridge 自动连接                   (无 API 调用)                           bridge-plugin 启动后
                                                                            WS 连接到 Core
                                                                            连接池注册
                                                                            bridge_connected=true

7. 开始聊天                          POST /api/v1/chat/send                  通过 bridge 转发到 Gateway
                                    GET  /api/v1/chat/messages               查询消息历史
                                    GET  /api/v1/chat/sessions               查询会话列表
```

### 3.2 实体关系链

```
User ──(owns)──→ Soul ──(occupies)──→ Shell(OpenClawInstance) ──(deployed on)──→ EcsInstance
                   │                         │
                   │                    bridge_token
                   │                    gateway_token
                   │                    model_provider
                   │                    model_name
                   │                         │
                   └──(persona/identity)     └──(chat)──→ ChatMessage
                                                         AgentRun
```

关键关系：
- `Soul.id` → `Shell.soul_id`（1:N，一个灵魂可占据多个壳）
- `EcsInstance.id` → `Shell.ecs_id`（1:N，一台 ECS 部署多个壳）
- `Shell.id` = `OpenClawInstance.id`（1:1，Joined Table Inheritance）
- `OpenClawInstance.id` → `ChatMessage.instance_id`（1:N）

---

## 四、前端改造计划

### 4.1 新增/修改页面清单

| 页面 | 文件 | 类型 | 说明 |
|------|------|------|------|
| 聊天实例选择 | `views/chat/ChatSelectView.vue` | **新增** | `/chat` 路由，展示在线实例列表供选择 |
| 创建实例向导 | `views/openclaw/OpenClawCreateView.vue` | **重构** | 改为 3 步 Stepper 向导 |
| Dashboard 改进 | `views/DashboardView.vue` | **修改** | 增加"快速开始"引导区 |
| 侧边栏 | `components/layout/AppSidebar.vue` | **修改** | 新增"聊天"菜单入口 |
| 实例列表 | `views/openclaw/OpenClawListView.vue` | **修改** | 每行增加"聊天"快捷按钮 |
| 实例详情 | `views/openclaw/OpenClawDetailView.vue` | **修改** | 部署进度可视化、状态徽章 |
| 聊天界面 | `views/chat/ChatView.vue` | **修改** | 实例切换、空状态引导、错误横幅 |

### 4.2 路由变更

```typescript
// 新增路由
{ path: '/chat', component: ChatSelectView, meta: { title: '聊天' } }

// 现有路由不变
{ path: '/chat/:instanceId', component: ChatView, meta: { title: '聊天' } }
```

### 4.3 侧边栏新增"聊天"入口

在 `AppSidebar.vue` 的菜单项中，在"OpenClaw"之后添加：

```typescript
{
  label: '聊天',
  key: '/chat',
  icon: renderIcon(ChatbubbleEllipses),
}
```

### 4.4 类型定义补充

`soul-ui/src/types/index.ts` 新增:

```typescript
// 模型提供商配置
interface ModelProviderConfig {
  id: string
  name: string
  models: { id: string; name: string; recommended?: boolean }[]
  baseUrl: string
}

// 部署进度
type DeployStatus = 'pending' | 'configuring' | 'deploying' | 'deployed'
  | 'connecting' | 'online' | 'failed' | 'stopped'
```

---

## 五、后端改造计划

### 5.1 deploy_status 细化

当前 `deploy_status` 仅有 `pending / deploying / deployed / failed`。扩展为：

```python
class DeployStatus(str, Enum):
    PENDING = "pending"
    CONFIGURING = "configuring"
    DEPLOYING = "deploying"
    DEPLOYED = "deployed"
    CONNECTING = "connecting"
    ONLINE = "online"
    FAILED = "failed"
    STOPPED = "stopped"
```

**迁移**: 新增 `configuring`、`connecting`、`online`、`stopped` 四个状态值，无需数据库 schema 变更（字段为 `VARCHAR`）。

### 5.2 Bridge 连接触发状态更新

`bridge_connection_pool.py` 中连接注册/注销时自动更新 `deploy_status`:

```python
async def register(self, instance_id, ws):
    # ... existing logic ...
    # 自动更新状态为 online
    async with async_session() as db:
        await openclaw_service.update_deploy_status(db, instance_id, "online")

async def unregister(self, instance_id):
    # ... existing logic ...
    # 如果之前是 online，改为 deployed（容器还在，只是 bridge 断了）
    async with async_session() as db:
        await openclaw_service.update_deploy_status(db, instance_id, "deployed")
```

### 5.3 Schema 扩展：支持自定义供应商

`OpenClawInstanceCreate` 新增 `base_url` 字段：

```python
class OpenClawInstanceCreate(BaseModel):
    name: str
    ecs_id: uuid.UUID
    soul_id: uuid.UUID | None = None
    org_id: uuid.UUID | None = None

    model_provider: str = "anthropic"
    model_name: str = "anthropic/claude-sonnet-4-20250514"
    base_url: str | None = None      # 新增：自定义供应商时必填
    api_key: str | None = None
    # ...
```

`OpenClawInstance` 模型同步新增 `base_url` 列（`VARCHAR`，可空），用于部署时渲染 `openclaw.json`。

### 5.4 模型提供商配置 API

新增端点提供前端模型选择器数据（含预设 + 自定义占位）：

```
GET /api/v1/config/model-providers
```

返回:

```json
[
  {
    "id": "google",
    "name": "Google Gemini",
    "models": [
      {"id": "gemini-3-flash-preview", "name": "Gemini 3 Flash Preview", "recommended": true},
      {"id": "gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
      {"id": "gemini-2.5-pro", "name": "Gemini 2.5 Pro"}
    ],
    "baseUrl": "https://generativelanguage.googleapis.com/v1beta",
    "apiKeyUrl": "https://aistudio.google.com/apikey"
  },
  {
    "id": "anthropic",
    "name": "Anthropic Claude",
    "models": [
      {"id": "claude-sonnet-4-20250514", "name": "Claude Sonnet 4", "recommended": true},
      {"id": "claude-haiku-3-20250506", "name": "Claude Haiku 3"}
    ],
    "baseUrl": "https://api.anthropic.com",
    "apiKeyUrl": "https://console.anthropic.com/settings/keys"
  },
  {
    "id": "openai",
    "name": "OpenAI",
    "models": [
      {"id": "gpt-4o", "name": "GPT-4o", "recommended": true},
      {"id": "gpt-4o-mini", "name": "GPT-4o Mini"}
    ],
    "baseUrl": "https://api.openai.com/v1",
    "apiKeyUrl": "https://platform.openai.com/api-keys"
  },
  {
    "id": "deepseek",
    "name": "DeepSeek",
    "models": [
      {"id": "deepseek-chat", "name": "DeepSeek Chat", "recommended": true},
      {"id": "deepseek-reasoner", "name": "DeepSeek Reasoner"}
    ],
    "baseUrl": "https://api.deepseek.com",
    "apiKeyUrl": "https://platform.deepseek.com/api_keys"
  },
  {
    "id": "custom",
    "name": "自定义供应商",
    "models": [],
    "baseUrl": "",
    "apiKeyUrl": "",
    "custom": true
  }
]
```

前端收到 `custom: true` 的条目时，展开自定义表单让用户手填 Provider ID / Base URL / Model ID / API Key。

此数据可先硬编码在后端配置中，后续改为数据库管理。

### 5.5 统一 SSH 部署（无本地特殊分支）

`deploy_service.py` 对本地和远程 ECS 走**同一条 SSH 代码路径**，不做 `127.0.0.1` 特判：

```python
async def deploy_instance(db, instance, core_bridge_ws_url):
    ecs = await ecs_service.get_ecs(db, instance.ecs_id)
    ssh_creds = await ecs_service.get_ssh_credentials(db, ecs.id)

    # 统一通过 SSH 部署，本地 127.0.0.1 也走 SSH 通道
    await _deploy_via_ssh(db, instance, ecs, ssh_creds, core_bridge_ws_url)
```

本地开发时，seed 数据中的 ECS 配置 `host: 127.0.0.1`、SSH 用户名填 macOS 系统用户，密码填系统登录密码（或使用 SSH Key）。macOS 需在 `系统设置 → 通用 → 共享 → 远程登录` 开启 SSH 服务。

这样做的好处：
- 消除本地/远程两套代码路径，减少维护成本
- 本地验证就是真实的远程部署流程，发现问题更早
- 无需维护 `setup.sh` 手动脚本，UI 点击"部署"即可

---

## 六、开发任务分解与优先级

### P0 — 最小可用链路（MVP）

目标：一个管理员能在 UI 上走完全流程并与 AI 对话。

| # | 任务 | 涉及文件 | 工作量 |
|---|------|----------|--------|
| 1 | 侧边栏添加"聊天"入口 | `AppSidebar.vue` | 0.5h |
| 2 | 新增 `/chat` 实例选择页 | `ChatSelectView.vue` + 路由 | 2h |
| 3 | ChatView 增加错误状态横幅和发送中状态 | `ChatView.vue` | 1h |
| 4 | OpenClaw 列表页增加"聊天"按钮 | `OpenClawListView.vue` | 0.5h |
| 5 | Bridge 连接/断开时自动更新 deploy_status | `bridge_connection_pool.py` | 1h |
| 6 | OpenClawDetailView 部署状态徽章优化 | `OpenClawDetailView.vue` | 1h |
| 7 | Dashboard "快速开始"引导区 | `DashboardView.vue` | 2h |

**MVP 总计**: ~8h

### P1 — 完善体验

| # | 任务 | 涉及文件 | 工作量 |
|---|------|----------|--------|
| 8 | OpenClawCreateView 改为 Stepper 向导 | `OpenClawCreateView.vue` | 4h |
| 9 | 模型提供商选择器（前端组件 + 后端 API） | `ModelProviderSelect.vue` + `config.py` | 3h |
| 10 | 部署进度可视化（Steps 组件 + 轮询） | `OpenClawDetailView.vue` | 2h |
| 11 | ECS 创建时的前置检查清单 | `EcsCreateView.vue` | 1.5h |
| 12 | 灵魂创建时的模板快速选择 | `SoulCreateView.vue` | 2h |
| 13 | 新用户首次登录引导 | `DashboardView.vue` | 2h |

**P1 总计**: ~14.5h

### P2 — 进阶优化

| # | 任务 | 涉及文件 | 工作量 |
|---|------|----------|--------|
| 14 | SSE 实时推送替代消息轮询 | `chat.py` + `ChatView.vue` | 6h |
| 15 | 聊天 Markdown 增强（代码高亮） | `ChatView.vue` | 2h |
| 16 | 多轮对话上下文保持验证 + 修复 | E2E 测试 | 2h |
| 17 | 部署失败的诊断信息展示 | `OpenClawDetailView.vue` + `deploy_service.py` | 2h |

**P2 总计**: ~12h

---

## 七、验证计划

### 7.1 手动 E2E 验证脚本

完成 P0 后的验证步骤：

```
1. 启动 Core + UI + PostgreSQL
   cd soulstore-core && uvicorn app.main:app --reload
   cd soul-ui && npm run dev

2. 浏览器打开 http://localhost:5174
   → 使用 admin/admin123 登录

3. 前置: macOS 开启 SSH
   系统设置 → 通用 → 共享 → 远程登录 → 开启

4. 侧边栏 → ECS → 添加 ECS
   → 名称: "本地开发机"
   → Host: 127.0.0.1
   → SSH 用户: (macOS 系统用户名)
   → SSH 密码: (macOS 登录密码)
   → 点击"测试连接" → ✅ 成功
   → 保存

5. 侧边栏 → 灵魂 → 创建灵魂
   → 名称: "测试助手"
   → 从默认模板 fork
   → 保存

6. 侧边栏 → OpenClaw → 创建实例
   → 名称: "test-agent"
   → ECS: 本地开发机
   → 灵魂: 测试助手
   → 模型: Google / gemini-3-flash-preview
   → API Key: (填入)
   → 创建

7. 实例详情页 → 点击"部署"
   → 后端通过 SSH 连接 127.0.0.1 → 生成配置 → docker compose up
   → 部署进度: configuring → deploying → deployed

8. 等待 Bridge 连接 (详情页状态变为 "在线")

9. 点击"聊天"按钮 或 侧边栏 → 聊天
   → 选择 test-agent 实例
   → 发送: "你好，你是谁？"
   → 等待 AI 回复

✅ 验证通过: 用户消息 + AI 回复都显示在聊天界面
```

### 7.2 自动化测试要点

| 测试场景 | 验证内容 |
|----------|----------|
| 实例创建 → 聊天 | API 层面的完整链路 |
| Bridge 断线恢复 | 重启容器后 bridge 自动重连 |
| 无在线实例时聊天 | 实例选择页显示"无可用实例" |
| 发送消息时 Bridge 离线 | 返回 503 并在 UI 显示提示 |
| 多会话切换 | 切换 session_key 后消息历史正确 |
| 多用户并发聊天 | 不同 session_key 互不干扰 |

---

## 八、与 Phase 2 的衔接

Phase 3 直接复用 Phase 2 的全部成果，不引入新的数据模型或协议变更：

| Phase 2 成果 | Phase 3 使用方式 |
|-------------|-----------------|
| Bridge WS 协议 + 连接池 | 不变，Phase 3 只做 UI 对接 |
| `chat.send` + 事件回传 | 不变，ChatView 直接调用 |
| `bridge_event_handler.py` | 不变，自动持久化 assistant 消息 |
| `openclaw.json.template` | 部署流程动态渲染，Phase 3 保持 |
| `soul-bridge-plugin` | 不变，Docker 容器挂载 dist/ |
| OpenClaw Gateway WS 协议 | Protocol 3 + `client.id: 'cli'` 不变 |
| `_normalize_session_key` | 不变，自动处理前缀 |

Phase 3 的变更**全部集中在 UI 层和少量后端状态管理**，不触碰已验证的通信链路。

---

## 九、风险与注意事项

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| SSH 部署不稳定（网络/权限） | 部署失败 | 本地 `127.0.0.1` 走同一 SSH 路径，先在本地完整验证 SSH 全流程 |
| OpenClaw 镜像版本更新 | 配置格式变化 | `openclaw.json.template` 固定经过验证的配置格式 |
| Gemini API Key 限额 | 聊天中断 | 前端显示错误信息，引导用户检查 API Key |
| 长时间无消息 Bridge 断线 | 聊天不可用 | WsClient 的 liveness ping + 自动重连已实现 |
| 轮询延迟（2 秒） | 用户体验不佳 | P2 实现 SSE 实时推送 |

---

## 十、里程碑定义

| 里程碑 | 完成标准 | 预计时间 |
|--------|----------|----------|
| **M1: MVP 可用** | 管理员能在 UI 上完成全流程并与 AI 聊天 | P0 完成后 |
| **M2: 体验完善** | 创建向导 + 模型选择器 + 部署进度 + 引导流程 | P0 + P1 完成后 |
| **M3: 生产就绪** | SSE 实时推送 + 远程部署 + 错误诊断 + 自动化测试 | P0 + P1 + P2 完成后 |

---

## 十一、Phase 3 P0 实施总结

### 11.1 已完成的变更

以下是 Phase 3 P0（MVP）阶段实际实施的全部变更：

#### 后端变更

| 文件 | 变更内容 |
|------|----------|
| `soulstore-core/app/services/deploy_service.py` | `generate_openclaw_config()` 同步 Phase 2 验证过的 5 项配置修复：`reload.mode: "off"`、`controlUi` fallback、`baseUrl`（按 provider 自动填充）、`models` 对象数组、`commands` 配置。新增 `PROVIDER_BASE_URLS` 常量。`stop_instance()` 状态改为 `"stopped"` 而非 `"pending"` |
| `soulstore-core/app/api/bridge.py` | Bridge 连接建立时自动将 `deploy_status` 从 `deployed`/`connecting` 推进到 `online`；断连时从 `online` 回退到 `deployed`。修复 `db.get()` 参数类型为 `uuid.UUID` |

#### 前端变更

| 文件 | 变更内容 |
|------|----------|
| `soul-ui/src/components/layout/AppSidebar.vue` | 新增"聊天 💬"菜单入口（位于 OpenClaw 之后），`/chat` 路由映射，`activeKey` 识别 `/chat*` 路径 |
| `soul-ui/src/router/index.ts` | 新增 `/chat` 路由指向 `ChatSelectView.vue` |
| `soul-ui/src/views/chat/ChatSelectView.vue` | **新建**：聊天实例选择页，分"在线实例"/"已部署（离线）"两组展示，卡片点击进入聊天，无实例时引导创建 |
| `soul-ui/src/views/chat/ChatView.vue` | 新增离线横幅（实例离线时显示警告并禁用输入）、"等待回复…"动画指示器（发送后显示，收到 assistant 消息后消失） |
| `soul-ui/src/views/openclaw/OpenClawDetailView.vue` | 部署状态徽章优化：支持 8 种状态的中文标签和颜色映射（未部署/配置中/部署中/已部署/连接中/在线/失败/已停止） |
| `soul-ui/src/views/openclaw/OpenClawListView.vue` | 同步部署状态中文标签和颜色映射 |
| `soul-ui/src/views/DashboardView.vue` | 新增"快速开始"三步引导（无实例时显示）、在线实例快捷聊天列表、"开始聊天"统计卡片入口 |

### 11.2 当前可用的用户流程

```
管理员登录 → Dashboard
  │
  ├── 无实例 → "快速开始"引导
  │     ├── Step 1: 添加 ECS → /ecs/create
  │     ├── Step 2: 创建灵魂 → /souls/create
  │     └── Step 3: 创建实例 → /openclaw/create
  │
  ├── 有在线实例 → Dashboard 直接显示在线实例列表 → 点击"聊天"
  │
  ├── 侧边栏 → 聊天 → /chat → 选择在线实例 → /chat/:instanceId
  │
  └── 侧边栏 → OpenClaw → 列表 → "聊天"按钮 / 详情 → "聊天"按钮
```

### 11.3 P1/P2 任务完成情况

| 优先级 | 任务 | 状态 | 备注 |
|--------|------|------|------|
| P1 | OpenClawCreateView 改为 Stepper 向导 | **已完成** | 3 步向导（基本信息 → 模型配置 → 确认创建），支持"仅创建"和"创建并部署" |
| P1 | 模型提供商选择器（含自定义供应商） | **已完成** | RadioGroup 预设 4 家供应商 + 自定义选项（Provider ID / Base URL / Model ID） |
| P1 | 部署进度可视化（Steps 组件 + 轮询） | **已完成** | NSteps 6 阶段进度条 + 3s 自动轮询 + 失败/停止 Alert |
| P1 | ECS 创建时的前置检查清单 | **已完成** | 4 项检查：SSH 连接 → Docker 安装 → Docker 运行 → 磁盘空间 |
| P1 | 灵魂创建时的模板快速选择 | **已完成** | 分类卡片网格布局，点击选择模板，支持空白创建 |
| P1 | 新用户首次登录引导 | *已有* | Dashboard 快速开始引导已在 P0 实现 |
| P2 | SSE 实时推送替代消息轮询 | → 转入 §12.5 C1 | 需后端新增 SSE 端点，纳入灵魂同步阶段实施 |
| P2 | 聊天 Markdown 增强（代码高亮） | **已完成** | 集成 highlight.js + marked-highlight，VS Code Dark+ 配色 |
| P2 | 多轮对话上下文保持验证 | → 转入 §12.5 C2 | 需 E2E 测试，纳入灵魂同步阶段实施 |
| P2 | 部署失败的诊断信息展示 | **已完成** | 读取 health.error 字段展示，含重试引导 |

### 11.4 P1/P2 实施详情

#### 1. OpenClaw 创建向导（Stepper）

重写 `OpenClawCreateView.vue`，由单页表单改为 3 步向导：

- **Step 1 - 基本信息**：实例名称、ECS 选择（含"去创建"快捷入口）、灵魂绑定
- **Step 2 - 模型配置**：
  - 预设供应商 RadioGroup：Google Gemini / Anthropic Claude / OpenAI / DeepSeek
  - 自定义供应商：输入 Provider ID、Base URL、Model ID
  - 每个预设供应商展示对应模型下拉列表 + API Key 获取链接
- **Step 3 - 确认创建**：NDescriptions 汇总所有配置，支持"仅创建"或"创建并部署"

#### 2. 部署进度可视化

在 `OpenClawDetailView.vue` 新增"部署进度"卡片：

- NSteps 组件展示 6 阶段：待部署 → 生成配置 → 部署容器 → 已部署 → Bridge 连接 → 在线
- 部署/重启操作后自动启动 3s 轮询，状态稳定后停止
- `failed` 状态显示 NAlert 错误信息（从 `health.error` 读取）
- `stopped` 状态显示提示及重新部署引导

#### 3. ECS 前置检查清单

在 `EcsCreateView.vue` 增加前置检查功能：

- 点击"前置检查"按钮先创建 ECS 记录，然后依次执行：
  1. SSH 连接测试（调用 `ecsSshTest`）
  2. Docker 安装检测（`docker --version`）
  3. Docker 运行状态（`docker info`）
  4. 磁盘空间检查（`df -BG /`，要求 >= 1GB）
- 每项显示 pass/fail 标签 + 详细信息
- 全部通过后可直接跳转详情页；也支持跳过检查直接创建

#### 4. 灵魂模板快速选择

重写 `SoulCreateView.vue` 模板选择区域：

- 按 category 分组的卡片网格（NGrid 3 列）
- 每张卡片展示：图标、名称、描述（2 行截断）、标签
- 点击高亮选中并自动填充名称
- 底部"空白创建"虚线卡片
- 保留原有下拉选择作为备选

#### 5. 聊天 Markdown 增强

在 `ChatView.vue` 集成代码高亮：

- 安装 `marked-highlight` 扩展
- 使用 `highlight.js` 进行语法高亮，优先按语言标记匹配，回退 auto-detect
- 自定义 VS Code Dark+ 风格 token 颜色（keyword / string / comment / function 等）
- 优化 `<pre><code>` 样式：圆角、内边距、字号

### 11.5 Phase 3 验证测试指南

> 以下测试覆盖 Phase 3 全部 P0 + P1/P2 已完成功能。建议按顺序执行，前置依赖不满足时跳过对应项。

#### 前置条件

| # | 条件 | 确认方式 |
|---|------|----------|
| 0-1 | Core 后端运行中 | `curl http://localhost:8000/docs` 能打开 Swagger |
| 0-2 | PostgreSQL 运行中 | Core 启动日志无 DB 连接错误 |
| 0-3 | Soul-UI dev server 运行中 | 浏览器打开 `http://localhost:5173` 看到登录页 |
| 0-4 | 至少一台可 SSH 的机器（本机或远程） | `ssh user@host` 能登录 |
| 0-5 | 目标机器已安装 Docker 且 daemon 运行中 | `docker info` 无报错 |

---

#### 测试 A：全链路冒烟测试（E2E Happy Path）

> 目标：走通从登录到聊天的全部流程，验证所有页面串联正常。

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| A1 | 浏览器打开 `/login`，输入管理员账号密码登录 | 跳转 Dashboard `/` | ☐ |
| A2 | Dashboard 无实例时，出现"快速开始"三步引导卡片 | 显示 Step 1/2/3 | ☐ |
| A3 | 点击 Step 1 "添加 ECS"，跳转 `/ecs/create` | ECS 创建页加载正常 | ☐ |
| A4 | 填写 ECS 名称 + SSH 信息，点击"前置检查" | 依次显示 4 项检查结果（SSH/Docker/Docker Running/磁盘） | ☐ |
| A5 | 全部 pass → 点击"查看详情"进入 ECS 详情页 | 基本信息、SSH 信息正确展示 | ☐ |
| A6 | 侧边栏 → 灵魂 → 创建灵魂 `/souls/create` | 模板卡片网格加载（或"暂无模板"） | ☐ |
| A7 | 选择一个模板（或空白创建），填写名称，点击"创建" | 跳转灵魂详情页，字段内容正确 | ☐ |
| A8 | 侧边栏 → OpenClaw → 创建实例 `/openclaw/create` | 3 步 Stepper 显示，当前在 Step 1 | ☐ |
| A9 | Step 1：填写名称，选择刚创建的 ECS，选择灵魂，点"下一步" | 进入 Step 2 模型配置 | ☐ |
| A10 | Step 2：选择 Google Gemini，选择模型，填 API Key，点"下一步" | 进入 Step 3 确认页 | ☐ |
| A11 | Step 3：确认信息汇总正确，点"创建并部署" | 提示"创建并部署成功"，跳转详情页 | ☐ |
| A12 | 详情页：部署进度条从"待部署"向右推进 | Steps 组件状态自动刷新（3s 轮询） | ☐ |
| A13 | 等待部署完成，进度条到达"在线" | NSteps 全部完成，状态标签显示"在线" | ☐ |
| A14 | 点击详情页"聊天"按钮 | 跳转 `/chat/:instanceId`，聊天页加载 | ☐ |
| A15 | 发送一条消息"你好" | 消息气泡出现在右侧，出现"等待回复…"动画 | ☐ |
| A16 | 等待 AI 回复 | 左侧灰色气泡出现回复内容，"等待回复…"消失 | ☐ |

---

#### 测试 B：OpenClaw Stepper 向导验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| B1 | Step 1 不填名称，点"下一步" | 按钮置灰，无法进入 Step 2 | ☐ |
| B2 | Step 1 不选 ECS，点"下一步" | 按钮置灰 | ☐ |
| B3 | 无 ECS 时，ECS 下拉旁出现"去创建"链接 | 点击跳转 `/ecs/create` | ☐ |
| B4 | 无灵魂时，灵魂下拉旁出现"去创建"链接 | 点击跳转 `/souls/create` | ☐ |
| B5 | Step 2 切换不同供应商（Google → Anthropic → OpenAI → DeepSeek） | 模型下拉列表跟随切换，默认选中第一个 | ☐ |
| B6 | Step 2 选择"自定义" | 出现 Provider ID / Base URL / Model ID 三个输入框 | ☐ |
| B7 | 自定义模式下不填 Provider ID 或 Model ID | "下一步"按钮置灰 | ☐ |
| B8 | 自定义填完后进 Step 3 | 确认页显示自定义 provider 和 model 名称 | ☐ |
| B9 | Step 3 点"上一步" | 回到 Step 2，之前填写的内容保留 | ☐ |
| B10 | Step 3 点"仅创建" | 实例创建成功，跳转详情页，`deploy_status` 为 `pending` | ☐ |

---

#### 测试 C：部署进度可视化验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| C1 | 实例 `deploy_status = pending`，查看详情页 | Steps 组件第 1 步高亮，无轮询 | ☐ |
| C2 | 点击"部署"按钮 | Steps 依次推进，自动 3s 轮询 | ☐ |
| C3 | 部署成功，status 到 `online` | Steps 全部完成（finish 状态），轮询停止 | ☐ |
| C4 | 模拟部署失败（如 SSH 密码错误） | Steps 显示 error 状态，NAlert 红色框展示错误信息 | ☐ |
| C5 | 失败后点"部署"重试 | Steps 重新开始推进 | ☐ |
| C6 | 点击"停止"按钮 | NAlert 黄色框提示"已停止"，Steps 回到起始位 | ☐ |
| C7 | 停止后点"重启" | 部署重新触发，轮询启动 | ☐ |

---

#### 测试 D：ECS 前置检查验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| D1 | 填写正确 SSH 信息，点"前置检查" | 4 项全部显示"通过" + 绿色标签 | ☐ |
| D2 | 填写错误 SSH 密码，点"前置检查" | SSH 连接显示"失败"，后续 3 项显示"SSH 连接失败，无法检测" | ☐ |
| D3 | SSH 正确但目标机器无 Docker | SSH 通过，Docker 安装显示"失败: Docker 未安装" | ☐ |
| D4 | 全部通过后，出现"查看详情"按钮 | 点击进入已创建的 ECS 详情页 | ☐ |
| D5 | 不做检查，直接点"直接创建" | ECS 创建成功，跳转详情页 | ☐ |
| D6 | 认证方式下拉切换 password ↔ key | 输入框跟随切换（密码框出现/消失） | ☐ |

---

#### 测试 E：灵魂模板快速选择验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| E1 | 有模板数据时，卡片按分类分组显示 | 每组显示分类标题 + 模板卡片网格 | ☐ |
| E2 | 点击某模板卡片 | 卡片蓝色高亮，名称自动填充到"灵魂名称"输入框 | ☐ |
| E3 | 切换选择另一模板 | 前一个取消高亮，新的高亮 | ☐ |
| E4 | 点击"空白创建"卡片 | 所有模板取消高亮，"空白创建"高亮，名称不清空 | ☐ |
| E5 | 模板卡片上显示 icon、name、description（截断 2 行）、tags（最多 3 个） | 内容符合对应模板数据 | ☐ |
| E6 | 无模板数据时 | 显示"暂无模板"，下方仍有"空白创建"卡片 | ☐ |
| E7 | 下拉选择与卡片选择联动 | 下拉选中后，对应卡片也高亮 | ☐ |

---

#### 测试 F：聊天 Markdown 与代码高亮验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| F1 | 发送消息引导 AI 回复包含代码块（如："写一段 Python hello world"） | AI 回复中代码块有深色背景 + 语法着色 | ☐ |
| F2 | 验证不同语言高亮：Python、JavaScript、Go、SQL | 关键字 / 字符串 / 注释颜色区分明显 | ☐ |
| F3 | AI 回复包含行内 `code` | 行内代码有浅色背景和圆角 | ☐ |
| F4 | AI 回复包含 Markdown 列表、加粗、标题 | 排版正确，不显示原始 Markdown 标记 | ☐ |
| F5 | 无语言标记的代码块（\`\`\` 无语言） | 自动检测高亮 (auto-detect) | ☐ |

---

#### 测试 G：Dashboard 与导航验证

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| G1 | 无 OpenClaw 实例时访问 Dashboard | 显示"快速开始"三步引导 | ☐ |
| G2 | 有在线实例时访问 Dashboard | 显示在线实例列表，每项有"聊天"入口 | ☐ |
| G3 | 侧边栏"聊天"菜单正确高亮 | 访问 `/chat` 或 `/chat/:id` 时"聊天"菜单项高亮 | ☐ |
| G4 | `/chat` 页面列出在线 / 离线分组 | 在线实例可点击进入聊天，离线实例显示状态和"查看详情" | ☐ |
| G5 | 聊天页实例离线时 | 黄色横幅"实例离线"，输入框和发送按钮禁用 | ☐ |
| G6 | 聊天页"等待回复…"指示器 | 发送消息后出现脉冲圆点 + 文字，收到回复后消失 | ☐ |
| G7 | 会话侧边栏新建 / 切换会话 | 新建后消息列表清空；切换后加载对应会话消息 | ☐ |

---

#### 测试 H：部署状态标签一致性

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| H1 | 检查 OpenClaw 列表页所有实例的状态标签 | 颜色和中文标签与详情页一致 | ☐ |
| H2 | 8 种状态对应关系 | pending→未部署(默认) / configuring→配置中(黄) / deploying→部署中(黄) / deployed→已部署(蓝) / connecting→连接中(蓝) / online→在线(绿) / failed→失败(红) / stopped→已停止(默认) | ☐ |

---

#### 测试 I：异常与边界场景

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| I1 | Core 后端未启动时操作 UI | API 请求失败，显示友好错误提示而非白屏 | ☐ |
| I2 | 创建 OpenClaw 实例时选择一个已被占用的 ECS | 后端返回错误，前端显示错误信息 | ☐ |
| I3 | 部署时 ECS 的 SSH 密码已过期 | 部署失败，详情页展示诊断错误信息 | ☐ |
| I4 | 聊天时 Bridge 断连（手动停止容器） | 重新加载后离线横幅出现，输入禁用 | ☐ |
| I5 | 删除一个正在运行的 OpenClaw 实例 | 确认弹窗 → 确认后删除成功，跳转列表 | ☐ |
| I6 | 快速连续点击"部署"按钮 | 按钮 loading 状态防重复提交，不触发多次部署 | ☐ |
| I7 | API Key 为空时创建实例 | 创建成功（API Key 可选），部署时模型调用可能失败，应有诊断信息 | ☐ |

---

#### 验证结果汇总模板

```
Phase 3 验证日期: ____-__-__
验证人: __________
Core 版本: __________
UI 版本: __________

测试 A (E2E):          __/16 通过
测试 B (Stepper):      __/10 通过
测试 C (部署进度):      __/7  通过
测试 D (ECS 检查):      __/6  通过
测试 E (灵魂模板):      __/7  通过
测试 F (Markdown):      __/5  通过
测试 G (导航):          __/7  通过
测试 H (状态标签):      __/2  通过
测试 I (异常):          __/7  通过

总计:                   __/67 通过

未通过项及说明:
  - [ ] ...
```

---

## 十二、Phase 3 之后：灵魂同步（Soul Sync）

### 12.1 Phase 3 交付后的断裂点

Phase 3 完成后，用户可以：
- 创建灵魂，编辑 persona / identity / tools 等配置
- 创建 OpenClaw 实例时**选择绑定**一个灵魂
- 部署实例并与 AI 聊天

**但灵魂的绑定只是数据库层面的一条关联记录**——Soul 的实际内容（persona、identity、tools、agents、bootstrap 等）**从未被写入** OpenClaw 的 workspace 目录。OpenClaw 容器里的 `AGENTS.md`、`BOOTSTRAP.md` 等是其自动生成的默认内容，和 Core 中精心编辑的灵魂配置**毫无关系**。

换句话说：Phase 3 的 AI 聊天用的是 OpenClaw 的默认人格，不是用户在 Core 里配置的灵魂。

### 12.2 已有组件盘点

灵魂同步的基础设施**已经大部分就绪**，只是没有串联起来：

```
已实现（但未接通）                           断裂点
─────────────────                           ─────────
Core 灵魂 CRUD + 版本管理                    ──┐
Core 同步 API (/sync/status, pull, push)    ──┤
soul-agent CLI (pull/push/sync)             ──┤  没有触发机制
OpenClaw 适配器 (Soul ↔ .md 文件映射)        ──┤  把它们串起来
Possession 绑定 (soul_id ↔ shell_id)        ──┤
Shell 文件 API (proxy 到 soul-agent)         ──┘
```

**映射关系**（`soul-agent/soul_agent/adapter/openclaw.py` 已实现）:

| Soul 字段 | OpenClaw workspace 文件 |
|-----------|------------------------|
| `soul` | `SOUL.md` |
| `identity` | `IDENTITY.md` |
| `user` | `USER.md` |
| `agents` | `AGENTS.md` |
| `bootstrap` | `BOOTSTRAP.md` |
| `tools` | `TOOLS.md` |
| `heartbeat` | `HEARTBEAT.md` |
| `memory` | `MEMORY.md` |

### 12.3 灵魂同步的三个时机

```
时机 1: 首次部署                时机 2: 手动/自动同步            时机 3: Core 变更推送
┌─────────────────┐           ┌─────────────────┐           ┌─────────────────┐
│ 部署 OpenClaw 时 │           │ soul-agent 运行  │           │ 用户在 UI 编辑   │
│ 如果绑定了 Soul  │           │ 在 Shell 上，   │           │ 灵魂后，Core     │
│ → 将 Soul 内容   │           │ 定期或按需同步   │           │ 主动推送变更到   │
│   写入 workspace │           │ Core ↔ 本地文件  │           │ 所有绑定的 Shell │
└─────────────────┘           └─────────────────┘           └─────────────────┘
```

#### 时机 1：部署时注入灵魂（Deploy-time Seed）

**触发点**: `deploy_service.py` 执行部署流程

**流程**:
```
deploy_instance()
  ├── 生成 openclaw.json 配置
  ├── 检查 instance.soul_id 是否存在
  │     ├── 有 → 从数据库读取 Soul 内容
  │     │       → 通过 SSH 将 8 个 .md 文件写入 workspace 目录
  │     │       → 然后 docker compose up
  │     └── 无 → 直接 docker compose up（使用 OpenClaw 默认人格）
  └── 更新 deploy_status
```

**实现方式**: SSH 执行 `cat > /path/to/workspace/AGENTS.md << 'EOF' ... EOF` 写入每个文件，在 `docker compose up` **之前**完成。

**优先级**: **P0** — 这是最小可用的灵魂同步，无需 soul-agent 介入。

#### 时机 2：soul-agent 持续同步（Runtime Sync）

**目的**: 部署后，灵魂在 Core 侧被编辑，变更需要同步到运行中的 Shell。

**方案 A — soul-agent 作为 Docker sidecar**:

```yaml
# docker-compose.yml (OpenClaw 实例部署模板)
services:
  openclaw-gateway:
    image: ghcr.io/openclaw/openclaw:latest
    volumes:
      - ./workspace:/home/node/.openclaw/workspace

  soul-agent:
    image: soulstore/soul-agent:latest
    environment:
      - CORE_URL=http://host.docker.internal:8000
      - SHELL_ID=${SHELL_ID}
      - API_KEY=${SOUL_AGENT_API_KEY}
    volumes:
      - ./workspace:/workspace    # 共享 workspace
    command: soul-agent sync --watch --path /workspace --adapter openclaw
```

soul-agent 以 sidecar 容器运行，共享 OpenClaw 的 workspace volume，定期执行 pull 同步。

**方案 B — soul-agent 内嵌到 bridge-plugin**:

在 `soul-bridge-plugin` 中增加灵魂同步能力：当 Core 通过 Bridge WS 发送 `soul.sync` 指令时，plugin 将内容直接写入本地 workspace 文件。

```
Core 编辑灵魂 → Core 调用 bridge_pool.send_to_instance() → 
  bridge-plugin 收到 soul.sync 帧 → 写入 workspace/*.md →
  OpenClaw 热加载新配置
```

**方案对比**:

| | 方案 A: sidecar | 方案 B: bridge-plugin |
|---|---|---|
| 复用现有代码 | ✅ soul-agent 已实现 | ❌ 需在 plugin 中重新实现写文件逻辑 |
| 架构复杂度 | 中（多一个容器） | 低（复用已有 WS 通道） |
| 双向同步 | ✅ pull + push 都支持 | 仅 Core→Shell 单向 |
| 离线同步 | ✅ soul-agent 有本地缓存 | ❌ 依赖 bridge 在线 |
| 推荐 | **首选**（更通用） | 作为补充（实时推送） |

**优先级**: P1（方案 A）+ P2（方案 B 作为增强）

#### 时机 3：Core 主动推送（Push on Edit）

**触发点**: 用户在 Soul-UI 中编辑灵魂并保存。

**流程**:
```
用户编辑灵魂 → PUT /api/v1/souls/:id
  → soul_service.update_soul()
  → 查询 possessions: 哪些 Shell 绑定了这个 Soul？
  → 对每个在线 Shell:
      方案 A: 不做任何事，等 soul-agent sidecar 下次 pull 自动发现
      方案 B: 通过 bridge WS 发送 soul.sync 帧，立即推送
```

**优先级**: P2

### 12.4 灵魂同步开发任务

| # | 任务 | 说明 | 涉及文件 | 优先级 |
|---|------|------|----------|--------|
| S1 | 部署时注入灵魂 | deploy 流程中 SSH 写入 .md 文件 | `deploy_service.py` | P0 |
| S2 | 重新部署时更新灵魂 | restart/redeploy 时重新写入最新 Soul 内容 | `deploy_service.py` | P0 |
| S3 | soul-agent Docker 镜像 | 打包 soul-agent 为 Docker 镜像 | `soul-agent/Dockerfile` | P1 |
| S4 | 部署模板增加 sidecar | docker-compose 模板增加 soul-agent 容器 | `deploy_service.py` 模板 | P1 |
| S5 | soul-agent `sync --watch` | 实现 watch 模式，定期 pull 检查更新 | `soul_agent/sync/sync_engine.py` | P1 |
| S6 | Possession 绑定触发首次同步 | `bind()` 后对已部署的 Shell 立即推送 Soul 内容 | `possession_service.py` | P1 |
| S7 | UI 灵魂同步状态展示 | Shell 详情页显示灵魂同步版本和状态 | `OpenClawDetailView.vue` | P1 |
| S8 | Bridge soul.sync 协议 | bridge-plugin 支持接收 soul.sync 帧写入文件 | `soul-bridge-plugin` | P2 |
| S9 | Core 编辑后主动推送 | Soul 更新时通过 bridge 推送到在线 Shell | `soul_service.py` | P2 |
| S10 | 灵魂版本冲突处理 | Shell 本地修改 vs Core 修改的合并策略 | `sync_engine.py` | P2 |

### 12.5 Phase 3 遗留的聊天增强任务

以下两项 Phase 3 P2 任务未在 Phase 3 阶段完成，纳入灵魂同步阶段一并实施：

| # | 任务 | 说明 | 涉及文件 | 优先级 | 原归属 |
|---|------|------|----------|--------|--------|
| C1 | SSE 实时推送替代消息轮询 | 后端新增 SSE 端点，前端订阅流式事件替代 2s 定时轮询，降低延迟和服务器负载 | 后端: `chat_router.py` 新增 `GET /api/v1/chat/{instance_id}/stream`；前端: `ChatView.vue` 用 `EventSource` 替代 `setInterval` | P1 | Phase 3 P2 |
| C2 | 多轮对话上下文保持验证 | E2E 验证：同一 session_key 下多轮对话的上下文连贯性（AI 能正确引用前文） | 需 E2E 测试脚本或手动验证流程 | P1 | Phase 3 P2 |

**SSE 实施要点**：

```
当前架构（轮询）:
  ChatView.vue  ──2s interval──→  GET /chat/messages?after_id=xxx  ──→ 响应 JSON

SSE 架构:
  ChatView.vue  ──EventSource──→  GET /chat/{instance_id}/stream?session_key=xxx
                                    ←── event: message  data: {...}
                                    ←── event: message  data: {...}
                                    ←── (keep-alive)
```

后端 SSE 端点设计：
1. 接受 `instance_id` + `session_key` + `last_id` 参数
2. 使用 `StreamingResponse` 持续推送新消息
3. 内部通过 Redis pub/sub 或内存队列监听新消息写入
4. 保留轮询 API 作为 fallback（SSE 连接断开时自动降级）

**多轮对话验证要点**：
1. 验证 `session_key` 在多次 `sendChatMessage` 中被正确传递
2. 验证 OpenClaw 收到的消息包含完整历史上下文
3. 验证 AI 回复中能正确引用 3 轮以上的前文内容
4. 验证新建会话后上下文隔离（不混入旧会话内容）

### 12.6 目标状态

灵魂同步完成后的完整链路：

```
用户在 UI 创建灵魂 → 编辑 persona/identity/tools
         ↓
创建 OpenClaw 实例 → 绑定灵魂
         ↓
点击部署 → SSH 写入灵魂内容到 workspace → docker compose up
         ↓
OpenClaw 启动 → 读取 workspace 中的 AGENTS.md 等 → AI 使用灵魂配置的人格回复
         ↓
用户在 UI 聊天 → AI 以灵魂定义的身份、能力、工具来响应
         ↓
用户编辑灵魂 → soul-agent sidecar 自动 pull 更新 → OpenClaw 热加载 → AI 人格实时变化
```

这是 SoulStore 的核心价值闭环：**灵魂定义在 Core，体现在 Shell，更新在 UI，生效在 AI**。

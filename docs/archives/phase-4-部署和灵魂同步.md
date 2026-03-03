# Phase 4：部署配置化与灵魂同步

> 前置：Phase 3 完成了 User → ECS → Soul → OpenClaw 的全链路创建、部署和聊天。
> Phase 4 目标：让 Soul 真正注入到 OpenClaw 实例中，使 AI 具有人格；同时完善部署配置、丰富初始数据。

---

## 一、Phase 4 需求总览

| # | 需求 | 优先级 | 来源 |
|---|------|--------|------|
| D1 | 环境变量配置化，输出 `.env.example` | P0 | 新增 |
| D2 | 灵魂同步：部署时注入 Soul 内容到 workspace | P0 | Phase 3 §12 S1 |
| D3 | 灵魂同步：重新部署时更新 Soul 内容 | P0 | Phase 3 §12 S2 |
| D4 | openclaw.json 只读挂载，仅 Core 可修改 | P1 | 新增 |
| D5 | 丰富灵魂模板初始数据（6+ 个角色） | P1 | 新增 |
| D6 | Soul 编辑后触发同步到已部署实例 | P1 | Phase 3 §12 S6/S9 |
| F1 | 遗留：SSE 实时推送替代消息轮询 | P2 | Phase 3 §12.5 C1 |
| F2 | 遗留：多轮对话上下文保持验证 | P2 | Phase 3 §12.5 C2 |
| F3 | 遗留：Model Provider 配置 API | P2 | Phase 3 未实现 |

**Phase 5 前瞻（本文档 §13 详细讨论）：**

| # | 需求 | 优先级 | 说明 |
|---|------|--------|------|
| S1-S2 | soul-agent sidecar 持续同步 | P0 | Phase 3 §12 方案 A，持续守护 workspace |
| S3-S4 | 反向同步：Shell → Core（MEMORY.md 等） | P0 | AI 运行时修改回写 Core，防止重部署丢失 |
| S5-S8 | 同步策略、冲突处理、审核 UI | P1 | 可配置 always/confirm/never + diff 审核 |
| S9-S10 | Bridge `soul.sync` 实时推送 | P2 | Phase 3 §12 方案 B，秒级推送补充 |

---

## 二、D1：环境变量配置化

### 目标
将所有可配置项从代码硬编码提取到环境变量，输出 `.env.example` 供部署参考。

### 配置项清单

```bash
# ─── 数据库 ───
SOULSTORE_DATABASE_URL=postgresql+asyncpg://soulstore:soulstore_dev@localhost:5432/soulstore

# ─── JWT 认证 ───
SOULSTORE_JWT_SECRET=dev-secret-change-in-production
SOULSTORE_JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
SOULSTORE_JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# ─── 超级管理员 ───
SOULSTORE_SUPERADMIN_USERNAME=admin
SOULSTORE_SUPERADMIN_PASSWORD=admin123

# ─── SSH 凭证加密 ───
SOULSTORE_ECS_CREDENTIAL_ENCRYPTION_KEY=

# ─── Bridge 连接 ───
# 本地 Docker Desktop 使用 host.docker.internal
SOULSTORE_BRIDGE_WS_URL=ws://host.docker.internal:8000/api/v1/bridge/ws
# 远程 ECS 公网地址。切换逻辑：部署时若 ECS 的 ssh_host 为远程（非 localhost/127.0.0.1/::1/host.docker.internal）
# 且本变量已配置，则 openclaw.json 自动使用本地址；否则使用 BRIDGE_WS_URL
SOULSTORE_BRIDGE_WS_URL_PUBLIC=

# ─── 插件目录 ───
# soul-bridge-plugin 构建产物 (dist/) 的本地路径
SOULSTORE_PLUGIN_DIR=/path/to/soul-bridge-plugin/dist
```

### 实施
- 在项目根目录创建 `.env.example`，带完整注释
- `.gitignore` 中忽略 `.env`（保留 `.env.example`）

---

## 三、D2 + D3：灵魂同步（Soul Sync）

### 3.1 核心流程

```
部署请求
  ↓
deploy_instance()
  ├── 1. generate_openclaw_config()      → openclaw.json
  ├── 2. _inject_soul_to_workspace()     → workspace/*.md  ← 新增
  ├── 3. SSH 创建目录 + 写入配置和灵魂文件
  ├── 4. chown 1000:1000
  ├── 5. generate_compose()              → docker-compose.yml
  └── 6. docker compose up -d
```

### 3.2 Soul → 文件映射

| Soul 字段 | 目标文件 | OpenClaw 用途 |
|-----------|----------|--------------|
| `soul` | `SOUL.md` | 灵魂核心定义 |
| `identity` | `IDENTITY.md` | 身份/人格描述 |
| `user` | `USER.md` | 用户说明 |
| `agents` | `AGENTS.md` | Agent 配置 |
| `bootstrap` | `BOOTSTRAP.md` | 启动行为 |
| `tools` | `TOOLS.md` | 工具列表 |
| `heartbeat` | `HEARTBEAT.md` | 定时任务 |
| `memory` | `MEMORY.md` | 记忆 |

### 3.3 实现方案

**`deploy_service.py` 新增 `_inject_soul_to_workspace()`：**

```python
async def _inject_soul_to_workspace(db, instance, base_dir):
    """将 Soul 内容写入实例的 workspace 目录。"""
    if not instance.soul_id:
        return
    soul = await soul_service.get_soul(db, instance.soul_id)
    if not soul:
        return

    FIELD_FILE_MAP = {
        "soul": "SOUL.md",
        "identity": "IDENTITY.md",
        "user": "USER.md",
        "agents": "AGENTS.md",
        "bootstrap": "BOOTSTRAP.md",
        "tools": "TOOLS.md",
        "heartbeat": "HEARTBEAT.md",
        "memory": "MEMORY.md",
    }

    workspace = f"{base_dir}/{instance.id}/workspace"
    for field, filename in FIELD_FILE_MAP.items():
        content = getattr(soul, field, "") or ""
        if content.strip():
            # SSH 写入文件
            write_cmd = f"cat > {workspace}/{filename} << 'EOFSOUL'\n{content}\nEOFSOUL"
            await ssh_service.execute_command(db, instance.ecs_id, write_cmd, timeout=10)
```

### 3.4 重新部署时更新（D3）

`deploy_instance()` 每次调用都执行 `_inject_soul_to_workspace()`，覆盖旧文件。

---

## 四、D4：openclaw.json 只读挂载

### 目标
防止 OpenClaw 容器内部修改 `openclaw.json`，所有配置变更必须通过 Core。

### 实现
修改 `generate_compose()` 中的 volume 挂载：

```yaml
volumes:
  - {base_dir}/{inst_id}/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
  - {base_dir}/{inst_id}/workspace:/home/node/.openclaw/workspace
```

**关键变化**：
- config 目录挂载改为**单文件只读挂载**（`:ro`）
- workspace 保持读写（AI 需要写入工作文件）
- 容器内 OpenClaw 可读取配置但不可修改

---

## 五、D5：丰富灵魂模板初始数据

### 模板角色列表

| # | 角色 | category | icon | 特点 |
|---|------|----------|------|------|
| 1 | 产品经理 | business | 📋 | 需求分析、产品规划、用户故事 |
| 2 | 软件工程师 | engineering | 💻 | 代码实现、架构设计、Code Review |
| 3 | 测试工程师 | engineering | 🧪 | 测试方案、用例设计、Bug 分析 |
| 4 | 公司 CEO | business | 👔 | 战略决策、团队管理、商业分析 |
| 5 | 财务专家 | business | 📊 | 财务分析、预算管理、合规建议 |
| 6 | 市场营销经理 | business | 📣 | 营销策略、内容创作、品牌建设 |
| 7 | 数据分析师 | engineering | 📈 | 数据挖掘、可视化、统计分析 |
| 8 | UI/UX 设计师 | creative | 🎨 | 界面设计、用户体验、设计系统 |

### 每个模板包含
- `soul`：角色核心定义（专业领域、工作目标）
- `identity`：性格、语言风格、沟通方式
- `user`：适用用户描述
- `agents`：Agent 配置（主 Agent + 可选子 Agent）
- `bootstrap`：首次对话的自我介绍和引导
- `tools`：角色常用工具配置
- `heartbeat`：定时检查提醒

---

## 六、D6：Soul 编辑触发同步

### 流程

```
UI 编辑 Soul → PUT /souls/{id}
  ↓
soul_service.update_soul()
  ↓
查找绑定此 Soul 的所有在线 OpenClaw 实例
  ↓
对每个实例：SSH 写入更新的 .md 文件到 workspace
  ↓
OpenClaw 自动检测 workspace 文件变化并重载
```

### 实现
- `soul_service.update_soul()` 结尾添加同步逻辑
- 新增 `deploy_service.sync_soul_to_instances()` 函数
- 仅同步到 `deploy_status == 'online'` 的实例

---

## 七、F1：SSE 实时推送（P2 遗留）

> 转入 Phase 5 实施。Phase 4 保持 polling 方案。

### 方案概要
- 新增 `GET /chat/{instance_id}/stream?session_key=xxx` SSE 端点
- 后端：`StreamingResponse` + 内存队列（或 Redis pub/sub）
- 前端：`EventSource` 替代 `setInterval` 轮询
- 保留 polling 作为 SSE 断连后的 fallback

---

## 八、F2：多轮对话上下文验证（P2 遗留）

> 转入 Phase 5 实施。

### 验证要点
- 同一 `session_key` 下多轮消息上下文连贯
- AI 可引用 3+ 轮前的对话内容
- 新 session 不继承旧 session 上下文

---

## 九、F3：Model Provider 配置 API（P2 遗留）

> 转入 Phase 5 实施。

### 概要
- `GET /api/v1/config/model-providers` 返回所有预设供应商及模型列表
- 前端从 API 获取而非硬编码 `providerPresets`

---

## 十、Phase 1~3 其他遗留项

### 已知待改进

| # | 项目 | 来源 | 建议阶段 |
|---|------|------|----------|
| L1 | Soul 版本对比 UI（diff 展示） | Phase 1 | Phase 5 |
| L2 | ECS 资源监控（CPU/内存/磁盘） | Phase 2 | Phase 5 |
| L3 | OpenClaw 实例批量管理（批量停止/重启） | Phase 3 | Phase 5 |
| L4 | 用户权限细粒度控制（RBAC） | Phase 1 | Phase 5 |
| L5 | 组织多租户隔离完善 | Phase 1 | Phase 5 |
| L6 | 容器资源限制（CPU/内存 limits） | Phase 3 | Phase 4 ✓ |
| L7 | 部署日志持久化 | Phase 3 | Phase 5 |
| L8 | Soul 导入/导出格式标准化 | Phase 1 | Phase 5 |

### Phase 4 顺带完成
- **L6**：在 `generate_compose()` 中为容器添加 `deploy.resources.limits`

---

## 十一、Phase 4 实施计划

### P0（必须完成）
1. `.env.example` 环境变量配置文件
2. `_inject_soul_to_workspace()` 部署时注入灵魂
3. 重新部署时自动更新灵魂文件

### P1（本期完成）
4. `openclaw.json` 只读挂载
5. 8 个丰富灵魂模板初始数据
6. Soul 编辑后触发同步到在线实例
7. 容器资源限制（CPU/内存）

### P2（转入 Phase 5）
8. SSE 实时推送
9. 多轮对话上下文验证
10. Model Provider 配置 API

### Phase 5 核心（详见 §13）
11. soul-agent sidecar 持续同步
12. 反向同步 Shell → Core（MEMORY.md 自动回写）
13. 同步策略配置 + 冲突处理 + UI 审核

---

## 十二、验收标准

1. **Soul Sync**：创建带灵魂的实例 → 部署 → 聊天 → AI 按灵魂人格回复
2. **重新部署**：修改 Soul → 重新部署 → AI 人格同步更新
3. **编辑同步**：编辑 Soul → 在线实例 workspace 文件自动更新
4. **只读配置**：容器内无法修改 `openclaw.json`
5. **模板创建**：从 8 个模板中选择创建 Soul → 内容自动填充
6. **环境配置**：通过 `.env` 文件启动 Core，不修改代码

---

## 十三、Phase 4 同步能力边界与 Phase 5 规划

### 13.1 Phase 4 实现 vs 完整同步能力

Phase 4 实现的是**单向、触发式**的同步——每当 Core 侧发生明确动作（部署/编辑保存），通过 SSH 将文件写入 workspace。这覆盖了最基本的场景，但存在两个显著缺口：

| 缺口 | 说明 | 影响 |
|------|------|------|
| **无持续同步守护** | 没有 soul-agent sidecar 进程持续监听 Core 变更 | SSH 写入是瞬时的，若写入失败或容器重启后文件丢失，没有自愈机制 |
| **无反向同步（Shell → Core）** | AI 在运行时修改 workspace 文件（如 MEMORY.md），变更不会回写 Core | Core 侧的 Soul 数据与实际运行状态逐渐偏离，重新部署会覆盖运行时积累的内容 |

```
Phase 4 覆盖:        Core ──SSH 推送──→ Shell workspace
Phase 5 补全:        Core ←──反向同步──→ Shell workspace
                           ↑  soul-agent 持续守护  ↑
```

### 13.2 soul-agent Sidecar 持续同步（Phase 5 — P0）

> 对应 Phase 3 §12 方案 A

#### 需求定义

soul-agent 作为 Docker sidecar 容器，与 OpenClaw 共享 workspace volume，持续保证 Core 灵魂数据与 workspace 文件的一致性。

#### 核心职责

```
┌──────────────────────────────────────────────────────────────┐
│  Docker Compose (单个 OpenClaw 实例)                         │
│                                                              │
│  ┌─────────────┐     shared volume      ┌────────────────┐  │
│  │  OpenClaw    │ ←─── workspace/*.md ──→│  soul-agent    │  │
│  │  Gateway     │                        │  (sidecar)     │  │
│  └─────────────┘                        └───────┬────────┘  │
│                                                  │           │
└──────────────────────────────────────────────────┼───────────┘
                                                   │
                                    HTTP/WS        │
                                                   ▼
                                             ┌──────────┐
                                             │   Core   │
                                             │  (API)   │
                                             └──────────┘
```

#### 工作模式

1. **启动同步（pull）**：容器启动时从 Core 拉取最新 Soul，写入 workspace
2. **定期轮询（pull）**：每 N 秒（默认 30s）检查 Core 侧 Soul 版本号，有更新则拉取
3. **文件监听（push）**：通过 `inotify/fswatch` 监听 workspace 文件变化，检测到变更后推送回 Core
4. **冲突处理**：版本号对比，Core 版本更高则覆盖本地，本地版本更新则推送（详见 13.4）

#### docker-compose 模板变更

```yaml
services:
  openclaw-{inst_short}:
    image: ghcr.io/openclaw/openclaw:latest
    volumes:
      - {base_dir}/{inst_id}/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
      - {base_dir}/{inst_id}/workspace:/home/node/.openclaw/workspace
      - {plugin_dir}:/app/plugins/soul-bridge:ro

  soul-agent-{inst_short}:
    image: soulstore/soul-agent:latest
    restart: unless-stopped
    environment:
      SOULSTORE_CORE_URL: http://host.docker.internal:8000
      SOULSTORE_SHELL_ID: {inst_id}
      SOULSTORE_SOUL_ID: {soul_id}
      SOULSTORE_API_KEY: {soul_agent_token}
      SOULSTORE_SYNC_INTERVAL: "30"
    volumes:
      - {base_dir}/{inst_id}/workspace:/workspace
    command: ["soul-agent", "sync", "--watch", "--path", "/workspace", "--adapter", "openclaw"]
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 256M
```

#### Core 侧需要新增的 API

| 方法 | 端点 | 用途 |
|------|------|------|
| GET | `/api/v1/sync/{soul_id}/version` | 返回 Soul 当前版本号 |
| GET | `/api/v1/sync/{soul_id}/pull` | 拉取 Soul 完整内容（带版本号） |
| POST | `/api/v1/sync/{soul_id}/push` | 推送 workspace 变更回 Core |
| POST | `/api/v1/sync/{soul_id}/heartbeat` | soul-agent 心跳上报 |

#### 实施要点

- soul-agent Docker 镜像需构建并发布（`soulstore/soul-agent:latest`）
- `deploy_service.generate_compose()` 增加 sidecar 服务块
- 新增 soul-agent 认证 token 生成和管理
- sidecar 资源消耗低（0.5 CPU / 256M），不显著增加 ECS 负担

---

### 13.3 反向同步：Shell → Core（Phase 5 — P0）

#### 场景分析

这是目前缺失的最关键场景。当 Soul 被注入到 OpenClaw 实例后，AI 在与用户交互过程中会**主动修改 workspace 文件**：

| 场景 | 被修改的文件 | 说明 |
|------|-------------|------|
| AI 积累对话记忆 | `MEMORY.md` | OpenClaw 将重要信息写入 memory 文件，用于长期记忆 |
| AI 自我完善人格 | `IDENTITY.md` / `SOUL.md` | 用户与 AI 讨论后，AI 可能调整自己的性格描述或工作方式 |
| AI 调整工作流 | `AGENTS.md` / `TOOLS.md` | 基于使用反馈，AI 优化 Agent 配置或工具使用策略 |
| 用户直接指令修改 | 任意 `.md` | 用户对 AI 说"记住我喜欢简洁回复"，AI 更新相关文件 |

**如果不做反向同步，会出现：**
1. 重新部署时，Core 的旧版本覆盖 AI 运行时积累的 memory 和人格完善——**AI 失忆**
2. 用户在 UI 看到的 Soul 内容与 AI 实际使用的不一致——**数据不一致**
3. 多实例绑定同一 Soul 时，各实例的运行时修改互相隔离——**无法汇聚经验**

#### 数据流

```
用户对话: "记住我喜欢简洁的回复"
  │
  ▼
OpenClaw Agent 执行: 写入 MEMORY.md / 修改 IDENTITY.md
  │
  ▼
soul-agent (fswatch) 检测到文件变化
  │
  ├── 读取变更文件内容
  ├── 与本地缓存对比，确认是实质性变更
  ├── 附带本地版本号，POST /api/v1/sync/{soul_id}/push
  │
  ▼
Core 接收推送
  ├── 版本冲突检查（见 13.4）
  ├── 更新 Soul 对应字段
  ├── 递增版本号
  ├── 创建 SoulVersion 记录（change_summary: "Runtime sync from instance xxx"）
  └── 如有其他在线实例绑定此 Soul → 触发推送（广播同步）
```

#### 需要解决的关键问题

**1. 哪些文件允许反向同步？**

不是所有 workspace 文件都应该回写 Core。需要定义白名单：

| 文件 | 允许反向同步 | 原因 |
|------|-------------|------|
| `MEMORY.md` | ✅ 始终允许 | AI 记忆是运行时核心产出，丢失影响最大 |
| `IDENTITY.md` | ⚠️ 需确认 | AI 自我调整人格，可能偏离预设意图 |
| `SOUL.md` | ⚠️ 需确认 | 核心定义变更需谨慎 |
| `AGENTS.md` | ❌ 默认禁止 | Agent 配置变更可能导致不可预期行为 |
| `TOOLS.md` | ❌ 默认禁止 | 工具配置变更影响安全性 |
| `BOOTSTRAP.md` | ❌ 默认禁止 | 启动行为不应被运行时修改 |
| `HEARTBEAT.md` | ❌ 默认禁止 | 定时任务配置不应被运行时修改 |
| `USER.md` | ⚠️ 需确认 | 用户说明可能随交互深入而完善 |

建议实现为**可配置的同步策略**：

```python
class SyncPolicy:
    ALWAYS = "always"       # 始终双向同步
    CONFIRM = "confirm"     # 变更需 UI 确认后才合入 Core
    NEVER = "never"         # 仅单向 Core → Shell

DEFAULT_SYNC_POLICY = {
    "MEMORY.md": SyncPolicy.ALWAYS,
    "IDENTITY.md": SyncPolicy.CONFIRM,
    "SOUL.md": SyncPolicy.CONFIRM,
    "USER.md": SyncPolicy.CONFIRM,
    "AGENTS.md": SyncPolicy.NEVER,
    "TOOLS.md": SyncPolicy.NEVER,
    "BOOTSTRAP.md": SyncPolicy.NEVER,
    "HEARTBEAT.md": SyncPolicy.NEVER,
}
```

**2. UI 如何展示运行时变更？**

对于 `SyncPolicy.CONFIRM` 的文件：

```
UI Soul 详情页:
  ┌─────────────────────────────────────────┐
  │  IDENTITY.md                    [更新]   │
  │                                         │
  │  ⚠️ 运行时修改待确认 (来自 openclaw-xxx) │
  │  ┌─ Core 版本 ─────────────────────┐    │
  │  │ 性格: 友善、专业               │    │
  │  └─────────────────────────────────┘    │
  │  ┌─ 运行时版本 (diff) ────────────┐    │
  │  │ 性格: 友善、专业、简洁         │    │
  │  └─────────────────────────────────┘    │
  │        [采纳运行时版本] [保留Core版本]    │
  └─────────────────────────────────────────┘
```

---

### 13.4 版本冲突处理策略（Phase 5 — P1）

当 Core 和 Shell 同时修改同一个 Soul 字段时，存在冲突可能：

#### 冲突场景

```
时间线:
  T1: Core Soul version = 5
  T2: 用户在 UI 编辑 IDENTITY.md, Core version → 6
  T3: soul-agent 基于 version 5 推送 MEMORY.md 变更
      → 无冲突 (不同字段)
  T4: soul-agent 基于 version 5 推送 IDENTITY.md 变更  
      → 冲突! Core 已是 version 6
```

#### 解决策略

```
                    push 请求 (version=N, field=X)
                            │
                            ▼
                    Core 当前 version == N ?
                     ╱                    ╲
                   是                      否
                   │                       │
            直接合入                 检查冲突字段
            version → N+1            │
                                     ▼
                              被修改的字段相同？
                               ╱            ╲
                             是               否
                             │                │
                      标记为待确认        自动合入
                      (pending_review)   version → N+1
                      通知 UI
```

#### 数据模型扩展

```python
class SoulSyncEvent(Base):
    id: UUID
    soul_id: UUID
    instance_id: UUID
    field: str                # "MEMORY.md", "IDENTITY.md" 等
    content: str              # 推送的内容
    local_version: int        # soul-agent 侧的版本号
    status: str               # "merged" | "pending_review" | "rejected"
    reviewed_by: UUID | None  # 审核人
    reviewed_at: datetime | None
    created_at: datetime
```

---

### 13.5 Bridge 增强：`soul.sync` 实时通道（Phase 5 — P2）

> 对应 Phase 3 §12 方案 B，作为 soul-agent sidecar 的**补充增强**

在已有的 soul-bridge-plugin WS 通道上增加灵魂同步指令，实现 Core 编辑后**秒级推送**：

```
Core 编辑 Soul → bridge_pool.broadcast({
  type: "soul.sync",
  payload: {
    soul_id: "xxx",
    version: 7,
    changed_fields: ["identity"],
    content: { identity: "新内容..." }
  }
}) → soul-bridge-plugin 收到 → 写入 workspace/IDENTITY.md
```

**与 soul-agent sidecar 的关系**：
- soul-agent sidecar 负责**可靠性**（定期轮询 + 文件监听 + 冲突处理）
- Bridge `soul.sync` 负责**实时性**（秒级推送，但依赖 WS 连接在线）
- 两者互补：Bridge 在线时秒级生效，离线时 soul-agent 定期轮询兜底

---

### 13.6 Phase 5 灵魂同步需求清单

| # | 需求 | 优先级 | 依赖 |
|---|------|--------|------|
| S1 | soul-agent Docker 镜像构建与发布 | P0 | — |
| S2 | soul-agent sidecar 集成到 deploy compose | P0 | S1 |
| S3 | Core Sync API（version/pull/push/heartbeat） | P0 | — |
| S4 | 反向同步：MEMORY.md 自动回写 Core | P0 | S2 + S3 |
| S5 | 反向同步策略配置（always/confirm/never） | P1 | S4 |
| S6 | UI 运行时变更审核界面（diff + 确认） | P1 | S5 |
| S7 | SoulSyncEvent 数据模型与审计日志 | P1 | S4 |
| S8 | 版本冲突检测与自动/手动解决 | P1 | S3 + S7 |
| S9 | Bridge `soul.sync` 实时推送指令 | P2 | bridge-plugin |
| S10 | 多实例绑定同一 Soul 时的变更广播 | P2 | S4 + S9 |
| S11 | soul-agent 同步状态 UI 展示（最后同步时间、状态） | P1 | S2 |

---

### 13.7 Phase 4 → Phase 5 的衔接

Phase 4 建立的基础为 Phase 5 做了如下铺垫：

| Phase 4 基础 | Phase 5 扩展 |
|-------------|-------------|
| `_inject_soul_to_workspace()` SSH 写入 | soul-agent pull 持续保持 |
| `sync_soul_to_instances()` 编辑触发 | Bridge `soul.sync` 秒级推送 |
| Soul → `.md` 文件映射 (SOUL_FIELD_FILE_MAP) | soul-agent adapter 复用同一映射 |
| `openclaw.json:ro` 只读挂载 | workspace 读写保留，反向同步可用 |
| Soul 版本号 (`soul.version`) | 冲突检测的基础版本号 |
| SoulVersion 表（历史记录） | SoulSyncEvent 表扩展审计能力 |

Phase 5 开始前，Phase 4 的 SSH 同步仍然是有效的过渡方案——灵魂内容会在部署和编辑时被正确注入，只是缺少运行时反向回写能力。

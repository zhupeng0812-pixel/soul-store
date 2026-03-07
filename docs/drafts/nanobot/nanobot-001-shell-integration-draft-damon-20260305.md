# PRD: Nanobot Shell 接入

> 状态: Draft | 作者: Damon | 日期: 2026-03-05

## 1. 背景与目标

SoulStore 当前的 Shell 体系采用 SQLAlchemy Joined Table Inheritance，`shells` 为基表，`openclaw_instances` 为唯一子表（`shell_type="openclaw"`）。架构设计之初即预留了多壳类型扩展能力（参见 phase-2 规划中 `shell_type = "openclaw / nanobot / generic"` 的定义）。

**Nanobot** 是一个轻量级 AI 智能体运行时，具备以下核心能力：

- **多渠道对话**: 支持 Telegram、CLI、Web 等多渠道接入，会话以 JSONL 格式持久化
- **工具调用**: 内置 `exec`（命令执行）、`cron`（定时任务）等工具
- **心跳任务**: 每 30 分钟检查 `HEARTBEAT.md`，执行周期性任务
- **记忆系统**: `memory/MEMORY.md` + `memory/HISTORY.md` 长期记忆
- **灵魂文件**: 与 OpenClaw 共享 SOUL.md / USER.md / AGENTS.md 等文件布局（已有模板 `templates/workspace-nanobot/`）

**目标**: 在 Shell 多态体系中新增 `NanobotInstance` 子类型，使 SoulStore 平台能够统一管理 Nanobot 智能体实例——创建、配置、部署、灵魂绑定、文件管理、生命周期控制。

---

## 2. 现有架构分析

### 2.1 Shell 基类（`shells` 表）

```
shells
├── id (UUID PK)
├── name, shell_type, agent_type, source
├── provision, endpoints, network, capabilities, hardware, health  (JSON)
├── org_id → organizations.id
├── ecs_id → ecs_instances.id
├── soul_id → souls.id
└── created_at, updated_at
```

`shell_type` 作为多态判别列（`polymorphic_on`）。基类字段已覆盖通用场景：
- `endpoints`: 存储服务端点（file_service, api, model_base_url 等）
- `health`: 运行时健康状态
- `capabilities`: 支持的能力声明

### 2.2 OpenClaw 子类（`openclaw_instances` 表）

通过 Joined Table Inheritance 扩展 Shell，存储 OpenClaw 特有字段：

| 类别 | 字段 | 说明 |
|------|------|------|
| Gateway | gateway_token, bridge_token | WS 桥接认证 |
| AI 模型 | model_provider, model_name, api_key_encrypted | 单模型配置 |
| 部署 | openclaw_config, docker_compose_hash, deploy_status, deployed_at | 容器编排 |
| Bridge | bridge_connected | WS 连接状态 |
| Sidecar | soul_agent_token, soul_agent_container_name, soul_agent_last_sync, soul_agent_status | Soul-Agent |
| 环境 | available_bins, available_env, platform_os | 运行环境探测 |

### 2.3 部署模式对比

| 特性 | OpenClaw | Nanobot |
|------|----------|---------|
| 运行时 | Node.js (openclaw.mjs) | Python (nanobot) |
| 对话通道 | Gateway WS + Bridge Plugin | 多渠道适配器（Telegram Bot / CLI / HTTP） |
| 模型调用 | 内置（Gateway 代理） | 直接调用 LLM API |
| 容器镜像 | `ghcr.io/openclaw/openclaw:latest` | `soulstore/nanobot:latest`（待构建） |
| 配置文件 | `openclaw.json` | `nanobot.yaml` 或环境变量 |
| Bridge WS | 需要（soul-bridge-plugin 中继） | 需要（Nanobot 内置 WS Client 直连，无需独立 plugin） |
| Sidecar | soul-agent（文件同步 + 文件服务） | 内置（Nanobot 自带文件管理能力） |
| 文件服务 | soul-agent :8081 | nanobot 内置 HTTP API |

### 2.4 Soul-Agent 适配器

soul-agent 已有适配器抽象（`soul_agent/adapter/base.py: AgentAdapter`），当前仅注册 OpenClaw 适配器。Nanobot 的灵魂文件布局与 OpenClaw 高度相似（均使用 Markdown 文件），但有细微差异：

| 文件 | OpenClaw | Nanobot |
|------|----------|---------|
| SOUL.md | 有 | 有 |
| IDENTITY.md | 有 | 无（合并到 SOUL.md） |
| USER.md | 有 | 有 |
| AGENTS.md | 有 | 有 |
| BOOTSTRAP.md | 有 | 无 |
| HEARTBEAT.md | 有 | 有 |
| TOOLS.md | 有 | 有 |
| MEMORY.md | 有（根目录） | 有（memory/ 子目录） |
| memory/HISTORY.md | 无 | 有 |
| sessions/*.jsonl | 无 | 有（会话历史） |

---

## 3. 需求规格

### 3.1 数据模型 — NanobotInstance

新建 `nanobot_instances` 子表，通过 Joined Table Inheritance 继承 Shell：

```python
class NanobotInstance(Shell):
    __tablename__ = "nanobot_instances"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shells.id", ondelete="CASCADE"),
        primary_key=True
    )

    # AI 模型配置
    model_provider: Mapped[str | None]       # "anthropic", "openai", "deepseek", ...
    model_name: Mapped[str | None]           # "anthropic/claude-sonnet-4-20250514"
    api_key_encrypted: Mapped[str | None]    # 加密存储

    # Bridge 连接（复用 Core WS Bridge 协议，Nanobot 内置 WS Client 替代 soul-bridge-plugin）
    bridge_token: Mapped[str | None]         # WS 认证 token（创建时自动生成）
    bridge_connected: Mapped[bool]           # WS 连接状态（运行时由连接池更新）

    # Nanobot 运行配置
    nanobot_config: Mapped[dict | None]      # JSON: 生成的 nanobot 配置快照
    channels: Mapped[dict]                   # JSON: 渠道配置
    # 示例: {"telegram": {"bot_token_encrypted": "...", "allowed_users": [8281248569]},
    #        "http": {"enabled": true, "port": 8080}}

    # 部署状态
    deploy_status: Mapped[str]               # pending / configuring / deployed / failed / stopped
    deployed_at: Mapped[datetime | None]
    docker_compose_hash: Mapped[str | None]

    # 运行时状态
    nanobot_version: Mapped[str | None]      # 上报的 nanobot 版本号
    active_channels: Mapped[list[str]]       # 当前活跃渠道列表 ["telegram", "cli"]
    last_heartbeat_at: Mapped[datetime | None]  # 最近一次心跳

    # 环境信息
    available_bins: Mapped[list[str]]        # ARRAY(String)
    available_env: Mapped[list[str]]         # ARRAY(String)
    platform_os: Mapped[str]                 # "linux" (default)

    __mapper_args__ = {"polymorphic_identity": "nanobot"}
```

**与 OpenClaw 的关键差异**:
- 无 `gateway_token`（Nanobot 没有 Gateway，不需要 Gateway 认证 token）
- 有 `bridge_token` + `bridge_connected`（Nanobot 内置 WS Client 直连 Core Bridge，替代 soul-bridge-plugin）
- 无 `soul_agent_*` 字段（Nanobot 内置文件服务 + 灵魂同步，不需要独立 sidecar）
- 新增 `channels` JSON 字段（Nanobot 的核心差异化特性：多渠道对话）
- 新增 `active_channels`、`last_heartbeat_at`（运行时状态上报）

### 3.2 API 设计

在现有 `/api/v1/shells` 路由前缀下扩展 Nanobot 端点，与 OpenClaw 端点风格保持一致：

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/shells/nanobot` | 创建 Nanobot 实例 |
| `GET` | `/shells/nanobot/list` | 列表（支持 ecs_id 过滤） |
| `GET` | `/shells/nanobot/{shell_id}` | 实例详情 |
| `PUT` | `/shells/nanobot/{shell_id}` | 全量更新 |
| `PATCH` | `/shells/nanobot/{shell_id}` | 部分更新（含 soul 绑定/解绑） |
| `POST` | `/shells/nanobot/{shell_id}/deploy` | 触发部署 |
| `POST` | `/shells/nanobot/{shell_id}/stop` | 停止实例 |
| `POST` | `/shells/nanobot/{shell_id}/restart` | 重启实例 |
| `GET` | `/shells/nanobot/{shell_id}/logs` | 容器日志 |
| `GET` | `/shells/nanobot/{shell_id}/deploy-logs` | 部署历史 |

**通用 Shell API 自动兼容**:
- `GET /shells` 列表自动包含 nanobot 类型（多态查询）
- `GET /shells/{id}` 详情自动返回正确子类型
- `DELETE /shells/{id}` 级联删除 nanobot_instances 记录
- `PUT /shells/{id}/heartbeat` 通用心跳更新

**文件管理**:
- 复用现有 `GET/PUT/DELETE /shells/{shell_id}/files/...` 通用文件端点
- Nanobot 内置 HTTP 文件服务，通过 `shell.endpoints.file_service` 访问
- 对于 ECS 上部署的 Nanobot，与 OpenClaw 类似通过 SSH direct-tcpip 代理

### 3.3 Pydantic Schemas

```python
# ── 创建 ──
class NanobotInstanceCreate(BaseModel):
    name: str
    ecs_id: uuid.UUID
    soul_id: uuid.UUID | None = None
    org_id: uuid.UUID | None = None

    # AI 模型
    model_provider: str = "anthropic"
    model_name: str = "anthropic/claude-sonnet-4-20250514"
    api_key: str | None = None

    # 渠道配置
    channels: dict = {}
    # 示例: {"telegram": {"bot_token": "123:ABC", "allowed_users": []}}

    # 可选覆盖
    provision: dict = {}
    endpoints: dict = {}
    capabilities: dict = {}

# ── 更新 ──
class NanobotInstanceUpdate(BaseModel):
    name: str | None = None
    soul_id: uuid.UUID | None = None
    model_provider: str | None = None
    model_name: str | None = None
    api_key: str | None = None
    channels: dict | None = None

# ── 响应 ──
class NanobotInstanceResponse(ShellResponse):
    model_provider: str | None = None
    model_name: str | None = None
    deploy_status: str = "pending"
    deployed_at: datetime | None = None
    bridge_connected: bool = False
    channels: dict = {}
    active_channels: list[str] = []
    nanobot_version: str | None = None
    last_heartbeat_at: datetime | None = None

class NanobotInstanceListResponse(ShellListResponse):
    deploy_status: str = "pending"
    model_provider: str | None = None
    model_name: str | None = None
    active_channels: list[str] = []
```

### 3.4 部署编排

#### 3.4.1 Docker Compose 生成

Nanobot 实例以 Docker 容器部署到 ECS，与 OpenClaw 共享 compose 网络：

```yaml
# 在 soulstore-openclaw-{ecs_short}.yml 中追加（或独立 soulstore-nanobot-{ecs_short}.yml）
services:
  nanobot-{inst_short}:
    image: soulstore/nanobot:latest
    container_name: nanobot-{inst_short}
    restart: unless-stopped
    environment:
      NANOBOT_MODEL_PROVIDER: anthropic
      NANOBOT_MODEL_NAME: claude-sonnet-4-20250514
      ANTHROPIC_API_KEY: ${api_key}
      NANOBOT_WORKSPACE: /workspace
      NANOBOT_FILE_SERVER_PORT: "8081"
      NANOBOT_CORE_URL: ${core_url}
      NANOBOT_INSTANCE_ID: ${instance_id}
      NANOBOT_API_KEY: ${nanobot_api_key}  # Core 认证用
      # 渠道相关
      TELEGRAM_BOT_TOKEN: ${telegram_token}  # 如果启用 Telegram
    volumes:
      - ${base_dir}/${inst_id}/workspace:/workspace
    ports:
      - "127.0.0.1:${host_port}:8081"  # 文件服务
    networks:
      - soulstore-net
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:8081/health || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 15s
```

**与 OpenClaw 部署的关键区别**:
- 不需要 Gateway 容器和独立的 Bridge Plugin（Nanobot 内置 WS Client 直连 Core Bridge）
- 不需要独立 soul-agent sidecar（Nanobot 内置文件服务 + 灵魂同步）
- 单容器 = 主进程 + 文件服务 + Bridge WS Client + 渠道适配器，比 OpenClaw（2 容器）更精简
- 容器资源占用更小（512M vs OpenClaw 的 2G）
- 渠道配置通过环境变量或配置文件注入

#### 3.4.2 部署流程

```
POST /shells/nanobot/{id}/deploy
    │
    ├── 1. 生成 bridge_token（如果尚未生成）+ 创建 API Key（灵魂同步用）
    ├── 2. 生成 nanobot 配置（环境变量 / nanobot.yaml）
    ├── 3. SSH 创建目录 + 写入配置
    ├── 4. 注入 Soul 内容到 workspace（复用 _inject_soul_to_workspace，使用 Nanobot 文件映射）
    ├── 5. 生成/更新 docker-compose-nanobot-{ecs_short}.yml
    ├── 6. 确保 nanobot 镜像在 ECS 上可用
    ├── 7. docker compose up -d nanobot-{inst_short}
    ├── 8. 更新 deploy_status = "deployed"
    └── 9. 等待 Bridge WS 连接（bridge_connected = true）确认上线
```

#### 3.4.3 灵魂注入

复用 `deploy_service._inject_soul_to_workspace()`，但需要适配 Nanobot 的文件布局：

```python
NANOBOT_SOUL_FIELD_FILE_MAP = {
    "soul": "SOUL.md",
    # identity 合并到 SOUL.md（Nanobot 不使用独立 IDENTITY.md）
    "user": "USER.md",
    "agents": "AGENTS.md",
    "tools": "TOOLS.md",
    "heartbeat": "HEARTBEAT.md",
    "memory": "memory/MEMORY.md",  # 注意：Nanobot 的 MEMORY 在子目录
}
```

### 3.5 Soul-Agent Nanobot 适配器

在 `soul-agent/soul_agent/adapter/` 中新增 Nanobot 适配器：

```python
# soul_agent/adapter/nanobot.py
NANOBOT_FILES = [
    "SOUL.md", "USER.md", "AGENTS.md", "TOOLS.md",
    "HEARTBEAT.md", "memory/MEMORY.md",
]
FIELD_TO_FILE = {
    "soul": "SOUL.md",
    "user": "USER.md",
    "agents": "AGENTS.md",
    "tools": "TOOLS.md",
    "heartbeat": "HEARTBEAT.md",
    "memory": "memory/MEMORY.md",
}

class NanobotAdapter(AgentAdapter):
    def name(self) -> str:
        return "nanobot"

    def detect(self, base_path: Path) -> bool:
        # Nanobot 特征：存在 sessions/ 目录或 memory/ 子目录
        return (base_path / "sessions").is_dir() or (base_path / "memory").is_dir()

    def export_soul(self, soul: SoulDict, target_path: Path) -> None:
        # 写入文件，确保 memory/ 子目录存在
        (target_path / "memory").mkdir(parents=True, exist_ok=True)
        for field_name, filename in FIELD_TO_FILE.items():
            content = soul.get(field_name) or ""
            (target_path / filename).write_text(content, encoding="utf-8")
        # identity 合并追加到 SOUL.md
        identity = soul.get("identity") or ""
        if identity:
            soul_path = target_path / "SOUL.md"
            existing = soul_path.read_text(encoding="utf-8")
            soul_path.write_text(existing + "\n\n" + identity, encoding="utf-8")

    # ... import_soul, watch_paths, diff 类似实现
```

注册到 `registry.py`:
```python
_REGISTRY = {
    "openclaw": OpenClawAdapter,
    "nanobot": NanobotAdapter,
}
```

### 3.6 心跳与状态上报

Nanobot 容器通过 Core API 主动上报状态（替代 OpenClaw 的 Bridge WS 连接）：

```
Nanobot Container ──(HTTP)──> Core API
    │
    ├── PUT /shells/{id}/heartbeat
    │   body: {
    │     "health": {"status": "online", "uptime": 3600, "version": "0.3.1"},
    │     "endpoints": {"file_service": "http://127.0.0.1:8081"}
    │   }
    │
    └── POST /api/v1/sync/heartbeat  (灵魂同步心跳，复用现有 soul-agent 协议)
```

通用 `PUT /shells/{id}/heartbeat` 端点已存在，Nanobot 可直接使用。在 `nanobot_service` 中额外更新子表字段：
- `last_heartbeat_at` = now
- `active_channels` = 从 health payload 中提取
- `nanobot_version` = 从 health payload 中提取

---

## 4. 实现计划

### Phase 1: 数据层 + API 骨架

| 任务 | 文件 | 说明 |
|------|------|------|
| N1.1 | `app/models/nanobot_instance.py` | NanobotInstance 模型（继承 Shell） |
| N1.2 | `alembic/versions/0XX_nanobot_instances.py` | 数据库迁移 |
| N1.3 | `app/schemas/shell.py` | 新增 Nanobot Pydantic schemas |
| N1.4 | `app/services/nanobot_service.py` | CRUD + 状态管理 |
| N1.5 | `app/api/shells.py` | 新增 Nanobot API 路由 |
| N1.6 | 测试 | nanobot_instance CRUD + API 测试 |

### Phase 2: 部署编排

| 任务 | 文件 | 说明 |
|------|------|------|
| N2.1 | `app/services/nanobot_deploy_service.py` | Compose 生成 + SSH 部署 |
| N2.2 | `deploy_service.py` 重构 | 提取通用部署逻辑到 `base_deploy_service.py` |
| N2.3 | 灵魂注入 | 支持 Nanobot 文件布局的 workspace 初始化 |
| N2.4 | Nanobot Docker 镜像 | Dockerfile + 构建流水线 |

### Phase 3: 适配器 + 灵魂同步

| 任务 | 文件 | 说明 |
|------|------|------|
| N3.1 | `soul_agent/adapter/nanobot.py` | Nanobot 适配器实现 |
| N3.2 | `soul_agent/adapter/registry.py` | 注册 nanobot 适配器 |
| N3.3 | 灵魂同步集成测试 | Nanobot workspace 双向同步 |

### Phase 4: 前端 + 渠道管理

| 任务 | 文件 | 说明 |
|------|------|------|
| N4.1 | `soul-ui` | Shell 详情页支持 nanobot 类型渲染 |
| N4.2 | `soul-ui` | Nanobot 创建/编辑表单（含渠道配置） |
| N4.3 | `soul-ui` | Nanobot 部署控制面板 |
| N4.4 | `soul-ui` | 渠道状态可视化（Telegram 在线状态等） |

---

## 5. 技术决策

### 5.1 共享 vs 独立 Compose

**方案 A**: 所有 Shell 类型共享同一个 `docker-compose-{ecs_short}.yml`
- 优点: 统一管理，共享网络
- 缺点: compose 文件膨胀，不同类型服务耦合

**方案 B**: 按类型分离 — `docker-compose-openclaw-{ecs}.yml` + `docker-compose-nanobot-{ecs}.yml`（推荐）
- 优点: 关注分离，独立生命周期管理
- 缺点: 需要共享外部网络

**建议**: 采用方案 B，通过 Docker external network 共享网络（如果需要）。

### 5.2 是否需要独立 Sidecar

Nanobot 自身已具备：
- 文件服务 HTTP API（读写 workspace 文件）
- 灵魂同步能力（通过 Core API 拉取/推送）
- 心跳上报

**结论**: 不需要独立 soul-agent sidecar。Nanobot 容器自身即承担 sidecar 角色。但仍在 soul-agent 中实现 Nanobot 适配器，以支持"非容器化场景"（如本地开发、桌面端运行 Nanobot 时使用 soul-agent 同步）。

### 5.3 渠道敏感配置存储

Telegram Bot Token 等敏感信息需要加密存储。方案：
- `channels` JSON 字段中存储非敏感配置（allowed_users、webhook_url 等）
- 敏感字段（bot_token）加密后存入 `channels` 对应位置，使用与 `api_key_encrypted` 相同的 `encrypt_credential()` 工具
- API 响应中对敏感字段做脱敏处理（仅返回 `"***masked***"`）

### 5.4 Nanobot 运行时通信协议

Nanobot 与 Core 通过两条通道通信：

```
┌─────────────────┐          ┌──────────────┐
│  Nanobot 容器   │──WS────>│  Core Bridge │  Web UI 对话（实时双向）
│  内置 WS Client │  Bridge  │  /bridge/ws  │  chat.send → event → SSE
│                 │  协议    │              │
│                 │──HTTP──>│  Core API    │  灵魂同步 + 心跳
│  - 心跳上报     │  PUT     │  /shells/    │
│  - 灵魂同步     │  POST    │  /sync/      │
│                 │          │              │
│  ← 文件代理 ←───│  SSH     │  /files/     │  Core → Nanobot :8081
│    :8081        │  tunnel  │              │
└─────────────────┘          └──────────────┘
```

**关键设计**：Nanobot 复用 Core 现有的 Bridge WS 协议（与 soul-bridge-plugin 相同帧格式），内置 WS Client 替代独立的 plugin 进程。Core 侧 bridge_pool、chat.py、sse_manager、bridge_event_handler 几乎零修改即可支持。详见第 10 章。

---

## 6. 通用 Shell 框架改进（可选）

在实现 Nanobot 的过程中，可以顺带改进 Shell 框架以便后续更快地接入新类型：

### 6.1 提取通用部署接口

```python
# app/services/base_deploy_service.py
class ShellDeployer(ABC):
    """通用 Shell 部署接口"""

    @abstractmethod
    async def generate_compose_service(self, instance, ...) -> str:
        """生成该类型 Shell 的 compose service 块"""

    @abstractmethod
    async def generate_config(self, instance, ...) -> dict:
        """生成该类型 Shell 的配置文件"""

    @abstractmethod
    def soul_field_file_map(self) -> dict[str, str]:
        """灵魂字段 -> 文件路径的映射"""

    # 通用方法（由基类提供）
    async def deploy(self, db, instance, ...) -> bool: ...
    async def stop(self, db, instance) -> bool: ...
    async def restart(self, db, instance) -> bool: ...
    async def teardown(self, db, instance) -> None: ...
    async def inject_soul(self, db, instance, base_dir) -> None: ...
```

### 6.2 Shell 类型注册表

```python
# app/services/shell_registry.py
SHELL_DEPLOYERS: dict[str, type[ShellDeployer]] = {
    "openclaw": OpenClawDeployer,
    "nanobot": NanobotDeployer,
}
```

---

## 7. 测试策略

| 层次 | 覆盖范围 | 方法 |
|------|---------|------|
| 单元测试 | NanobotInstance 模型 CRUD | pytest + SQLAlchemy async |
| 单元测试 | Nanobot 适配器 export/import/diff | pytest（纯文件操作） |
| API 测试 | 全部 Nanobot API 端点 | pytest + httpx AsyncClient |
| 集成测试 | Compose 生成 + 配置验证 | 断言生成内容正确性 |
| E2E 测试 | 本地 ECS 部署完整流程 | Docker + SSH（手动 / CI） |

---

## 8. 风险与依赖

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| Nanobot 运行时尚未容器化 | 无法部署 | 先完成 Nanobot Dockerfile 和镜像构建 |
| 渠道配置复杂度（Telegram 需要 Bot Token + Webhook） | 用户体验 | 提供渠道配置向导 UI |
| 与 OpenClaw 部署逻辑重复 | 维护成本 | 提取通用部署框架（Phase 2 中的 N2.2） |
| Nanobot 心跳轮询延迟 | 状态展示不及时 | 初期可接受，后续升级 SSE |

---

## 9. 附录

### A. 现有文件路径参考

**模型层**:
- `soulstore-core/app/models/shell.py` — Shell 基类
- `soulstore-core/app/models/openclaw_instance.py` — OpenClaw 子类（参照）

**Schema 层**:
- `soulstore-core/app/schemas/shell.py` — Shell + OpenClaw schemas

**API 层**:
- `soulstore-core/app/api/shells.py` — Shell + OpenClaw 路由
- `soulstore-core/app/api/shell_files.py` — 通用文件管理
- `soulstore-core/app/api/openclaw_files.py` — OpenClaw SSH 代理文件

**服务层**:
- `soulstore-core/app/services/shell_service.py` — 通用 Shell CRUD
- `soulstore-core/app/services/openclaw_service.py` — OpenClaw 业务逻辑
- `soulstore-core/app/services/deploy_service.py` — OpenClaw 部署编排

**适配器**:
- `soul-agent/soul_agent/adapter/base.py` — AgentAdapter 抽象基类
- `soul-agent/soul_agent/adapter/openclaw.py` — OpenClaw 适配器
- `soul-agent/soul_agent/adapter/registry.py` — 适配器注册表

**模板**:
- `templates/workspace-nanobot/` — Nanobot workspace 文件模板

### B. Nanobot Workspace 文件结构

```
workspace/
├── SOUL.md           # 灵魂定义（人格 + 身份）
├── USER.md           # 用户画像
├── AGENTS.md         # Agent 行为指令
├── HEARTBEAT.md      # 周期性任务清单
├── TOOLS.md          # 工具使用说明
├── memory/
│   ├── MEMORY.md     # 长期记忆
│   └── HISTORY.md    # 交互历史摘要
└── sessions/
    ├── cli_direct.jsonl       # CLI 会话
    └── telegram_12345.jsonl   # Telegram 会话
```

---

## 10. 消息通道架构：Nanobot 如何替代 Bridge

这是 Nanobot 接入最核心的架构问题。OpenClaw 依赖 `soul-bridge-plugin` + WebSocket Bridge 实现 Web UI 双向对话，Nanobot 没有这套机制，需要设计替代方案。

### 10.1 OpenClaw 消息链路回顾

```
 Web UI                 Core                        ECS 容器
┌──────┐          ┌──────────────┐           ┌─────────────────────────┐
│ 用户 │─POST────>│ /chat/send   │           │  soul-bridge-plugin     │
│ 输入 │  消息    │              │──req帧──>│  (WS client)            │
│      │          │  bridge_pool │  chat.send│    │                    │
│      │          │  .send_to_   │           │    ▼                    │
│      │          │  instance()  │           │  OpenClaw Gateway       │
│      │          │              │           │  (WS :18789)            │
│      │          │              │           │    │                    │
│      │          │              │           │    ▼  LLM API 调用      │
│      │          │              │           │  AI 生成回复             │
│      │          │              │           │    │                    │
│ SSE  │<──event──│ sse_manager  │<──event帧─│  Gateway 推送           │
│ 渲染 │  stream  │ .publish()   │  chat.    │  (WS → plugin → Core)  │
│ 回复 │          │              │  delta/   │                         │
│      │          │  bridge_     │  final    │                         │
│      │          │  event_      │           │                         │
│      │          │  handler     │           │                         │
│      │          │  → persist   │           │                         │
│      │          │  → SSE push  │           │                         │
└──────┘          └──────────────┘           └─────────────────────────┘

关键组件:
1. bridge.py         — WS 端点，接受 plugin 连接，认证 bridge_token
2. bridge_pool       — 连接池，按 instance_id 索引，转发 req/res 帧
3. chat.py           — REST API，前端调用 POST /chat/send + GET /chat/stream
4. bridge_event_handler — 处理 plugin 上报的 event 帧，持久化消息 + 推送 SSE
5. sse_manager       — 内存队列，按 (instance_id, session_key) 分发事件到浏览器 SSE
6. chat_service      — 消息持久化到 chat_messages 表
```

**核心依赖**：OpenClaw Gateway 只接受 WebSocket 连接，且消息格式是自定义帧协议（`type: req/res/event`）。bridge-plugin 充当 Core WS ↔ Gateway WS 的双向中继。

### 10.2 Nanobot 消息架构方案

Nanobot 没有 Gateway，也没有 bridge-plugin。需要一条新的消息通路。

#### 方案对比

| 方案 | 原理 | 流式支持 | 复杂度 | 推荐 |
|------|------|---------|--------|------|
| **A: HTTP Chat Proxy** | Core 通过 SSH direct-tcpip 代理到 Nanobot 的 HTTP /chat API | SSE 转发 | 中 | 中 |
| **B: Nanobot 主动 WS 连接 Core** | Nanobot 启动时 WS 连接到 Core，替代 bridge-plugin | 原生 WS | 中 | **推荐** |
| **C: 消息队列轮询** | Core 存消息到 DB/Redis，Nanobot 轮询取消息，回写响应 | 无流式 | 低 | 不推荐 |
| **D: Core 直接调 LLM** | Core 代替 Nanobot 调用 LLM API，结果写入 workspace | 有 | 高 | 不推荐 |

#### 推荐方案 B: Nanobot 内置 WS Client 连接 Core

Nanobot 容器启动时主动建立 WebSocket 连接到 Core（复用现有 `/api/v1/bridge/ws` 端点），**行为等价于 soul-bridge-plugin**，但逻辑内置在 Nanobot 进程中：

```
 Web UI                 Core                        ECS 容器
┌──────┐          ┌──────────────┐           ┌─────────────────────────┐
│ 用户 │─POST────>│ /chat/send   │           │  Nanobot 进程           │
│ 输入 │  消息    │              │──req帧──>│  内置 WS Client         │
│      │          │  bridge_pool │  chat.send│  (连接到 Core bridge)    │
│      │          │  .send_to_   │           │    │                    │
│      │          │  instance()  │           │    ▼  解析 chat.send     │
│      │          │              │           │  构建 LLM prompt         │
│      │          │              │           │  (读取 SOUL.md 等)       │
│      │          │              │           │    │                    │
│      │          │              │           │    ▼  调用 LLM API       │
│      │          │              │           │  流式生成回复             │
│      │          │              │           │    │                    │
│ SSE  │<──event──│ sse_manager  │<──event帧─│  WS Client 推送         │
│ 渲染 │  stream  │ .publish()   │  chat.    │  chat.delta / chat.final│
│ 回复 │          │              │  delta    │                         │
└──────┘          └──────────────┘           └─────────────────────────┘
```

**关键优势**：
- **完全复用现有 Core 基础设施**：bridge.py、bridge_pool、chat.py、sse_manager、bridge_event_handler — 全部零修改
- **前端零改动**：soul-ui 的聊天组件对 OpenClaw 和 Nanobot 实例使用相同 API
- **chat_messages 表统一存储**：消息持久化逻辑不变
- **流式输出**：通过 event 帧的 `chat.delta` 实现，与 OpenClaw 一致

#### 11.2.1 Nanobot 端实现要求

Nanobot 需要内置一个 WS Client 模块，实现 bridge-plugin 的协议：

```python
# nanobot 内部模块：core_bridge_client.py

class CoreBridgeClient:
    """连接 SoulStore Core Bridge WS，接收 chat 请求，返回 AI 回复。"""

    def __init__(self, bridge_ws_url: str, bridge_token: str):
        self.url = bridge_ws_url
        self.token = bridge_token

    async def connect(self):
        """建立 WS 连接并发送认证帧。"""
        self.ws = await websockets.connect(self.url)
        # 发送 connect 帧（与 soul-bridge-plugin 相同协议）
        await self.ws.send(json.dumps({
            "type": "req",
            "id": "connect-1",
            "method": "connect",
            "params": {
                "auth": {"token": self.token},
                "protocol": 1,
            }
        }))
        res = json.loads(await self.ws.recv())
        if not res.get("ok"):
            raise ConnectionError(f"Bridge auth failed: {res}")

    async def listen(self):
        """主循环：接收来自 Core 的 req 帧，处理后返回 event 帧。"""
        async for raw in self.ws:
            frame = json.loads(raw)

            if frame.get("type") == "ping":
                await self.ws.send(json.dumps({"type": "pong"}))
                continue

            if frame.get("type") == "req" and frame.get("method") == "chat.send":
                await self._handle_chat_send(frame)

    async def _handle_chat_send(self, frame: dict):
        """处理 chat.send 请求：调用 LLM，流式返回结果。"""
        request_id = frame["id"]
        params = frame.get("params", {})
        user_message = params["message"]
        session_key = params.get("sessionKey", "default")

        # 1. 构建 prompt（读取 SOUL.md, USER.md, AGENTS.md, 历史消息等）
        prompt = self._build_prompt(user_message, session_key)

        # 2. 调用 LLM API（流式）
        async for chunk in self._stream_llm(prompt):
            # 3. 每个 chunk 发送 chat.delta event 帧
            await self.ws.send(json.dumps({
                "type": "event",
                "event": "chat",
                "payload": {
                    "state": "delta",
                    "delta": chunk,
                    "sessionKey": session_key,
                }
            }))

        # 4. 发送 chat.final event 帧（完整回复）
        await self.ws.send(json.dumps({
            "type": "event",
            "event": "chat",
            "payload": {
                "state": "final",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": full_response}],
                },
                "sessionKey": session_key,
                "runId": run_id,
            }
        }))

        # 5. 发送 agent lifecycle end event（token 用量统计）
        await self.ws.send(json.dumps({
            "type": "event",
            "event": "agent",
            "payload": {
                "stream": "lifecycle",
                "sessionKey": session_key,
                "runId": run_id,
                "data": {
                    "phase": "end",
                    "model": self.model_name,
                    "provider": self.model_provider,
                    "durationMs": duration_ms,
                    "usage": {
                        "inputTokens": prompt_tokens,
                        "outputTokens": completion_tokens,
                    },
                },
            }
        }))

        # 6. 返回 res 帧确认
        await self.ws.send(json.dumps({
            "type": "res",
            "id": request_id,
            "ok": True,
            "payload": {"status": "completed"},
        }))
```

#### 11.2.2 NanobotInstance 模型需要增加 bridge_token

既然 Nanobot 也使用 Bridge WS 协议，`nanobot_instances` 表需要包含 `bridge_token` 字段：

```python
class NanobotInstance(Shell):
    __tablename__ = "nanobot_instances"
    ...
    bridge_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    bridge_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    ...
```

**注意**：仍然不需要 `gateway_token`（那是 OpenClaw Gateway 的内部认证 token，Nanobot 没有 Gateway 进程）。

#### 11.2.3 bridge.py 需要的小幅改动

当前 `bridge.py` 的 `_authenticate_plugin()` 只查 `OpenClawInstance` 表：

```python
# 现在
result = await db.execute(
    select(OpenClawInstance).where(OpenClawInstance.bridge_token == token)
)
```

需要改为同时查询 NanobotInstance，或者改为查询 Shell 基类 + JOIN：

```python
# 方案 1: 查询两个表（简单直接）
async def _authenticate_plugin(ws: WebSocket) -> str | None:
    ...
    async with async_session() as db:
        # 先查 OpenClaw
        result = await db.execute(
            select(OpenClawInstance).where(OpenClawInstance.bridge_token == token)
        )
        instance = result.scalar_one_or_none()
        if not instance:
            # 再查 Nanobot
            result = await db.execute(
                select(NanobotInstance).where(NanobotInstance.bridge_token == token)
            )
            instance = result.scalar_one_or_none()
    ...

# 方案 2: 把 bridge_token 上移到 shells 基表（更优雅但需要迁移）
# 不推荐：bridge_token 不是所有 shell 类型都需要的通用字段
```

**推荐方案 1**，保持子表独立，代码改动最小。

#### 11.2.4 chat.py 需要的改动

当前 `chat.py` 所有端点只查 `OpenClawInstance`：

```python
instance = await oc_svc.get_openclaw_instance(db, body.instance_id, org_id=org_id)
```

需要泛化为"查找任意已连接 Bridge 的 Shell 实例"：

```python
# 方案: 先尝试 OpenClaw，再尝试 Nanobot
async def _get_chat_instance(db, instance_id, org_id):
    """查找支持 chat 的实例（OpenClaw 或 Nanobot）。"""
    inst = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if inst:
        return inst
    inst = await nanobot_svc.get_nanobot_instance(db, instance_id, org_id=org_id)
    if inst:
        return inst
    return None
```

或者更干净的做法：直接查 Shell 基类 + 检查 bridge_pool 连接状态：

```python
async def _get_chat_instance(db, instance_id, org_id):
    shell = await shell_svc.get_shell(db, instance_id, org_id=org_id)
    if not shell:
        return None
    if shell.shell_type not in ("openclaw", "nanobot"):
        return None  # generic shell 不支持 chat
    return shell
```

#### 11.2.5 bridge 帧协议兼容性

Core 的 `bridge_event_handler.py` 已经处理以下 event 帧类型：

| event | payload | 用途 |
|-------|---------|------|
| `chat` + `state=delta` | `{delta, sessionKey}` | 流式 token 推送到 SSE |
| `chat` + `state=final` | `{message: {role, content}, sessionKey, runId}` | 完整消息持久化 + SSE |
| `agent` + `stream=lifecycle` + `phase=end` | `{model, usage, durationMs, ...}` | Token 用量统计 |

**Nanobot 只需发送这三种 event 帧**，Core 侧即可完全复用现有逻辑。这是方案 B 最大的优势——协议兼容而非另起炉灶。

#### 10.2.6 Nanobot 的对话上下文管理

OpenClaw 自己管理对话历史（内置 session/context）。Nanobot 需要自己维护对话上下文：

```
收到 chat.send(message, sessionKey) 后:
1. 从 sessions/{sessionKey}.jsonl 加载历史消息
2. 读取 SOUL.md + USER.md + AGENTS.md 构建 system prompt
3. 拼接历史 + 当前消息 → LLM API
4. 将 user message + assistant response 追加到 sessions/{sessionKey}.jsonl
5. 通过 WS 返回 event 帧
```

这意味着 **sessions/ 目录是 Nanobot 的对话状态**，不由 Core 管理。Core 的 `chat_messages` 表存储的是 Web UI 侧的消息副本（用于展示历史），真正的上下文在 Nanobot 本地。

### 10.3 Telegram/CLI 等渠道的消息如何纳入 Core

除了 Web UI（通过 Bridge），Nanobot 还可能在 Telegram、CLI 等渠道上产生对话。这些消息流不经过 Core：

```
Telegram 用户 → Telegram API → Nanobot → LLM → Nanobot → Telegram API → 用户
                                    └──── sessions/telegram_XXX.jsonl
```

**问题**：Core 如何知道 Telegram 渠道上发生了什么？

**建议的分层策略**：

| 层次 | 说明 |
|------|------|
| **实时对话**（Web UI） | 通过 Bridge WS，Core 完全感知，消息持久化到 chat_messages |
| **外部渠道对话**（Telegram/CLI） | Nanobot 本地管理，Core 通过文件代理 API 可读取 sessions/*.jsonl |
| **对话摘要同步** | Nanobot 定期将关键对话摘要写入 memory/HISTORY.md，灵魂同步到 Core |

```
Nanobot 周期任务（心跳）:
  1. 读取最近的 Telegram 对话
  2. 提取重要信息更新 memory/MEMORY.md
  3. 更新 memory/HISTORY.md
  4. 灵魂同步 push → Core 存储
  → Core UI 可通过 Soul 详情页查看 MEMORY / HISTORY 变化
```

Web UI 也可以通过文件代理直接查看原始会话：

```
GET /api/v1/nanobot/{id}/files/sessions/telegram_8281248569.jsonl
→ SSH tunnel → Nanobot :8081 → 返回 JSONL 内容
→ 前端解析渲染为对话气泡
```

### 10.4 消息架构总结

```
                    ┌─────────────────────────────────────────────┐
                    │              SoulStore Core                  │
                    │                                             │
  Web UI ──POST──> │  /chat/send ──bridge_pool──> WS ──req──>   │
  Web UI <──SSE──  │  /chat/stream <──sse_manager <──event──     │
                    │                                             │
                    │  chat_messages 表（Web UI 消息持久化）        │
                    └──────────────────────┬──────────────────────┘
                                           │ WS (Bridge 协议)
                                           │
                    ┌──────────────────────┴──────────────────────┐
                    │            Nanobot 容器                      │
                    │                                             │
                    │  WS Client ──┐                              │
                    │              ▼                              │
                    │  Chat Engine (构建 prompt → 调用 LLM)       │
                    │      │                                      │
                    │      ├── sessions/*.jsonl (本地对话历史)     │
                    │      ├── SOUL.md / AGENTS.md (灵魂上下文)   │
                    │      └── memory/MEMORY.md (长期记忆)        │
                    │                                             │
                    │  Telegram Bot ──┐                           │
                    │  CLI Server   ──┤  外部渠道                  │
                    │  HTTP API    ───┘  (不经过 Core)             │
                    │                                             │
                    │  File Server :8081 (Core SSH 代理可访问)     │
                    │  灵魂同步 (定期 pull/push Soul 字段)          │
                    └─────────────────────────────────────────────┘
```

### 10.5 需要修改的现有 Core 文件清单

| 文件 | 改动 | 说明 |
|------|------|------|
| `app/api/bridge.py` | `_authenticate_plugin()` | 增加查询 NanobotInstance.bridge_token |
| `app/api/chat.py` | `send_message()`, `chat_stream()`, `list_messages()`, `list_sessions()` 等 | 将 `oc_svc.get_openclaw_instance` 替换为泛化查询 |
| `app/services/bridge_event_handler.py` | 无需修改 | event 帧协议兼容，天然支持 |
| `app/services/bridge_connection_pool.py` | 无需修改 | 按 instance_id 索引，不关心 shell_type |
| `app/services/sse_manager.py` | 无需修改 | 纯内存队列，不关心来源 |
| `app/services/chat_service.py` | 无需修改 | ChatMessage 的 instance_id 是 UUID，已支持任意 shell |

**总修改量**：bridge.py 认证函数 + chat.py 实例查询泛化，其余全部复用。

---

## 11. Nanobot 项目实现注意事项

本节面向实际开发，汇总文件系统、灵魂同步、soul-agent 集成、部署编排等方面需要特别注意的细节。

### 11.1 文件系统差异与兼容

#### 11.1.1 MEMORY.md 路径不同

这是 Nanobot 与 OpenClaw 最关键的文件差异：

| 字段 | OpenClaw 路径 | Nanobot 路径 |
|------|-------------|-------------|
| memory | `MEMORY.md`（workspace 根目录） | `memory/MEMORY.md`（子目录下） |

**影响范围**：
- `deploy_service._inject_soul_to_workspace()` 中的 `SOUL_FIELD_FILE_MAP` 写入路径
- `soul_agent/adapter/nanobot.py` 的 `FIELD_TO_FILE` 映射
- `nanobot_deploy_service.py` 生成灵魂注入 SSH 命令时，需要先 `mkdir -p {workspace}/memory`
- 通过 Core 文件代理 API 访问时，路径变为 `/shells/{id}/files/memory/MEMORY.md`

**实现要点**：灵魂注入函数需要改为接收 field_file_map 参数，而非硬编码 OpenClaw 的映射：

```python
# deploy_service.py — 现有代码中 SOUL_FIELD_FILE_MAP 是模块级常量
# 改为：根据 shell_type 选择不同的映射
OPENCLAW_FIELD_FILE_MAP = { ... }   # 现有映射
NANOBOT_FIELD_FILE_MAP = {
    "soul": "SOUL.md",
    "user": "USER.md",
    "agents": "AGENTS.md",
    "tools": "TOOLS.md",
    "heartbeat": "HEARTBEAT.md",
    "memory": "memory/MEMORY.md",
}

async def _inject_soul_to_workspace(db, instance, base_dir, field_file_map=None):
    fmap = field_file_map or OPENCLAW_FIELD_FILE_MAP
    workspace = f"{base_dir}/{instance.id}/workspace"
    parts = [f"mkdir -p {workspace}", f"mkdir -p {workspace}/memory"]  # 确保子目录
    for field, filename in fmap.items():
        content = getattr(soul, field, "") or ""
        if not content.strip():
            continue
        b64 = base64.b64encode(content.encode()).decode()
        parts.append(f"echo '{b64}' | base64 -d > {workspace}/{filename}")
    ...
```

#### 11.1.2 IDENTITY.md 合并处理

Nanobot 没有独立的 IDENTITY.md 文件。Soul 数据库中的 `identity` 字段内容需要合并到 SOUL.md：

```python
# 灵魂注入时：
soul_content = (getattr(soul, "soul", "") or "").strip()
identity_content = (getattr(soul, "identity", "") or "").strip()
if identity_content:
    soul_content = soul_content + "\n\n## Identity\n\n" + identity_content

# 灵魂导入时（import_soul / push）：
# Nanobot 的 SOUL.md 不拆分 identity，整个文件内容赋给 soul 字段
# identity 字段设为空字符串
```

**注意**：这意味着从 Nanobot push 回 Core 的数据不会更新 `identity` 字段。如果同一个 Soul 同时绑定在 OpenClaw 和 Nanobot 实例上，需要在文档中明确说明这一行为差异。

#### 11.1.3 BOOTSTRAP.md 不写入

Nanobot 不使用 BOOTSTRAP.md（首次启动引导），灵魂注入时跳过该字段。FIELD_FILE_MAP 中不包含 `"bootstrap"` 键即可。

#### 11.1.4 sessions/ 和 memory/HISTORY.md 是 Nanobot 私有数据

这两个路径由 Nanobot 运行时自行管理，Core 不主动写入：

- `sessions/*.jsonl` — 对话历史，按渠道分文件（如 `telegram_8281248569.jsonl`、`cli_direct.jsonl`）
- `memory/HISTORY.md` — Nanobot 自动整理的交互摘要

**文件代理 API 可以读写这些文件**（用户通过 UI 查看会话历史），但灵魂同步不涉及它们。

#### 11.1.5 文件权限

Nanobot 容器内进程以 root 运行（与 OpenClaw 的 node 用户不同），因此：
- 灵魂注入后 **不需要** `chown -R 1000:1000`（OpenClaw 需要，因为容器内 node 用户 UID=1000）
- 如果 Nanobot 后续改为非 root 运行，需要在 Dockerfile 中定义 UID 并在部署时 chown

### 11.2 Soul-Agent 集成

#### 11.2.1 两种运行场景

Nanobot 存在两种部署模式，soul-agent 的角色不同：

| 场景 | 灵魂同步 | 文件服务 | soul-agent 角色 |
|------|---------|---------|----------------|
| **容器化部署**（ECS） | Nanobot 自身实现 | Nanobot 内置 :8081 | **不需要 sidecar**，Nanobot 直接调用 Core API |
| **本地/桌面运行** | soul-agent 代理 | soul-agent :8081 | **作为独立进程**，与本地 Nanobot 配合 |

#### 11.2.2 soul-agent serve 命令适配

当前 `soul-agent serve` 的 `--adapter` 参数默认值是 `"openclaw"`。本地场景下运行 Nanobot 时需要传入 `--adapter nanobot`：

```bash
# 本地场景：soul-agent 为本地 Nanobot 提供灵魂同步
soul-agent serve \
  --soul-id "$SOUL_ID" \
  --path ~/.nanobot/workspace \
  --adapter nanobot \
  --port 8081
```

#### 11.2.3 NanobotAdapter 的 detect() 优先级

当 workspace 中同时存在 OpenClaw 和 Nanobot 特征文件时，需要明确优先级。建议检测逻辑：

```python
class NanobotAdapter(AgentAdapter):
    def detect(self, base_path: Path) -> bool:
        base_path = base_path.expanduser().resolve()
        if not base_path.is_dir():
            return False
        # Nanobot 唯一特征：sessions/ 目录
        if (base_path / "sessions").is_dir():
            return True
        # 次要特征：memory/ 子目录 + 无 IDENTITY.md
        if (base_path / "memory").is_dir() and not (base_path / "IDENTITY.md").exists():
            return True
        return False
```

注册表的检测顺序也需要注意。`get_adapter()` 是按名称精确查找的，但如果未来加入自动检测（auto-detect），需要先检测 OpenClaw 再检测 Nanobot（因为 OpenClaw 特征更明确——有 IDENTITY.md）。

#### 11.2.4 watch_paths 排除 sessions/

soul-agent 的 file watcher 在 daemon 模式下监听 workspace 变更并自动 push。Nanobot 的 `sessions/` 目录变更非常频繁（每次对话都写入），不应触发灵魂同步 push：

```python
class NanobotAdapter(AgentAdapter):
    def watch_paths(self, base_path: Path) -> list[Path]:
        base_path = base_path.expanduser().resolve()
        paths = []
        for f in NANOBOT_FILES:  # 只监听灵魂相关文件
            paths.append(base_path / f)
        return paths
        # 不包含 sessions/ 和 memory/HISTORY.md
```

#### 11.2.5 SoulDiff 的 identity 处理

`SoulDiff` dataclass 包含 `identity` 字段。Nanobot adapter 的 `diff()` 方法应永远不设置 `diff.identity`（因为 Nanobot 不产生独立 identity 内容）：

```python
def diff(self, soul: SoulDict, base_path: Path) -> SoulDiff:
    local = self.import_soul(base_path)
    diff = SoulDiff()
    for field_name in FIELD_TO_FILE:  # 只对比 FIELD_TO_FILE 中的字段
        remote_val = soul.get(field_name) or ""
        local_val = local.get(field_name) or ""
        if remote_val != local_val:
            setattr(diff, field_name, local_val)
    # identity / bootstrap 不在 FIELD_TO_FILE 中，自动跳过
    return diff
```

### 11.3 部署编排注意事项

#### 11.3.1 容器内 Nanobot 需要实现的接口

Nanobot 容器要在 SoulStore 生态中正常运行，需要实现以下能力：

| 接口 | 用途 | 协议 |
|------|------|------|
| `GET /health` | 健康检查（compose healthcheck + Core 探测） | HTTP :8081 |
| `GET /files`, `GET/PUT/DELETE /files/{path}` | 文件服务（Core 代理转发） | HTTP :8081 |
| 灵魂同步：`GET /api/v1/sync/status`, `POST /api/v1/sync/pull`, `POST /api/v1/sync/push` | 向 Core 拉取/推送灵魂变更 | HTTP → Core API |
| 心跳上报：`PUT /api/v1/shells/{id}/heartbeat` | 上报运行状态给 Core | HTTP → Core API |

**重要**：Nanobot 的文件服务 API 必须与 soul-agent 的 fileserver 兼容（相同的路径和响应格式），因为 Core 的 `shell_files.py` 和 `openclaw_files.py`（以后是 `nanobot_files.py`）会代理调用这些端点。

soul-agent fileserver 的 API 格式（`soul_agent/fileserver/server.py`）：
- `GET /files` → `[{"name": "SOUL.md", "type": "file", "size": 123}, ...]`
- `GET /files/{path}` → 文件为 `{"content": "..."}`, 目录为文件列表
- `PUT /files/{path}` + body → `{"ok": true}`
- `DELETE /files/{path}` → `{"ok": true}`
- `POST /files/{path}` → 创建目录
- `PATCH /files/{path}` + `{"new_path": "..."}` → 重命名

#### 11.3.2 文件代理路由

需要新建 `app/api/nanobot_files.py`，与 `openclaw_files.py` 结构一致，但查询 NanobotInstance 而非 OpenClawInstance：

```python
# app/api/nanobot_files.py
router = APIRouter(prefix="/nanobot", tags=["nanobot-files"])

async def _get_instance_and_port(db, instance_id, org_id):
    instance = await nanobot_svc.get_nanobot_instance(db, instance_id, org_id=org_id)
    # ... 与 openclaw_files.py 逻辑相同
    host_port = _sidecar_host_port(instance.id)  # 复用同一端口分配策略
    return instance, host_port, f"nanobot-{_short_id(instance.id)}"
```

注意 `_sidecar_host_port()` 函数可以直接复用——它基于 UUID 计算端口，不依赖 Shell 类型。但要确保同一 ECS 上 OpenClaw sidecar 和 Nanobot 实例的端口不冲突（概率极低但存在）。

#### 11.3.3 镜像构建与分发

参照 `deploy_service.py` 中 soul-agent 的镜像管理模式：

```python
NANOBOT_IMAGE = "soulstore/nanobot:latest"

# 在 config.py 中增加：
nanobot_source_dir: str = str(_REPO_ROOT / "nanobot")  # Nanobot 源码目录

# 复用 _ensure_soul_agent_image_on_ecs 的模式：
# 1. 本地构建 → docker build -t soulstore/nanobot:latest .
# 2. 本地 ECS → 共享 Docker daemon，无需传输
# 3. 远程 ECS → docker save → SFTP → docker load
```

#### 11.3.4 compose 独立文件 + 共享网络

推荐 Nanobot 使用独立 compose 文件，但与 OpenClaw 共享 Docker bridge 网络（如果存在跨容器通信需求）：

```yaml
# docker-compose-nanobot-{ecs_short}.yml
name: soulstore-nanobot-{ecs_short}

services:
  # ... nanobot 服务定义

networks:
  soulstore-net:
    external: true    # 引用 OpenClaw compose 创建的网络
    name: soulstore-openclaw-{ecs_short}_soulstore-net
```

如果 ECS 上没有 OpenClaw 实例（纯 Nanobot 部署），则 Nanobot compose 自行创建网络：

```python
def generate_nanobot_compose(..., has_openclaw_compose: bool = False) -> str:
    ...
    if has_openclaw_compose:
        network_block = f"""networks:
  soulstore-net:
    external: true
    name: soulstore-openclaw-{ecs_short}_soulstore-net
"""
    else:
        network_block = """networks:
  soulstore-net:
    driver: bridge
"""
```

#### 11.3.5 渠道敏感配置注入

Telegram Bot Token 等敏感配置在 compose 环境变量中以明文传入（compose 文件权限需要保护）。加密/解密流程：

```
创建时: API 接收明文 bot_token → encrypt_credential() → 存入 channels JSON
部署时: 从 channels 读取 → decrypt_credential() → 写入 compose 环境变量
响应时: channels 中的敏感字段替换为 "***masked***"
```

需要定义一个敏感字段列表：

```python
CHANNEL_SENSITIVE_FIELDS = {
    "telegram": ["bot_token"],
    "slack": ["bot_token", "signing_secret"],
    "wechat": ["app_secret"],
}
```

### 11.4 建议的 Docker Compose 配置

以下是一个完整的 Nanobot 实例 compose 配置示例（由 `nanobot_deploy_service.py` 动态生成）：

```yaml
# /opt/soulstore/instances/docker-compose-nanobot-a1b2c3d4.yml
# 自动生成 — 请勿手动编辑
name: soulstore-nanobot-a1b2c3d4

services:
  # ── Nanobot 实例 ──────────────────────────────────
  nanobot-e5f6g7h8:
    image: soulstore/nanobot:latest
    pull_policy: never
    container_name: nanobot-e5f6g7h8
    restart: unless-stopped
    environment:
      # ── AI 模型 ──
      NANOBOT_MODEL_PROVIDER: "anthropic"
      NANOBOT_MODEL_NAME: "claude-sonnet-4-20250514"
      ANTHROPIC_API_KEY: "sk-ant-api03-xxxx"

      # ── Workspace ──
      NANOBOT_WORKSPACE: "/workspace"
      NANOBOT_FILE_SERVER_PORT: "8081"

      # ── Core 通信 ──
      SOULSTORE_SERVER_URL: "http://host.docker.internal:8000"
      NANOBOT_INSTANCE_ID: "e5f6g7h8-1234-5678-9abc-def012345678"
      NANOBOT_API_KEY: "sk_live_xxxx"
      NANOBOT_SOUL_ID: "a1b2c3d4-5678-9abc-def0-123456789abc"
      NANOBOT_SYNC_INTERVAL: "30"

      # ── Bridge WS（Web UI 对话通道）──
      NANOBOT_BRIDGE_WS_URL: "ws://host.docker.internal:8000/api/v1/bridge/ws"
      NANOBOT_BRIDGE_TOKEN: "brg_xxxx"

      # ── 渠道：Telegram ──
      TELEGRAM_BOT_TOKEN: "123456789:ABCdefGHIjklMNOpqrsTUVwxyz"
      TELEGRAM_ALLOWED_USERS: "8281248569,1234567890"

      # ── 安全 ──
      NANOBOT_EXEC_RESTRICT_WORKSPACE: "true"
      NANOBOT_EXEC_TIMEOUT: "60"
      NANOBOT_EXEC_BLOCKED_COMMANDS: "rm -rf,format,dd,shutdown,reboot"

    volumes:
      - /opt/soulstore/instances/e5f6g7h8-1234-5678-9abc-def012345678/workspace:/workspace

    ports:
      - "127.0.0.1:21234:8081"    # 文件服务，端口由 _sidecar_host_port(uuid) 计算

    networks:
      - soulstore-net

    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M

    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:8081/health || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 15s

    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

  # ── 第二个 Nanobot 实例（同一 ECS 上可以有多个）──
  nanobot-i9j0k1l2:
    image: soulstore/nanobot:latest
    pull_policy: never
    container_name: nanobot-i9j0k1l2
    restart: unless-stopped
    environment:
      NANOBOT_MODEL_PROVIDER: "openai"
      NANOBOT_MODEL_NAME: "gpt-4o"
      OPENAI_API_KEY: "sk-xxxx"
      NANOBOT_WORKSPACE: "/workspace"
      NANOBOT_FILE_SERVER_PORT: "8081"
      SOULSTORE_SERVER_URL: "http://host.docker.internal:8000"
      NANOBOT_INSTANCE_ID: "i9j0k1l2-..."
      NANOBOT_API_KEY: "sk_live_yyyy"
      NANOBOT_SOUL_ID: "b2c3d4e5-..."
      NANOBOT_SYNC_INTERVAL: "30"
      # 无 Telegram — 仅 HTTP 渠道
    volumes:
      - /opt/soulstore/instances/i9j0k1l2-.../workspace:/workspace
    ports:
      - "127.0.0.1:25678:8081"
    networks:
      - soulstore-net
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:8081/health || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 15s
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

networks:
  soulstore-net:
    driver: bridge
```

#### Compose 配置说明

| 配置项 | 说明 |
|--------|------|
| `pull_policy: never` | 镜像通过 Core 构建/传输到 ECS，不从 registry 拉取 |
| `ports: "127.0.0.1:${port}:8081"` | 仅绑定 localhost，Core 通过 SSH direct-tcpip 访问 |
| `memory: 512M` | Nanobot 比 OpenClaw 轻量（Python vs Node.js + Gateway），默认 512M 足够 |
| `logging.max-size: 10m` | 限制日志文件大小，防止磁盘膨胀 |
| `NANOBOT_BRIDGE_*` | Bridge WS 连接配置，Web UI 对话通道 |
| `NANOBOT_EXEC_*` | exec 工具安全限制（沙箱配置） |
| `NANOBOT_SYNC_INTERVAL` | 灵魂同步轮询间隔（秒），Nanobot 自行实现 pull/push |

#### 与 OpenClaw Compose 对比

```
OpenClaw 每实例 = openclaw 容器 + soul-agent sidecar 容器（2 个 service）
Nanobot 每实例 = nanobot 容器（1 个 service，内置文件服务 + 同步）
```

| 对比项 | OpenClaw | Nanobot |
|--------|----------|---------|
| Service 数/实例 | 2（openclaw + soul-agent） | 1 |
| 总内存/实例 | ~2.25 GB (2G + 256M) | ~512 MB |
| 需要 plugin 卷挂载 | 是（soul-bridge-plugin） | 否 |
| 需要 config 卷 | 是（openclaw.json） | 否（环境变量足够） |
| 配置热更新 | 需重新生成 openclaw.json + restart | 环境变量变更需 recreate |

### 11.5 Nanobot 容器入口与启动流程

Nanobot 容器启动后的预期行为：

```
容器启动
│
├── 1. 读取环境变量（NANOBOT_*、渠道 Token 等）
├── 2. 初始化 workspace（检查/创建 memory/ 和 sessions/ 子目录）
├── 3. 启动文件服务 HTTP（:8081）
│      ├── GET /health → {"status": "ok", "version": "0.3.1", "channels": ["telegram"]}
│      └── GET/PUT/DELETE /files/... → 文件操作
├── 4. 灵魂同步：首次从 Core 拉取灵魂数据写入 workspace
│      └── GET {SOULSTORE_SERVER_URL}/api/v1/sync/pull?soul_id={NANOBOT_SOUL_ID}
├── 5. 建立 Bridge WS 连接（Web UI 对话通道）
│      ├── WS connect → {NANOBOT_BRIDGE_WS_URL}
│      ├── 发送 connect 帧（auth.token = NANOBOT_BRIDGE_TOKEN）
│      └── 主循环：接收 chat.send 请求 → 调用 LLM → 返回 event 帧
├── 6. 启动灵魂同步轮询（每 NANOBOT_SYNC_INTERVAL 秒）
│      ├── 检查 Core 是否有更新 → pull
│      ├── 检查本地文件是否有变更 → push
│      └── 发送心跳 → PUT /shells/{NANOBOT_INSTANCE_ID}/heartbeat
├── 7. 启动渠道适配器
│      ├── Telegram: 启动 polling / webhook
│      ├── HTTP: 启动 HTTP chat API
│      └── CLI: (容器内一般不启用)
└── 8. 启动心跳任务
       └── 每 30 分钟检查 HEARTBEAT.md，有任务则执行
```

### 11.6 Config (settings) 扩展

`soulstore-core/app/config.py` 中需要新增：

```python
class Settings(BaseSettings):
    ...
    # Nanobot 源码目录（含 Dockerfile），用于本地构建镜像
    nanobot_source_dir: str = str(_REPO_ROOT / "nanobot")
```

### 11.7 Alembic 迁移注意

创建 `nanobot_instances` 表时，参照 `004_shell_inheritance_openclaw.py` 的模式：

```python
def upgrade():
    op.create_table(
        "nanobot_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("shells.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("model_provider", sa.String, nullable=True),
        sa.Column("model_name", sa.String, nullable=True),
        sa.Column("api_key_encrypted", sa.Text, nullable=True),
        sa.Column("bridge_token", sa.Text, nullable=True),
        sa.Column("bridge_connected", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("nanobot_config", postgresql.JSON, nullable=True),
        sa.Column("channels", postgresql.JSON, nullable=False, server_default="{}"),
        sa.Column("deploy_status", sa.String, nullable=False, server_default="pending"),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("docker_compose_hash", sa.String, nullable=True),
        sa.Column("nanobot_version", sa.String, nullable=True),
        sa.Column("active_channels", postgresql.ARRAY(sa.String(128)),
                  nullable=False, server_default="{}"),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("available_bins", postgresql.ARRAY(sa.String(128)),
                  nullable=False, server_default="{}"),
        sa.Column("available_env", postgresql.ARRAY(sa.String(128)),
                  nullable=False, server_default="{}"),
        sa.Column("platform_os", sa.String(32), nullable=False, server_default="linux"),
    )

    op.create_index(
        "ix_nanobot_instances_bridge_token",
        "nanobot_instances", ["bridge_token"], unique=True,
    )

def downgrade():
    op.drop_index("ix_nanobot_instances_bridge_token")
    op.drop_table("nanobot_instances")
```

**注意**：不需要修改 `shells` 表，`shell_type="nanobot"` 的值会自动写入已有的 `shell_type` 列。

### 11.8 常见陷阱清单

| 陷阱 | 说明 | 防范 |
|------|------|------|
| 多态查询返回 NanobotInstance | `select(Shell)` 会自动 JOIN nanobot_instances，确保模型已在 `__init__.py` 中导入 | 在 `app/models/__init__.py` 添加 `from app.models.nanobot_instance import NanobotInstance` |
| bridge.py 只查 OpenClaw | `_authenticate_plugin()` 只查 `OpenClawInstance.bridge_token`，Nanobot 连不上 | 增加 NanobotInstance 查询（见 10.2.3） |
| chat.py 只查 OpenClaw | `send_message()` 等端点硬编码 `oc_svc.get_openclaw_instance`，Nanobot 实例 404 | 泛化为按 shell_type 分发查询（见 10.2.4） |
| bridge_token 唯一索引跨表 | OpenClaw 和 Nanobot 各有独立的 bridge_token 唯一索引，理论上两张表可能有相同 token 值 | token 生成使用足够长的随机串（uuid4），冲突概率可忽略 |
| 端口冲突 | 同一 ECS 上 OpenClaw sidecar 和 Nanobot 实例可能算出相同端口 | `_sidecar_host_port()` 基于 UUID 前 2 字节，不同实例 UUID 冲突概率约 0.45%/10 实例。部署时检测端口占用 |
| compose 文件名冲突 | OpenClaw 使用 `docker-compose-{ecs_short}.yml`，Nanobot 必须用不同名称 | 使用 `docker-compose-nanobot-{ecs_short}.yml` |
| `DELETE /shells/{id}` teardown | 通用删除端点需要根据 shell_type 调度正确的 teardown 逻辑 | 在 `shells.py` 的 delete handler 中检查 `shell.shell_type`，调用对应的 teardown |
| channels JSON 中的敏感数据 | 直接返回 channels 会泄露 bot_token | Response 序列化前过滤敏感字段 |
| soul-agent 不识别 nanobot adapter | 未注册到 registry 会抛出 `ValueError: Unknown adapter: nanobot` | 确保 `adapter/registry.py` 中添加 nanobot 条目 |
| Nanobot 容器时区 | cron 和心跳任务依赖正确时区 | compose 中注入 `TZ: Asia/Shanghai` 或由用户配置 |
| Bridge WS 断线重连 | Nanobot WS Client 断线后 Core 标记 bridge_connected=false，前端看到"离线" | Nanobot 内置指数退避重连（baseMs=1000, maxMs=30000），与 soul-bridge-plugin 策略一致 |

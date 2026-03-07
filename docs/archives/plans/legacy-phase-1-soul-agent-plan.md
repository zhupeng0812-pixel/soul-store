# Soul-Agent 设计与功能文档

**版本**: v0.1  
**日期**: 2026-02-28  
**状态**: 设计定稿，实现进行中

---

## 一、定位与目标

Soul-Agent 是运行在终端设备上的轻量客户端，负责：

1. **设备注册为壳**：向 SoulStore Core 注册当前设备，使 Web/其他客户端可发现并管理该壳。
2. **灵魂拉取与同步**：从 Core 拉取绑定的灵魂，转换为本地 Agent（如 OpenClaw）格式；将本地变更同步回 Core。
3. **壳文件服务**：暴露 REST File API，供 Core 中继或客户端直连，实现远程浏览/读写壳上文件。
4. **适配层**：将 Core 统一的灵魂 JSON 与各终端 Agent 的目录/文件格式互转。

与 Core、UI、ECS 的关系：

- **Core**：提供 REST API（灵魂/模板/壳/同步/认证/ECS 等）；壳文件中继将请求转发到 Soul-Agent File API。
- **Soul-UI**：通过 Core 管理灵魂/壳/ECS；壳文件管理器通过 Core 访问壳文件（中继模式）；ECS 页面可远程 SSH 执行 soul-agent 命令。
- **Soul-Agent**：使用 Core 的认证（JWT 或 API Key）、调用 Core API、提供 File API 供 Core 或直连访问。
- **ECS 资源池**：ECS 是壳的资源池，Soul-Agent 安装并运行在 ECS 上；通过 UI 远程 SSH 执行 `soul-agent init` 即可将 ECS 注册为壳。

---

## 二、技术栈

| 项目       | 选型           | 说明 |
|------------|----------------|------|
| 语言       | Python 3.12+    | 与 Core 一致，便于复用类型与逻辑 |
| CLI        | Typer + Rich   | 类型安全、友好输出 |
| HTTP 客户端 | httpx          | 异步、与 Core 通信 |
| 本地存储   | SQLite（aiosqlite） | 离线缓存灵魂、配置、绑定关系 |
| 文件监听   | watchfiles     | 检测本地灵魂文件变更 |
| 配置       | YAML/TOML      | 本地配置与 root_paths |
| 文件服务   | FastAPI + uvicorn | 轻量 REST File API |

---

## 三、功能清单

### 3.1 认证（P0）

| 功能     | 说明 |
|----------|------|
| login    | 交互式输入 server、username、password；调用 Core `POST /auth/login`，将 access/refresh token 写入本地存储 |
| logout   | 清除本地 token 与 server 配置（可选保留 server URL） |

- 支持 `--server` 指定 Core 地址；支持 API Key 方式（如 `--apikey xxx`）替代账号密码。
- Token 存储路径：可配置，默认 `~/.soul-agent/tokens.json` 或 SQLite 中。

### 3.2 设备注册为壳（P0）

| 功能 | 说明 |
|------|------|
| init | 初始化当前设备并向 Core 注册为壳；需已 login |

- 调用 Core `POST /api/v1/shells`，上报：name、agent_type（如 openclaw）、endpoints（含 `file_service`）、capabilities（file_management.root_paths、max_upload_mb 等）、hardware（os、arch、cpu、memory 等）。
- 将返回的 shell_id 与本地配置持久化，供后续 pull/push、文件服务上报使用。
- 若已注册（本地已有 shell_id），可支持 `soul-agent init --refresh` 更新端点或能力。
- **ECS 场景**：在 ECS 上安装 soul-agent 后，通过 UI 远程 SSH 执行 `soul-agent login --server <url> --apikey <key> && soul-agent init`，即可将 ECS 注册为壳。Core 注册壳成功后，可自动关联对应的 ECS 记录（通过 IP 匹配或手动关联）。

### 3.3 灵魂拉取与同步（P0）

| 命令 | 说明 |
|------|------|
| pull \<soul-id\> | 从 Core 拉取指定灵魂（GET soul 或 sync/pull），经适配器写入本地目录 |
| push [--path PATH] | 将本地目录变更通过 sync/push 推送到 Core |
| sync --once | 单次同步：先 pull 再 push（或按状态决定方向） |
| sync --watch | 监听本地文件变更，有变更时执行 push |
| status | 显示本地已拉取的灵魂、版本、同步状态 |

- **pull**：可选 `--adapter openclaw`、`--path ~/.openclaw`；拉取后根据 adapter 写出 SOUL.md、IDENTITY.md 等。
- **push**：根据 adapter 从本地目录生成 Soul 字段（soul、identity、user 等），与本地缓存版本比较，调用 `POST /sync/push`（base_version + 变更字段）。
- **sync/status**：依赖 Core `GET /sync/status?soul_id=xxx&local_version=yyy` 与本地缓存；展示是否有远程更新、是否需 push。

### 3.4 模板与灵魂创建（P0）

| 命令 | 说明 |
|------|------|
| templates | 列出 Core 可用模板（GET /templates 或 /templates/builtin） |
| create --template \<tmpl-id\> | 从模板创建灵魂（交互式填 name 等，调用 Core POST /souls） |
| create --blank | 空白创建灵魂 |

- 创建后可选是否立即 `pull` 到本地。

### 3.5 壳文件服务（P0）

| 功能 | 说明 |
|------|------|
| 本地 File API | 在壳上启动 HTTP 服务，提供 REST 文件接口，供 Core 中继或直连 |

**端点设计**（与 phase-1-mvp 一致）：

```
GET    /files                     # 列出已授权的根目录（返回 root_paths 或首层目录）
GET    /files/*path               # 浏览目录（返回子项列表）或读取文件内容（文本返回内容，二进制可 base64 或流）
GET    /files/*path?download=true # 下载文件（二进制流）
PUT    /files/*path               # 上传/覆盖文件
POST   /files/*path               # 创建目录
DELETE /files/*path               # 删除文件或目录
GET    /files/*path?stat=true     # 获取文件元信息（大小、修改时间等）
```

- **认证**：请求需携带 `Authorization: Bearer <token>`；token 可为 JWT（与 Core 一致）或 API Key。Core 中继时转发 UI 的 Bearer token 到 Agent。
- **沙箱**：仅允许访问注册时声明的 `root_paths`，禁止路径遍历（如 `..`）。
- **限制**：单文件上传限制（如 50MB）、可配置。

### 3.6 心跳（P1）

- 定期调用 Core `PUT /shells/:id/heartbeat`，上报 health（status、last_heartbeat、cpu_usage_pct、memory_usage_pct 等）、可选 endpoints 更新。
- 可与文件服务同进程内定时执行，或单独后台任务。

### 3.7 列出绑定灵魂（P0）

| 命令 | 说明 |
|------|------|
| list | 调用 Core GET /possessions（或 GET /souls 按权限），列出当前用户/壳绑定的灵魂 |

---

## 四、适配器设计

### 4.1 抽象接口

与 phase-1-mvp 一致，适配器负责：

- **detect(base_path)**：检测指定路径是否为该类型 Agent 的根目录。
- **export_soul(soul, target_path)**：将 Core 灵魂（JSON 字段）导出为本地文件（如 SOUL.md、IDENTITY.md）。
- **import_soul(source_path)**：从本地目录读取并组装为 Core 灵魂格式（各字段字符串）。
- **watch_paths(base_path)**：返回需要监听变更的文件路径列表。
- **diff(soul, base_path)**：比较当前灵魂与本地目录，返回字段级差异（用于 push 时只传变更字段）。

### 4.2 OpenClaw 适配器（P0）

- **目录结构**：`SOUL.md`、`IDENTITY.md`、`USER.md`、`AGENTS.md`、`BOOTSTRAP.md`、`TOOLS.md`、`HEARTBEAT.md`、`MEMORY.md` 等，与 Core Soul 字段一一对应。
- **export_soul**：将 soul.identity、soul.user 等写入对应 .md 文件。
- **import_soul**：读取各 .md 文件内容，缺失文件用空字符串。
- **watch_paths**：上述 .md 文件及可选 skills/ 等目录。

### 4.3 通用适配器（P1）

- 单文件 `soul.json` 或目录 `soul/` 下多文件，与 Core 字段名一致；便于非 OpenClaw 的 Agent 或调试。

---

## 五、本地存储与配置

### 5.1 目录与文件

- **配置根目录**：默认 `~/.soul-agent/`（可环境变量 `SOUL_AGENT_HOME` 覆盖）。
- **文件建议**：
  - `config.yaml` 或 `config.toml`：server_url、default_adapter、default_path、file_service.port、root_paths 等。
  - `tokens.json` 或 SQLite 表：access_token、refresh_token、expires_at；或使用 SQLite 统一存储。
  - `cache.db`（SQLite）：本地灵魂缓存（soul_id、version、各字段快照）、shell_id、绑定关系、同步状态。

### 5.2 配置项示例

```yaml
server_url: "https://soulstore.example.com"
default_adapter: "openclaw"
default_path: "~/.openclaw"
file_service:
  port: 8081
  root_paths:
    - "~/.openclaw"
    - "~/workspace"
  max_upload_mb: 50
```

---

## 六、与 Core 的对接要点

### 6.1 认证

- **登录**：`POST /api/v1/auth/login` → `{ "access_token", "refresh_token", "expires_in" }`；refresh 用 `POST /api/v1/auth/refresh`（body 含 refresh_token）。
- **API Key**：请求头 `Authorization: Bearer <api_key>` 或 `X-API-Key: <api_key>`（以 Core 实现为准）；用于无交互场景（如 CI/壳服务）。

### 6.2 壳注册

- **创建壳**：`POST /api/v1/shells`，body 含 name、agent_type、endpoints（必须含 file_service，如 `http://<本机>:8081`）、capabilities（file_management.root_paths 等）、hardware。
- **心跳**：`PUT /api/v1/shells/:id/heartbeat`，body 含 health、可选 endpoints。

### 6.3 同步

- **状态**：`GET /api/v1/sync/status?soul_id=xxx&local_version=yyy` → `{ "soul_id", "version", "has_update" }`。
- **拉取**：`POST /api/v1/sync/pull`，body `{ "soul_id", "from_version" }` → 返回当前灵魂各字段与 version。
- **推送**：`POST /api/v1/sync/push`，body `{ "soul_id", "base_version", "name?", "soul?", "identity?", ... }` → `{ "new_version", "status" }`。

### 6.4 壳文件中继

- Core 收到 `GET /api/v1/shells/:id/files` 或 `/files/{path}` 时，根据 shell 的 `endpoints.file_service` 转发到 Soul-Agent 的 `GET /files` 或 `GET /files/{path}`。
- Core 转发时携带原始请求的 `Authorization`（若存在），Soul-Agent 校验 Bearer token（可调用 Core 校验或本地校验 JWT 签名）。

---

## 七、CLI 命令汇总

```bash
# 认证
soul-agent login [--server URL]
soul-agent logout

# 设备与壳
soul-agent init [--refresh]

# 灵魂
soul-agent list
soul-agent pull <soul-id> [--adapter openclaw] [--path DIR]
soul-agent push [--path DIR]
soul-agent sync --once | --watch [--path DIR]
soul-agent status

# 模板与创建
soul-agent templates
soul-agent create --template <tmpl-id> | --blank

# 文件服务（常驻）
soul-agent serve [--port 8081]
```

- `serve` 可单独运行，也可与 `init` 后台一起启动（由用户或 systemd 管理）。

---

## 八、项目结构（实现）

```
soul-agent/
├── pyproject.toml
├── soul_agent/
│   ├── __init__.py
│   ├── cli.py              # Typer 入口
│   ├── config.py           # 配置加载（YAML/TOML + 环境变量）
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── login.py        # 交互式登录、token 获取
│   │   └── token_store.py  # 本地 token 存储与刷新
│   ├── client/
│   │   ├── __init__.py
│   │   └── api_client.py   # httpx 封装、自动附带 token、Core API 方法
│   ├── adapter/
│   │   ├── __init__.py
│   │   ├── base.py         # AgentAdapter 抽象基类
│   │   ├── openclaw.py     # OpenClaw 适配器
│   │   └── generic.py      # 通用适配（可选）
│   ├── cache/
│   │   ├── __init__.py
│   │   └── local_cache.py  # SQLite 灵魂缓存、shell_id、绑定
│   ├── sync/
│   │   ├── __init__.py
│   │   └── sync_engine.py  # pull/push/sync 逻辑
│   ├── fileserver/
│   │   ├── __init__.py
│   │   ├── server.py       # FastAPI 应用、uvicorn 启动
│   │   ├── routes.py       # GET/PUT/POST/DELETE /files
│   │   └── sandbox.py      # root_paths 解析、路径遍历检查
│   └── watcher/
│       ├── __init__.py
│       └── file_watcher.py # watchfiles 封装、回调
└── tests/
    ├── test_adapter.py
    └── test_sync.py
```

---

## 九、实现顺序建议

1. **配置与认证**：config 加载、login/logout、token 存储与刷新、api_client 基础封装。
2. **Core API 封装**：auth、souls、templates、shells、sync、possessions 的调用方法。
3. **适配器**：base 抽象、OpenClaw 的 export_soul/import_soul/detect/watch_paths/diff。
4. **pull/push/status**：sync_engine 使用 api_client 与 adapter，实现 pull、push、status；CLI 命令挂接。
5. **init 与 list**：shell 注册、list 绑定灵魂、templates、create。
6. **文件服务**：sandbox、routes、server；CLI `serve`。
7. **本地缓存**：SQLite 缓存灵魂与版本，支撑离线与 diff。
8. **文件监听**：watcher 与 sync --watch。
9. **心跳**（P1）：定时 heartbeat 调用。

---

## 十、参考

- `docs/archives/plans/legacy-phase-1-platform-mvp-plan.md`：架构、Soul-Agent 小节、同步流程、项目结构。
- `docs/archives/plans/legacy-phase-1-ecs-mvp-plan.md`：ECS 资源池设计，Soul-Agent 在 ECS 上的安装与初始化流程。
- `docs/archives/summary/legacy-phase-1-summary-and-next-steps.md`：Core/UI 完成情况与 Soul-Agent 在整体中的位置。
- soulstore-core：`app/api/`、`app/schemas/sync.py`、`app/services/sync_service.py`、`app/api/shell_files.py`。

# OpenClaw 实例部署流程全链路分析

> 本文档完整梳理一个 OpenClaw 实例从创建到容器运行的部署全过程，包括两条路径：**自动化部署**（Core API → SSH → Docker）和**手动本地部署**（setup.sh），分析每一步涉及的代码、配置文件和数据流。

---

## 一、部署总览

### 1.1 两条部署路径

```
路径 A: 自动化部署（生产路径）
  UI 点击"部署" → Core API → deploy_service.py → SSH → ECS → Docker

路径 B: 手动本地部署（开发路径）
  开发者执行 setup.sh → 读 .env + Core API → 渲染 openclaw.json → docker compose up
```

### 1.2 自动化部署时序图

```
用户浏览器                Core API                 deploy_service.py         SSH → ECS
    │                      │                            │                      │
    │ POST /shells/        │                            │                      │
    │  openclaw/:id/deploy │                            │                      │
    │ ─────────────────→   │                            │                      │
    │                      │ 校验实例 + 权限             │                      │
    │                      │ update status→"deploying"  │                      │
    │                      │                            │                      │
    │                      │ deploy_instance()          │                      │
    │                      │ ───────────────────────→   │                      │
    │                      │                            │                      │
    │                      │          ┌── Step 1: 生成 openclaw.json           │
    │                      │          │                 │                      │
    │                      │          ├── Step 2: SSH 创建目录 + 写入配置      │
    │                      │          │                 │ ──── mkdir + cat ──→ │
    │                      │          │                 │ ←── exit 0 ───────── │
    │                      │          │                 │                      │
    │                      │          ├── Step 3: 生成 docker-compose.yml      │
    │                      │          │   (包含该 ECS 上所有实例)               │
    │                      │          │                 │ ──── cat > yml ───→  │
    │                      │          │                 │ ←── exit 0 ───────── │
    │                      │          │                 │                      │
    │                      │          └── Step 4: docker compose up -d        │
    │                      │                            │ ──── up -d ───────→ │
    │                      │                            │ ←── exit 0 ───────── │
    │                      │                            │                      │
    │                      │ update status→"deployed"   │                      │
    │ ←───── 200 OK ───── │                            │                      │
    │                      │                            │                      │
    │                      │   (异步) Bridge WS 连接    │                      │
    │                      │ ←─────────────────── soul-bridge-plugin ──────── │
    │                      │ bridge_connected=true      │                      │
```

---

## 二、自动化部署详解（路径 A）

### 2.1 入口：API 端点

**文件**: `soulstore-core/app/api/shells.py`

```python
@router.post("/openclaw/{shell_id}/deploy")
async def deploy_openclaw_instance(shell_id, db, current_user):
```

**流程**:
1. 校验用户权限（`require_permissions("shell:deploy")`）
2. 查询 `OpenClawInstance`，检查 `ecs_id` 存在
3. 更新 `deploy_status` → `"deploying"`
4. 从 `settings.bridge_ws_url` 获取 Core 的 Bridge WS 地址（默认 `ws://localhost:8000/api/v1/bridge/ws`）
5. 调用 `deploy_service.deploy_instance(db, instance, core_ws_url)`
6. 成功返回 200 + 实例信息，失败返回 500

### 2.2 核心逻辑：deploy_service.py

**文件**: `soulstore-core/app/services/deploy_service.py`

`deploy_instance()` 函数分 5 步执行：

#### Step 1: 生成 openclaw.json

**函数**: `generate_openclaw_config(instance, core_bridge_ws_url)`

**输入**:
- `instance`: OpenClawInstance 对象（含 gateway_token、bridge_token、model_provider、model_name、api_key_encrypted）
- `core_bridge_ws_url`: Core 的 Bridge WS 端点地址

**输出**: Python dict，序列化为 JSON 后写入 ECS

**生成的 openclaw.json 结构**:

```json
{
  "models": {
    "mode": "merge",
    "providers": {
      "<provider>": {           // 如 "google"、"anthropic"
        "apiKey": "<解密后明文>"
      }
    }
  },
  "agents": {
    "defaults": {
      "model": {
        "primary": "<model_name>"   // 如 "google/gemini-3-flash-preview"
      },
      "workspace": "/home/node/.openclaw/workspace",
      "compaction": { "mode": "safeguard" },
      "maxConcurrent": 4,
      "subagents": { "maxConcurrent": 8 }
    },
    "list": [
      { "id": "main", "default": true, "subagents": { "allowAgents": ["*"] } }
    ]
  },
  "gateway": {
    "port": 18789,
    "mode": "local",
    "bind": "lan",
    "auth": { "mode": "token", "token": "<gateway_token 解密后明文>" },
    "reload": { "mode": "hot", "debounceMs": 300 }
  },
  "plugins": {
    "load": { "paths": ["/app/plugins/soul-bridge"] },
    "entries": {
      "soul-bridge": {
        "config": {
          "bridge": {
            "url": "<core_bridge_ws_url>",
            "token": "<bridge_token>",
            "userId": "<instance_id>"
          },
          "gateway": {
            "url": "ws://127.0.0.1:18789",
            "token": "<gateway_token>",
            "clientId": "bridge-<inst_short>"
          },
          "retry": { "baseMs": 1000, "maxMs": 30000, "maxAttempts": 0 }
        }
      }
    }
  }
}
```

**修改位置**:

| 部署路径 | 修改文件 | 修改方式 |
|----------|----------|----------|
| 路径 A: 自动化部署 | `soulstore-core/app/services/deploy_service.py` → `generate_openclaw_config()` 函数 | 修改 Python dict 构建逻辑（约第 82-136 行） |
| 路径 B: 手动本地部署 | `openclaw-local/openclaw.json.template` | 直接编辑 JSON 模板文件 |

> 两处必须保持同步。当前已知路径 A 缺少路径 B 中验证过的配置项（详见第七章"当前存在的问题"）。建议后续统一为：`deploy_service.py` 读取一个共享的模板/配置构建器，避免两处逻辑分叉。

**关键数据来源**:

| 配置项 | 数据来源 | 加密处理 |
|--------|----------|----------|
| `models.providers.<p>.apiKey` | `instance.api_key_encrypted` | Fernet 解密 (`decrypt_credential`) |
| `gateway.auth.token` | `instance.gateway_token` | Fernet 解密 |
| `plugins.entries.soul-bridge.config.bridge.token` | `instance.bridge_token` | 明文存储（用于 plugin WS 认证） |
| `plugins.entries.soul-bridge.config.bridge.url` | `settings.bridge_ws_url` | 配置文件 |
| `agents.defaults.model.primary` | `instance.model_name` | 明文 |

**注意**: `gateway_token` 和 `api_key` 在数据库中加密存储，部署时解密写入配置文件。`bridge_token` 是明文存储的（因为 Core 需要用它来匹配 WS 连接）。

#### Step 2: SSH 创建目录 + 写入配置

**执行命令**:
```bash
mkdir -p /opt/soulstore/instances/<instance_id>/config && \
mkdir -p /opt/soulstore/instances/<instance_id>/workspace && \
cat > /opt/soulstore/instances/<instance_id>/config/openclaw.json << 'EOFCFG'
{...生成的JSON...}
EOFCFG
```

**ECS 上的目录结构**:
```
/opt/soulstore/
├── instances/
│   └── <instance_id>/                    # 每个实例一个目录
│       ├── config/
│       │   └── openclaw.json             # 挂载为 /home/node/.openclaw
│       └── workspace/                    # 挂载为 /home/node/.openclaw/workspace
│           ├── AGENTS.md                 # OpenClaw 自动生成（目前非 Soul 内容）
│           ├── BOOTSTRAP.md
│           └── ...
├── plugins/
│   └── soul-bridge/                      # bridge-plugin 编译产物
│       ├── index.js
│       ├── openclaw.plugin.json
│       └── ...
└── docker-compose-<ecs_short>.yml        # 该 ECS 上所有实例的 compose 文件
```

#### Step 3: 生成 docker-compose.yml

**函数**: `generate_compose(instances, ecs_id)`

**关键逻辑**: 查询该 ECS 上**所有** OpenClaw 实例，生成一个包含所有实例服务定义的 compose 文件。

**生成的 docker-compose.yml**:

```yaml
name: soulstore-openclaw-<ecs_short>

services:
  openclaw-<inst_short>:
    image: ghcr.io/openclaw/openclaw:latest
    container_name: openclaw-<inst_short>
    restart: unless-stopped
    environment:
      HOME: /home/node
      OPENCLAW_GATEWAY_TOKEN: <gateway_token 明文>
      GOOGLE_API_KEY: <api_key 明文>           # 根据 provider 动态命名
    volumes:
      - /opt/soulstore/instances/<id>/config:/home/node/.openclaw
      - /opt/soulstore/instances/<id>/workspace:/home/node/.openclaw/workspace
      - /opt/soulstore/plugins/soul-bridge:/app/plugins/soul-bridge:ro
    command: ["node", "openclaw.mjs", "gateway", "--bind", "lan", "--port", "18789"]
    networks:
      - soulstore-net
    healthcheck:
      test: ["CMD-SHELL", "node openclaw.mjs health --token \"$OPENCLAW_GATEWAY_TOKEN\" 2>/dev/null || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 20s

  # ... 该 ECS 上的其他实例 ...

networks:
  soulstore-net:
    driver: bridge
```

**写入位置**: `/opt/soulstore/docker-compose-<ecs_short>.yml`

**注意**: 每次部署任何一个实例，compose 文件都会重新生成并包含该 ECS 上所有实例的定义。这意味着多实例共享同一个 compose 文件和 Docker network。

#### Step 4: Docker Compose Up

**执行命令**:
```bash
docker compose -f /opt/soulstore/docker-compose-<ecs_short>.yml up -d openclaw-<inst_short>
```

只启动/更新目标实例的容器，不影响同 ECS 上的其他实例。

**超时**: 120 秒

#### Step 5: 更新数据库状态

成功后更新实例记录：
- `deploy_status` → `"deployed"`
- `docker_compose_hash` → compose 文件的 SHA256（前 16 字符）
- `deployed_at` → 当前 UTC 时间
- `openclaw_config` → 生成的 JSON 配置（存入 JSON 列）
- `health.status` → `"starting"`

### 2.3 SSH 执行层

**文件**: `soulstore-core/app/services/ssh_service.py`

**库**: `asyncssh`（异步 SSH 客户端）

**凭证获取链路**:
```
deploy_service → ssh_service.execute_command(db, ecs_id, cmd)
                     → ecs_service.get_ssh_credentials(db, ecs_id)
                         → 查询 EcsInstance + EcsSshCredential
                         → decrypt_credential() 解密密码/私钥
                     → asyncssh.connect(host, port, username, password/key)
                     → conn.run(command)
```

**认证方式**:
- `password`: 密码认证（从 `ecs_ssh_credentials.encrypted_password` 解密）
- `key`: 私钥认证（从 `encrypted_private_key` + `encrypted_passphrase` 解密）

**安全设置**: `known_hosts=None`（跳过主机指纹验证，适合内部 ECS 管理场景）

### 2.4 数据实体关系

```
EcsInstance                    OpenClawInstance (继承 Shell)
┌─────────────┐               ┌──────────────────────┐
│ id           │←─── ecs_id ──│ id (= shell.id)      │
│ ssh_host     │               │ gateway_token (加密)  │
│ ssh_port     │               │ bridge_token (明文)   │
│ ssh_username │               │ model_provider       │
│ ssh_auth_type│               │ model_name           │
└──────┬──────┘               │ api_key_encrypted    │
       │                      │ deploy_status        │
       │ 1:1                  │ openclaw_config (JSON)│
       │                      │ bridge_connected     │
┌──────┴──────┐               │ soul_id (可选)       │
│EcsSshCred   │               └──────────────────────┘
│ enc_password │
│ enc_priv_key │
│ enc_passphrase│
└─────────────┘
```

---

## 三、Phase 2 手动本地部署（路径 B，即将废弃）

> **注意**: 路径 B 是 Phase 2 期间为快速验证 E2E 链路而创建的手动部署方式。Phase 3 将统一为路径 A（SSH 自动化部署），本地开发也通过 SSH 连接 `127.0.0.1` 走同一条代码路径。路径 B 的 `openclaw-local/` 目录将作为历史参考保留，不再作为主要部署方式。

### 3.1 文件结构

```
openclaw-local/
├── .env                           # 环境变量（Token、API Key、端口）
├── setup.sh                       # 一键部署脚本
├── openclaw.json.template         # 配置模板（含占位符）
├── docker-compose.yml             # Docker Compose 定义
└── data/
    ├── config/
    │   └── openclaw.json          # 运行时生成（gitignore）
    └── workspace/                 # OpenClaw workspace（gitignore）
```

### 3.2 setup.sh 执行流程

```
setup.sh
  │
  ├── 1. load_env()
  │      读取 .env，逐行 export 变量
  │
  ├── 2. check_api_key()
  │      验证 GOOGLE_API_KEY 非空
  │
  ├── 3. 健康检查
  │      curl http://localhost:8000/health
  │      检查 soul-bridge-plugin/dist/index.js 存在
  │
  ├── 4. render_config()
  │   │
  │   ├── 4a. 登录 Core API 获取 JWT token
  │   │       POST /auth/login → access_token
  │   │
  │   ├── 4b. 查询实例列表，找到 "local-dev-agent" 的 instance_id
  │   │       GET /shells/openclaw/list → 匹配 name
  │   │
  │   └── 4c. Python 脚本渲染模板
  │           读取 openclaw.json.template
  │           替换 ${GOOGLE_API_KEY}、${OPENCLAW_GATEWAY_TOKEN}、
  │                ${BRIDGE_TOKEN}、${INSTANCE_ID}
  │           移除无 apiKey 的 provider
  │           写入 data/config/openclaw.json
  │
  ├── 5. docker compose up -d
  │
  └── 6. 等待 5 秒，检查容器状态
```

### 3.3 模板 vs 自动生成的差异

| 对比项 | 路径 A (deploy_service) | 路径 B (setup.sh) |
|--------|------------------------|-------------------|
| 配置生成方式 | Python 代码动态构建 dict | JSON 模板 + 变量替换 |
| Token 来源 | DB 加密存储 → 解密 | .env 文件明文 |
| gateway.reload.mode | `"hot"` | `"off"` |
| gateway.controlUi | 未设置 | `dangerouslyAllowHostHeaderOriginFallback: true` |
| models.providers 细节 | 仅 `apiKey` | 含 `baseUrl`、`models` 数组 |
| compose 生成 | 含该 ECS 所有实例 | 仅单个实例 |
| plugin 挂载 | `/opt/soulstore/plugins/soul-bridge` | `../soul-bridge-plugin/dist` |
| 网络 | 自建 `soulstore-net` | 默认 + `extra_hosts` |

> **重要**: 两条路径生成的配置有细微差异。Phase 2 E2E 验证发现的关键修复（`reload.mode: "off"`、`controlUi` 设置等）只应用在了手动模板中，**尚未同步回 `deploy_service.py`** 的代码生成逻辑。Phase 3 统一部署路径时需要将这些修复合并到 `deploy_service.py`。

---

## 四、容器内部结构

### 4.1 Docker 镜像

**镜像**: `ghcr.io/openclaw/openclaw:latest`

**入口命令**: `node openclaw.mjs gateway --bind lan --port 18789`

### 4.2 容器内目录映射

| 容器内路径 | 宿主机路径（自动部署） | 宿主机路径（本地） | 说明 |
|-----------|----------------------|-------------------|------|
| `/home/node/.openclaw/` | `instances/<id>/config/` | `data/config/` | 配置目录，含 `openclaw.json` |
| `/home/node/.openclaw/workspace/` | `instances/<id>/workspace/` | `data/workspace/` | Agent workspace |
| `/app/plugins/soul-bridge/` | `/opt/soulstore/plugins/soul-bridge/` | `soul-bridge-plugin/dist/` | Bridge 插件（只读挂载） |

### 4.3 容器启动后的内部流程

```
容器启动
  │
  ├── 1. OpenClaw 读取 /home/node/.openclaw/openclaw.json
  │      - 初始化 models/providers
  │      - 配置 gateway（端口、认证）
  │      - 注册 agent "main"
  │
  ├── 2. 加载 plugins
  │      - 扫描 /app/plugins/soul-bridge/
  │      - 读取 openclaw.plugin.json manifest
  │      - 执行 index.js 的 register(api)
  │      - 传入 pluginConfig（bridge/gateway 配置）
  │
  ├── 3. soul-bridge-plugin 初始化
  │      - 创建 BridgeService 实例
  │      - 连接 Core Bridge WS (bridge.url + bridge.token)
  │      - 连接本地 Gateway WS (gateway.url + gateway.token)
  │      - 开始双向帧转发
  │
  ├── 4. Gateway 监听端口 18789
  │      - 等待来自 plugin 的 WS 连接
  │      - Protocol 3 握手 + token 认证
  │
  └── 5. 健康检查就绪
         healthcheck 通过后 Docker 标记为 healthy
```

### 4.4 Bridge 连接建立

容器启动后，`soul-bridge-plugin` 会同时建立两条 WebSocket 连接：

```
Core                              soul-bridge-plugin              OpenClaw Gateway
  │                                      │                              │
  │ ← WS connect ──────────────────────── │                              │
  │   url: ws://<core>/api/v1/bridge/ws  │                              │
  │   header: X-Bridge-Token: <token>    │                              │
  │                                      │                              │
  │ ──── auth ok ──────────────────────→ │                              │
  │                                      │                              │
  │                                      │ ── WS connect ─────────────→ │
  │                                      │    url: ws://127.0.0.1:18789 │
  │                                      │    connect frame:            │
  │                                      │      minProtocol: 3          │
  │                                      │      maxProtocol: 3          │
  │                                      │      client.id: 'cli'        │
  │                                      │      auth.token: <gw_token>  │
  │                                      │                              │
  │                                      │ ←── connect ok ──────────── │
  │                                      │                              │
  │  bridge_connected = true             │                              │
```

Core 侧的 `bridge_connection_pool.py` 注册连接后，更新 `instance.bridge_connected = True`。

---

## 五、停止 / 重启 / 日志

### 5.1 停止实例

**API**: `POST /shells/openclaw/:id/stop`

```bash
docker compose -f /opt/soulstore/docker-compose-<ecs>.yml stop openclaw-<inst>
```

状态更新: `deploy_status → "pending"`, `bridge_connected → false`

### 5.2 重启实例

**API**: `POST /shells/openclaw/:id/restart`

```bash
docker compose -f /opt/soulstore/docker-compose-<ecs>.yml restart openclaw-<inst>
```

状态更新: `health.status → "restarting"`

### 5.3 查看日志

**API**: `GET /shells/openclaw/:id/logs?lines=100`

```bash
docker compose -f /opt/soulstore/docker-compose-<ecs>.yml logs --tail=100 openclaw-<inst> 2>&1
```

---

## 六、加密与安全

### 6.1 凭证加密链路

```
用户输入                  数据库存储                    部署使用
─────────                ──────────                   ────────
API Key  ──encrypt──→  api_key_encrypted  ──decrypt──→  openclaw.json 明文
GW Token ──encrypt──→  gateway_token      ──decrypt──→  openclaw.json 明文 + env
SSH密码  ──encrypt──→  encrypted_password ──decrypt──→  asyncssh connect
```

**加密方式**: Fernet（AES-128-CBC），密钥由 `SOULSTORE_ECS_CREDENTIAL_ENCRYPTION_KEY` 环境变量配置。开发环境使用 PBKDF2 从固定字符串派生。

### 6.2 安全注意事项

| 风险点 | 现状 | 建议 |
|--------|------|------|
| openclaw.json 中含明文 Token/Key | 通过 SSH 写入 ECS 文件系统 | 文件权限应设为 600 |
| docker-compose.yml 含明文 env | 明文写入 ECS | 改为 Docker secrets 或 env_file |
| bridge_token 明文存储 | DB 中非加密 | 改为加密存储（需同步修改匹配逻辑） |
| SSH known_hosts=None | 跳过主机验证 | 生产环境应维护 known_hosts |
| 开发环境加密密钥固定 | 硬编码派生自 `dev-secret` | 生产必须设置独立密钥 |

---

## 七、当前存在的问题

### 7.1 两条路径配置不一致

Phase 2 E2E 验证中发现并修复了多个配置问题，但这些修复只应用在了 `openclaw-local/openclaw.json.template`（手动路径），`deploy_service.py` 中的代码生成逻辑**尚未同步更新**：

| 配置项 | openclaw.json.template (手动) | deploy_service.py (自动) | 说明 |
|--------|-------------------------------|--------------------------|------|
| `gateway.reload.mode` | `"off"` | `"hot"` | hot 会导致 plugin 反复重注册 |
| `gateway.controlUi` | 有（允许 fallback） | 无 | 非 loopback 绑定需要此配置 |
| `models.providers.*.baseUrl` | 有 | 无 | Google 等 provider 需要显式指定 |
| `models.providers.*.models` | 有（对象数组） | 无 | 部分 provider 需要 models 列表 |
| `commands` 配置 | 有 | 无 | native/nativeSkills 设置 |

### 7.2 Soul 内容未注入 workspace

部署流程创建了 `workspace/` 目录但**不写入任何文件**。即使实例绑定了 Soul，workspace 中的 AGENTS.md、BOOTSTRAP.md 等仍是 OpenClaw 自动生成的默认内容。

### 7.3 Plugin 部署未自动化

`soul-bridge-plugin` 的编译产物需要预先部署到 ECS 的 `/opt/soulstore/plugins/soul-bridge/` 目录。当前没有自动化流程——需要手动 SCP 或其他方式将 `dist/` 目录上传到 ECS。

### 7.4 多实例 compose 更新风险

每次部署一个实例都会重新生成包含该 ECS 上所有实例的 compose 文件。如果同时部署两个实例，可能产生 compose 文件的写入竞争。

---

## 八、关键文件索引

| 文件 | 作用 | 路径 |
|------|------|------|
| **API 路由** | 部署/停止/重启/日志端点 | `soulstore-core/app/api/shells.py` |
| **部署编排** | 配置生成 + SSH 推送 + Docker 启动 | `soulstore-core/app/services/deploy_service.py` |
| **SSH 执行** | 异步 SSH 连接与命令执行 | `soulstore-core/app/services/ssh_service.py` |
| **实例管理** | OpenClaw 实例 CRUD + 状态更新 | `soulstore-core/app/services/openclaw_service.py` |
| **ECS 管理** | ECS CRUD + SSH 凭证获取 | `soulstore-core/app/services/ecs_service.py` |
| **凭证加密** | Fernet 加密/解密 | `soulstore-core/app/utils/crypto.py` |
| **实例模型** | OpenClawInstance ORM（Joined Table Inheritance） | `soulstore-core/app/models/openclaw_instance.py` |
| **壳基类** | Shell ORM（多态基类） | `soulstore-core/app/models/shell.py` |
| **ECS 模型** | EcsInstance + EcsSshCredential ORM | `soulstore-core/app/models/ecs.py` |
| **应用配置** | bridge_ws_url 等设置 | `soulstore-core/app/config.py` |
| **Schema** | 请求/响应 Pydantic 模型 | `soulstore-core/app/schemas/shell.py` |
| **手动模板** | ~~本地开发用配置模板（Phase 3 后废弃）~~ | `openclaw-local/openclaw.json.template` |
| **手动 compose** | ~~本地开发用 Docker Compose（Phase 3 后废弃）~~ | `openclaw-local/docker-compose.yml` |
| **手动脚本** | ~~本地一键部署脚本（Phase 3 后废弃）~~ | `openclaw-local/setup.sh` |
| **环境变量** | ~~本地 Token/Key/端口（Phase 3 后废弃）~~ | `openclaw-local/.env` |

---

## 九、Phase 3 改进方案：统一部署路径

### 9.1 核心变更：消除路径 B

Phase 3 的关键改进是**废弃手动本地部署路径（路径 B）**，本地开发和远程 ECS 统一走路径 A：

```
Phase 2 现状:
  本地开发 → setup.sh → 手动渲染模板 → docker compose up      (路径 B)
  远程 ECS → Core API → deploy_service.py → SSH → Docker      (路径 A)

Phase 3 统一后:
  本地开发 → Core API → deploy_service.py → SSH 127.0.0.1 → Docker  (路径 A)
  远程 ECS → Core API → deploy_service.py → SSH <公网IP> → Docker   (路径 A)
```

本地开发时，ECS 配置 `host: 127.0.0.1` + macOS 系统 SSH 账号密码，部署时 Core 通过 SSH 连接到本机执行完全相同的命令。

### 9.2 deploy_service.py 需同步的配置修复

将 Phase 2 验证中在 `openclaw.json.template` 上的修复合并到 `generate_openclaw_config()`：

| 修改项 | 当前值 | 修正为 | 原因 |
|--------|--------|--------|------|
| `gateway.reload.mode` | `"hot"` | `"off"` | hot 导致 plugin 每 30s 重注册，bridge 反复断连 |
| `gateway.controlUi` | 无 | `{ "dangerouslyAllowHostHeaderOriginFallback": true }` | 非 loopback 绑定需要此配置 |
| `models.providers.*.baseUrl` | 无 | 根据 provider 填充 | Google 等需要显式指定 baseUrl |
| `models.providers.*.models` | 无 | `[{"id": "...", "name": "..."}]` | 部分 provider 需要 models 列表 |
| `commands` | 无 | `{ "native": "auto", "nativeSkills": "auto" }` | 启用原生命令支持 |

### 9.3 Plugin 自动部署

当前 `soul-bridge-plugin/dist/` 需要预先手动上传到 ECS。Phase 3 改进：

```
deploy_instance()
  ├── Step 0 (新增): 检查 ECS 上 plugin 是否存在
  │     SSH: ls /opt/soulstore/plugins/soul-bridge/index.js
  │     ├── 存在 → 跳过
  │     └── 不存在 → SCP 上传 soul-bridge-plugin/dist/ → /opt/soulstore/plugins/soul-bridge/
  │
  ├── Step 1: 生成 openclaw.json (含上述修复)
  ├── Step 2: SSH 创建目录 + 写入配置
  ├── Step 3: 生成 docker-compose.yml
  └── Step 4: docker compose up -d
```

### 9.4 deploy_status 状态细化

```
Phase 2:  pending → deploying → deployed / failed

Phase 3:  pending → configuring → deploying → deployed → connecting → online / failed / stopped
```

`bridge_connection_pool.py` 在 Bridge 连接建立时自动将状态从 `deployed` 推进到 `online`，断连时回退到 `deployed`。

### 9.5 本地开发环境前置准备

统一路径后，本地开发需要一次性准备：

```
1. macOS 开启 SSH:
   系统设置 → 通用 → 共享 → 远程登录 → 开启

2. 在 UI 中创建 ECS:
   名称: 本地开发机
   Host: 127.0.0.1
   SSH 用户: <macOS 用户名>
   SSH 密码: <macOS 登录密码>
   → 测试连接通过

3. 确保本地环境:
   Docker Desktop 已安装运行
   soul-bridge-plugin 已编译 (npm run build)

4. 后续所有部署操作通过 UI 点击"部署"按钮完成，不再需要手动执行脚本
```

### 9.6 openclaw-local/ 目录的保留策略

统一部署路径后，`openclaw-local/` 目录不再是主要部署方式，但作为**历史参考和紧急调试工具**保留：

| 文件 | 保留原因 |
|------|----------|
| `openclaw.json.template` | 作为 `generate_openclaw_config()` 的配置参考 |
| `setup.sh` | 当 Core API 或 SSH 链路出问题时的应急调试手段 |
| `docker-compose.yml` | 理解容器参数的参考（`extra_hosts`、`init: true` 等） |
| `.env` | 本地调试时的环境变量参考 |

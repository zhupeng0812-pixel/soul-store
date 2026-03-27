# Soul-Agent

Soul-Agent 是 SoulStore 的终端客户端 / sidecar，负责：

- 把当前设备注册成 Shell：`init`
- 把当前设备附着到一个既有的本地 OpenClaw 实例：`attach`
- 把 Core 中的 Soul 拉取到本地工作区，并把本地修改推回 Core：`pull` / `push` / `sync`
- 暴露受路径沙箱保护的文件服务 REST API：`serve`
- 把 Soul 字段映射成 OpenClaw 工作区文件：`SOUL.md`、`IDENTITY.md`、`USER.md`、`AGENTS.md`、`BOOTSTRAP.md`、`TOOLS.md`、`HEARTBEAT.md`、`MEMORY.md`

当前内置适配器：`openclaw`

## 前置要求

- Python `3.12+`
- `uv`
- 可访问的 `soulstore-core` 服务
- 可用的登录方式：账号密码，或 API Key

## 安装

### 方式 1：在仓库根目录可编辑安装

```bash
cd soul-store
uv pip install -e soul-agent/
soul-agent --help
```

### 方式 2：只在 `soul-agent/` 子目录内运行

```bash
cd soul-agent
uv sync
uv run soul-agent --help
```

如果你只是在本仓库里开发或调试，通常直接使用方式 2 即可。

### 方式 3：Docker / sidecar

```bash
docker build -t soul-agent ./soul-agent
docker run --rm soul-agent --help
```

## 配置目录

默认配置目录：`~/.soul-agent/`

可通过环境变量覆盖：

```bash
export SOUL_AGENT_HOME=/custom/path/.soul-agent
```

这个目录下常见文件：

- `tokens.json`：登录后保存的 `server_url`、access token、refresh token
- `cache.db`：本地 SQLite 缓存，记录 soul 快照、shell_id 和 soul/path 绑定关系
- `config.yaml`：可选的默认配置

示例 `~/.soul-agent/config.yaml`：

```yaml
default_adapter: openclaw
default_path: ~/.openclaw
file_service:
  root_paths:
    - ~/.openclaw
  max_upload_mb: 512
```

注意：

- `push` 依赖 `cache.db` 里的绑定关系，所以第一次使用前要先执行一次 `pull`
- `init` 向 Core 上报的 `root_paths` 取自 `config.yaml` 里的 `file_service.root_paths`
- `serve` 实际提供服务的工作区由 `--path` 指定；如果你要让 Core 访问这个文件服务，`--path` 最好与 `root_paths` 保持一致
- 单独写 `config.yaml` 不等于已登录；CLI 实际认证信息保存在 `tokens.json`

## 快速开始

### 1. 登录

账号密码模式：

```bash
cd soul-agent
uv run soul-agent login --server https://your-core.example.com
```

执行后会提示输入 `username` 和 `password`。

API Key 模式：

```bash
cd soul-agent
uv run soul-agent login --server https://your-core.example.com --apikey <api-key>
```

### 2. 把当前设备注册成 Shell

```bash
cd soul-agent
uv run soul-agent init --name damon-mac --file-port 8081
```

`init` 会调用 Core 创建 shell 记录，并把返回的 `shell_id` 缓存在本地。

### 2A. 把当前设备附着到一个既有的本地 OpenClaw 实例

如果你的场景是：

- Core 上已经创建好了一个 `source=local_manual` 的 `OpenClawInstance`
- 本机只需要 `soul-bridge-plugin + soul-agent sync-only`
- 不需要文件服务

那么应使用 `attach`，而不是 `init`：

```bash
cd soul-agent
uv run soul-agent attach \
  --instance-id <instance-id> \
  --name damon-mac
```

`attach` 会：

- 读取 Core 中现有的 `OpenClawInstance`
- 校验它必须是 `local_manual`
- 上报本机平台、能力和 Gateway 端点
- 把 `instance_id` 缓存到本地 `cache.db`
- 打印该实例绑定的 `soul_id`

### 3. 查看当前可访问的 Souls

```bash
cd soul-agent
uv run soul-agent list
```

### 4. 拉取 Soul 到本地工作区

```bash
cd soul-agent
uv run soul-agent pull <soul-id> --adapter openclaw --path ~/.openclaw
```

执行后会把 Soul 内容写到本地目录，例如：

- `~/.openclaw/SOUL.md`
- `~/.openclaw/IDENTITY.md`
- `~/.openclaw/USER.md`
- `~/.openclaw/AGENTS.md`
- `~/.openclaw/BOOTSTRAP.md`
- `~/.openclaw/TOOLS.md`
- `~/.openclaw/HEARTBEAT.md`
- `~/.openclaw/MEMORY.md`

`pull` 会按字段做合并：如果某个本地文件已经被你改过，并且和缓存版本不一致，远端更新不会直接覆盖本地改动。

### 5. 修改本地文件后推回 Core

```bash
cd soul-agent
uv run soul-agent push --soul-id <soul-id> --path ~/.openclaw
```

如果本地只绑定了一个 soul，`--soul-id` 可以省略。

### 6. 查看同步状态

```bash
cd soul-agent
uv run soul-agent status
```

## 常用同步模式

### 单次拉取

```bash
cd soul-agent
uv run soul-agent sync --soul-id <soul-id> --path ~/.openclaw --direction pull
```

### 单次推送

```bash
cd soul-agent
uv run soul-agent sync --soul-id <soul-id> --path ~/.openclaw --direction push --summary "update soul"
```

### 单次双向同步

```bash
cd soul-agent
uv run soul-agent sync --soul-id <soul-id> --path ~/.openclaw --direction both
```

### 守护进程模式

```bash
cd soul-agent
uv run soul-agent sync --soul-id <soul-id> --path ~/.openclaw --direction both --daemon --interval 30
```

守护进程模式会：

- 启动时先执行一次 `pull`
- 每隔 `interval` 秒向 Core 轮询远端更新
- 监听本地工作区文件变化，发现变更后自动 `push`

如果你希望 daemon 同时向 `OpenClawInstance` 上报 heartbeat，用于 `local_manual` 实例进入聊天 ready 状态，应补上 `--instance-id`：

```bash
cd soul-agent
uv run soul-agent sync \
  --daemon \
  --soul-id <soul-id> \
  --instance-id <instance-id> \
  --path ~/.openclaw \
  --interval 30
```

如果你前面已经执行过 `attach`，但不想再手动输入 `instance-id`，`sync` 会优先尝试复用本地缓存中的 attached instance。

## 本地 OpenClaw sync-only 场景

这是当前推荐的本机接入方式：

1. Core 管理员先创建 `source=local_manual` 的 OpenClaw 实例，并绑定目标 Soul
2. 本机执行 `login`
3. 本机执行 `attach --instance-id <instance-id>`
4. 本机执行 `sync --daemon --soul-id <soul-id> --instance-id <instance-id> --path <workspace>`
5. 本机 OpenClaw 加载 `soul-bridge-plugin`，使用该实例的 `bridge_token` 连接 Core

这个模式下：

- `soul-agent` 负责 Soul 同步和 heartbeat
- `soul-bridge-plugin` 负责聊天桥接
- 不需要 `soul-agent serve`
- 不要求 Core 能访问本机文件服务

## `serve` 用法

`serve` 有两种模式。

### 1. 仅文件服务模式

不传 `--soul-id` 时，只启动文件服务，不做 Soul 同步：

```bash
cd soul-agent
uv run soul-agent serve --path ~/.openclaw --port 8081
```

### 2. Sidecar 模式

传入 `--soul-id` 后，`serve` 会同时启动：

- 初始 `pull`
- 后台轮询同步
- 心跳上报
- 文件服务 REST API
- 本地文件监听与自动 `push`

最直接的启动方式：

```bash
cd soul-agent
uv run soul-agent serve \
  --soul-id <soul-id> \
  --server https://your-core.example.com \
  --apikey <api-key> \
  --path /workspace \
  --port 8081 \
  --interval 30
```

容器 / 无头环境更适合用环境变量：

```bash
export SOULSTORE_SERVER_URL=https://your-core.example.com
export SOUL_AGENT_APIKEY=<api-key>
export SOUL_AGENT_SOUL_ID=<soul-id>
export SOUL_AGENT_INSTANCE_ID=<instance-id>
export SOUL_AGENT_FILE_PORT=8081
export SOUL_AGENT_SYNC_INTERVAL=30

cd soul-agent
uv run soul-agent serve --path /workspace
```

如果你之前已经执行过 `login`，也可以不给 `--server` 和 `--apikey`，直接复用 `tokens.json` 中保存的登录态。

## 文件服务 API

`serve` 暴露的 REST API：

- `GET /files`：列出允许访问的根目录
- `GET /files/{path}`：读取文件，或列出目录内容
- `GET /files/{path}?download=true`：下载文件
- `GET /files/{path}?stat=true`：查看文件元信息
- `PUT /files/{path}`：上传或覆盖文件
- `POST /files/{path}`：创建目录
- `PATCH /files/{path}`：重命名或移动路径，请求体示例：`{"new_path":"new.txt"}`
- `DELETE /files/{path}`：删除文件或目录

文件服务带路径沙箱保护，只允许访问已声明的根目录，路径遍历会被拒绝。

## 常见问题

### `Not logged in. Run: soul-agent login --server <URL>`

说明本地没有可用的 `tokens.json`，或者当前 `SOUL_AGENT_HOME` 指向了一个空目录。先执行 `login`，或在 `serve` 时传入 `--server` 和 `--apikey`。

### `No soul bindings. Pull a soul first.`

说明还没有建立本地工作区和 soul 的绑定关系。先执行：

```bash
uv run soul-agent pull <soul-id> --path ~/.openclaw
```

### `serve` 启动了，但没有同步行为

如果没传 `--soul-id`，`serve` 会进入 file-only 模式，只提供文件 API，不会做 `pull` / `push` / heartbeat。

## 相关文档

- [Soul-Agent 设计与功能文档](../docs/archives/plans/legacy-phase-1-soul-agent-plan.md)
- [项目阶段评审（含 soul-agent 当前状态）](../docs/summary/project-stage-review-20260312.md)
- [Soul Desktop 技术可行性说明（含 soul-agent 当前职责边界）](../docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md)

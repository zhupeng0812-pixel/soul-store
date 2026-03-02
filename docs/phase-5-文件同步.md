# Phase 5：详情编辑、soul-agent Sidecar 与文件管理

> 前置：Phase 4 完成了灵魂同步（SSH 写入）、openclaw.json 只读挂载、8 个角色模板、环境变量配置化。
> Phase 5 目标：让平台从"只读展示"升级为"可编辑管理"，并通过 soul-agent sidecar 建立持续的双向灵魂同步闭环。
>
> **实施状态（2026-03-02）**：P0 全部完成，P1 完成 5/6（S3 审核 UI 后端已实现，前端 diff UI 待 Phase 6）。
> 详见 [phase-5-测试总结和建议.md](./phase-5-测试总结和建议.md)。

---

## 一、Phase 5 需求总览

| # | 需求 | 优先级 | 来源 |
|---|------|--------|------|
| E1 | Soul 详情页支持在线编辑 | P0 | 新增 |
| E2 | Template 详情页支持在线编辑 | P0 | 新增 |
| E3 | Shell 详情页支持在线编辑 | P0 | 新增 |
| E4 | OpenClaw 实例详情页支持在线编辑 | P0 | 新增 |
| A1 | soul-agent Docker 镜像构建与发布 | P0 | Phase 4 §13.2 S1 |
| A2 | soul-agent sidecar 集成到 deploy compose | P0 | Phase 4 §13.2 S2 |
| A3 | soul-agent daemon 模式（周期 pull + fswatch push） | P0 | Phase 4 §13.2 |
| A4 | Core 新增心跳 API | P0 | Phase 4 §13.2 |
| F1 | OpenClaw 实例增加文件管理标签页（浏览） | P0 | phase-5-文件同步.md |
| F2 | OpenClaw 实例文件管理支持编辑操作 | P0 | phase-5-文件同步.md |
| S1 | SoulSyncEvent 数据模型（审计日志） | P1 | Phase 4 §13.4 S7 |
| S2 | 反向同步策略配置（always/confirm/never） | P1 | Phase 4 §13.3 S5 |
| S3 | UI 运行时变更审核界面（diff + 确认） | P1 | Phase 4 §13.3 S6 |
| S4 | 版本冲突检测与处理 | P1 | Phase 4 §13.4 S8 |
| S5 | soul-agent 同步状态 UI 展示 | P1 | Phase 4 §13.6 S11 |
| C1 | SSE 实时推送替代消息轮询 | P2 | Phase 4 F1 遗留 |
| C2 | Bridge `soul.sync` 实时推送指令 | P2 | Phase 4 §13.5 S9 |
| C3 | 多实例同一 Soul 变更广播 | P2 | Phase 4 §13.6 S10 |
| C4 | Model Provider 配置 API | P2 | Phase 4 F3 遗留 |

---

## 二、已实现的基础能力（Phase 5 可直接复用）

Phase 4 和前期工作已建立以下基础，Phase 5 在其上扩展：

| 能力 | 状态 | 文件位置 |
|------|------|---------|
| Core Sync API（status/pull/push） | ✅ 已实现 | `app/api/sync.py` + `app/services/sync_service.py` |
| soul-agent sync engine（pull_soul/push_soul） | ✅ 已实现 | `soul-agent/soul_agent/sync/sync_engine.py` |
| soul-agent fileserver（GET/PUT/POST/DELETE /files） | ✅ 已实现 | `soul-agent/soul_agent/fileserver/` |
| Core Shell 文件中继 API | ✅ 已实现 | `app/api/shell_files.py` |
| Shell 文件浏览 UI（ShellFilesView） | ✅ 已实现 | `soul-ui/src/views/shells/ShellFilesView.vue` |
| soul-agent file watcher（watchfiles） | ✅ 已实现 | `soul-agent/soul_agent/watcher/file_watcher.py` |
| Soul 版本历史（SoulVersion 表） | ✅ 已实现 | `app/models/soul_version.py` |
| OpenClaw 实例聊天界面（基础） | ✅ 已实现 | `soul-ui/src/views/openclaw/OpenClawDetailView.vue` |

---

## 三、E1–E4：详情页在线编辑

### 3.1 目标

当前所有详情页均为只读展示，用户需回到列表页或调用 API 才能修改内容。Phase 5 在各详情页增加"编辑"模式，实现原地编辑保存。

### 3.2 E1：Soul 详情页编辑

**当前状态**：`SoulDetailView.vue` 以 Tab 展示 8 个 Markdown 字段（soul/identity/user/agents/bootstrap/tools/heartbeat/memory），只读。

**改动**：

```
Soul 详情页布局:
┌─────────────────────────────────────────────────────┐
│  Soul 名称        v12   [编辑]  [同步状态] [历史]    │
├─────────────────────────────────────────────────────┤
│  [SOUL] [IDENTITY] [USER] [AGENTS] [BOOTSTRAP]      │
│  [TOOLS] [HEARTBEAT] [MEMORY]                        │
├─────────────────────────────────────────────────────┤
│  编辑模式:                                           │
│  ┌─────────────────────────────────────────────┐   │
│  │  <NInput type="textarea" v-model="editVal"> │   │
│  └─────────────────────────────────────────────┘   │
│  [保存当前字段]  [取消]                              │
└─────────────────────────────────────────────────────┘
```

**实现要点**：
- 每个 Tab 独立的 `isEditing` 状态，点击"编辑"切换为 `NInput type="textarea"`
- 保存调用 `PATCH /api/v1/souls/{id}`（仅传修改的字段）
- 保存后自动触发 `sync_soul_to_instances()`（已有，无需额外实现）
- 展示当前版本号，历史按钮跳转版本列表

### 3.3 E2：Template 详情页编辑

**改动**：参照 Soul 详情页，支持编辑所有 Markdown 字段，调用 `PUT /api/v1/templates/{id}`。

**额外**：支持修改模板名称、图标、分类（category）。

### 3.4 E3：Shell 详情页编辑

**当前状态**：`ShellDetailView.vue` 展示 Shell 基本信息，只读。

**可编辑字段**：
- `name`：Shell 显示名称
- `description`：备注说明
- `endpoints`：文件服务地址（JSON 编辑器）

**实现**：调用 `PUT /api/v1/shells/{id}`，需确认该接口存在（必要时新增）。

### 3.5 E4：OpenClaw 实例详情页编辑

**可编辑字段**：
- `name`：实例显示名称
- `soul_id`：绑定的 Soul（下拉选择，切换后提示重新部署生效）
- `description`：备注

**注意**：修改 `soul_id` 后不自动重新部署，需用户手动触发部署以注入新灵魂。

---

## 四、A1–A4：soul-agent Sidecar 持续同步

### 4.1 架构回顾

```
┌──────────────────────────────────────────────────────────────┐
│  Docker Compose (单个 OpenClaw 实例)                         │
│                                                              │
│  ┌─────────────────┐    shared volume    ┌────────────────┐  │
│  │  openclaw-{id}  │ ←── workspace/*.md ──→ soul-agent-{id}│  │
│  │  (AI gateway)   │                     │  (sidecar)     │  │
│  └─────────────────┘                     └───────┬────────┘  │
│                                                   │           │
└───────────────────────────────────────────────────┼───────────┘
                                                    │ HTTP
                                                    ▼
                                              ┌──────────┐
                                              │   Core   │
                                              │  (API)   │
                                              └──────────┘
```

Phase 4 的 SSH 写入是**一次性的**；soul-agent sidecar 提供**持续守护**：
- 启动时拉取最新 Soul
- 定期轮询更新（默认 30s）
- 文件变更时推送回 Core（反向同步）

### 4.2 A1：soul-agent Docker 镜像

**目标**：构建 `soulstore/soul-agent:latest` Docker 镜像，供 sidecar 使用。

**Dockerfile 要点**（位于 `soul-agent/Dockerfile`）：

```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN pip install uv
COPY pyproject.toml uv.lock ./
RUN uv sync --no-dev
COPY soul_agent/ ./soul_agent/
ENTRYPOINT ["uv", "run", "soul-agent"]
```

**发布**：通过 GitHub Actions 构建并推送到 Docker Hub 或 GHCR。

**本地测试**（挂载 workspace 目录）：

```bash
docker run --rm \
  -e SOULSTORE_SERVER_URL=http://host.docker.internal:8000 \
  -e SOUL_AGENT_APIKEY=<key> \
  -v /opt/soulstore/instances/{id}/workspace:/workspace \
  soulstore/soul-agent:latest \
  sync --soul-id <soul_id> --path /workspace --adapter openclaw --daemon
```

### 4.3 A3：daemon 模式实现

**新增 CLI 命令**：`soul-agent sync --daemon`

```python
@app.command()
def sync_daemon(
    soul_id: str = typer.Option(..., "--soul-id"),
    path: str = typer.Option("/workspace", "--path"),
    adapter: str = typer.Option("openclaw", "--adapter"),
    interval: int = typer.Option(30, "--interval", help="Poll interval (seconds)"),
    apikey: str = typer.Option(None, "--apikey", envvar="SOUL_AGENT_APIKEY"),
    server: str = typer.Option(None, "--server", envvar="SOULSTORE_SERVER_URL"),
):
    """持续同步：周期 pull + fswatch push。"""
    # 1. 初始化 client（apikey 认证）
    # 2. 启动时 pull_soul() 写入 /workspace
    # 3. 后台线程：每 interval 秒 check version → 有更新则 pull
    # 4. 主线程：watch_paths() → 有变更则 push_soul()
    ...
```

**认证方式**：使用 API Key（比 JWT 更适合无人值守进程），需在 Core 新增专用 API Key 类型（`shell_agent`）。

### 4.4 A4：Core 新增心跳 API

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/v1/sync/heartbeat` | soul-agent 上报心跳（instance_id + version + last_sync） |

**请求体**：

```json
{
  "instance_id": "xxx",
  "soul_id": "yyy",
  "local_version": 12,
  "last_sync_at": "2026-03-02T10:00:00Z",
  "status": "ok"
}
```

Core 存储到 `SoulSyncEvent` 表（Phase 5 S1 新增），供 UI 显示同步状态。

### 4.5 A2：docker-compose sidecar 集成

**`deploy_service.generate_compose()` 修改**：

```yaml
services:
  openclaw-{inst_short}:
    image: ghcr.io/openclaw/openclaw:latest
    restart: unless-stopped
    # ... 其他配置不变 ...
    volumes:
      - {base_dir}/{inst_id}/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
      - {base_dir}/{inst_id}/workspace:/home/node/.openclaw/workspace
      - {plugin_dir}:/app/plugins/soul-bridge:ro
    depends_on:
      - soul-agent-{inst_short}

  soul-agent-{inst_short}:
    image: soulstore/soul-agent:latest
    restart: unless-stopped
    environment:
      SOULSTORE_SERVER_URL: {bridge_url_base}
      SOUL_AGENT_APIKEY: {soul_agent_token}
      SOUL_AGENT_SOUL_ID: {soul_id}
      SOUL_AGENT_SYNC_INTERVAL: "30"
    volumes:
      - {base_dir}/{inst_id}/workspace:/workspace
    command:
      - sync
      - --daemon
      - --soul-id
      - "{soul_id}"
      - --path
      - /workspace
      - --adapter
      - openclaw
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 256M
```

**新增字段**：
- `OpenClawInstance` 模型添加 `soul_agent_token`（生成时写入，随实例存储）
- `deploy_service.deploy_instance()` 生成 soul_agent_token 并写入 compose

**前提条件**：`soul_id` 不为空时才添加 sidecar（无 Soul 的实例不需要）。

---

## 五、F1–F2：OpenClaw 实例文件管理界面

### 5.1 核心网络问题：Core 如何访问容器内的 soul-agent fileserver？

这是文件管理功能的关键技术难点，必须先明确，再讨论实现。

**当前网络拓扑**：

```
┌─────────────────────────────────────────────────────┐
│  本机 / Core 服务器                                  │
│  ┌──────────┐                                        │
│  │  Core    │  HTTP API  ←  soul-ui (浏览器)         │
│  │  :8000   │                                        │
│  └──────────┘                                        │
│       │ SSH (asyncssh, 已有能力)                     │
└───────┼─────────────────────────────────────────────┘
        │
        ▼  (公网 SSH)
┌─────────────────────────────────────────────────────┐
│  ECS 主机                                            │
│  ┌─────────────────────────────────────────────┐    │
│  │  Docker bridge 网络: soulstore-net          │    │
│  │                                             │    │
│  │  ┌──────────────┐   ┌────────────────────┐  │    │
│  │  │  openclaw-   │   │  soul-agent-       │  │    │
│  │  │  {inst_short}│   │  {inst_short}      │  │    │
│  │  │  :18789      │   │  :8081 (fileserver)│  │    │
│  │  └──────────────┘   └────────────────────┘  │    │
│  └─────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

**问题**：soul-agent 的 HTTP fileserver（`:8081`）在 Docker 内网，Core 无法直接 HTTP 访问。

---

### 5.2 三种方案对比

#### 方案 A：ECS 主机端口映射（不推荐）

docker-compose 中将 soul-agent 的 `8081` 端口映射到 ECS 主机的某个端口（如 `18081`），Core 通过 `http://{ecs_public_ip}:18081` 直接访问。

```yaml
# docker-compose 中加
soul-agent-{inst_short}:
  ports:
    - "18081:8081"    # 需要为每个实例分配不同端口
```

**问题**：
- ❌ 端口暴露在公网，安全风险大（需配置安全组）
- ❌ 多实例需要为每个 soul-agent 分配不同主机端口，管理复杂
- ❌ soul-agent 无内置认证，任何能访问 ECS IP 的人都能读写文件

#### 方案 B：Bridge WebSocket 文件代理（复杂度高）

扩展现有 soul-bridge-plugin 的 WebSocket 连接，Core 通过已有的 WS 双向通道发送文件请求，bridge-plugin 转发给 soul-agent。

```
UI → Core → bridge_pool.send_and_wait({type:"file.get",...}) → WS → bridge-plugin → soul-agent HTTP
```

**问题**：
- ❌ 需要修改 soul-bridge-plugin 协议，增加文件代理逻辑
- ❌ 大文件传输走 WebSocket 效率低，需要分片
- ❌ soul-bridge-plugin 是 OpenClaw 插件，额外依赖 OpenClaw 在线
- ✅ 不需要额外 SSH 连接

#### 方案 C：asyncssh direct-tcpip 隧道（推荐）✅

Core 已有 asyncssh SSH 连接能力。asyncssh 支持 `direct-tcpip` 通道——通过 SSH 连接打开一条 TCP 隧道，直接连到 ECS 内网（包括 Docker 容器网络）的任意地址。

```
Core (asyncssh)
  → SSH 连接到 ECS 主机
  → open_connection("soul-agent-{inst_short}", 8081)   ← direct-tcpip
  → 在隧道内发 HTTP 请求
  → 得到 fileserver 响应
```

**优势**：
- ✅ 复用已有 SSH 认证和连接逻辑，无需额外基础设施
- ✅ 不暴露任何端口到公网，完全走加密 SSH 通道
- ✅ soul-agent 容器名（`soul-agent-{inst_short}`）固定可预测，无需动态注册
- ✅ ECS 主机 Docker 网络内可解析容器名，`direct-tcpip` 天然支持
- ✅ soul-agent 只需在 Docker 内网监听，不暴露给外部

---

### 5.3 方案 C 具体实现

#### 5.3.1 asyncssh direct-tcpip 原理

`asyncssh.connect()` 返回的连接对象支持 `open_connection(host, port)` 方法，等价于 SSH 的 `-L` 端口转发，但是按需、单次连接：

```python
async with asyncssh.connect(**ecs_conn_kw) as ssh_conn:
    # 通过 SSH 隧道打开到容器内网地址的 TCP 连接
    # ECS 主机能解析 Docker 内网容器名，相当于从 ECS 内部发起 TCP 连接
    reader, writer = await ssh_conn.open_connection(
        "soul-agent-{inst_short}",  # 容器名，ECS 内网可解析
        8081                         # soul-agent fileserver 端口
    )
    # reader/writer 是 asyncio.StreamReader/StreamWriter
    # 可以直接读写原始 HTTP 字节流
```

#### 5.3.2 新增 SSH 文件代理服务

在 `ssh_service.py` 中新增：

```python
async def proxy_file_request(
    db: AsyncSession,
    ecs_id: uuid.UUID,
    container_name: str,
    container_port: int,
    method: str,
    path: str,
    body: bytes = b"",
    headers: dict | None = None,
) -> tuple[int, str, bytes]:
    """
    通过 SSH direct-tcpip 隧道向容器内的 HTTP 服务发请求。
    返回 (status_code, content_type, response_body)
    """
    host, port, username, auth_type, password, private_key, passphrase = (
        await ecs_svc.get_ssh_credentials(db, ecs_id)
    )
    conn_kw = _build_conn_kw(host, port, username, auth_type, password, private_key, passphrase)

    async with asyncssh.connect(**conn_kw) as ssh_conn:
        # 通过 SSH 打开到容器的 TCP 连接
        reader, writer = await ssh_conn.open_connection(container_name, container_port)

        # 构造 HTTP/1.0 请求（简单，不需要 keep-alive）
        req_lines = [f"{method} {path} HTTP/1.0"]
        req_lines.append(f"Host: {container_name}")
        if body:
            req_lines.append(f"Content-Length: {len(body)}")
        if headers:
            for k, v in headers.items():
                req_lines.append(f"{k}: {v}")
        req_lines.append("")  # 空行
        req_lines.append("")
        raw_request = "\r\n".join(req_lines).encode() + body

        writer.write(raw_request)
        await writer.drain()

        # 读取响应
        raw_response = await reader.read(10 * 1024 * 1024)  # 最大 10MB
        writer.close()

    # 解析 HTTP 响应
    header_end = raw_response.find(b"\r\n\r\n")
    header_bytes = raw_response[:header_end]
    response_body = raw_response[header_end + 4:]

    header_lines = header_bytes.decode().split("\r\n")
    status_line = header_lines[0]  # "HTTP/1.0 200 OK"
    status_code = int(status_line.split(" ")[1])

    content_type = "application/octet-stream"
    for line in header_lines[1:]:
        if line.lower().startswith("content-type:"):
            content_type = line.split(":", 1)[1].strip()
            break

    return status_code, content_type, response_body
```

#### 5.3.3 容器名确定方式

容器名从 `deploy_service._short_id(instance.id)` 确定：

```python
# deploy_service.py 中
container_name = f"soul-agent-{_short_id(instance.id)}"  # 与 compose 中一致
container_port = 8081  # soul-agent fileserver 固定端口
```

容器名存储在 `OpenClawInstance` 的新字段 `soul_agent_container_name`，或在需要时从 instance.id 动态推导（无需存储）。

#### 5.3.4 soul-agent compose 配置（无端口暴露）

soul-agent 不需要 `ports` 映射，只在 Docker 内网监听：

```yaml
soul-agent-{inst_short}:
  image: soulstore/soul-agent:latest
  container_name: soul-agent-{inst_short}
  restart: unless-stopped
  networks:
    - soulstore-net      # 同一内网，openclaw 可访问
  # 注意：没有 ports 映射，只在内网暴露
  command:
    - serve
    - --path
    - /workspace
    - --port
    - "8081"
    - --soul-id
    - "{soul_id}"
    - --daemon           # 同时运行 sync daemon
  volumes:
    - {base_dir}/{inst_id}/workspace:/workspace
  environment:
    SOULSTORE_SERVER_URL: {core_url}
    SOUL_AGENT_APIKEY: {soul_agent_token}
```

#### 5.3.5 Core 文件中继 API

新增 `app/api/openclaw_files.py`（或扩展现有 `app/api/openclaw.py`）：

```python
@router.get("/{instance_id}/files")
@router.get("/{instance_id}/files/{path:path}")
async def get_instance_file(instance_id: UUID, path: str = "", ...):
    instance = await get_instance_or_404(db, instance_id)
    ecs = await get_ecs_or_404(db, instance.ecs_id)

    container_name = f"soul-agent-{_short_id(instance.id)}"
    file_path = f"/files/{path}" if path else "/files"

    status, content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name=container_name,
        container_port=8081,
        method="GET",
        path=file_path,
    )

    if status >= 400:
        raise HTTPException(status_code=status, detail=body.decode())

    if "application/json" in content_type:
        return JSONResponse(json.loads(body))
    return Response(content=body, media_type=content_type)


@router.put("/{instance_id}/files/{path:path}")
async def put_instance_file(instance_id: UUID, path: str, request: Request, ...):
    body = await request.body()
    instance = await get_instance_or_404(db, instance_id)
    container_name = f"soul-agent-{_short_id(instance.id)}"

    status, _, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name=container_name,
        container_port=8081,
        method="PUT",
        path=f"/files/{path}",
        body=body,
        headers={"Content-Type": "text/plain; charset=utf-8"},
    )
    if status >= 400:
        raise HTTPException(status_code=status, detail=resp_body.decode())
    return {"path": path, "status": "ok"}
```

---

### 5.4 完整请求链路

```
┌─────────────────────────────────────────────────────────────────────┐
│                           完整文件访问链路                            │
└─────────────────────────────────────────────────────────────────────┘

① 用户在浏览器打开 OpenClaw 实例详情 → 切换到"文件管理"标签

② soul-ui → GET /api/v1/openclaw/{instance_id}/files
             (Core 的 HTTP API，带 JWT 认证)

③ Core 收到请求
   ├── 查询 OpenClawInstance，获取 ecs_id 和 instance.id
   ├── container_name = "soul-agent-{_short_id(instance.id)}"
   └── 调用 ssh_service.proxy_file_request(ecs_id, container_name, 8081, "GET", "/files")

④ ssh_service:
   ├── 从数据库获取 ECS SSH 凭证（已有）
   ├── asyncssh.connect(ecs_host, ecs_port, ...)
   └── ssh_conn.open_connection("soul-agent-{inst_short}", 8081)
       ↓ SSH direct-tcpip 隧道建立
       ↓ ECS 主机将 TCP 连接转发到 Docker 内网的 soul-agent 容器

⑤ soul-agent 容器的 fileserver 收到 HTTP GET /files 请求
   └── 返回 /workspace 目录列表（JSON）

⑥ 响应原路返回：soul-agent → SSH tunnel → Core → HTTP → soul-ui

⑦ soul-ui 渲染文件列表

编辑文件时：
② soul-ui → PUT /api/v1/openclaw/{instance_id}/files/workspace/MEMORY.md
   (body: 新的文件内容)

③~⑥ 同上，Core 通过 SSH 隧道转发 PUT 请求

⑦ soul-agent fileserver 将内容写入 /workspace/MEMORY.md
⑧ soul-agent 的 fswatch 检测到文件变化 → 自动 push 到 Core sync API → 更新 Core Soul.memory
```

---

### 5.5 性能考量与连接复用

每次文件请求都建立新 SSH 连接开销较大（典型 SSH 握手 ~200ms）。对于文件列表和单文件读取可接受，但批量操作时需要连接复用。

**优化方案**：在 `ssh_service.py` 中维护连接池：

```python
class SshConnectionPool:
    """按 ecs_id 缓存 SSH 连接，超时后自动断开重连。"""
    _connections: dict[UUID, tuple[asyncssh.SSHClientConnection, float]] = {}
    TTL = 300  # 5 分钟空闲断开

    async def get_connection(self, ecs_id, **conn_kw) -> asyncssh.SSHClientConnection:
        now = time.monotonic()
        if ecs_id in self._connections:
            conn, last_used = self._connections[ecs_id]
            if now - last_used < self.TTL:
                try:
                    # 发送 keepalive 确认连接存活
                    await conn.run("true", timeout=2)
                    self._connections[ecs_id] = (conn, now)
                    return conn
                except Exception:
                    pass
        conn = await asyncssh.connect(**conn_kw)
        self._connections[ecs_id] = (conn, now)
        return conn

ssh_pool = SshConnectionPool()
```

MVP 阶段可先不做连接池，每次请求新建连接（接受 ~200ms 延迟），后续按需优化。

---

### 5.6 F1：文件浏览 UI

**位置**：`OpenClawDetailView.vue` 增加"文件管理"标签页。

```
OpenClaw 实例详情页:
┌──────────────────────────────────────────────────────┐
│  [概览] [聊天] [文件管理] [日志]                      │
├──────────────────────────────────────────────────────┤
│  文件管理                                             │
│  ┌────────────────────────────────────────────────┐  │
│  │  soul-agent 状态: ● 在线                       │  │
│  ├────────────────────────────────────────────────┤  │
│  │ 📁 /                                           │  │
│  │   📄 SOUL.md           2.1 KB  03-02 10:00     │  │
│  │   📄 IDENTITY.md       1.8 KB  03-02 10:00     │  │
│  │   📄 MEMORY.md          512 B  03-02 14:23     │  │
│  │   📄 USER.md            890 B  03-02 10:00     │  │
│  │   📄 AGENTS.md         3.2 KB  03-02 10:00     │  │
│  │   📄 TOOLS.md          1.5 KB  03-02 10:00     │  │
│  └────────────────────────────────────────────────┘  │
│  [刷新]                                               │
└──────────────────────────────────────────────────────┘
```

**soul-agent 离线时**（实例未部署或容器未启动）：
```
soul-agent 状态: ● 离线
文件管理功能需要实例处于在线状态，当前无法访问。
```

**API 调用**：`GET /api/v1/openclaw/{instance_id}/files`

soul-agent 离线时 Core 的 SSH 代理会返回连接超时错误，UI 展示友好提示，不是白屏。

### 5.7 F2：文件编辑 UI

点击文件名打开右侧编辑面板（drawer 或全屏）：

```
┌──────────────────────────────────────────────────────┐
│  ← MEMORY.md                          [保存] [关闭]  │
├──────────────────────────────────────────────────────┤
│  ┌────────────────────────────────────────────────┐  │
│  │  # 记忆                                        │  │
│  │                                                │  │
│  │  用户喜欢简洁的回复。                           │  │
│  │  用户的名字是 Damon。                           │  │
│  │  偏好用 Python 而非 JavaScript。               │  │
│  │  ...                                           │  │
│  └────────────────────────────────────────────────┘  │
│  大小: 512 B | 修改: 2026-03-02 14:23               │
│                                                       │
│  ⚠️ 保存后 soul-agent 将自动检测变更并同步回 Core    │
└──────────────────────────────────────────────────────┘
```

**保存流程**：
1. UI → `PUT /api/v1/openclaw/{instance_id}/files/MEMORY.md` (body: 文本内容)
2. Core → SSH 隧道 → soul-agent fileserver 写入文件
3. soul-agent fswatch 检测到 MEMORY.md 变化 → 触发 `push_soul()`
4. Core sync/push 端点收到变更 → 更新 Soul.memory 字段（strategy=always 自动合入）

**限制**：
- 文件 > 1MB：仅显示下载按钮，不支持在线编辑
- 非 UTF-8 文本（二进制）：仅下载，不显示编辑器

---

### 5.8 soul-agent fileserver 的根路径配置

soul-agent sidecar 启动时，fileserver 的根路径指向 `/workspace`（Docker volume 挂载点），等价于宿主机的 `{base_dir}/{inst_id}/workspace`。

UI 上显示的文件路径直接是 `/workspace` 内的相对路径，例如：
- `MEMORY.md` → `/workspace/MEMORY.md`
- `projects/report.md` → `/workspace/projects/report.md`

Core 转发时，路径前缀自动加上（或 soul-agent 本身就以 `/workspace` 为根，返回的路径是相对路径）。

---

## 六、S1–S5：双向同步完善

### 6.1 S1：SoulSyncEvent 数据模型

**新增 migration 007**：

```python
class SoulSyncEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "soul_sync_events"

    soul_id: Mapped[uuid.UUID]
    instance_id: Mapped[uuid.UUID | None]   # 来源实例
    direction: Mapped[str]                   # "push" (shell→core) | "pull" (core→shell) | "heartbeat"
    field: Mapped[str | None]                # "MEMORY.md" | None（全量）
    content: Mapped[str | None]              # push 时的内容
    local_version: Mapped[int]               # push 时 soul-agent 侧的版本号
    core_version: Mapped[int]                # Core 侧版本号
    status: Mapped[str]                      # "merged" | "pending_review" | "rejected" | "conflict"
    reviewed_by: Mapped[uuid.UUID | None]
    reviewed_at: Mapped[datetime | None]
    change_summary: Mapped[str | None]
```

**用途**：
- 记录每次 push/pull 事件，供审计和 UI 展示
- 存储 `pending_review` 状态的变更，等待用户确认

### 6.2 S2：反向同步策略配置

**Core 侧**：在 Soul 模型中存储各字段的同步策略（或使用全局默认值）。

**默认策略**（与 Phase 4 §13.3 一致）：

```python
DEFAULT_SYNC_POLICY = {
    "MEMORY.md":    "always",   # 始终双向同步
    "IDENTITY.md":  "confirm",  # 变更需 UI 确认
    "SOUL.md":      "confirm",  # 核心定义需确认
    "USER.md":      "confirm",  # 用户描述需确认
    "AGENTS.md":    "never",    # 禁止反向同步
    "TOOLS.md":     "never",
    "BOOTSTRAP.md": "never",
    "HEARTBEAT.md": "never",
}
```

**push 端点增强**：`sync_service.push()` 根据策略决定处理方式：
- `always`：直接合入，版本 +1
- `confirm`：写入 `SoulSyncEvent`（status=pending_review），通知 UI，不修改 Soul 数据
- `never`：返回 403 Forbidden

### 6.3 S3：UI 运行时变更审核界面

**位置**：Soul 详情页增加"待审核"标签（有 pending 事件时显示红点）。

```
┌─────────────────────────────────────────────────────────────┐
│  IDENTITY.md                         [待审核 1]              │
├─────────────────────────────────────────────────────────────┤
│  来源：openclaw-abc123 | 时间：2026-03-02 14:23              │
│                                                             │
│  ┌─ Core 版本（当前） ─────────────────────────────────┐    │
│  │  性格：友善、专业、注重细节                         │    │
│  └─────────────────────────────────────────────────────┘    │
│  ┌─ 运行时版本（差异） ────────────────────────────────┐    │
│  │  性格：友善、专业、注重细节、回复简洁               │    │ ← 绿色高亮新增
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│       [采纳运行时版本]          [保留 Core 版本]              │
└─────────────────────────────────────────────────────────────┘
```

**后端接口**：
```
GET  /api/v1/sync/events?soul_id=xxx&status=pending_review
POST /api/v1/sync/events/{event_id}/review   # body: {"action": "accept"|"reject"}
```

### 6.4 S4：版本冲突检测

**当前 push 接口**已有基础版本冲突检测（返回 409）。Phase 5 完善处理：

```
soul-agent 收到 409 Conflict:
  ├── 拉取 Core 最新版本
  ├── 对比变更字段是否与 Core 新版本相同字段冲突
  │    ├── 不同字段 → 基于新版本重新 push（字段级合并）
  │    └── 相同字段 → 写入本地 conflict 日志，通知 UI
  └── 记录到 SoulSyncEvent（status=conflict）
```

### 6.5 S5：soul-agent 同步状态 UI

**OpenClaw 实例列表和详情页**显示同步状态：

| 字段 | 说明 |
|------|------|
| 同步状态 | online / offline / error |
| 最后同步 | 2026-03-02 14:23 |
| 当前版本 | v12 |
| 待审核 | 2 条 |

数据来源：`GET /api/v1/openclaw/{instance_id}` 返回中包含 `soul_agent_status`、`soul_agent_last_sync` 字段。

---

## 七、C1：SSE 实时推送（P2 遗留）

> Phase 4 F1 遗留，转 Phase 5 P2 实施。

### 方案概要

**后端**：新增 `GET /api/v1/chat/{instance_id}/stream` SSE 端点。

```python
@router.get("/{instance_id}/stream")
async def chat_stream(instance_id: UUID, session_key: str, ...):
    async def event_generator():
        async for msg in bridge_pool.subscribe(instance_id, session_key):
            yield f"data: {msg.model_dump_json()}\n\n"
    return StreamingResponse(event_generator(), media_type="text/event-stream")
```

**前端**：`EventSource` 替代 `setInterval` 轮询，断连后自动 fallback 到 polling。

---

## 八、C2：Bridge `soul.sync` 实时推送（P2）

> Phase 4 §13.5 规划，Bridge 在线时秒级推送 Soul 变更。

```
Core 编辑 Soul → sync_soul_to_instances()
  ├── SSH 同步（现有）
  └── bridge_pool.broadcast({
        "type": "soul.sync",
        "soul_id": "xxx",
        "version": 13,
        "changed_fields": ["identity"],
        "content": { "identity": "新内容..." }
      })
      → soul-bridge-plugin 收到 → 写入 workspace/IDENTITY.md
```

与 soul-agent sidecar 互补：Bridge 在线时秒级生效，离线时 sidecar 定期轮询兜底。

---

## 九、C4：Model Provider 配置 API（P2）

> Phase 4 F3 遗留。

```
GET /api/v1/config/model-providers
返回:
[
  {
    "id": "anthropic",
    "name": "Anthropic",
    "models": ["claude-opus-4-6", "claude-sonnet-4-6", "claude-haiku-4-5-20251001"]
  },
  {
    "id": "openai",
    "name": "OpenAI",
    "models": ["gpt-4o", "gpt-4o-mini"]
  }
]
```

前端从 API 获取而非硬编码 `providerPresets`。

---

## 十、其他遗留项

| # | 项目 | 来源 | 建议阶段 |
|---|------|------|----------|
| L1 | Soul 版本 diff 对比 UI | Phase 1 | Phase 5 P1 |
| L2 | ECS 资源监控（CPU/内存/磁盘） | Phase 2 | Phase 6 |
| L3 | OpenClaw 实例批量管理（批量停止/重启） | Phase 3 | Phase 6 |
| L4 | 用户权限细粒度控制（RBAC） | Phase 1 | Phase 6 |
| L5 | 组织多租户隔离完善 | Phase 1 | Phase 6 |
| L7 | 部署日志持久化 | Phase 3 | Phase 5 P2 |
| L8 | Soul 导入/导出格式标准化 | Phase 1 | Phase 5 P2 |

### L1：Soul 版本 diff UI（P1）

**位置**：Soul 详情页"历史版本"列表，点击任意两个版本可对比差异。

```
版本对比视图:
  ← v11 (2026-03-01 10:00)   |   v12 (2026-03-02 14:23) →
  MEMORY.md 变更:
  - 用户喜欢详细解释          |  + 用户喜欢详细解释
                              |  + 用户喜欢简洁回复（新增）
```

使用前端 diff 库（如 `diff` npm 包）实现可视化对比。

---

## 十一、Phase 5 实施计划

### P0（必须完成）

1. **E1-E4**：各详情页添加在线编辑模式
2. **F1-F2**：OpenClaw 实例文件管理标签页（浏览 + 编辑）
3. **A3**：soul-agent sync daemon 模式（`--daemon` 参数）
4. **A4**：Core 心跳 API + OpenClawInstance 新增 soul_agent_* 字段（migration 007）
5. **A1**：soul-agent Dockerfile 构建
6. **A2**：deploy compose 集成 soul-agent sidecar

### P1（本期完成）

7. **S1**：SoulSyncEvent 数据模型（migration 008）
8. **S2**：反向同步策略配置（push 端点按 policy 处理）
9. **S3**：UI 运行时变更审核界面（diff + 采纳/拒绝）
10. **S4**：409 冲突处理完善（soul-agent 侧重试 + SyncEvent 记录）
11. **S5**：OpenClaw 实例同步状态展示
12. **L1**：Soul 版本 diff 对比 UI

### P2（转入 Phase 6 或本期末尾）

13. **C1**：SSE 实时推送
14. **C2**：Bridge `soul.sync` 指令
15. **C3**：多实例同一 Soul 变更广播
16. **C4**：Model Provider 配置 API
17. **L7**：部署日志持久化
18. **L8**：Soul 导入/导出

---

## 十二、数据库迁移计划

| Migration | 内容 |
|-----------|------|
| 007 | OpenClawInstance 新增 `soul_agent_token`, `soul_agent_endpoint`, `soul_agent_last_sync`, `soul_agent_status` |
| 008 | 新增 `soul_sync_events` 表（SoulSyncEvent） |

---

## 十三、验收标准

1. **详情页编辑**：Soul/Template/Shell/OpenClaw 各详情页点击"编辑"可修改并保存，刷新后数据持久化
2. **soul-agent sidecar**：部署含 Soul 的 OpenClaw 实例 → docker ps 可见 soul-agent 容器 → Core 侧 soul_agent_status 为 "ok"
3. **持续同步**：修改 Core 侧 Soul 内容 → 30s 内 workspace 文件自动更新（无需手动 SSH）
4. **反向同步 MEMORY.md**：与 AI 对话后 AI 更新 MEMORY.md → soul-agent 自动推送 → Core 侧 MEMORY 字段更新（strategy=always）
5. **反向同步审核**：AI 更新 IDENTITY.md → Core 侧显示"待审核" → 用户点击采纳/拒绝 → 正确处理
6. **文件管理界面**：OpenClaw 实例详情页文件管理 Tab → 可浏览 workspace 文件 → 点击 MEMORY.md 可查看和编辑
7. **SSE（P2）**：聊天界面使用 EventSource，消息实时到达，不依赖轮询

---

## 十四、Phase 4 → Phase 5 衔接

| Phase 4 基础 | Phase 5 扩展 |
|-------------|-------------|
| SSH 注入 `_inject_soul_to_workspace()` | soul-agent sidecar pull（替代 SSH，可靠性更高） |
| `sync_soul_to_instances()` 编辑触发 SSH 同步 | Bridge `soul.sync` 秒级推送（C2）；sidecar 轮询兜底 |
| `sync.py` API（status/pull/push） | 心跳 API + SoulSyncEvent 完善审计 |
| soul-agent sync_engine（已实现） | daemon 模式封装为常驻进程 |
| soul-agent fileserver（已实现） | 通过实例文件中继 API 暴露给 UI |
| Shell 文件浏览 UI（已实现） | OpenClaw 实例文件管理（复用逻辑，指向 soul-agent endpoint） |
| Soul 版本号 + SoulVersion 表 | SoulSyncEvent 扩展审计；版本 diff UI |

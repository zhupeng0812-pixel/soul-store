# SoulStore 当前系统完整架构图

日期：2026-03-12

已渲染静态文件：

1. [当前系统全景图 SVG](./current-system-architecture-overview-20260312.svg)
2. [主链路时序图 SVG](./current-system-main-flows-20260312.svg)

## 1. 适用范围

本文档基于以下事实绘制“当前态”架构，而不是目标态或规划态：

1. 仓库当前代码实现
2. `docs/summary/` 中最近的阶段总结
3. `docs/helps/server-deployment-guide.md` 中当前推荐的服务端部署口径
4. `docs/helps/openclaw-deploy-analysis.md` 与当前 `deploy_service.py` 的交叉核对

说明：

1. `Web 主平台` 是当前主战场。
2. `soul-mobile` 已进入 Alpha，可接入现有 Core。
3. `soul-desktop` 已形成 Alpha Baseline，拥有独立本地 Runtime 轨。
4. `OpenClaw` 运行时由 Core 通过 SSH + Docker Compose 编排到 ECS / 远端主机。
5. `Redis`、全量平台容器编排等仍属于需求/规划态，不在本图中。

## 2. 当前系统全景图

```mermaid
flowchart LR
  %% -----------------------------
  %% Users / Entry
  %% -----------------------------
  subgraph Users["用户与入口"]
    Browser["浏览器用户"]
    MobileUser["移动端用户"]
    DesktopUser["桌面端用户"]
    Admin["管理员 / 运维"]
  end

  %% -----------------------------
  %% Frontend / Client
  %% -----------------------------
  subgraph Clients["接入层 / 客户端"]
    UI["soul-ui<br/>Vue 3 + Vite SPA"]
    Mobile["soul-mobile<br/>Expo / React Native"]

    subgraph Desktop["soul-desktop"]
      DRenderer["Renderer<br/>Vue 3 UI"]
      DMain["Electron Main / Preload<br/>IPC / 本地状态"]
      DRuntime["runtime-python<br/>本地 ask / plan / agent"]
    end
  end

  Browser --> UI
  MobileUser --> Mobile
  DesktopUser --> DRenderer
  Admin --> UI

  DRenderer <--> DMain
  DMain <--> DRuntime

  %% -----------------------------
  %% Core / Control plane
  %% -----------------------------
  subgraph Cloud["SoulStore Cloud / 控制面"]
    Core["soulstore-core<br/>FastAPI /api/v1"]
    Bridge["Bridge WS Endpoint<br/>bridge_connection_pool"]
    Deploy["部署编排<br/>deploy_service + ssh_service"]
    HB["心跳监控<br/>heartbeat_loop"]
    Gov["Token 治理<br/>quota + reconciliation"]
    SkillSvc["技能与制品<br/>skills / releases / artifacts"]
    AuthSvc["认证与组织目录<br/>auth / orgs / dingtalk"]
  end

  UI -->|"REST + SSE"| Core
  Mobile -->|"REST + SSE"| Core
  DRenderer -->|"Cloud API"| Core

  Core <--> Bridge
  Core --> Deploy
  Core --> HB
  Core --> Gov
  Core --> SkillSvc
  Core --> AuthSvc

  %% -----------------------------
  %% Platform state
  %% -----------------------------
  subgraph State["平台状态与存储"]
    PG[("PostgreSQL")]
    SkillArtifact[("技能制品存储<br/>本地目录 / 阿里云 OSS")]
    ImageArchive[("OpenClaw 镜像归档<br/>Core 本地受控目录")]
  end

  Core <--> PG
  SkillSvc <--> SkillArtifact
  Deploy <--> ImageArchive

  %% -----------------------------
  %% Runtime plane
  %% -----------------------------
  subgraph Runtime["运行面：ECS / 远端主机 / 本地主机"]
    SSHD["sshd + docker compose"]

    subgraph Instance["每个 OpenClaw 实例的运行单元"]
      OC["OpenClaw Gateway 容器"]
      Plugin["soul-bridge-plugin"]
      Sidecar["soul-agent sidecar<br/>fileserver + soul sync"]
      Workspace[("实例目录<br/>config + workspace")]
    end
  end

  Deploy -->|"SSH / SFTP"| SSHD
  SSHD --> OC
  SSHD --> Sidecar
  Workspace <--> OC
  Workspace <--> Sidecar
  Plugin <--> OC
  Plugin <-->|"WebSocket Bridge"| Bridge
  Sidecar -->|"Core API / sync / heartbeat"| Core
  Core -. "文件代理: SSH direct-tcp -> 127.0.0.1:sidecar_port" .-> Sidecar

  %% -----------------------------
  %% External systems
  %% -----------------------------
  subgraph External["外部系统"]
    LLM["LLM / Model Providers<br/>OpenAI / Anthropic / Google / DeepSeek ..."]
    DingTalk["钉钉 OAuth / OpenAPI"]
    OTel["OTel Collector / diagnostics ingest<br/>可选启用"]
  end

  OC -->|"模型调用 / 工具执行"| LLM
  AuthSvc <--> DingTalk
  OC -. "OTLP traces / metrics / logs" .-> OTel
  OTel -. "ingest / token usage raw events" .-> Core
```

## 3. 主链路时序图

```mermaid
sequenceDiagram
  autonumber
  actor User as 用户
  participant Client as Web / Mobile / Desktop
  participant Core as soulstore-core
  participant Bridge as Bridge WS / Pool
  participant SSH as ssh_service
  participant ECS as ECS Host
  participant Plugin as soul-bridge
  participant OC as OpenClaw Gateway
  participant SA as soul-agent sidecar
  participant LLM as Model Provider
  participant OTel as OTel Collector

  alt 聊天主链路
    User->>Client: 发送消息
    Client->>Core: POST /chat/send
    Core->>Bridge: req frame(chat.send)
    Bridge->>Plugin: WebSocket req
    Plugin->>OC: 本地 Gateway WS
    OC->>LLM: 模型调用 / 工具执行
    LLM-->>OC: 回复
    OC-->>Plugin: event / res frame
    Plugin-->>Bridge: WebSocket frame
    Bridge-->>Core: frame handler
    Core-->>Client: SSE / 历史消息查询
  else 文件管理主链路
    User->>Client: 浏览 / 编辑实例文件
    Client->>Core: /openclaw/{id}/files
    Core->>SSH: SSH direct-tcp
    SSH->>SA: 127.0.0.1:{host_port} -> fileserver
    SA->>SA: 读写 workspace
    SA-->>Core: 文件内容 / 状态
    Core-->>Client: JSON / 文件流
  else 部署 / 重启主链路
    User->>Client: 点击部署 / 重启
    Client->>Core: /shells/openclaw/{id}/deploy
    Core->>SSH: 写 openclaw.json / compose / plugin / image
    SSH->>ECS: docker compose up -d
    ECS->>OC: 启动 Gateway 容器
    OC->>Plugin: 加载插件
    Plugin-->>Bridge: 建立 WS 连接
    Bridge-->>Core: bridge_connected 更新
  end

  opt Token 治理 / diagnostics（已实现，可按环境开关）
    OC-->>OTel: diagnostics / OTLP
    OTel-->>Core: ingest usage
    Core->>Core: 账本写入 / reservation / reconciliation
  end
```

## 4. 仓库模块映射

| 仓库目录 | 当前角色 |
|---|---|
| `soulstore-core/` | 云端控制面：认证、组织、Soul、Shell、ECS、OpenClaw、聊天、技能、模型、Token 治理、图谱、监控 |
| `soul-ui/` | Web 管理台 / 主平台前端 |
| `soul-mobile/` | 移动端 Alpha，复用 Core API 与 OpenClaw 文件接口 |
| `soul-desktop/` | 桌面端 Alpha，包含 Electron 主进程、Renderer、本地状态与本地 Python Runtime |
| `soul-agent/` | sidecar / CLI：文件服务、Soul 同步、远程工作区支撑 |
| `soul-bridge-plugin/` | OpenClaw 插件：把 Core Bridge WS 与本地 Gateway WS 连接起来 |
| `openclaw-local/` | 本地 OpenClaw 开发与验证环境 |
| `deploy/` + `scripts/deploy/` | 当前推荐的服务端部署脚本与环境模板 |

## 5. 当前架构的关键判断

### 5.1 这是一个“双平面系统”

当前系统可以明确分成两层：

1. `控制面`：`soulstore-core + soul-ui + PostgreSQL`
2. `运行面`：远端 OpenClaw 实例、bridge 插件、sidecar、workspace

Web / Mobile / Desktop 实际上都在消费控制面；真正执行 AI 对话与工具调用的是运行面。

### 5.2 当前 Web 主平台最完整

按当前代码与总结文档：

1. `soul-ui + soulstore-core + OpenClaw runtime` 是最完整、最稳定的主链路。
2. `soul-mobile` 已可用，但仍是 Alpha。
3. `soul-desktop` 已有独立架构，但仍是 Alpha Baseline，不应与 Web 主平台等同看待。

### 5.3 OpenClaw 是“远端执行层”，不是主平台本身

当前实现里：

1. 聊天请求最终是由 OpenClaw 实例处理。
2. 文件管理实际是经 Core 代理到 `soul-agent sidecar`。
3. OpenClaw 实例的生命周期由 Core 经 SSH / Docker Compose 管理。

因此，OpenClaw 更像“平台托管的远端执行环境”，而不是和 Core 同层的业务系统。

### 5.4 技能跨运行时主链路已建立，但仍有后续补完项

当前架构里，技能中心已经覆盖：

1. Core / Web 的 release 与 artifact 管理
2. OpenClaw 实例的安装 API 与 bridge 事件推送

但 `soul-agent` 的 artifact 拉取 / reconcile，以及 Desktop 的本地 managed install，还在后续阶段。

所以图中把“技能制品存储”放进了当前全景图，但没有把“所有运行时的技能安装闭环”画成已完全对称。

## 6. 读图时需要注意的边界

1. 根目录当前 `docker-compose.yml` 只编排了 PostgreSQL，不代表整个平台已经 full-docker 化。
2. 当前推荐的服务端部署方式是：
   - `PostgreSQL` 用 Docker Compose
   - `soulstore-core` 用宿主机进程
   - `soul-ui` 作为静态产物托管
3. OpenClaw 实例的 Docker 化与平台主站的 Docker 化是两件不同的事。
4. `OTel Collector`、`阿里云 OSS`、`钉钉组织同步` 都是当前代码已经支持、但按环境开关启用的条件性能力。

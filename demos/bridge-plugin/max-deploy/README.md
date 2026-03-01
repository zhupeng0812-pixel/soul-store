# OpenClaw + Bridge Server 部署指南

完整的 Docker 部署方案，包含 `openclaw-gateway`、`claw-bridge-plugin`、`bridge-server` 三个组件。

## 目录结构

```
deploy/
├── docker-compose.yml          # 服务编排
├── .env.example                # 环境变量模板
├── openclaw.json.template      # OpenClaw 配置模板（自动生成）
├── deploy.sh                   # 自动化部署脚本
└── README.md                   # 本文档

# 同级目录（部署时需要）：
../claw-bridge-plugin/          # OpenClaw 插件（挂载到容器）
../bridge-server/               # Python FastAPI 服务（构建为镜像）
```

## 快速开始

### 1. 首次初始化

```bash
cd deploy
./deploy.sh setup
```

自动完成：
- 从 `.env.example` 创建 `.env`
- 生成随机 Gateway Token
- 创建数据目录 `./data/`
- 生成 `openclaw.json` 配置文件

### 2. 填写配置

编辑 `.env`，至少填写一个 AI 模型 Key：

```env
ANTHROPIC_API_KEY=sk-ant-xxxx
# 或
OPENAI_API_KEY=sk-xxxx

# 频道 Token（可选，按需填写）
TELEGRAM_BOT_TOKEN=xxxx:yyyy
DISCORD_BOT_TOKEN=xxxx
```

### 3. 启动服务

```bash
./deploy.sh up
```

### 4. 查看状态

```bash
./deploy.sh status
```

输出示例：
```
═══════════════════════════════════════
  OpenClaw Stack 状态
═══════════════════════════════════════
NAME                STATUS    PORTS
openclaw-gateway    Up        0.0.0.0:18789->18789/tcp
bridge-server       Up        0.0.0.0:8080->8080/tcp

访问地址：
  OpenClaw Gateway WS:  ws://localhost:18789
  bridge-server API:    http://localhost:8080
  SSE 事件流:           http://localhost:8080/sse/events
  WS 事件流:            ws://localhost:8080/ws/events
  API 文档:             http://localhost:8080/docs
```

---

## 命令参考

```bash
./deploy.sh setup              # 首次初始化
./deploy.sh up                 # 启动所有服务
./deploy.sh down               # 停止所有服务
./deploy.sh restart [服务名]   # 重启（不填则全部重启）
./deploy.sh logs [服务名]      # 查看日志
./deploy.sh status             # 查看状态和地址
./deploy.sh token              # 显示 Gateway Token
./deploy.sh channel telegram xxxx:yyyy   # 添加 Telegram 频道
./deploy.sh clean              # 清理所有数据（危险）
```

---

## 架构说明

```
┌─────────────────────────────────────────────────────────┐
│                    宿主机                                │
│                                                         │
│  ┌──────────────────────┐   ┌─────────────────────────┐ │
│  │   openclaw-gateway   │   │     bridge-server       │ │
│  │                      │   │                         │ │
│  │  port 18789          │   │  port 8080              │ │
│  │                      │   │                         │ │
│  │  挂载：              │   │  POST /openclaw/event   │ │
│  │  ~/.openclaw/ (配置) │   │  GET  /sse/events       │ │
│  │  workspace/   (文件) │   │  WS   /ws/events        │ │
│  │  /app/plugins/claw-  │   │  GET  /api/*            │ │
│  │    bridge    (插件)  │   │  GET  /health           │ │
│  └──────────┬───────────┘   └──────────▲──────────────┘ │
│             │                          │                 │
│             └────── openclaw-net ───────┘                │
└─────────────────────────────────────────────────────────┘
```

### Token 注入流程

```
.env
 ├── OPENCLAW_GATEWAY_TOKEN
 │     ├──► openclaw-gateway 环境变量（Gateway 验证入站连接）
 │     └──► bridge-server 环境变量（WS 握手时携带 token）
 └── CLAW_BRIDGE_URL=http://bridge-server:8080
       └──► openclaw-gateway 环境变量（插件上报地址）
```

### 文件挂载说明

| 宿主机路径 | 容器内路径 | 说明 |
|-----------|-----------|------|
| `./data/openclaw-config/` | `/home/node/.openclaw/` | openclaw.json + session 数据 |
| `./data/workspace/` | `/home/node/.openclaw/workspace/` | Agent 工作目录 |
| `./claw-bridge-plugin/` | `/app/plugins/claw-bridge/` | 插件（只读） |
| `bridge-data` (volume) | `/data/` | SQLite 数据库 |

---

## 添加聊天频道

```bash
# Telegram
./deploy.sh channel telegram 1234567890:ABCDefg...

# Discord（交互式）
./deploy.sh channel discord

# Slack（交互式）
./deploy.sh channel slack
```

---

## 内容安审配置

在 `.env` 中：

```env
MODERATION_ENABLED=true
MODERATION_BLOCK_KEYWORDS=违禁词1,违禁词2
```

命中时的处理流程：
1. `bridge-server` 在 `llm_output` 响应中返回 `blocked: true`
2. `claw-bridge-plugin` 取消消息出站（`{ cancel: true }`）
3. `bridge-server` 通过 SSE 广播 `message_retract` 事件
4. 前端撤回已显示的内容

---

## 更新部署

```bash
# 仅重建 bridge-server
docker compose build bridge-server
./deploy.sh restart bridge-server

# 更新 OpenClaw 镜像
docker compose pull openclaw-gateway
./deploy.sh restart openclaw-gateway
```

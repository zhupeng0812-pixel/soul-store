# claw-bridge plugin

OpenClaw 插件，将所有消息事件透传到同 Pod 的 Python 服务，并提供内容安审拦截能力。

## 目录结构

```
claw-bridge-plugin/
├── index.ts                 # 插件主逻辑
├── package.json             # 包描述
├── openclaw.plugin.json     # OpenClaw 插件配置 & configSchema
└── README.md                # 本文档
```

## 功能概览

### 1. 事件透传（Event Forwarding）
将 OpenClaw 所有关键事件 POST 到 `{CLAW_BRIDGE_URL}/openclaw/event`：

| Hook / 来源 | 事件 type | 说明 |
|------------|-----------|------|
| Plugin Hook | `message_received` | 用户消息到达（同时发 heartbeat） |
| Plugin Hook | `llm_output` | LLM 完整输出（触发安审） |
| Plugin Hook | `message_sent` | 消息投递到渠道确认 |
| Plugin Hook | `agent_end` | Agent 执行结束 |
| Plugin Hook | `before_tool_call` | 工具调用前 |
| Plugin Hook | `after_tool_call` | 工具调用后（含结果） |
| Gateway WS  | `agent_event` | LLM 流式 chunk、工具、生命周期 |
| Plugin Hook | `hot_reload_complete` | 热重载完成通知 |

### 2. 内容安审（Content Moderation）
- `llm_output` 时 POST 到 py 服务，读取响应中的 `blocked` 字段
- `message_sending` 出站钩子查询缓存（或等待安审结果），若 `blocked=true` 则 `{ cancel: true }` 取消发送
- 支持流式场景：chunk 先到时会等待安审结果（最多 20 秒），超时则 fail-open 放行
- 缓存 TTL：30 秒，自动清理过期条目

### 3. 心跳过滤（Heartbeat Filter）
- 心跳 run（`messageProvider` 为 `heartbeat`/`exec-event`/`cron-event`）的事件不转发
- 通过 `llm_input` 提前记录心跳 runId，后续所有 hook 和 WS 事件均跳过

### 4. Gateway WS 自连接（Agent Event Stream）
- 插件自身作为 `operator` 客户端连接 `ws://127.0.0.1:{port}`
- 监听 `agent` 类型事件，转发 LLM 流式 delta、工具调用等实时数据
- 断线自动重连（5 秒后重试）

## 配置

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `CLAW_BRIDGE_URL` | `http://127.0.0.1:8080` | Python 服务地址 |
| `CLAW_BRIDGE_LANE` | `""` | 泳道 header（多环境隔离） |

### openclaw.json 配置

```json
{
  "plugins": {
    "load": {
      "paths": ["/path/to/claw-bridge-plugin"]
    },
    "entries": {
      "claw-bridge": {
        "config": {
          "verbose": false
        }
      }
    }
  }
}
```

## Python 服务接口约定

插件向 `POST /openclaw/event` 发送 JSON，`llm_output` 事件期望响应：

```json
{
  "blocked": false,
  "replacement": "optional replacement text"
}
```

- `blocked: true` → 插件取消出站发送，py 服务负责触发重新生成 + 前端撤回
- `blocked: false` → 正常放行

## 安审流程时序

```
用户消息
  │
  ▼
message_received ──────────────────► POST /openclaw/event (message_received + heartbeat)
  │
  ▼
LLM 推理 (流式 agent_event) ────────► POST /openclaw/event (agent_event × N)
  │
  ▼
llm_output ─────────────────────────► POST /openclaw/event (llm_output)
  │                                        │
  │                                        ▼
  │                                   py 服务安审
  │                                        │
  │                          ┌─────────────┴──────────────┐
  │                     blocked=false               blocked=true
  │                          │                            │
  ▼                          │                            │
message_sending              │                     触发重新生成
  ├── 查缓存/等待 ◄──────────┘                      前端撤回
  ├── blocked=false → 放行
  └── blocked=true  → { cancel: true }
```

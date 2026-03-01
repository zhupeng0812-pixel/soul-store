# bridge-server

OpenClaw 事件桥接服务 —— Python + FastAPI 实现。

接收 `claw-bridge` 插件上报的所有事件，执行内容安审，持久化落库，并通过 SSE / WebSocket 实时推送给前端。

## 目录结构

```
bridge-server/
├── main.py              # FastAPI 入口、生命周期
├── config.py            # 配置（pydantic-settings）
├── database.py          # SQLAlchemy 数据库模型
├── routes.py            # 所有 HTTP / WS / SSE 路由
├── event_handlers.py    # 各类事件处理逻辑
├── gateway_ws.py        # 主动连接 OpenClaw Gateway 的 WS 客户端
├── moderation.py        # 内容安审模块
├── sse.py               # SSE 广播器
├── requirements.txt     # Python 依赖
├── .env.example         # 环境变量示例
└── README.md            # 本文档
```

## 快速启动

```bash
cd bridge-server

# 安装依赖
pip install -r requirements.txt

# 复制配置
cp .env.example .env
# 按需编辑 .env（特别是 OPENCLAW_GATEWAY_TOKEN）

# 启动
python main.py
```

服务默认监听 `http://0.0.0.0:8080`。

## API 一览

### 事件上报（claw-bridge 插件调用）

```
POST /openclaw/event
Content-Type: application/json

{ "type": "llm_output", "session_key": "...", ... }
```

**llm_output 响应**（含安审结果）：
```json
{ "blocked": false }
{ "blocked": true, "replacement": "此内容已被安全策略拦截" }
```

其他事件响应：`{ "ok": true }`

---

### 前端实时订阅

**SSE（推荐）**
```
GET /sse/events
Accept: text/event-stream
```

```js
const es = new EventSource('http://localhost:8080/sse/events');
es.onmessage = (e) => console.log(JSON.parse(e.data));
```

**WebSocket**
```
WS /ws/events
```

```js
const ws = new WebSocket('ws://localhost:8080/ws/events');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

### 查询接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/sessions` | 会话列表 |
| GET | `/api/sessions/{session_key}/runs` | 某会话的 Agent Run 列表 |
| GET | `/api/runs/{run_id}/chunks` | 某 Run 的流式 chunk |
| GET | `/api/events` | 原始事件列表（支持过滤） |
| GET | `/health` | 健康检查 |

---

### 健康检查

```
GET /health
→ { "status": "ok", "timestamp": 1234567890, "sse_clients": 2 }
```

## 事件类型

| type | 来源 | 说明 |
|------|------|------|
| `message_received` | claw-bridge | 用户消息到达 |
| `llm_output` | claw-bridge | LLM 完整输出（触发安审） |
| `message_sent` | claw-bridge | 消息投递到渠道确认 |
| `agent_end` | claw-bridge | Agent 执行结束 |
| `before_tool_call` | claw-bridge | 工具调用前 |
| `after_tool_call` | claw-bridge | 工具调用后 |
| `agent_event` | Gateway WS | LLM 流式 chunk（实时） |
| `heartbeat` | claw-bridge | 心跳（不落库） |
| `hot_reload_complete` | claw-bridge | 热重载完成 |

## 安审配置

在 `.env` 中配置：

```env
MODERATION_ENABLED=true
MODERATION_BLOCK_KEYWORDS=违禁词1,违禁词2
```

命中关键词时：
1. `llm_output` 响应 `blocked: true`
2. claw-bridge 取消消息出站（`{ cancel: true }`）
3. bridge-server 通过 SSE/WS 广播 `message_retract` 事件给前端
4. 前端收到后撤回已展示内容

## 架构图

```
┌──────────────────────────────────────────────────────┐
│                    OpenClaw Gateway                  │
│  ws://127.0.0.1:18789                                │
└────────────┬─────────────────────────┬───────────────┘
             │ agent events (WS)       │ plugin hooks
             ▼                         ▼
┌──────────────────────────────────────────────────────┐
│                   bridge-server                      │
│                                                      │
│  gateway_ws.py ←─── WebSocket 主动连接               │
│  POST /openclaw/event ←─── claw-bridge 插件上报      │
│                                                      │
│  event_handlers.py                                   │
│    ├── 落库 (SQLite / 可换 PostgreSQL)               │
│    ├── 安审 moderation.py                            │
│    └── 广播 sse.py                                   │
│                                                      │
│  GET /sse/events ──► 前端 SSE                        │
│  WS  /ws/events  ──► 前端 WebSocket                  │
│  GET /api/*      ──► 查询接口                        │
└──────────────────────────────────────────────────────┘
```

## 扩展安审为外部 API

在 `moderation.py` 中取消注释 `_check_by_external_api` 并在 `moderate()` 中调用即可接入任意第三方安审服务。

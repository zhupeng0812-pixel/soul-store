# SSE 原理深度解析

> Server-Sent Events（服务端推送事件）基于 HTTP 的单向实时推送协议。本文从协议、格式、连接生命周期、实现模式到与 WebSocket 对比做系统梳理。

---

## 一、协议本质：HTTP 长连接 + 流式响应

### 1.1 与普通 HTTP 的差异

| 维度 | 普通 HTTP | SSE |
|------|-----------|-----|
| 请求-响应 | 一发一收，响应结束即关闭 | 一发多收，响应体持续开放 |
| Content-Type | 如 `application/json` | **必须** `text/event-stream` |
| 数据形态 | 一次性 body | 持续追加的文本流（chunked） |
| 谁主动 | 客户端轮询 | 服务端按需推送 |

SSE 不发明新传输层，而是约定：**在一条已有的 HTTP 连接上，用特定 MIME 类型和文本格式，持续写多段「事件」**。连接由服务端或网络中断才关闭，否则一直可写。

### 1.2 与长轮询的对比

- **长轮询**：客户端发 GET → 服务端挂起直到有数据或超时 → 返回一段数据 → 客户端立刻再发 GET。本质是多次「短连接」，每次都要 TCP/TLS 握手、HTTP 往返。
- **SSE**：客户端发一次 GET → 连接保持 → 服务端有数据就写、没数据就保持或发注释行。**单连接、低延迟、服务端可随时推**。

因此 SSE 在「服务端→客户端单向」场景下，比轮询更省资源、延迟更低。

---

## 二、事件流格式（Wire Format）

### 2.1 基本语法

事件流是**纯文本**，UTF-8 编码。每个事件由若干行 + **一个空行**（`\n\n` 或 `\r\n\r\n`）结束。行类型：

| 行前缀 | 含义 | 是否必须 |
|--------|------|----------|
| `event:` | 事件类型，如 `message`、`chat.token` | 否，缺省为 `message` |
| `data:` | 载荷，一行或多行 | 是（无 data 的事件会被忽略） |
| `id:` | 事件 ID，用于重连时 Last-Event-ID | 否 |
| `retry:` | 重连间隔（毫秒） | 否 |
| `:` 开头 | 注释行，客户端忽略 | 否 |

规则要点：

- **多行 data**：用多行 `data:`，客户端会按行拼接，行间加 `\n`。
- **字段名后的空格**：`event: foo` 与 `event: foo` 等价，冒号后第一个空格会被去掉。
- **仅注释**：只发 `: keepalive\n\n` 不携带 data，常用于保活。

### 2.2 示例

```text
event: connected
data: {"ts": 1234567890}

id: 42
event: chat.token
data: {"delta": "你"}

data: {"delta": "好"}

: keepalive

event: chat.message
id: 43
data: {"content": "你好世界", "role": "assistant"}
```

解析结果：

1. 事件 `connected`，data 为 `{"ts": 1234567890}`，无 id。
2. 事件 `chat.token`，id=42，data 为 `{"delta": "你"}`。
3. 下一事件仍为 `chat.token`（沿用上一 event），data 为 `{"delta": "好"}`。
4. 注释行，不触发事件。
5. 事件 `chat.message`，id=43，data 为单行 JSON。

### 2.3 服务端实现注意点

- 每个事件必须以**空行**结束，否则客户端会缓冲不解析。
- 若使用 `id:`，建议单调递增，便于重连后「从 last-event-id 之后」补发。
- 二进制不可直接发，需 Base64 或另开通道。

---

## 三、连接生命周期

### 3.1 建立连接

1. 客户端用 **GET** 请求 SSE  URL（可带 query、Cookie、Authorization 等）。
2. 服务端返回：
   - 状态码 **200**；
   - `Content-Type: text/event-stream`；
   - 建议：`Cache-Control: no-cache`、`X-Accel-Buffering: no`（若经 Nginx 等反向代理，避免代理缓冲）。
3. 连接保持打开，响应体以 chunked 方式持续写入。

### 3.2 保活（Keepalive）

- 许多代理/负载均衡对「长时间无数据」的连接会超时关闭（如 30–60 秒）。
- 做法：在没有业务数据时，定期发送注释行，例如每 15–25 秒发一次 `: keepalive\n\n`。
- 本项目 `sse_manager` 在 `subscribe()` 里用 `asyncio.wait_for(q.get(), timeout=25)`，超时即 yield 注释行，实现保活。

### 3.3 断开与重连

- **服务端关闭连接**：如进程退出、超时、主动结束流，客户端会收到 `error` 并进入重连逻辑。
- **客户端**：`EventSource` 会**自动重连**（除非调 `close()`）。重连时再次发起 GET，并可带 `Last-Event-ID` 请求头（值为上次收到的最后一个 `id:`）。
- **retry**：服务端可发 `retry: 3000\n\n` 建议 3 秒后再连；未指定时浏览器使用内置默认（通常约 3 秒）。

### 3.4 Last-Event-ID 与断点续传

- 重连请求头：`Last-Event-ID: 43`。
- 服务端可根据该 ID 从存储或缓冲区中取出「ID > 43」的事件，先补发再发新事件，实现「重连后消息不丢」。
- 若业务不依赖 id（例如总是用 REST 拉历史），也可以不实现 Last-Event-ID，仅靠 `/chat/messages` 等接口补全历史。

---

## 四、浏览器端：EventSource API

### 4.1 基本用法

```javascript
const es = new EventSource('/api/stream?session=abc');

// 默认事件名 "message"
es.onmessage = (e) => { console.log(e.data); };

// 具名事件
es.addEventListener('chat.token', (e) => { console.log(JSON.parse(e.data)); });
es.addEventListener('chat.message', (e) => { ... });

// 建连成功（连接打开）
es.onopen = () => { ... };

// 错误（含网络断开、非 2xx、解析错误等）
es.onerror = (e) => {
  // readyState: 0=CONNECTING, 1=OPEN, 2=CLOSED
  if (es.readyState === EventSource.CLOSED) return; // 已主动关闭
  // 否则多为断线，会自动重连
};
```

### 4.2 与带认证的配合

`EventSource` 构造函数只接受 URL，**不能直接设置 Header**，因此：

- 若用 **Cookie** 做会话：同源下会自动带上 Cookie，无需额外处理。
- 若用 **JWT 等 Header**：只能通过 **URL 参数** 传 token（如 `?token=xxx`），或先换成一个带 HttpOnly Cookie 的会话。

本项目 Core 的 `/chat/stream` 使用 JWT，前端需把 token 放在 query 或改用 Cookie 会话以便 EventSource 同源携带。

### 4.3 关闭连接

```javascript
es.close(); // 不再重连，释放连接
```

---

## 五、服务端实现模式

### 5.1 通用模式：异步生成器 + 队列

1. 为每个「订阅维度」（如 `(instance_id, session_key)`）维护一个或多个**队列**（如 asyncio.Queue）。
2. **订阅**：HTTP 请求进来 → 创建队列、注册到该维度 → 用异步生成器从队列 `get()`，将取到的内容格式化为 SSE 行并 yield。
3. **发布**：业务侧（如 Bridge 事件处理）根据维度找到所有队列，`put` 进一条格式化好的 SSE 字符串（含 `event:`、`data:`、`id:` 等）。
4. **保活**：在生成器里对 `get()` 设 `timeout`，超时则 yield 注释行。
5. **断开**：请求断开时在 `finally` 里把该队列从注册表移除，避免泄漏。

本项目 `sse_manager.subscribe()` / `publish()` 即此模式：按会话维度的队列 + 25 秒超时保活。

### 5.2 背压（Backpressure）

- 若生产速度大于消费速度，队列会积压。可设 `maxsize`，`put_nowait` 失败时丢弃或踢掉慢客户端，避免拖垮进程。
- `sse_manager` 使用 `maxsize=200`，满则从订阅列表移除该队列。

### 5.3 多实例与代理

- SSE 是**有状态长连接**，连接挂在某台后端进程上。多实例时，**同一会话的订阅者应被路由到同一实例**（如用 sticky session 或按 session_key 一致性哈希），否则 publish 只在本进程生效，其他实例上的客户端收不到。
- Nginx：`proxy_buffering off`；`proxy_read_timeout`、`proxy_send_timeout` 适当调大，或使用 `proxy_http_version 1.1` 等以正确转发 chunked 流。

---

## 六、与 WebSocket 的对比

| 维度 | SSE | WebSocket |
|------|-----|-----------|
| 方向 | 仅服务端 → 客户端 | 双向 |
| 协议 | HTTP（同源、可带 Cookie/Query） | 独立协议，握手后升级 |
| API | EventSource，仅 GET | WebSocket，可发可收 |
| 重连 | 内置自动重连 + Last-Event-ID | 需自行实现重连与状态同步 |
| 代理/防火墙 | 普通 HTTP，易放行 | 部分环境会拦截或需特殊配置 |
| 二进制 | 需 Base64 等 | 原生支持 |
| 实现复杂度 | 低（流式 HTTP 即可） | 较高（帧、心跳、路由） |

**选型建议**：

- **只需服务端推**（通知、行情、AI 流式 token、日志流）→ 优先 SSE。
- **需要客户端高频上行**（聊天发消息、游戏指令、协同编辑的细粒度操作）→ 用 WebSocket 或「SSE 收 + HTTP POST 发」混合。

---

## 七、本项目中的对应关系

| 原理点 | 本项目实现 |
|--------|------------|
| 长连接 + 流式响应 | `GET /api/v1/chat/stream` → `StreamingResponse(event_generator(), media_type="text/event-stream")` |
| 事件格式 | `sse_manager.publish()` 拼出 `event: ...\ndata: ...\n\n` |
| 按维度订阅 | `(instance_id, session_key)` → 每个客户端一个 `asyncio.Queue` |
| 保活 | `subscribe()` 内 `wait_for(q.get(), timeout=25)`，超时 yield `: keepalive\n\n` |
| 背压 | `Queue(maxsize=200)`，满则移出订阅 |
| 事件来源 | `bridge_event_handler` 收 Bridge 帧后 `publish(..., "chat.token"|"chat.message", ...)` |
| 重连与历史 | 前端 EventSource 自动重连；历史通过 `GET /chat/messages` 补全 |

更细的接口与事件类型见 [Phase 6 完善体验 - F6-01 附录](../archives/requirements/legacy-phase-6-experience-improvements-requirement.md)。

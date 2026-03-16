# OpenClaw 聊天运行时可观测性方案

**文档编号**：openclaw-004  
**版本**：v1  
**日期**：2026-03-14  
**状态**：待评审

## 一、结论摘要

推荐方案是沿用当前正式链路，在 Core 和前端扩展中间事件协议，而不是引入 demo 里的 `claw-bridge + bridge-server` 分支架构。

结论分两段：

1. 工具调用过程、生命周期状态，可以基于当前 OpenClaw 官方 Gateway 能力直接落地
2. 逐段 reasoning 文本，不宜承诺“马上可用”
   - 当前 OpenClaw 内部确实有 `onReasoningStream`
   - 但现有公开 Gateway / Plugin 路径没有稳定、明确的 reasoning SSE/WS 事件协议
   - 因此正式方案应先交付“状态 + 工具过程”，把 reasoning 文本作为二阶段增强

## 二、当前实现分析

### 2.1 当前部署配置

`deploy_service.generate_openclaw_config()` 生成的 OpenClaw 配置包含以下关键点：

1. OpenClaw 以 `gateway` 模式启动，本地监听 `127.0.0.1:18789`
2. `gateway.auth.mode=token`
3. 仅允许并加载 `soul-bridge` 插件
4. `soul-bridge` 插件同时连接：
   - SoulStore Core 的 `/api/v1/bridge/ws`
   - 本地 OpenClaw Gateway `ws://127.0.0.1:18789`

`generate_compose()` 也明确把插件目录挂载到容器：

1. `- {plugin_dir}:/app/plugins/soul-bridge:ro`
2. 启动命令固定为 `node openclaw.mjs gateway --bind loopback --port 18789`

这说明当前生产架构已经标准化为：

`OpenClaw Gateway <-> soul-bridge <-> SoulStore Core bridge ws`

### 2.2 当前聊天链路

当前聊天链路如下：

1. 前端 `POST /api/v1/chat/send`
2. Core 通过 `bridge_pool.send_and_wait()` 把 `chat.send` 发给实例
3. `soul-bridge` 把请求转发到本地 OpenClaw Gateway
4. OpenClaw Gateway 把 `chat` / `agent` 事件回推给 `soul-bridge`
5. `soul-bridge` 原样转发回 Core bridge ws
6. `bridge_event_handler` 把少量事件映射为 `chat.token / chat.message / chat.error`
7. 前端 `openChatStream()` 只消费这三类事件

当前缺口是：

1. Core 没有把 `agent.stream=tool` 转成聊天 SSE
2. Core 只消费了少量 lifecycle，且没有对前端暴露结构化状态
3. 前端没有中间过程状态区
4. 请求侧没有 `thinking / reasoningLevel / verboseLevel`

## 三、OpenClaw 官方能力分析

### 3.1 当前官方公开能力

基于官方文档和源码，和本需求直接相关的能力如下：

1. Gateway 协议支持 `event=chat` 与 `event=agent`
2. Gateway 客户端 capability 有 `tool-events`
3. `soul-bridge` 当前已经带着 `tool-events` capability 连接 Gateway
4. Plugin Hook 官方类型明确支持：
   - `before_tool_call`
   - `after_tool_call`
5. 会话配置官方支持：
   - `thinkingLevel`
   - `reasoningLevel`
   - `verboseLevel`
6. `chat.send` 官方参数支持 `thinking`

### 3.2 工具过程能力判断

工具过程是明确可落地的，原因如下：

1. `agent.stream=tool` 已经存在
2. `tool-events` capability 已经存在
3. `server-chat.ts` 明确处理了 `tool start/update/result`
4. 即使 `verboseLevel` 不是 `full`，至少也能拿到工具开始/结束等骨架信息

### 3.3 reasoning 文本能力判断

reasoning 要拆成两类：

1. “思考状态”可以做
   - 例如收到 lifecycle start，但尚未进入 assistant delta 时，可以展示“正在思考”
2. “思考文本”不能直接承诺
   - OpenClaw 内部 embedded runner 确实有 `onReasoningStream`
   - 但当前 Gateway 对外主路径并没有稳定的 `reasoning` 流事件
   - 官方 Plugin Hook 列表里也没有 reasoning-stream hook

因此本方案把 reasoning 文本定义为二阶段增强。

## 四、为什么不切换到 demo bridge-server

不建议把 demo 里的 `claw-bridge + bridge-server` 引入正式聊天链路，原因如下：

1. 当前生产部署、鉴权、实例状态、聊天发送都围绕 `soul-bridge + Core bridge ws`
2. demo 链路会引入第二套事件接收服务、第二套 SSE 和第二套部署编排
3. 现有 bridge ws 已经足够拿到工具和生命周期事件
4. 当前缺的是事件映射和前端协议，不是缺一条新的传输链路

结论：正式方案应扩展现有架构，而不是平行再造一套聊天事件系统。

## 五、推荐方案

### 5.1 总体策略

按两阶段落地：

#### 阶段一：正式能力

目标：先把“状态 + 工具过程”打通

1. 扩展 Core SSE 事件
2. 扩展前端流式消费与 UI
3. 补齐请求侧 `thinking / reasoningLevel / verboseLevel` 控制项
4. 先不承诺逐段 reasoning 文本

#### 阶段二：增强能力

目标：如果上游 OpenClaw 能暴露 reasoning stream，则补上 reasoning lane

1. 优先验证官方后续版本是否已给 Gateway reasoning 事件
2. 若没有，则评估是否需要定制 OpenClaw upstream / 自维护 patch

## 六、详细设计

### 6.1 后端接口扩展

#### 6.1.1 `ChatSendRequest` 扩展字段

建议在 `soulstore-core/app/schemas/chat.py` 增加：

1. `thinking: str | None = None`
2. `reasoning_level: Literal["on", "off", "stream"] | None = None`
3. `verbose_level: Literal["off", "on", "full"] | None = None`

用途：

1. `thinking`：透传给 OpenClaw `chat.send`
2. `reasoning_level`：通过 `sessions.patch` 设置会话 reasoning 模式
3. `verbose_level`：控制工具结果详情透出粒度

#### 6.1.2 `POST /chat/send` 处理顺序

建议顺序：

1. 确认实例和模型权限
2. `ensure_session`
3. 若传入 `model`，发送 `sessions.patch`
4. 若传入 `reasoning_level / verbose_level`，再发送一次 `sessions.patch`
5. 最后发送 `chat.send`
   - `params.message`
   - `params.sessionKey`
   - `params.idempotencyKey`
   - `params.attachments`
   - `params.thinking`

这样可以保证当前 run 从一开始就带着正确的 session 设置。

### 6.2 Core 事件映射扩展

#### 6.2.1 保持现有兼容事件

保留：

1. `chat.token`
2. `chat.message`
3. `chat.error`

旧前端继续可用。

#### 6.2.2 新增 SSE 事件

建议新增：

1. `chat.status`
2. `chat.tool`
3. `chat.reasoning`

其中：

1. `chat.status` 为第一阶段必做
2. `chat.tool` 为第一阶段必做
3. `chat.reasoning` 为第二阶段可选

#### 6.2.3 建议载荷

`chat.status`

```json
{
  "instanceId": "uuid",
  "sessionKey": "session-xxx",
  "runId": "run-xxx",
  "phase": "start",
  "source": "lifecycle",
  "message": "Agent started"
}
```

`chat.tool`

```json
{
  "instanceId": "uuid",
  "sessionKey": "session-xxx",
  "runId": "run-xxx",
  "toolCallId": "tool-123",
  "toolName": "read",
  "phase": "start",
  "args": { "path": "MEMORY.md" },
  "isError": false,
  "result": null
}
```

`chat.reasoning`

```json
{
  "instanceId": "uuid",
  "sessionKey": "session-xxx",
  "runId": "run-xxx",
  "phase": "delta",
  "text": "Reasoning chunk"
}
```

#### 6.2.4 `bridge_event_handler` 映射规则

建议在 `handle_bridge_frame()` 内扩展：

1. `event_name == "chat" && state == "delta"`
   - 继续发布 `chat.token`
   - 当存在结构化 thinking block 时，拆出 `chat.reasoning`
2. `event_name == "chat" && state == "final"`
   - 继续发布 `chat.message`
3. `event_name == "chat" && state == "error"`
   - 继续发布 `chat.error`
4. `event_name == "agent" && stream == "lifecycle"`
   - 发布 `chat.status`
5. `event_name == "agent" && stream == "tool"`
   - 发布 `chat.tool`
6. `event_name == "agent" && stream == "assistant"`
   - 继续作为 token 辅助来源或状态辅助来源

### 6.3 工具事件裁剪策略

为了避免把大块工具输出直接塞进聊天 SSE，建议：

1. `phase=start`
   - 允许透出 `toolName`
   - 允许透出轻量参数摘要
2. `phase=update`
   - 默认只透出状态
   - 仅当 `verbose_level=full` 才透出 `partialResult`
3. `phase=result`
   - 默认透出 `isError`、摘要文本、耗时
   - 仅当 `verbose_level=full` 才透出完整 `result`

同时增加：

1. 长度上限，例如 8KB
2. 敏感键名裁剪，如 `token`、`password`、`secret`、`api_key`

### 6.4 前端流式协议扩展

#### 6.4.1 `openChatStream()` 扩展 handler

建议新增：

1. `onStatus`
2. `onTool`
3. `onReasoning`

并保留现有：

1. `onConnected`
2. `onToken`
3. `onMessage`
4. `onError`

#### 6.4.2 `ChatView` 状态结构

建议新增：

1. `currentRunId`
2. `runtimeStatus`
3. `toolEvents: RuntimeToolEvent[]`
4. `reasoningText`
5. `reasoningCollapsed`

展示层建议：

1. 最终答案气泡继续放在主消息流
2. 中间过程放在“正在回复”区域上方或下方
3. 工具调用用步骤卡片或时间线
4. reasoning 独立一块，默认折叠

### 6.5 reasoning 的正式边界

第一阶段的 UI 允许显示：

1. “正在思考”
2. “正在调用工具”
3. “工具执行完成”

第一阶段不承诺显示：

1. 模型逐字 reasoning 内容

如果后续满足以下任一条件，再启用 `chat.reasoning`：

1. 官方 Gateway 新增 reasoning stream
2. 当前 Gateway 已能稳定输出含 thinking block 的 `chat.delta`
3. 团队决定维护 OpenClaw 定制 patch，把 `onReasoningStream` 转成 Gateway 事件

## 七、实施步骤

### Phase 1：打通状态与工具过程

1. 扩展 `ChatSendRequest`，增加 `thinking / reasoning_level / verbose_level`
2. 扩展 `POST /chat/send`，支持 `sessions.patch`
3. 扩展 `bridge_event_handler`，发布 `chat.status / chat.tool`
4. 扩展 `openChatStream()`，解析新事件
5. 扩展 `ChatView`，展示状态和工具时间线
6. 保持 `chat.token / chat.message / chat.error` 兼容

### Phase 2：补齐控制项 UI

1. 在聊天页增加“过程可见性”设置
2. 允许选择：
   - 是否显示工具过程
   - 是否请求 reasoning
   - 工具详情粒度
3. 把这些选择映射到 `thinking / reasoning_level / verbose_level`

### Phase 3：reasoning 文本增强

1. 验证官方新版 OpenClaw 是否已提供公开 reasoning 事件
2. 若没有，评估是否做 OpenClaw patch：
   - 把内部 `onReasoningStream` 转为 Gateway `agent.stream=reasoning`
   - 或新增 `chat.state=reasoning_delta`
3. Core 新增 `chat.reasoning`
4. 前端新增 reasoning lane

## 八、测试方案

### 8.1 后端测试

新增或补充：

1. `bridge_event_handler` 对 `agent.lifecycle` 的映射测试
2. `bridge_event_handler` 对 `agent.tool start/update/result` 的映射测试
3. `chat.send` 对 `sessions.patch` 和 `chat.send(thinking=...)` 的调用顺序测试
4. SSE 兼容测试，确认旧事件未破坏

### 8.2 前端测试

新增或补充：

1. `openChatStream()` 新事件解析测试
2. `ChatView` 工具时间线展示测试
3. 无中间事件时的安全退化测试
4. reasoning 区域默认折叠和忽略导出测试

### 8.3 手工验收

至少覆盖：

1. 一个纯文本问答，不触发工具
2. 一个明确触发 `read/exec/search` 的工具型问答
3. 一个工具失败场景
4. 一个开启 `verbose=full` 的工具详情场景
5. 一个开启 reasoning 设置但运行时不支持 reasoning 文本的场景

## 九、风险与待确认事项

### 9.1 需要确认的技术点

1. 当前 OpenClaw 版本下，`thinking` 与 `reasoningLevel` 的组合在目标模型上是否都有效
2. 当前 Gateway 的 `chat.final` 是否在某些模型下会带 thinking blocks
3. 是否需要把部分中间事件落库，还是先保持内存态 SSE 即可

### 9.2 主要风险

1. reasoning 文本需求如果被定义为 P0，会引入上游改造风险
2. 工具结果透出过多会带来安全和性能风险
3. 如果 UI 直接展示原始工具结果，聊天界面可能被大文本污染

## 十、建议决策

建议按以下口径立项：

1. P0 正式目标：聊天页可见运行状态和工具调用过程
2. P1 增强目标：支持控制 `thinking / reasoning / verbose`
3. P2 研究目标：若业务必须看到“逐段思考文本”，则单独立项做 OpenClaw upstream 能力验证或 patch

这样可以保证第一阶段交付可控、对现有架构扰动最小，同时不给“思考文本”做不成立的承诺。

## 十一、参考链接

### OpenClaw 官方

1. <https://docs.openclaw.ai/guide/gateway>
2. <https://docs.openclaw.ai/guide/plugin-authoring>
3. <https://github.com/openclaw/openclaw/blob/main/docs/gateway/protocol.md>
4. <https://github.com/openclaw/openclaw/blob/main/src/plugins/types.ts>
5. <https://github.com/openclaw/openclaw/blob/main/src/gateway/server-chat.ts>

### 本仓库基线

1. `soulstore-core/app/services/deploy_service.py`
2. `soul-bridge-plugin/src/bridge-service.ts`
3. `soulstore-core/app/services/bridge_event_handler.py`
4. `soulstore-core/app/api/chat.py`
5. `soul-ui/src/api/chat.ts`
6. `soul-ui/src/views/chat/ChatView.vue`

# ISS-025：OpenClaw 聊天链路偶发无回复、刷新后才出现回复、部分回复永久丢失

> 状态：调查中  
> 发现日期：2026-03-27  
> 当前阶段：静态代码审查、本地在线复现、修复方案整理已完成，待进入实施  
> 范围：`soul-bridge-plugin`、`soulstore-core`、`soul-ui`、`soul-desktop`

---

## 一、问题现象

用户在与 OpenClaw 实例聊天时，观察到以下不稳定表现：

1. 发送消息后前端长时间没有 assistant 回复
2. 有时刷新页面后，之前“消失”的回复会突然出现
3. 有时刷新后仍无回复，表现为本轮回复永久丢失
4. 该问题并非只像单点前端渲染问题，更像跨 `bridge-plugin -> core SSE -> UI/Desktop` 的链路级不一致

---

## 二、当前静态审查结论

### 2.1 `soul-ui` 存在一个可直接解释“刷新后才看到回复”的具体缺陷

`chat.message` SSE 事件当前没有携带持久化后的 assistant message id。

代码证据：

1. Core 在 `chat.final` 或 fallback 路径中推送 `chat.message` 时，只发送：
   - `content`
   - `role`
   - `sessionKey`
   - `runId`
2. 未发送数据库中的真实消息 id

对应位置：

1. `soulstore-core/app/services/bridge_event_handler.py`
2. `_handle_chat_final()`
3. `_publish_missing_final_fallback()`

这导致 `soul-ui` 只能在本地构造伪消息 id：

1. `soul-ui/src/views/chat/ChatView.vue`
2. `onMessage()` 中使用 `id: sse-${Date.now()}`

随后 `soul-ui` 在重连后的增量同步中，又把这条伪 id 当成 `after_id` 去请求 `/api/v1/chat/messages`：

1. `soul-ui/src/views/chat/ChatView.vue`
2. `syncLatestMessages()`

但后端 `after_id` 实际语义是数据库 message UUID。  
因此一旦最后一条消息是伪 id，增量拉取就可能失败，而这里的异常又被静默吞掉：

1. `loadMessages()` `catch { /* ignore */ }`
2. `syncLatestMessages()` `catch { /* ignore */ }`

这条路径可以直接解释：

1. 流期间 UI 曾显示部分内容
2. 一旦 SSE 中断或重连
3. 前端无法正确增量补齐最新 assistant 消息
4. 整页刷新重新全量拉取后，消息又“出现了”

### 2.2 Core SSE 管理器会静默移除慢订阅者，存在“连接表面还活着，但消息已不再投递”的风险

`soulstore-core/app/services/sse_manager.py` 为每个订阅者创建 `maxsize=200` 的队列。  
发布事件时，如果队列满了：

1. 不会阻塞等待
2. 不会显式通知客户端
3. 直接把该订阅者从列表中移除

这意味着：

1. 长回复
2. reasoning 流
3. tool trace
4. 高频状态事件

都可能把某些客户端订阅者“挤掉”。  
客户端侧可能仍保有 SSE 连接，只持续收到 keepalive，但实际聊天事件已不再投递。

这条路径更容易在 `soul-ui` 暴露，因为它缺少稳定的轮询兜底；`soul-desktop` 由于有 reply poll 和全量重拉，风险较低但不为零。

### 2.3 `soul-bridge-plugin` 在 Core bridge socket 不 ready 时会直接丢 Gateway 帧，没有缓冲或重放

`soul-bridge-plugin/src/bridge-service.ts` 中，Gateway -> Core 的事件转发路径在 `bridgeClient` 不 ready 时直接：

1. 记录 warning
2. 丢弃当前 frame

没有：

1. 内存队列
2. reconnect 后补发
3. 至少对 `chat.final` / `agent.lifecycle end` 做关键帧兜底

因此若 mid-run 期间 bridge 到 Core 的 WS 短暂抖动，可能丢失：

1. `chat.delta`
2. `chat.final`
3. `chat.error`
4. `agent.lifecycle end`
5. `agent.tool`
6. `agent.reasoning`

如果只丢 `delta`，用户看到的是“流中断，但最终答案还可能出现”。  
如果 `chat.final` 和 lifecycle 相关事件一起丢，则更可能出现“这一轮回复永久丢失”。

### 2.4 Core 虽然有“缺 final fallback”，但它并不是可靠补偿

`soulstore-core/app/services/bridge_event_handler.py` 已实现：

1. 缓存 delta / assistant 文本
2. 在 agent lifecycle `end` 后延迟触发 `missing final fallback`

但该 fallback 成立的前提是：

1. 至少收到了部分 delta 或 assistant text
2. 最终还收到了 lifecycle `end`

如果 bridge 抖动时两者都没到 Core，那么：

1. assistant 消息不会持久化
2. SSE 也不会收到 `chat.message`
3. 刷新后仍然没有回复

因此这条 fallback 只能降低部分丢 final 场景，不能覆盖“关键事件整体丢失”。

### 2.5 `soul-desktop` 的远程聊天链路存在 stream controller 清理竞态

桌面端 renderer 复用一个固定的 `streamChannelId`：

1. 切会话时先 `stopChatStream(channelId)`
2. 再 `startChatStream(channelId)`

而 main 进程 `cloud-manager.mjs` 中，每个流任务在 `finally` 都会对同一个 `channelId` 执行：

1. `streamControllers.delete(channelId)`
2. `remoteChatStreamPerf.delete(channelId)`

如果旧流比新流更晚结束，就可能把新流的控制器状态删掉。  
这会带来：

1. 重连行为与当前活跃流错位
2. 诊断日志缺失
3. 快速切会话 / 新建会话时流状态不稳定

这不是当前“刷新后才出现”的主因，但属于桌面端聊天链路的重要隐患。

### 2.6 `soul-ui` 的错误处理会把短暂断流放大成“看起来像没有回复”

`soul-ui/src/api/chat.ts` 在 transport 错误后会自动重连；  
但 `ChatView.vue` 的 `onError()` 会立即：

1. 设置 `runtimeStatus=error`
2. `resetStreamingState()`
3. 清掉 `waitingReply`
4. 清掉 `streamingBubble`

这意味着即使只是瞬时断流，用户也会立刻看到“回复消失”或“等待状态结束”，而不是一个持续的“正在重连/等待补齐”状态。

---

## 三、2026-03-27 本地在线复现新增结论

### 3.1 `chat.message` 在线返回值确认不带真实 message id

本地直接走真实链路：

1. `POST /api/v1/chat/send`
2. `GET /api/v1/chat/stream`
3. 等待 `chat.message`

实际收到的 `chat.message` 负载只有：

1. `content`
2. `role`
3. `sessionKey`
4. `runId`

确认没有数据库消息 `id`。  
这与静态审查结论一致，说明 `soul-ui` / `soul-desktop` 当前确实只能本地造 assistant 消息 id。

### 3.2 在线确认：部分实例的“正文流”主要不是 `chat.token`，而是 `chat.status(source=assistant)`

在 `local-dev-agent` 实例上，实际一次正常回复的 SSE 事件统计为：

1. `connected: 1`
2. `chat.status: 42`
3. `chat.message: 1`
4. `chat.token: 0`

这说明该实例在回复过程中，正文相关的中间事件主要来自 `agent.assistant -> chat.status(source=assistant)`，而不是 `chat.delta -> chat.token`。

而当前前端处理方式是：

1. `soul-ui` 只有 `onToken()` 才会把正文灌进 `streamingBubble`
2. `onStatus()` 只更新 runtime status，不消费 assistant text
3. `soul-desktop` 也是 `event.type === 'token'` 才累加 `liveRemoteReply`
4. `status/tool/reasoning` 事件主要走 trace/status 展示，不进入正文

这意味着：

1. 某些实例上用户会长时间看不到 assistant 正文增量
2. 只有最终 `chat.message` 到达时才突然出现完整回复
3. 一旦最终 `chat.message` 丢失，用户侧就更容易感知为“根本没回复”

这是本次在线复现新增确认出的重要原因，之前静态审查里没有把它定为主因之一。

### 3.3 在线确认：实例 mid-run 重启后，当前轮回复可以永久丢失且无显式错误

复现方法：

1. 建立 SSE 订阅
2. 发送一个长回复请求
3. 在收到 assistant 流式状态后，立即 `docker restart openclaw-5780a0f2`

本次复现中：

1. 在第 11 个 `chat.status(source=assistant)` 后触发重启
2. SSE 侧共收到 `chat.status: 15`、`connected: 1`
3. 后续没有 `chat.message`
4. 后续没有 `chat.error`
5. 70+ 秒后查询 `/api/v1/chat/messages`，只有用户消息，没有 assistant 消息
6. `/api/v1/bridge/connections` 已恢复为 connected

这说明存在一个非常糟糕的窗口：

1. run 已开始
2. 前端也已经收到部分“正在回答”的状态
3. 但最终 assistant 回复既没有落库，也没有错误事件告诉前端
4. bridge 恢复后也没有补发

这个现象与用户描述的“有时候就是没有回复”完全一致，而且比“刷新后才看到”更严重。

### 3.4 在线确认：`soul-ui` 的伪 id 增量同步请求会被后端直接拒绝

本地按真实返回值模拟 `soul-ui` 行为：

1. 先通过 SSE 收到一个不带 `id` 的 `chat.message`
2. 前端本地只能构造 `sse-时间戳` 作为 assistant id
3. 之后把该伪 id 作为 `/api/v1/chat/messages?after_id=...` 的 `after_id`

实际后端响应：

1. HTTP `422`
2. `uuid_parsing`

而 `soul-ui` 当前对该同步错误是静默吞掉的。  
这条路径已经从“静态推断”升级为“在线请求实证”。

## 四、按现象对应的当前主假设

### 4.1 “刷新后才出现回复”

当前最强假设：

1. SSE 中断或订阅者被 Core 静默移除
2. `soul-ui` 重连后使用伪 message id 做 `after_id` 增量同步
3. 增量同步失败且错误被吞掉
4. 手工刷新后全量拉取消息，因此回复重新出现

### 4.2 “有时就是没有回复”

当前最强假设：

1. `soul-bridge-plugin` 在 bridge not ready 窗口直接丢失关键帧
2. Core 未收到 `chat.final`，也未收到足够信息触发 fallback
3. assistant 消息既未持久化，也未通过 SSE 投递
4. 因而刷新后也看不到回复

### 4.3 “Desktop 也偶发异常，但通常比 Web 轻”

当前最强假设：

1. Desktop 有 polling + full sync 兜底
2. 因此对 SSE 丢事件更耐受
3. 但自身存在 `channelId` 复用与流清理竞态
4. 在切会话、重连、短时间快速发送时仍可能出现异常表现

---

## 五、风险等级

### 5.1 高风险

1. `soul-ui` 以伪 message id 驱动增量补同步
2. `sse_manager` 队列满时静默移除订阅者
3. `soul-bridge-plugin` 在 bridge 未 ready 时直接丢关键帧

### 5.2 中风险

1. Desktop `streamChannelId` 复用导致的 controller/perf 清理竞态
2. UI 状态机把 transient error 过早展示成最终失败

### 5.3 低到中风险

1. SSE 解析器均为手写实现，对多行 `data:`、更严格 SSE 语义、边界换行处理的兼容性不足
2. 当前代码库已有移动端实现对 `\r\n` 做归一化，Web/Desktop 版本尚未统一

---

## 六、当前代码证据落点

1. `soul-ui/src/views/chat/ChatView.vue`
2. `soul-ui/src/api/chat.ts`
3. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
4. `soul-desktop/electron/cloud-manager.mjs`
5. `soulstore-core/app/services/sse_manager.py`
6. `soulstore-core/app/services/bridge_event_handler.py`
7. `soulstore-core/app/api/chat.py`
8. `soul-bridge-plugin/src/bridge-service.ts`
9. `soul-bridge-plugin/src/index.ts`

---

## 七、剩余待验证项

在线复现已确认核心链路问题，剩余更偏专项验证的项包括：

1. Web 端在 assistant message 已持久化、但 SSE 中途断开时，是否会因为伪 id 增量同步失败而只在刷新后看见回复
2. Core SSE 订阅者在 reasoning/tool 高频事件下，是否会因为队列满而被静默移除
3. bridge-plugin 与 Core WS 若在 run 中重连，是否可稳定复现 `chat.final` 丢失
4. Desktop 在快速切会话或新建会话后，旧流 `finally` 是否会误删新流状态

---

## 八、修复方案（按优先级）

### 8.1 P0：先修“刷新后才出现回复”的确定性问题

目标：

1. 让前端拿到真实 assistant message id
2. 让 Web/Desktop 不再用伪 id 做增量同步
3. 让 SSE 重连后的补同步失败不再被静默吞掉

建议改动：

1. Core 在 `chat.message` 事件中带上真实持久化消息字段：
   - `id`
   - `created_at`
   - `runId`
   - 如有必要保留 `content/role/sessionKey`
2. `soulstore-core/app/services/bridge_event_handler.py` 中：
   - `_persist_assistant_message()` 改为返回持久化后的 assistant message 或最少返回 `id/created_at/run_id`
   - `_handle_chat_final()` 和 missing-final fallback 都统一发布带真实 id 的 `chat.message`
3. `soul-ui/src/views/chat/ChatView.vue` 中：
   - `onMessage()` 优先使用服务端返回的 `payload.id`
   - 若 `payload.id` 缺失，不再把伪 id 用作后续 `after_id`
   - `syncLatestMessages()` 发现最后一条不是 UUID 时，直接回退到全量 `loadMessages()`
   - 删除空 `catch {}`，至少记录 warning，并在必要时触发全量重拉
4. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue` 中：
   - `event.payload.id` 为空时，不把本地构造 id 当成远端真实 message id
   - 收到 final message 后始终做一次轻量 `loadRemoteMessages()` 对齐真实消息 id

涉及文件：

1. `soulstore-core/app/services/bridge_event_handler.py`
2. `soulstore-core/app/services/chat_service.py`
3. `soulstore-core/tests/`
4. `soul-ui/src/views/chat/ChatView.vue`
5. `soul-ui/src/api/chat.ts`
6. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`

验收标准：

1. 正常聊天时，SSE `chat.message` 负载包含真实 UUID
2. Web 刷新前后的 assistant 消息 id 一致
3. 模拟重连后，`soul-ui` 不再发出 `after_id=sse-xxx`
4. `/api/v1/chat/messages?after_id=` 不再出现由前端伪 id 导致的 `422`

### 8.2 P0：补齐“中间有回复但页面一直没正文”的链路

目标：

1. 让用户在回复过程中能看到真实正文进展
2. 不再把 assistant 文本只作为 `chat.status` 的 phase 元信息处理

推荐方案：

1. Core 不再把 `agent.assistant` 文本只转换成 `chat.status(source=assistant)`
2. 为 assistant 中间正文定义一个明确的正文事件，而不是继续塞进 status：
   - 优先方案：新增 `chat.partial`，语义为“当前 assistant 正文快照”
   - 备选方案：将 `agent.assistant` 规范化为真正的 `chat.token` delta
3. 若采用 `chat.partial`：
   - `soulstore-core/app/services/bridge_event_handler.py` 在 `_handle_agent_assistant()` 中发布 `chat.partial`
   - `chat.status` 只保留 phase/source/tool/reasoning 等状态元信息
4. `soul-ui` 与 `soul-desktop` 同时支持：
   - `chat.token` 时做增量拼接
   - `chat.partial` 时用快照覆盖流式正文缓存

为什么推荐 `chat.partial`：

1. 当前 `agent.assistant` 更像“当前全文快照”而不是稳定 delta
2. 直接差分成 token 更容易引入重复字、断句错误、emoji 截断等问题
3. `chat.partial` 语义更清晰，也更容易和最终 `chat.message` 做去重收敛

涉及文件：

1. `soulstore-core/app/services/bridge_event_handler.py`
2. `soulstore-core/app/services/sse_manager.py`
3. `soul-ui/src/api/chat.ts`
4. `soul-ui/src/views/chat/ChatView.vue`
5. `soul-desktop/electron/cloud-manager.mjs`
6. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`

验收标准：

1. `local-dev-agent` 这类实例在 final 前即可看到正文变化
2. 只有 `chat.status` 而无正文流的情况消失
3. 同一轮回复不会出现“中间全文快照”和最终全文重复插入两条消息”

### 8.3 P1：修“永久无回复且无错误”的关键帧丢失问题

目标：

1. 降低 bridge 抖动导致的最终消息永久丢失
2. 就算 run 被中断，也要尽量落库部分回复或明确报错

建议改动：

1. `soul-bridge-plugin` 为 Gateway -> Core 的关键事件增加有界缓冲与重放：
   - 至少覆盖 `chat.*`、`agent.lifecycle.*`、`agent.assistant`、`agent.tool`、`agent.reasoning`
   - bridge socket 不 ready 时先入缓冲，不要立即丢弃
   - reconnect 后按原顺序冲刷
   - 使用 `runId + seq + event type` 做基础去重
2. 缓冲要区分优先级：
   - 高优先级：`chat.final/chat.error/agent.lifecycle end`
   - 中优先级：`agent.assistant`
   - 低优先级：reasoning、部分 tool/status
   - 缓冲逼近上限时，先裁掉低优先级，而不是裁 final
3. Core 的 missing-final fallback 要从“依赖 lifecycle end”升级为“依赖 run idle/bridge disconnect 也能触发”：
   - 只要收到了 assistant 文本，就启动或刷新 idle timer
   - 长时间未收到 final 时，把当前 buffer 以“中断回复”状态持久化
   - 若完全没有 assistant 文本，也至少向 SSE 发一个明确 error/status，而不是静默结束
4. `soulstore-core/app/api/bridge.py` 或连接池断连路径增加实例级 sweep：
   - bridge disconnect 时，检查该实例所有活跃 run
   - 对已有 assistant buffer 的 run 触发补持久化
   - 对完全无正文的 run 发出明确失败事件

涉及文件：

1. `soul-bridge-plugin/src/bridge-service.ts`
2. `soul-bridge-plugin/src/index.ts`
3. `soulstore-core/app/services/bridge_event_handler.py`
4. `soulstore-core/app/services/bridge_connection_pool.py`
5. `soulstore-core/app/api/bridge.py`
6. `soulstore-core/tests/`

验收标准：

1. 复现“mid-run docker restart openclaw”时，不再出现只有用户消息且无错误事件
2. 至少能得到以下两种结果之一：
   - assistant 部分回复被落库并标记为中断
   - 前端收到明确的 error/interrupted 事件
3. bridge 恢复后不会重复落库同一条 assistant 消息

### 8.4 P1：修 SSE 订阅者静默失效

目标：

1. 队列满时不再出现“连接还在，但消息没了”的假活状态
2. 优先保证 final/error/message 这类关键事件投递

建议改动：

1. `soulstore-core/app/services/sse_manager.py` 中对事件分类：
   - 关键事件：`chat.message`、`chat.error`、连接关闭/重连控制事件
   - 次关键事件：正文流事件 `chat.token/chat.partial`
   - 可降级事件：`chat.status/chat.tool/chat.reasoning`
2. 队列接近上限时，优先丢弃或合并低价值 status/reasoning/tool 事件
3. 如果仍然无法投递，不要静默删除订阅者：
   - 应显式关闭该订阅流，让客户端尽快重连
   - 让前端进入“reconnecting + full sync”路径，而不是僵尸连接
4. 为 queue overflow 增加日志与指标：
   - overflow 次数
   - 被降级事件类型
   - 被强制关闭的 subscriber 数

涉及文件：

1. `soulstore-core/app/services/sse_manager.py`
2. `soulstore-core/app/api/chat.py`
3. `soul-ui/src/api/chat.ts`
4. `soul-desktop/electron/cloud-manager.mjs`

验收标准：

1. 人工压测高频 status/reasoning/tool 时，关键 final message 仍能到前端
2. 发生 overflow 时，客户端会走显式重连而不是静默挂死

### 8.5 P2：修 Web/Desktop 的状态机和桌面端流竞态

目标：

1. 避免 transient error 被用户感知成“模型没回”
2. 避免桌面端旧流 `finally` 误删新流状态

建议改动：

1. `soul-ui`：
   - `onError()` 区分“可自动重连的 transport error”和“终态业务错误”
   - 自动重连期间保留 `waitingReply` 与当前流式正文缓存
   - 超过阈值后再转成用户可见错误
2. `soul-desktop`：
   - 不再长期复用单一 `streamChannelId`
   - 每次 `startRemoteChatStream()` 生成新的 channel/generation id
   - `finally` 只在 controller 仍属于当前 generation 时才执行 delete
3. Web/Desktop 都改为：
   - 以 `message id` 或 `runId + role` 做最终消息去重
   - 不再仅用 `content` 相等判断是否重复

涉及文件：

1. `soul-ui/src/views/chat/ChatView.vue`
2. `soul-ui/src/api/chat.ts`
3. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
4. `soul-desktop/electron/cloud-manager.mjs`

验收标准：

1. 短暂断流时，用户界面显示“重连中/等待补齐”，而不是立即结束等待
2. Desktop 快速切会话或连续发送时，不再出现旧流清理新流的竞态

### 8.6 建议实施顺序

建议按下面顺序推进，而不是并行散改：

1. 先做 `P0 assistant message id + 增量同步修复`
2. 再做 `P0 assistant 正文流统一`
3. 再做 `P1 bridge 关键帧缓冲 + Core fallback 升级`
4. 然后做 `P1 SSE overflow 处理`
5. 最后做 `P2 UI/Desktop 状态机与竞态`

原因：

1. 第 1 步能最快消除“刷新后才看到”
2. 第 2 步能最快改善“长时间没正文”
3. 第 3 步才是“永久无回复”的核心可靠性修复
4. 第 4、5 步属于稳定性和体验补强，但不应先于主链路修正

### 8.7 建议测试矩阵

每个阶段都至少覆盖以下场景：

1. 正常短回复
2. 长回复
3. reasoning/tool 高频事件
4. SSE 主动断开后自动重连
5. `docker restart openclaw` 的 mid-run 中断
6. Desktop 快速切会话
7. Web 刷新后消息一致性

---

## 九、当前结论

本次静态审查加 2026-03-27 本地在线复现已经确认：  
当前“无回复 / 刷新后才出现 / 永久无回复”并不是单一前端 bug，而是一个跨层链路问题，其中最明确、最应优先修复的是：

1. `chat.message` 缺真实 message id
2. `soul-ui` 用伪 id 做增量同步且静默吞错
3. 某些实例的正文流主要通过 `chat.status(source=assistant)` 暴露，但 Web/Desktop 都不把这类事件当正文流展示
4. Core SSE 队列满时静默移除订阅者
5. bridge-plugin 对关键帧无缓冲、无重放
6. bridge / runtime 在 mid-run 抖动时，可真实复现“只有用户消息，assistant 永久丢失且无错误事件”

这些问题叠加后，足以解释大部分用户侧现象。

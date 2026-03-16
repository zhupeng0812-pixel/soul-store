---
id: openclaw-004
title: OpenClaw Chat Runtime Observability Requirement
type: requirement
status: draft
track: openclaw
owner: damon
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/plans/openclaw/openclaw-004-chat-runtime-observability-plan-v1.md
  - soulstore-core/app/services/deploy_service.py
  - soulstore-core/app/services/bridge_event_handler.py
  - soulstore-core/app/services/sse_manager.py
  - soulstore-core/app/api/chat.py
  - soulstore-core/app/schemas/chat.py
  - soul-ui/src/api/chat.ts
  - soul-ui/src/views/chat/ChatView.vue
  - soul-bridge-plugin/src/bridge-service.ts
---

# OpenClaw 聊天运行时可观测性需求说明书

## 1. 背景

当前 SoulStore 的 OpenClaw 聊天链路已经可用，但用户在聊天界面里只能稳定接收到三类结果：

1. `chat.token`：答案文本增量
2. `chat.message`：最终助手消息
3. `chat.error`：失败消息

这条链路足以完成基础问答，但对于真实的 Agent 场景仍然信息不足：

1. 当 OpenClaw 进入工具调用阶段时，用户无法知道当前是否在读文件、执行命令、访问网页或等待工具结果
2. 当模型正在思考但尚未开始输出答案时，用户只能看到“等待回复”，无法区分“模型处理中”和“系统卡住”
3. 当前运行时中间事件即使已经存在，也没有被完整映射到 SoulStore 的聊天 SSE 协议与前端 UI

本需求希望把聊天体验从“只能等最终答案”升级为“可以观察运行时过程”。

## 2. 现状结论

基于当前仓库代码和 OpenClaw 官方资料，现状如下：

1. 当前部署使用的是 `soul-bridge` 双 WebSocket 中继插件，不是 demo 目录中的 `claw-bridge + bridge-server` HTTP 方案
2. `deploy_service` 生成的 `openclaw.json` 已启用本地 Gateway，并把 `soul-bridge` 作为唯一插件加载到 OpenClaw 容器中
3. `soul-bridge` 连接本地 OpenClaw Gateway 时已声明 `tool-events` capability，说明官方链路本身支持工具过程事件透出
4. Core 当前只把 Gateway 的 `chat delta/final/error` 和少量 lifecycle 事件转换成聊天 SSE，未把 `tool`、更细粒度的 `lifecycle`、潜在的 reasoning 事件暴露给前端
5. 前端 `openChatStream()` 和 `ChatView` 目前也只解析 `connected / chat.token / chat.message / chat.error`
6. 当前 `ChatSendRequest` 只支持 `message / session_key / model / attachments`，没有传递 OpenClaw 官方 `thinking`、`reasoningLevel`、`verboseLevel` 相关控制参数

结论分两层：

1. “工具调用过程”和“运行状态”可以基于当前官方 Gateway 能力和现有部署架构扩展出来
2. “逐段思考文本”不能假设现有公共 Gateway 协议已经稳定提供；只有在 OpenClaw 运行时明确给出可展示 reasoning 事件时，SoulStore 才能安全展示

## 3. 目标

本需求的目标是：

1. 在不替换当前部署架构的前提下，让聊天页能显示 OpenClaw 的中间运行状态
2. 让聊天页至少能显示工具调用开始、进行中、结束/失败等过程信息
3. 为 reasoning / thinking 的展示预留协议与 UI 扩展位，但不伪造模型私有推理链路
4. 保持现有 `chat.token / chat.message / chat.error` 兼容，避免旧前端失效

## 4. 非目标

本需求不包含以下内容：

1. 不切换到 demo 里的 `claw-bridge + bridge-server` 新链路作为正式方案
2. 不在本需求中重构 OpenClaw 官方 Gateway 协议
3. 不默认暴露模型私有推理链路或任何未经运行时显式授权的内部思考内容
4. 不要求把所有中间事件都持久化入库；第一阶段允许只做 SSE 透传和前端即时展示
5. 不改变现有消息表、会话表、权限模型的主结构

## 5. 功能需求

### F1：运行状态事件

系统必须能够在聊天会话维度提供结构化运行状态事件，至少覆盖：

1. 已发送
2. 运行开始
3. 工具处理中
4. 答案输出中
5. 运行结束
6. 运行失败

状态事件必须包含可关联字段：

1. `instance_id`
2. `session_key`
3. `run_id`
4. `phase` 或等价字段

### F2：工具调用事件

系统必须在聊天过程中向前端提供工具调用事件，至少包含：

1. `toolCallId`
2. `toolName`
3. `phase`，至少支持 `start / update / result`
4. `isError`
5. 必要的摘要信息，如参数摘要、结果摘要、耗时

要求如下：

1. 工具事件必须与最终聊天消息分离展示
2. 工具事件必须可以按 `run_id + toolCallId` 聚合
3. 结果详情允许按权限、长度和配置进行裁剪

### F3：思考流能力分级

系统对“思考”必须区分两种能力：

1. 状态级能力：可以告诉用户“正在思考”
2. 文本级能力：可以展示运行时显式提供的 reasoning 文本

要求如下：

1. 当运行时只提供状态，不提供文本时，前端只能展示状态，不能伪造思考内容
2. 当运行时提供 reasoning 文本时，前端必须把其与最终答案分开展示
3. reasoning 文本默认不参与普通复制、导出和引用

### F4：聊天请求控制项

聊天请求链路需要支持把与运行时可观测性相关的控制项传入 OpenClaw，包括但不限于：

1. `thinking`
2. `reasoningLevel`
3. `verboseLevel`

要求如下：

1. 控制项必须是可选的
2. 未设置时，系统必须回退到当前默认行为
3. 控制项的错误或不支持不能导致基础聊天不可用

### F5：聊天 UI 展示

聊天 UI 必须支持中间过程展示，至少满足：

1. 在答案气泡之外展示“运行中”信息区
2. 支持工具调用列表或步骤流展示
3. 支持运行状态与最终答案并存
4. 当没有中间事件时，退化为当前的 token + 最终消息体验

### F6：兼容性与安全

系统必须满足：

1. 旧前端忽略新增 SSE 事件后仍能正常聊天
2. 新前端面对旧后端时仍能正常聊天，只是没有中间过程
3. 工具参数和结果必须做长度限制与敏感字段裁剪
4. reasoning 展示必须是显式开启能力，而不是默认开启

## 6. 技术约束

### 6.1 当前正式链路约束

正式部署必须以当前链路为基础扩展：

`OpenClaw Gateway -> soul-bridge -> Core bridge websocket -> Core SSE -> ChatView`

不得为了显示中间过程而绕开当前主链路另起一套生产级聊天协议。

### 6.2 OpenClaw 官方能力约束

1. 官方 Gateway 已有 `chat` 事件和 `agent` 事件
2. 工具事件依赖 `tool-events` capability
3. 官方插件 Hook 已明确支持 `before_tool_call` 和 `after_tool_call`
4. 当前公开 Gateway / Plugin 文档没有给出稳定的“reasoning 文本实时流”协议承诺

因此：

1. 工具过程透出应作为第一优先级正式能力
2. reasoning 文本透出应作为“有上游能力时启用”的增强能力

## 7. 验收标准

### A1：工具过程可见

在一个明确会触发工具调用的聊天请求中，用户必须能在最终答案返回前看到至少以下过程：

1. 运行开始
2. 某个工具开始执行
3. 工具结束或失败
4. 最终答案返回

### A2：无中间事件时安全退化

在不支持中间事件或未开启相关能力的实例中：

1. 聊天仍可正常发送和回复
2. 前端不报错
3. 前端不展示伪造的工具/思考内容

### A3：协议兼容

1. 新增 SSE 事件后，现有 `chat.token / chat.message / chat.error` 不变
2. 旧客户端忽略新事件后仍可获得最终答案

### A4：thinking / reasoning 控制项兼容

1. 当控制项传给支持的模型与会话时，系统能正确生效
2. 当控制项传给不支持的模型或旧运行时时，系统给出可诊断的降级或错误提示

## 8. 风险说明

### R1：逐段思考文本未必可直接拿到

当前公开能力下，工具过程可以实现，但 reasoning 文本未必能通过现有 Gateway 直接拿到。该部分必须在计划中单独拆分为增强阶段。

### R2：工具结果可能过大或含敏感信息

工具原始输出可能包含：

1. 大文本
2. 文件路径
3. 环境变量
4. 敏感参数

因此默认展示必须偏摘要化，详细结果需要长度限制和脱敏。

## 9. 参考资料

### 仓库内基线

1. `soulstore-core/app/services/deploy_service.py`
2. `soul-bridge-plugin/src/bridge-service.ts`
3. `soulstore-core/app/services/bridge_event_handler.py`
4. `soulstore-core/app/api/chat.py`
5. `soul-ui/src/api/chat.ts`
6. `soul-ui/src/views/chat/ChatView.vue`

### OpenClaw 官方资料

1. Gateway 说明：<https://docs.openclaw.ai/guide/gateway>
2. Plugin Authoring：<https://docs.openclaw.ai/guide/plugin-authoring>
3. Gateway 协议：<https://github.com/openclaw/openclaw/blob/main/docs/gateway/protocol.md>
4. Plugin Hook 类型：<https://github.com/openclaw/openclaw/blob/main/src/plugins/types.ts>
5. Gateway chat / agent 事件实现：<https://github.com/openclaw/openclaw/blob/main/src/gateway/server-chat.ts>

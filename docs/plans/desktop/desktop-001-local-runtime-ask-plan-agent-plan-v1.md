---
id: desktop-001
title: Soul Desktop Local Runtime Ask Plan Agent Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-08
updated: 2026-03-08
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-sprint-b.md
  - docs/plans/desktop/desktop-001-local-shell-persistence-and-memory-plan-v1.md
  - docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md
---

# Soul Desktop 本地 Runtime 的 Ask / Plan / Agent 实现方案

> 文档角色：说明当前 `soul-desktop` 本地智能体 runtime 的实际实现方式、执行链路和后续演进边界
> 适用范围：本地工作区下的 `ask / plan / agent` 三种模式

## 1. 结论先行

当前实现不是在 `soul-desktop` 前端或 Electron Main 里手写一套复杂 Agent 编排器，而是采用了下面这条链路：

1. `Vue / Electron` 负责模式选择、会话状态、事件展示和审批交互
2. `Electron runtime-manager` 负责创建 `session / run`、保存事件和转发调用
3. `Electron runtime/local-runtime.mjs` 负责启动 Python daemon
4. `soul-desktop/runtime-python/soul_desktop_runtime/server.py` 负责本地智能体执行
5. `server.py` 内部使用 `PydanticAI` 完成模型调用、工具调用和结构化输出

一句话总结：

- `soul-desktop` 表面上没直接 import `PydanticAI`
- 但本地 runtime 的核心执行层实际上就是 `PydanticAI + 自定义事件状态机 + 人工审批写文件`

## 2. 为什么看起来像“没有用 PydanticAI”

如果只查看 `soul-desktop` 目录，会看到它主要是：

1. Vue 界面
2. Electron IPC
3. 本地状态存储
4. Python 子进程桥接

因此会很容易误以为本地 Agent 是 Electron 自己写的。

实际情况是：

1. `soul-desktop/electron/runtime/local-runtime.mjs` 会启动 `uv run --project soul-desktop/runtime-python python -m soul_desktop_runtime`
2. 真正的运行逻辑在 `soul-desktop/runtime-python/soul_desktop_runtime/server.py`
3. 该文件直接依赖 `pydantic_ai.Agent`、`RunContext`、`OpenAIChatModel`、`AgentRunResultEvent`
4. `soul-desktop/runtime-python/README.md` 已明确说明这是只服务于 `soul-desktop` 的本地 Python runtime daemon

所以当前方案可以定义为：

- `Electron` 是壳
- `soul-desktop/runtime-python` 是本地智能体 runtime package
- `soul-agent` 继续承担 CLI / sidecar / 远程相关职责，不再承载桌面本地 ask / plan / agent 的运行入口
- `PydanticAI` 是 runtime 内部的模型与工具循环引擎

## 3. 总体架构

当前本地模式的职责划分如下：

| 层 | 主要职责 |
| --- | --- |
| Renderer | 选择 `ask / plan / agent`、输入消息、展示步骤流、展示审批弹窗 |
| Electron Main | 统一 IPC、管理本地状态、落库 `session / run / event / artifact / action` |
| Runtime Bridge | 拉起 Python daemon，并通过 JSON 行协议转发请求 |
| Desktop Runtime | 构造 prompt、装配模型、注册工具、执行模式分流 |
| PydanticAI Agent | 处理模型推理、工具调用、结构化输出和流式事件 |

其中最关键的设计点是：

1. 桌面端保留自己的 `Run State` 和 `Runtime Event` 模型
2. 模型推理和工具循环交给 `PydanticAI`
3. 写文件等敏感动作不交给模型直接执行，而是转成待审批提议

## 4. 本地运行链路

### 4.1 前端发起运行

用户在桌面端选择模式、模型和上下文文件后，前端调用 `desktopApi.runtime.startRun(...)`。

这一层只负责提交：

1. `workspaceId`
2. `sessionId`
3. `mode`
4. `message`
5. `modelId`
6. `contextRefs`

### 4.2 Electron 创建运行上下文

`runtime-manager` 负责：

1. 读取工作区配置和模型配置
2. 读取 provider secret
3. 创建或更新 `session`
4. 记录用户消息
5. 创建 `run`
6. 调用 runtime daemon 的 `runtime.startRun`

### 4.3 Node 启动 Python daemon

`runtime/local-runtime.mjs` 不做智能体逻辑，只做两件事：

1. 如果 daemon 未启动，则拉起 `soul_desktop_runtime`
2. 将 IPC 请求写入 daemon stdin，并把 daemon stdout 解析成 JSON 消息返回 Electron Main

### 4.4 Python runtime 执行任务

`runtime-python` 包中的 `DesktopRuntimeServer.execute_run()` 会：

1. 发送 `run.created`
2. 发送 `run.mode_selected`
3. 读取上下文文件
4. 读取本地 shell 记忆文件
5. 构造 `prompt`
6. 构造 `model`
7. 根据 `mode` 分流到 `run_text_mode()` 或 `run_agent_mode()`

## 5. Prompt 和上下文装配

当前 prompt 不是单一的“用户输入”，而是拼接以下上下文：

1. 工作区名称
2. 当前本地 shell 名称
3. `.soul-shell` 下的 `SOUL.md / MEMORY.md / TOOLS.md`
4. 工作区文件树快照
5. 显式选择的上下文文件内容
6. 最近会话历史摘要
7. 当前用户任务

这个设计的目的很明确：

1. 让 `ask / plan / agent` 共用统一上下文装配逻辑
2. 避免每次都全量读取工作区
3. 让本地 shell 记忆能稳定进入模型上下文

## 6. 工具模型

当前 runtime 注册了三类内建工具：

1. `list_workspace_tree`
2. `read_text_file`
3. `search_in_workspace`

它们同时注册给：

1. `TEXT_AGENT`
2. `STRUCTURED_AGENT`

工具边界是当前方案里非常重要的一部分：

1. 只能访问工作区内路径
2. 只允许读取文本文件
3. `ask` 模式下，如果用户提供了 `contextRefs`，则只允许读取这些显式选择的文件
4. `ask` 模式禁止全工作区搜索
5. 写文件不作为模型可直接调用的工具暴露给 `PydanticAI`

这说明当前方案刻意把“读上下文”和“写工作区”分成两个权限等级。

## 7. Ask 模式实现

`ask` 模式复用 `run_text_mode()`，由 `TEXT_AGENT.run_stream_events(...)` 驱动。

其行为特征是：

1. 初始状态进入 `running`
2. 支持流式 `message.delta`
3. 允许按需调用读取类工具
4. 不生成文件改动提议
5. 最终输出 `message.completed` 和 `run.completed`

因此 `ask` 的本质是：

- 面向回答
- 可以补充读取上下文
- 不进入写文件审批流

## 8. Plan 模式实现

`plan` 模式和 `ask` 共用 `run_text_mode()`，区别主要来自 instruction 和状态事件：

1. 初始状态进入 `planning`
2. 先发 `run.planning_started`
3. instruction 要求输出目标、步骤、风险、建议产物
4. 可以读取更多工作区上下文
5. 结束时额外发 `run.plan_ready`

因此 `plan` 并不是单独的一套 planner 引擎，而是：

- 同一个 `TEXT_AGENT`
- 不同的系统指令
- 不同的状态语义

## 9. Agent 模式实现

`agent` 模式不走流式文本输出，而是走 `STRUCTURED_AGENT.run(...)`。

模型必须返回结构化结果：

1. `assistant_reply`
2. `plan_summary`
3. `proposed_actions`

当前 `proposed_actions` 被严格限制为 `write_file`，这意味着 `agent` 模式的能力边界是：

1. 先分析任务
2. 生成计划摘要
3. 给出一个候选文件改动
4. 等待桌面端审批
5. 审批通过后由 runtime 写文件

这里有两个关键设计：

1. 模型不直接拿到 `write_file` 工具
2. 模型先“提议”，运行时再“执行”

这使得 `agent` 模式具备了最小闭环：

- 计划
- 提议
- 审批
- 落地

但它还不是完全自治的多步执行器。

## 10. 当前“本地 agent 循环”到底是什么

严格来说，当前实现有两层循环。

### 10.1 内层循环：PydanticAI 工具循环

这层由 `PydanticAI` 提供，负责：

1. 模型收到 prompt
2. 模型决定是否调用工具
3. runtime 执行工具
4. 工具结果回到模型
5. 模型继续生成，直到返回最终结果

这部分在 `ask / plan` 下表现得更明显，因为用了 `run_stream_events(...)`。

### 10.2 外层循环：桌面端状态机

这层由 `runtime-manager + runtime-python server` 自定义，负责：

1. `run.created`
2. `planning / running / tool_pending / completed / failed / cancelled`
3. `step.started / step.completed`
4. `tool.proposed / tool.approved / tool.completed`
5. `artifact.created`

用户在 UI 里看到的“任务流”，本质上就是这套事件状态机。

### 10.3 这套循环当前的边界

当前 `agent` 模式只做到：

1. 生成一轮计划
2. 生成一个写文件提议
3. 经审批后执行写入
4. 直接结束

它还没有做到：

1. 写完一个文件后继续回到模型执行下一步
2. 多个工具动作串联推进
3. 中间失败后的自动重规划
4. 多轮审批和继续执行

所以更准确的定义应当是：

- 当前是“带审批的单步 agent 提议流”
- 不是“完整自治的多步 agent executor”

## 11. 审批和文件写入流程

`agent` 模式生成提议后，runtime 会：

1. 为提议生成 `toolCallId`
2. 把提议缓存到 `pending_writes`
3. 发出 `tool.proposed`
4. 将 `run` 状态切换为 `tool_pending`

前端拿到 `tool.proposed` 后弹出审批 UI。用户选择批准或拒绝：

1. 拒绝：
   - 发送 `tool.rejected`
   - 状态直接完成
2. 批准：
   - 发送 `tool.approved`
   - 真正写入目标文件
   - 发送 `artifact.created`
   - 发送 `tool.completed`
   - 发送 `run.completed`

因此真正的写文件动作，不是由模型完成，而是由 runtime 在审批后代执行。

## 12. 为什么这个方案是合理的

当前方案的工程取舍是务实的。

优点：

1. UI、状态存储、智能体执行层分离清楚
2. 可以复用 `PydanticAI` 的工具调用与结构化输出能力
3. 写文件动作有明确审批边界
4. 本地 shell 记忆和工作区上下文容易接入
5. 现阶段复杂度可控，适合 `1.0`

代价：

1. `agent` 还不是真正的多步自治执行
2. 当前只支持单个 `write_file` 提议
3. 工具集合仍然偏少
4. 中间恢复、断点续跑和重规划能力还没建立

## 13. 后续演进建议

如果后续要把 `agent` 升级成更完整的本地多步执行器，建议按下面顺序演进：

1. 将 `proposed_actions` 从单个 `write_file` 扩展为动作列表
2. 审批通过后，把动作结果重新注入模型，允许继续下一步
3. 将 `write_file / rename / mkdir / delete / open_external` 统一为受控动作协议
4. 引入 `resume_token / pending_step / step_result`，支持中断恢复
5. 将审批粒度从“整次 run 一个提议”升级为“每个敏感动作单独审批”

冻结建议：

1. `1.0` 先保持当前单提议闭环
2. `1.0.x` 再加多动作协议
3. `1.1` 再考虑真正的多步自治执行

## 14. 文档落点建议

这份内容属于“当前有效实施方案”，应放在：

- `docs/plans/desktop/`

不建议额外新建泛化的“技术方案说明”顶层目录，原因是：

1. 仓库已经明确区分 `drafts / requirements / plans / tests / summary`
2. 当前内容属于正式工程方案，不是临时草稿
3. 再新建一层目录会破坏现有检索入口

## 15. 最终结论

当前 `soul-desktop` 的本地 ask / plan / agent 实现可以概括为：

1. Electron 负责外层状态机和持久化
2. Python daemon 负责本地 runtime
3. `PydanticAI` 负责模型与读取类工具的推理循环
4. `agent` 模式通过结构化输出生成待审批文件提议
5. 审批后由 runtime 执行写文件并结束 run

因此：

- 这是一个已经可用、工程边界清楚的 `1.0` 方案
- 但它还是“可控的单步 agent 提议流”
- 还不是“完整多步自治本地 agent”

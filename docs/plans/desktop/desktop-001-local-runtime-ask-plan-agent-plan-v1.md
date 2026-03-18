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
module: runtime-chat-and-skills
mainline_stage: runtime
source_tasks: []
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

## 16. 本地工具、Skills 与 MCP 扩展技术评估

围绕本地智能体，如果后续要把能力从“读取工作区 + 生成单个写文件提议”扩展到更丰富的工具、skills、MCP server，本质上不是再补几个函数，而是要把当前 runtime 从“硬编码工具集”升级为“受策略控制的能力编排层”。

### 16.1 当前基础能力现状

从当前实现看，本地 runtime 已经具备三个后续扩展最关键的基础：

1. 已有稳定的本地 daemon 进程模型
2. 已有 ask / plan / agent 三种运行模式和统一事件流
3. 已有“模型输出提议 -> runtime 审批执行”的安全边界

但它也有几个明显限制：

1. 工具注册仍然是 runtime 内部硬编码
2. 没有独立的 `tool registry`
3. 没有 skill manifest、skill loader、skill lifecycle
4. 没有 MCP client、server 启停、会话复用、失败恢复
5. 没有面向工具级别的权限模型、审批矩阵、配置诊断
6. `agent` 模式还没有“执行结果回注模型继续下一步”的闭环

所以当前方案适合作为本地智能体 `1.0` 基线，但还不能直接承载通用插件生态。

### 16.2 扩展工具能力的技术判断

如果只是扩展本地内置工具，例如：

- `stat_file`
- `read_multiple_files`
- `glob_workspace`
- `list_git_diff`
- `read_terminal_log`
- `write_file_patch`

这条路线技术风险最低，原因是：

1. 工具调用模型已经存在
2. 权限边界仍然可由 runtime 完全控制
3. 不需要引入额外进程协议
4. 出错面主要集中在参数校验、路径约束和结果裁剪

因此，扩展“内置受控工具”是高可行、低到中等成本的事项，适合放在 `1.0.x` 持续增强。

但即便是内置工具，也不建议继续沿用“直接在 agent 上写装饰器”的方式无限增加数量。工具数量一多，问题会立刻出现：

1. 不同模式下暴露哪些工具会变得难维护
2. 安全级别无法集中管理
3. 前端无法清楚展示某次 run 实际可用的能力集合
4. 后续 skill 和 MCP 接入时，没有统一抽象层可以复用

因此，第一步应该先抽出工具描述和工具注册层，而不是先追求工具数目。

### 16.3 扩展 Skills 的技术判断

本地 `skills` 如果按工程角度拆开，至少有两种完全不同的东西：

1. Prompt/流程型 skill
2. 可执行工具型 skill

第一类更接近“模板化能力包”，例如：

- 一组 system prompt 片段
- 推荐上下文装配规则
- 允许使用的工具白名单
- 特定输出 schema

这类 skill 本质上是对已有 agent 能力的组合和约束，技术上最容易落地，也最适合作为本地 skills 的第一阶段，因为：

1. 不需要引入新的执行权限
2. 不会扩大本地攻击面
3. 可以和现有 ask / plan / agent 模式自然融合

第二类才是真正的“可执行扩展”，例如一个 skill 自带脚本、依赖、命令或额外服务。它的复杂度显著更高，因为必须回答下面这些问题：

1. skill 从哪里安装和发现
2. skill 需要哪些依赖和环境变量
3. skill 可访问哪些目录
4. skill 是否允许启动子进程
5. skill 失败、超时、升级、卸载时如何处理
6. skill 的输出如何标准化成模型可消费的 tool result

所以本地 skills 的正确顺序不应是“一开始就做任意可执行 skill”，而应是：

1. 先做 prompt/配置型 skill
2. 再做受控 manifest 注册的工具型 skill
3. 最后才考虑半开放的第三方可执行 skill 生态

如果跳过这一步，直接把“任意脚本能力”暴露给本地 agent，本质上等同于给模型开一个弱隔离的命令执行入口，风险会高于收益。

### 16.4 引入 MCP 的技术判断

MCP 的价值，在于把“外部能力接入”标准化成可发现、可枚举、可调用的工具协议。对 Soul Desktop 来说，它解决的不是“模型能不能调工具”，而是：

1. 如何接入运行在本机或远端的外部能力
2. 如何复用第三方生态，而不是所有工具都自己实现
3. 如何把工具接入从硬编码改成协议化接入

但 MCP 在本地桌面端落地，复杂度明显高于新增内置工具，主要难点有：

1. server 配置和安装来源管理
2. server 启停、重连、健康检查和超时控制
3. 每个 server 暴露工具的权限审核
4. 工作区路径、凭据、环境变量、网络访问的安全边界
5. UI 上的启用、禁用、授权、报错和诊断
6. 模型上下文长度控制，避免把过多工具直接暴露给单次 run

因此，MCP 是值得做的，但它不应该在 `1.0` 被视为“顺手加上”的能力，而应该视为一层新的运行时子系统。

### 16.5 推荐的目标架构

为了同时支持内置工具、skills、MCP，建议把本地 runtime 收敛成三层：

1. 能力定义层
2. 策略决策层
3. 执行适配层

能力定义层负责描述每个能力“是什么”，最少要包含：

- `id`
- `source_type`，区分 `builtin / skill / mcp`
- `mode_scope`，区分 `ask / plan / agent`
- `risk_level`
- `input_schema`
- `output_schema`
- `requires_approval`
- `requires_config`

策略决策层负责回答“这次 run 允许暴露哪些能力”，输入应至少包括：

1. 当前运行模式
2. 当前工作区和 context refs
3. 用户显式启用的 skills / MCP servers
4. shell memory 或工作区策略
5. 桌面端安全策略和组织策略

执行适配层负责真正落地调用，建议分成三类 adapter：

1. `BuiltinToolAdapter`
2. `LocalSkillAdapter`
3. `McpToolAdapter`

这样做的关键好处是：

1. 模型侧看到的是统一工具接口
2. runtime 可以在暴露前集中做权限过滤
3. UI 可以对不同来源的能力做一致化展示
4. 后续增加来源类型时，不需要重写主 run loop

### 16.6 还需要补哪些核心能力

如果要把 tools / skills / MCP 做到可用，而不是停留在概念层，至少还需要补齐下面这些模块。

第一组：工具和能力编排基础设施

1. `ToolDescriptor` / `CapabilityDescriptor` 数据结构
2. 统一 `tool registry`
3. 按模式、路径、风险级别筛选工具的策略层
4. tool result 的标准事件和错误模型

第二组：本地 skills 基础设施

1. skill manifest 格式
2. skill discovery 和本地安装目录规范
3. skill 依赖检查与环境校验
4. skill 配置和 secrets 注入机制
5. skill 启用、禁用、升级、卸载管理

第三组：MCP 基础设施

1. MCP server 配置存储
2. server 生命周期管理
3. 会话复用和并发控制
4. server 能力同步和缓存
5. 失败重试、超时、断线恢复

第四组：安全和审批能力

1. 工具级权限模型
2. 按动作类型区分的审批矩阵
3. 工作区路径白名单和越界检查
4. 凭据最小暴露策略
5. 审计日志和可追踪事件

第五组：产品化能力

1. 桌面端“能力中心”UI
2. tool / skill / MCP 的健康检查和诊断面板
3. 首次启用时的授权提示
4. 用户可理解的失败原因和修复建议

如果这些层缺失，即便底层能把 tool call 打通，最终也会停在“能演示、难交付”的状态。

### 16.7 对当前版本最现实的落地顺序

结合当前代码状态，更现实的演进顺序是：

`1.0.0`

1. 保持内置少量只读工具
2. 保持 `write_file` 提议式审批
3. 不引入本地 MCP 执行
4. 不开放任意可执行 skill

`1.0.x`

1. 抽出 `tool registry`
2. 增加更多内置受控工具
3. 引入 prompt/配置型 skills
4. 为本地工具型 skills 预留 manifest 和策略接口

`1.1`

1. 接入本地 MCP client 能力
2. 增加 MCP server 管理和授权 UI
3. 将部分外部能力通过 MCP 暴露给 agent
4. 建立按来源和风险级别的统一审批体系

`1.2+`

1. 支持多步 agent loop
2. 支持动作结果回注和重规划
3. 在多步 loop 中接入 skills 和 MCP
4. 评估是否开放更强的本地可执行扩展

### 16.8 最终评估结论

针对本地智能体，工具、skills、MCP 都值得做，但三者不应被视为同一个层级的问题。

更准确地说：

1. 内置工具扩展，是当前 runtime 的自然延伸
2. skills，首先应该做成“能力包和约束包”，而不是“任意执行包”
3. MCP，是未来外部能力生态的主要接入方式，但它需要单独的运行时治理层

因此，当前最合理的技术路线不是“立刻做一个开放插件系统”，而是：

1. 先把本地 runtime 升级成受控能力编排层
2. 再接入 prompt/配置型 skills
3. 最后再把 MCP 作为标准化外部能力入口接上来

只有这样，后续 tools、skills、MCP 才能和 ask / plan / agent 三种模式稳定共存，而不会把 `1.0` 的可控边界打穿。

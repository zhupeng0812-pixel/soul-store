---
id: desktop-001
title: Soul Desktop PydanticAI Vs AionUi Agent Architecture Comparison
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-08
updated: 2026-03-08
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md
  - docs/pmm/soul-desktop-competitor-research-report.md
  - docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md
module: runtime-chat-and-skills
mainline_stage: runtime
source_tasks: []
---
# Soul Desktop 当前 Agent 编排框架与 AionUi DAG 方案深度对比

> 文档角色：为 Soul Desktop 的本地 Agent 编排路线提供一次“当前选型 vs 竞品架构”的深度对比
> 结论类型：技术决策支持文档，不是营销对比稿

## 1. 结论先行

当前 Soul Desktop 选择的编排框架是：

1. `PydanticAI`
2. 运行于 `soul-desktop/runtime-python`
3. 由桌面端自定义事件状态机、审批流和工作区权限边界包裹

如果把它和 `AionUi` 对比，最关键的结论不是“谁更先进”，而是两者的控制平面根本不同：

1. Soul Desktop 当前是“交互式 Agent 运行时”路线：
   - 以会话、上下文读取、审批写入、结构化事件为中心
2. AionUi 公开仓库更像“多 Agent 管理器 + Cron 自动化 + 内置/外置 Agent 统一接入”路线
3. 本仓库 `docs/pmm/soul-desktop-competitor-research-report.md` 中把 AionUi 抽象为“DAG 工作流引擎”是有参考价值的架构抽象，但从其公开仓库当前可见实现看，不能直接等同于“存在一个清晰暴露的通用 DAG 编排内核”

因此：

1. Soul Desktop 在 `1.0` 阶段继续坚持 `PydanticAI + 自定义状态机` 是合理的
2. 若未来要支持复杂多阶段自动化、可恢复长任务、批处理文档流水线，再在 `PydanticAI` 之上叠加工作流层，比直接把核心切换成 DAG 更稳妥

## 2. 对比范围与证据边界

这次对比分为两类证据。

### 2.1 Soul Desktop 侧证据

高置信度，来自当前仓库实现：

1. `docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md`
2. `docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md`
3. `soul-desktop/runtime-python/soul_desktop_runtime/server.py`

可确认事实：

1. 本地 runtime 采用 `PydanticAI`
2. ask / plan / agent 三模式由同一 runtime 分流实现
3. 当前 `agent` 模式是“结构化提议 + 审批写入”，不是完整多步 DAG

### 2.2 AionUi 侧证据

分为两层：

高置信度，来自公开仓库与包元数据：

1. `AionUi` README：强调 built-in agent、multi-agent、cron、remote access
2. `AionUi` `package.json`：依赖 `@office-ai/aioncli-core`
3. `@office-ai/aioncli-core` NPM 元数据：仓库指向 `office-sec/aioncli`
4. 该仓库当前公开 README 与 `package.json` 实际指向 `google-gemini/gemini-cli`
5. `AionUi` 源码中存在多个 `*AgentManager.ts` 和 `CronService.ts`

中等置信度，来自本仓库竞品报告中的技术抽象：

1. `docs/pmm/soul-desktop-competitor-research-report.md` 把 AionUi 归纳为“规则工作流引擎 + DAG 执行器”

这意味着本次对比必须明确区分：

1. **公开仓库可证实事实**
2. **竞品研究中的架构抽象与推断**

## 3. Soul Desktop 当前编排模型

### 3.1 基本形态

Soul Desktop 当前本地运行时的基本形态是：

1. Electron 启动 Python daemon
2. Python daemon 使用 `PydanticAI` 承载模型与工具循环
3. 桌面端保存 `session / run / event / artifact / action`
4. UI 用结构化事件流渲染任务过程

运行边界：

1. `ask`：回答为主，可读取上下文
2. `plan`：规划为主，不落文件
3. `agent`：输出结构化提议，审批后写文件

### 3.2 控制中心

Soul Desktop 的控制中心不是图编辑器，也不是 workflow DSL，而是：

1. 当前会话
2. 当前工作区
3. 当前模型
4. 当前上下文文件
5. 当前 run 的状态机

也就是说，Soul 当前是“以对话任务为中心”的编排，而不是“以节点图为中心”的编排。

### 3.3 当前优势

1. 非常贴合本地 ask / plan / agent 交互
2. 模型工具调用和结构化输出成本低
3. 人工审批点清晰
4. 工作区权限容易收口
5. 与桌面端事件流天然对齐

### 3.4 当前短板

1. 还不适合长链路多阶段自动化
2. 缺少显式的中间状态模型
3. 缺少任务级重规划和断点恢复
4. 当前 `agent` 仍然是单提议闭环，不是图式执行

## 4. AionUi 公开实现更像什么

基于公开仓库，AionUi 当前更像下面这个组合体：

1. 一个 Electron 桌面壳
2. 一个统一多 Agent 接入层
3. 一个内置 Agent core 包
4. 一套定时任务和远程访问能力
5. 一组 assistant / skills / preview / file 生态

### 4.1 公开仓库可直接看到的结构

可以直接观察到：

1. `src/process/task/` 下是按 Agent 类型拆开的 manager：
   - `AcpAgentManager.ts`
   - `CodexAgentManager.ts`
   - `GeminiAgentManager.ts`
   - `OpenClawAgentManager.ts`
   - `NanoBotAgentManager.ts`
2. `BaseAgentManager.ts` 负责统一确认、发送消息、停止任务、YOLO 模式等
3. `src/process/services/cron/CronService.ts` 负责基于 `croner` 的计划任务调度
4. `package.json` 依赖 `@office-ai/aioncli-core`

这些证据更接近：

1. 多 Agent 接入管理器
2. 统一审批与消息桥接
3. 会话绑定的 Cron 自动化

而不是一个公开可见的“通用 DAG Executor”。

### 4.2 内置 Agent core 的可见性问题

`AionUi` 的 built-in agent 并不完全在 `AionUi` 仓库里。

从包元数据可以确认：

1. `AionUi` 使用 `@office-ai/aioncli-core`
2. 该包描述为 `Gemini CLI Core`
3. 包仓库指向 `office-sec/aioncli`
4. 该公开仓库当前内容又与 `google-gemini/gemini-cli` 对齐

这会带来一个很重要的判断：

1. AionUi 的“内置 Agent 编排内核”并没有像 Soul Desktop 的 `runtime-python` 一样，在主仓库中完全透明展开
2. 因此如果说它“使用 DAG”，这更像是产品层或研究层的架构归纳，不是当前公开主仓库里一眼可见的核心抽象

### 4.3 竞品报告中的 DAG 该如何理解

`docs/pmm/soul-desktop-competitor-research-report.md` 中将 AionUi 概括为：

1. 声明式工作流定义
2. DAG 执行器
3. 节点类型运行时
4. SQLite 状态持久化

这套抽象对于“理解它可能适合什么场景”很有价值，但在当前公开实现层面，更稳妥的理解是：

1. AionUi 已经具备工作流化产品能力的外观
2. 但公开仓库更清楚地展示了“多 Agent 管理 + 调度 + 技能系统”
3. 是否存在一个成熟、泛化、可配置的 DAG 引擎，公开证据并不充分

## 5. 深度对比

### 5.1 编排原语

| 维度 | Soul Desktop 当前方案 | AionUi 公开实现 / 竞品抽象 |
| --- | --- | --- |
| 编排核心原语 | `Agent loop + tool calls + structured output` | `Agent manager + scheduled automation`，研究抽象中接近 `workflow/DAG` |
| 任务组织方式 | 围绕单次会话 run 展开 | 围绕 conversation、agent manager、cron job、assistant 展开 |
| 控制入口 | prompt + mode + context refs | built-in agent / multi-agent / cron / assistant / remote channel |
| 显式图结构 | 当前没有 | 公开仓库未见清晰通用图内核；竞品报告抽象为 DAG |

判断：

1. Soul 当前是运行时导向
2. AionUi 更像产品壳层整合导向

### 5.2 模型与工具集成

| 维度 | Soul Desktop 当前方案 | AionUi |
| --- | --- | --- |
| 模型接入 | 通过 `PydanticAI` 统一接入 OpenAI-compatible / Ollama 等 | README 强调 20+ 平台与任意 API key；具体 built-in core 由外部包承担 |
| 工具暴露方式 | Python tool functions，权限边界明确 | built-in agent + MCP + 多 CLI Agent 统一管理 |
| 工具权限 | ask / plan / agent 分级控制 | 更强调产品能力统一和 agent 接入兼容性 |
| 文件写入 | 通过提议与审批执行 | README 强调 full file access 和 approval，但公开仓库更多是 manager 层封装 |

判断：

1. Soul 的工具边界更适合做“可控共创”
2. AionUi 的工具体系更适合做“统一代理平台”

### 5.3 人工审批与控制感

| 维度 | Soul Desktop 当前方案 | AionUi |
| --- | --- | --- |
| 审批位置 | 桌面 runtime 明确发 `tool.proposed`，UI 审批后才执行 | `BaseAgentManager` 中存在 confirmation / yoloMode 机制 |
| 默认心智 | 人类是文件落地审批者 | 人类是多 Agent 协作监督者 |
| 自动化倾向 | 审批优先，当前更保守 | YOLO、Cron、远程访问更偏自动化运营 |

判断：

1. Soul 更适合非技术用户的“可解释、可中断”体验
2. AionUi 更适合已经接受 AI 自主运行心智的重度用户

### 5.4 状态管理与可恢复性

| 维度 | Soul Desktop 当前方案 | AionUi |
| --- | --- | --- |
| run 状态 | `created / planning / tool_pending / running / completed / failed` | 会话与任务状态由 manager、DB、CronStore 分散管理 |
| 恢复粒度 | 当前以 run / event 恢复为主 | 计划任务和 conversation 持久化能力更明显 |
| 可恢复工作流 | 当前较弱 | Cron 与 conversation 绑定更强，但图级恢复公开证据不足 |

判断：

1. Soul 当前更像短事务执行器
2. AionUi 当前更像长期运行平台

### 5.5 多 Agent 与异构生态

| 维度 | Soul Desktop 当前方案 | AionUi |
| --- | --- | --- |
| 多 Agent | 当前本地 runtime 仍是单 runtime 主体 | README 明确强调 multi-agent，支持 Claude Code、Codex、OpenClaw、Qwen Code 等 |
| Agent 抽象 | 统一为 `ask / plan / agent` 模式 | 统一为多种 agent adapter / manager |
| 第三方 CLI 兼容 | 当前未作为核心设计 | 是 AionUi 的核心卖点之一 |

判断：

1. Soul 当前优化目标是“一个本地智能体把事做清楚”
2. AionUi 优化目标是“把很多 agent 接到一个统一工作台”

### 5.6 调度与后台自动化

| 维度 | Soul Desktop 当前方案 | AionUi |
| --- | --- | --- |
| 调度能力 | 当前没有正式 workflow scheduler | README 与源码都明确支持 Cron |
| 无人值守 | 当前不主打 | 是 AionUi 核心卖点之一 |
| 适合的任务 | 交互式共创、计划、审批写入 | 重复任务、周期任务、远程监控与长期协作 |

判断：

1. 如果 Soul 未来想进入“7x24 自动办公”，仅有 `PydanticAI` 不够
2. 需要额外的 scheduler / workflow layer

## 6. 对 Soul Desktop 的真实启示

### 6.1 不应简单复制 AionUi 的“DAG”叙事

原因不是 DAG 不好，而是 Soul 当前阶段的核心问题不是：

1. 图编排能力不足
2. 节点 DSL 不够丰富
3. 工作流编辑器不够强

Soul 当前真正的问题是：

1. 本地 run 仍是单提议闭环
2. 多步执行与恢复能力弱
3. 审批后的继续运行还没建立
4. 工具系统深度不够

这些问题先通过“运行时增强”更直接。

### 6.2 Soul 更适合先走“PydanticAI 上层加工作流层”

推荐路线：

1. `1.0`：保持 `PydanticAI` 为运行时核心
2. `1.0.x`：增加动作列表、动作结果回注、审批后继续执行
3. `1.1`：引入轻量 workflow layer
4. `1.1+`：再考虑是否把 repeatable pipeline 抽象为声明式 DAG

也就是说，正确的演进不是：

- 用 DAG 替换 `PydanticAI`

而是：

- 用 DAG/Workflow 层补 `PydanticAI` 的长流程与可恢复能力短板

### 6.3 未来可以借鉴 AionUi 的三点

1. **统一多 Agent 接入层**
   - 将来可考虑远程 Shell、本地 runtime、第三方 CLI agent 统一在一个 agent adapter 抽象下
2. **Cron / 定时任务**
   - 可作为 Soul 的远期自动化入口
3. **长期运行与远程监管**
   - 对应 Soul 后续的远程工作区和云端协作能力

## 7. 最终决策建议

### 7.1 当前阶段建议

保持当前技术决策：

1. Soul Desktop 本地编排核心继续使用 `PydanticAI`
2. 不把“切换到 DAG”当成当前阶段主任务
3. 优先把现有本地 runtime 从“单提议”升级到“多步可继续执行”

### 7.2 中期建议

在不替换核心运行时的前提下，新增上层工作流能力：

1. `Run Plan`
2. `Action Queue`
3. `Approval Gate`
4. `Resume Token`
5. `Cron Trigger`

这会比直接上通用 DAG 更贴合 Soul Desktop。

### 7.3 何时应该真正考虑 DAG

只有在同时满足以下条件时，再考虑把工作流层显式抽象成 DAG：

1. 任务必须由多个稳定节点串联执行
2. 节点间依赖关系明确且可复用
3. 需要批量模板化运行
4. 需要图级重试、跳过、回放
5. 需要可视化 workflow builder

若不满足这些条件，DAG 很可能只是增加抽象成本。

## 8. 开放问题

1. AionUi 的 built-in agent core 是否在未公开部分实现了更完整的 DAG / workflow engine？
2. 其 README 所描述的多步骤自动化，底层是 agent loop、cron + conversation，还是显式工作流图？
3. 若要做更高置信度的竞品架构判断，后续应继续补充：
   - `AionUi` 官方 wiki / 设计文档
   - `@office-ai/aioncli-core` 可获取源码
   - 运行时 trace 或视频级行为验证

在这些信息没有补齐前，更严谨的表述应该是：

1. **Soul Desktop 当前明确采用 `PydanticAI`**
2. **AionUi 当前公开实现明确采用“多 Agent 管理 + 调度 + assistant/skills 平台”**
3. **AionUi 是否以“通用 DAG 引擎”为核心内核，公开证据不足，竞品报告中的 DAG 更适合作为架构抽象来参考，而不是当成已证实事实**

## 9. 参考资料

### 9.1 Soul Desktop 仓库内资料

1. `docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md`
2. `docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md`
3. `soul-desktop/runtime-python/soul_desktop_runtime/server.py`
4. `docs/pmm/soul-desktop-competitor-research-report.md`

### 9.2 AionUi 公开资料

1. GitHub 仓库：`https://github.com/iOfficeAI/AionUi`
2. AionUi README：`https://raw.githubusercontent.com/iOfficeAI/AionUi/main/readme.md`
3. AionUi 中文 README：`https://raw.githubusercontent.com/iOfficeAI/AionUi/main/readme_ch.md`
4. AionUi `package.json`：`https://raw.githubusercontent.com/iOfficeAI/AionUi/main/package.json`
5. AionUi 任务管理目录：`https://api.github.com/repos/iOfficeAI/AionUi/contents/src/process/task?ref=main`
6. AionUi `CronService.ts`：`https://raw.githubusercontent.com/iOfficeAI/AionUi/main/src/process/services/cron/CronService.ts`
7. `@office-ai/aioncli-core` NPM 元数据：`https://www.npmjs.com/package/@office-ai/aioncli-core`

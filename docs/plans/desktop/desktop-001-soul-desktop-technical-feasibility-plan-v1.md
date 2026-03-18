---
id: desktop-001
title: Soul Desktop Technical Feasibility Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-07
updated: 2026-03-08
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/plans/desktop/desktop-001-local-shell-persistence-and-memory-plan-v1.md
  - docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/pmm/soul-desktop-competitor-research-report.md
  - docs/summary/release-1.0-foundation-summary-20260303.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 技术可行性分析

> 文档角色：桌面端 `1.0` 关键技术方案收口文档
> 目标：为后续 sprint 开发提供技术选型、对象边界、协议设计和实现优先级依据

## 1. 结论先行

当前最合理的 `1.0` 技术路线不是重新引入一套重型 Agent 平台，而是：

1. 以 `Electron + Vue 3` 作为桌面壳和工作台
2. 将本地 Python runtime 内聚到 `soul-desktop/runtime-python`，并与 `soul-agent` CLI / sidecar 解耦
3. 以 Python 侧工具注册和事件流作为本地智能体执行底座
4. 在 Agent 编排层优先采用 `PydanticAI`，但把工具协议、事件协议和权限边界掌握在我们自己手里
5. `1.0.0` 文件支持坚持“文本类文件内建共创，Office 文件外部打开为主，提取阅读为辅”
6. `ask / plan / agent` 不是三套 UI，而是同一套运行框架下的三种执行等级

一句话总结：

- `1.0` 先做“可控、本地优先、文本共创优先”的智能体桌面工作台
- 不要在 `1.0` 就做动态插件市场、任意 pip 安装、复杂多 Agent 编排

## 实现更新

截至 `2026-03-08`，本地 ask / plan / agent runtime 已从 `soul-agent` 目录迁移到 `soul-desktop/runtime-python`。

这意味着：

1. `soul-agent` 保持 `CLI / sidecar / 远程相关` 角色
2. 桌面本地 Python daemon 现在作为 `soul-desktop` 的内部子包维护
3. 本文中仍提到 `soul-agent` 的部分，主要表示历史选型背景和可复用能力来源，不再表示当前代码入口位置

## 2. 现有仓库可直接复用的基础

### 2.1 当前边界：`soul-agent` 与 `soul-desktop/runtime-python`

需要先明确：当前仓库里已经形成了两条清晰边界。

`soul-desktop/runtime-python` 当前负责：

1. 桌面端本地 ask / plan / agent 的 Python daemon
2. `PydanticAI` Agent、工具注册、结构化输出和事件流
3. 本地 runtime 的独立测试与打包

`soul-agent` 当前仍主要负责：

1. `CLI / sidecar`
2. 文件服务与路径沙箱
3. 认证、缓存、同步
4. 远程 Shell / OpenClaw 相关能力

这意味着桌面端本地智能体的运行入口已经不在 `soul-agent`，但两者仍然共享同一仓库中的 Python 生态和设计经验。

### 2.2 `soulstore-core` 已有能力

`soulstore-core` 当前已经具备：

1. 多协议 LLM 适配层：
   - OpenAI compatible
   - Anthropic
   - Google
   - Ollama
2. 远程实例聊天 API
3. 远程文件代理 API
4. 技能目录和实例技能 API
5. 权限与组织边界

这意味着桌面端远程 Shell 工作区也不需要重造协议。

## 3. 本地智能体技术方案

### 3.1 推荐架构

推荐将本地智能体拆成五层：

1. `Renderer`
   - 聊天、文件、任务可视化、审批交互
2. `Electron Main`
   - 启动 Python Runtime、系统能力、安全存储、文件对话框
3. `Local Runtime API`
   - 本地 HTTP 或 IPC 服务
   - 为前端提供统一 Agent Run 接口
4. `Agent Orchestrator`
   - 负责 ask / plan / agent 三种执行模式
   - 负责工具选择、审批暂停、结果归档
5. `Tool Runtime`
   - 文件工具
   - 搜索工具
   - 技能 / MCP 工具
   - 外部程序打开工具

## 3.2 为什么将本地 runtime 独立到 `soul-desktop/runtime-python`

相比继续把桌面本地 runtime 挂在 `soul-agent` 目录下，独立到 `soul-desktop/runtime-python` 的收益更直接：

1. 代码归属更清晰，桌面专用 runtime 与 sidecar/CLI 职责不再混杂
2. Electron 启动链路与 Python 包入口一一对应，发布与调试更直接
3. 本地 ask / plan / agent 的依赖、测试和问题定位可以独立演进
4. `soul-agent` 继续专注远程 sidecar、同步、文件服务，不被桌面本地逻辑侵入
5. 后续若有共用模块，再按能力提取，而不是继续靠目录混挂

推荐做法：

1. 保留现有 `soul-agent` CLI，继续承担登录、同步、sidecar、shell 注册等职责
2. 以 `soul-desktop/runtime-python` 作为桌面本地 runtime 的唯一 Python package 与启动目标
3. 如需复用文件服务、认证、缓存、adapter、watcher，再以共享模块方式抽取
4. 将本地文件工具、模型适配、事件流输出整合进桌面 runtime，而不是整合进 CLI 命令本身

## 3.3 本地模型接入方案

### 推荐支持顺序

`1.0.0` 先支持两类模型接入：

1. OpenAI 兼容接口
   - 覆盖 OpenAI、DeepSeek、vLLM、LM Studio、OpenRouter 等兼容端点
2. Ollama
   - 作为本地模型的标准入口

理由：

1. 与现有 `llm_adapter` 已有能力一致
2. 覆盖面最广
3. 足够支撑 `1.0` 本地工作区能力

`1.0.x` 再考虑：

1. Anthropic
2. Google
3. 其他专用 provider

### 模型配置对象

建议最小模型配置如下：

| 字段 | 含义 |
| --- | --- |
| `profile_id` | 配置 ID |
| `provider_type` | `openai-compatible / ollama / anthropic / google` |
| `base_url` | 服务地址 |
| `api_key_ref` | 安全存储引用 |
| `model_name` | 模型名称 |
| `temperature` | 采样参数 |
| `max_tokens` | 生成限制 |
| `supports_tools` | 是否启用工具调用 |

## 3.4 工具注入策略

### `1.0.0` 工具分层

本地智能体工具不要一开始就做“任意安装、任意执行”。推荐分三层：

#### A. 内建安全工具

默认提供，且最先落地：

1. `list_workspace_tree`
2. `read_text_file`
3. `read_file_stat`
4. `search_in_workspace`
5. `write_text_file`
6. `create_text_file`
7. `rename_path`
8. `delete_path`
9. `save_artifact`

#### B. 系统桥接工具

受控启用：

1. `open_in_default_app`
2. `reveal_in_finder`
3. `select_directory`
4. `import_file_into_workspace`

#### C. 扩展工具

延期到 `1.0.x / 1.1`：

1. MCP toolsets
2. 本地命令型 skills
3. 专业软件桥接工具

### 工具授权策略

| 工具动作 | Ask | Plan | Agent |
| --- | --- | --- | --- |
| 读文件 | 可读已选上下文 | 可读工作区 | 可读工作区 |
| 搜索文件 | 否 | 可 | 可 |
| 写文件 | 否 | 否 | 需审批 |
| 删除/重命名 | 否 | 否 | 强审批 |
| 打开外部程序 | 否 | 否 | 需审批 |
| 外部网络 | 否 | 否 | 默认关闭 |
| MCP/扩展工具 | 否 | 否 | 默认关闭，按策略开启 |

## 3.5 工具安装方案

### `1.0.0` 不建议支持

以下能力不建议进入 `1.0.0`：

1. 让模型自行 `pip install`
2. 让模型自行下载并执行任意脚本
3. 让模型动态修改 Python 运行环境

原因：

1. 安全风险高
2. 可重复性差
3. 调试和审计成本高

### `1.0.0` 建议方案

工具安装采用“受控注册”机制：

1. 内建工具直接随应用发布
2. 本地技能通过 manifest 注册，不做运行时任意安装
3. `1.0.0` 不接入本地 MCP 执行链路，只保留未来配置入口或能力说明
4. 云端技能先服务远程 Shell 工作区，不强行映射到本地工作区

## 3.6 Agent 框架选型

### 选型目标

框架选型重点不是“功能最多”，而是：

1. 是否适合 Python 本地 Runtime
2. 是否适合多模型 provider
3. 是否适合工具审批与事件可视化
4. 是否能和现有 `soul-agent` sidecar 体系及多 provider 模型体系共存

### 方案比较

| 方案 | 优点 | 风险 | 适合度 |
| --- | --- | --- | --- |
| 自研轻量工具循环 | 完全可控；与现有代码最贴合 | 自己补验证、重试、审批、结构化输出 | 高 |
| `PydanticAI` | Python 原生；Pydantic 2 兼容；支持 function tools、toolsets、MCP、审批、durable execution；多 provider 支持较好 | 需要我们自己定义运行事件和桌面协议；生态不如 LangChain 大 | 很高 |
| `LangGraph` | 适合复杂状态机、interrupt、长任务恢复 | 引入概念重；更适合复杂图编排；`1.0` 可能过重 | 中 |
| `OpenAI Agents SDK` | 工具、上下文、审批能力完整；本地 runtime 工具丰富 | 更偏 OpenAI 生态；与现有多 provider 体系耦合度不够理想 | 中低 |

### 推荐结论

`1.0` 推荐路线：

1. 运行时宿主：独立 Python daemon package `soul-desktop/runtime-python`
2. Agent 编排层：优先采用 `PydanticAI`
3. 我们自己保留：
   - 工具权限模型
   - 工作区对象模型
   - ask / plan / agent 事件协议
   - 审批与可视化协议

不推荐 `1.0` 直接上 `LangGraph` 的原因：

1. 当前产品主需求不是复杂多节点图编排
2. `1.0` 更需要稳定的工具调用和可视化，而不是复杂持久化工作流

`LangGraph` 更适合进入条件：

1. 明确需要多阶段可恢复长任务
2. 明确需要大量 interrupt / resume
3. 明确需要图级状态机

## 4. 工作区文件共创支持方案

### 4.1 文件支持原则

文件支持必须遵循三条原则：

1. 工作区文件是主对象，预览器只是视图
2. `1.0.0` 先支持文本类文件深度共创
3. Office 文件先保证可打开和可回流，不强做内建编辑器

### 4.2 `1.0.0` 文件支持矩阵

| 文件类型 | 应用内预览 | 应用内编辑 | 智能体直接共创 | 默认策略 |
| --- | --- | --- | --- | --- |
| `txt / md / json / yaml / xml / html / css / js / ts / py / java / go / rs` | 是 | 是 | 是 | 主支持 |
| `csv / tsv` | 是 | 基础编辑 | 是 | 主支持 |
| `pdf` | 是 | 否 | 只读提取 | 预览优先 |
| `png / jpg / jpeg / webp / gif` | 是 | 否 | 作为附件理解 | 预览优先 |
| `docx / xlsx / pptx` | 否 | 否 | 受限 | 外部打开 |
| 二进制 / 压缩包 | 否 | 否 | 否 | 下载或外部打开 |

### 4.3 Office 文件策略

#### `1.0.0` 推荐策略

`docx / xlsx / pptx` 在 `1.0.0` 采用：

1. 系统默认程序打开
2. 文件变化监听
3. 用户需要 AI 参与时，走“导入为上下文快照”

这意味着：

1. Word / Excel / PPT 的编辑工作仍由外部软件完成
2. Soul Desktop 负责：
   - 打开文件
   - 跟踪文件变更
   - 重新载入
   - 生成可供智能体阅读的文本快照

#### 为什么不建议 `1.0.0` 内建 Office 编辑

1. 体量过大
2. 渲染和格式兼容复杂
3. 非程序员用户对 Office 格式一致性要求高，轻量编辑器容易出问题

### 4.4 Office 文件“导入为上下文”方案

对于 `docx / xlsx / pptx`，`1.0.0` 建议支持只读抽取：

1. 用户点击“导入为上下文”
2. Runtime 将文件转换为中间文本快照
3. 快照写入工作区缓存目录
4. 智能体读取快照，不直接写回 Office 文件

抽取优先级：

1. `docx`：文本段落、标题、表格文本
2. `xlsx`：sheet 名、表头、单元格文本摘要
3. `pptx`：页面标题、文本框、备注摘要

写回策略：

1. `1.0.0` 不直接写回 Office 原文件
2. 智能体输出修改建议、摘要、替代文案或结构化结果
3. 用户在外部软件中人工应用，或后续版本再做定向写回

### 4.5 文本类文件共创方案

文本类文件建议直接采用“文件即上下文”的共创模型：

1. 文件可被拖入当前会话
2. 智能体可读取多个文本文件
3. 智能体可输出：
   - 新文件
   - 覆盖建议
   - patch 说明
4. 所有写回动作都经过确认

## 5. Ask / Plan / Agent 模式与可视化

## 5.1 三种执行等级

### Ask

定义：

- 只回答，不执行工具写操作

能力边界：

1. 可基于用户输入和已附加上下文回答
2. 不主动搜索整个工作区
3. 不写文件
4. 不触发审批

适用场景：

1. 问答
2. 润色
3. 解释当前文件

### Plan

定义：

- 允许分析工作区并生成计划，但不落地执行

能力边界：

1. 可读取工作区文件和目录结构
2. 可生成任务拆解、执行方案、文件清单
3. 不写文件
4. 输出结构化计划

适用场景：

1. 先看资料再给步骤
2. 批量修改前先出方案
3. 创建交接计划

### Agent

定义：

- 允许在审批后执行工具动作

能力边界：

1. 可读文件
2. 可生成结果
3. 可写文件、重命名、删除、调用扩展工具
4. 敏感动作必须审批

适用场景：

1. 执行整理任务
2. 生成文件产物
3. 批量处理资料

## 5.2 推荐运行状态机

统一运行状态如下：

```text
created
-> planning
-> waiting_for_approval
-> running
-> paused
-> completed / failed / cancelled
```

补充说明：

1. `ask` 通常只会经历 `created -> running -> completed`
2. `plan` 通常经历 `created -> planning -> completed`
3. `agent` 可能进入 `waiting_for_approval`

## 5.3 统一事件协议

本地 Runtime 在 `1.0.0` 必须直接实现统一事件协议；远程 Shell 工作区在 `1.0.0` 只要求映射其可得子集，不强求与本地等价。

建议事件包结构：

| 字段 | 含义 |
| --- | --- |
| `event_id` | 事件 ID |
| `run_id` | 本次任务 ID |
| `workspace_id` | 工作区 ID |
| `session_id` | 会话 ID |
| `source` | `local-runtime / remote-bridge / ui` |
| `type` | 事件类型 |
| `timestamp` | 时间 |
| `payload` | 事件内容 |

建议首版事件类型：

1. `run.created`
2. `run.mode_selected`
3. `run.planning_started`
4. `run.plan_ready`
5. `message.delta`
6. `message.completed`
7. `tool.proposed`
8. `tool.approved`
9. `tool.rejected`
10. `tool.started`
11. `tool.completed`
12. `tool.failed`
13. `artifact.created`
14. `run.completed`
15. `run.failed`

### 5.3A 远程事件降级策略

`1.0.0` 的远程 Shell 工作区只要求映射以下能力：

1. 消息流：`message.delta / message.completed`
2. 连接态：连接中、已连接、离线、重连中
3. 结果入口：最近结果、附件、日志摘要
4. 错误态：权限不足、实例离线、网络异常、会话失效

不要求：

1. 远程侧输出完整 `tool.*` 事件
2. 远程侧恢复本地同等级的步骤流回放
3. 远程侧提供与本地等价的审批流协议

## 5.4 可视化建议

任务执行区建议固定三块：

1. 顶部：当前模式与当前状态
2. 中部：步骤流 / 工具动作流
3. 底部：产物与日志

敏感动作显示格式建议统一为：

1. 动作摘要
2. 目标对象
3. 影响范围
4. 批准 / 拒绝 / 改写后执行

## 6. 其他关键技术问题

### 6.1 本地数据存储

建议本地存储至少分三层：

1. 元数据存储
   - 工作区
   - 会话
   - 任务索引
2. 敏感数据存储
   - token
   - API key
   - provider secrets
3. 工作缓存
   - Office 文本快照
   - 任务临时产物
   - 诊断日志

### 6.2 权限与沙箱

本地工作区权限不要等到后面再补。

建议 `1.0.0` 直接落地：

1. 工具按工作区根目录沙箱运行
2. 路径穿越严格禁止
3. 写入、重命名、删除都经过策略层
4. 外部程序和网络访问默认关闭

### 6.3 远程与本地统一

前端不应该知道“这是本地工具调用还是远程事件”。

建议统一：

1. 工作区适配器接口
2. 会话模型
3. 运行事件协议
4. 产物模型

### 6.4 大文件与性能

`1.0.0` 需要提前规避的大问题：

1. 大文件不要一次性全读入上下文
2. 文本读取要有大小阈值
3. 文件树必须分页或懒加载
4. Office 快照要异步生成

### 6.5 更新与 Runtime 分发

如果本地 Runtime 依赖 Python 环境，发布时必须明确：

1. 是内置 Python runtime
2. 还是首次启动按需安装

`1.0.0` 推荐：

1. 桌面应用自带 Runtime 所需最小依赖
2. 不依赖用户机器已有 Python

## 7. 分阶段建议

### Sprint A

必须先完成：

1. 统一工作区对象模型
2. 文件支持矩阵确定
3. 本地缓存和安全存储确定

### Sprint B

必须先完成：

1. Local Runtime API
2. ask / plan / agent 执行框架
3. 内建文件工具
4. 本地 Shell 注册能力

### Sprint C

必须先完成：

1. 远程 Shell 工作区适配器
2. 远程消息流到统一事件协议的映射
3. 远程文件与本地文件交换策略

### Sprint D

必须先完成：

1. 技能中心与扩展工具的边界
2. 诊断日志与审计出口
3. 交接包与产物模型

## 8. 推荐决策清单

进入开发前建议锁定以下决策：

1. 本地 Runtime 是否固定以内聚到 `soul-desktop/runtime-python` 的独立 Python package 形式维护
2. `1.0` Agent 编排层是否采用 `PydanticAI`
3. Office 文件是否统一采用“外部打开 + 上下文快照”策略
4. ask / plan / agent 的统一事件协议是否按本文定义收口
5. `1.0.0` 是否明确不支持运行时任意安装工具

## 9. 外部参考

以下官方资料直接支撑本次结论：

1. PydanticAI：模型与 provider 支持、tools、toolsets、approval、durable execution
   - https://ai.pydantic.dev/
   - https://ai.pydantic.dev/tools/
   - https://ai.pydantic.dev/toolsets/
   - https://ai.pydantic.dev/models/
2. LangGraph：interrupt、human-in-the-loop、durable execution
   - https://docs.langchain.com/oss/python/langgraph
   - https://docs.langchain.com/oss/python/langgraph/human-in-the-loop
   - https://docs.langchain.com/oss/python/langgraph/durable-execution
3. OpenAI Agents SDK：tools、local runtime tools、agent orchestration
   - https://openai.github.io/openai-agents-python/
   - https://openai.github.io/openai-agents-python/tools/

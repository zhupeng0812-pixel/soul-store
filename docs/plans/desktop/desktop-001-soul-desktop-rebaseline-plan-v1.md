---
id: desktop-001
title: Soul Desktop Rebaseline Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-08
updated: 2026-03-08
related_docs:
  - docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/plans/desktop/desktop-001-local-shell-persistence-and-memory-plan-v1.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/helps/documentation-process-spec.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 Rebaseline 计划

> 文档角色：在现有 `desktop alpha baseline` 之上，重新定义 `Sprint A-D` 的执行方式
> 核心变化：不再追求一次性交付 `A-D`，改为逐 Sprint 开发、逐 Sprint 测试、逐 Sprint 验收
> 执行原则：每个 Sprint 都必须形成一个可验证增量，而不是页面堆叠

## 目标

本计划解决四个问题：

1. 重新定义桌面端当前基线，避免继续把原型当成 `1.0`
2. 明确每个 Sprint 的补强目标、边界、关键实现方案和验收口径
3. 强制引入“开发 -> 测试 -> 总结 -> 建议”的迭代闭环
4. 用更保守的节奏，把 `Soul Desktop` 做成真实可交付产品，而不是继续扩页面

## 当前执行基线

后续所有开发以以下结论为前提：

1. 当前独立项目 `soul-desktop/` 已成立，但只可视为 `alpha baseline`
2. `soul-ui/` 不再承担桌面端开发职责
3. 原有 `desktop-001-soul-desktop-1-0-plan-v1.md` 仍保留为总设计计划
4. 后续真正的开发顺序以本文为准

## 开发方式重置

从本轮开始，桌面端开发必须遵守以下规则：

1. 每次只做一个 Sprint，不跨 Sprint 偷跑
2. 每个 Sprint 都必须先定义“本轮唯一核心闭环”
3. 每个 Sprint 完成时必须输出四类结果：
   - 开发完成项
   - 自动测试结果
   - Sprint 总结
   - 下一步建议
4. 每个 Sprint 单独提交一次 commit
5. 当前 Sprint 未验收前，不进入下一 Sprint

## 冻结边界

以下边界继续有效，后续开发不得反复漂移：

1. 本地工作区负责完整任务可视化；远程工作区在 `1.0.0` 只做信息流、消息流、连接状态和结果入口
2. 技能中心 `1.0.0` 优先接远程 `skills`，本地 MCP 延后到 `1.0.x / 1.1`
3. 首发交接包只做 `Markdown + 文件夹`
4. 一个工作区对应一个智能体容器
5. 桌面端是独立产品线，不回灌到 `soul-ui`

## 统一验收标准

无论哪个 Sprint，均使用以下共通验收标准：

1. 需求范围清晰，没有跨 Sprint 漂移
2. 至少有本 Sprint 对应的自动测试或集成验证
3. 关键链路可重复复现，不依赖手工拼运气
4. 有明确的失败路径、提示和回退行为
5. 有本 Sprint 总结和下一步建议

## Sprint A

### 目标

把“桌面壳 + 工作区 + 文件系统”做成真正稳定的工作台基础，而不是一组基础页面。

### 本轮唯一核心闭环

用户可以稳定地创建、打开、恢复、编辑和管理工作区中的文件，并在关闭应用后找回最近工作状态。

### 范围

1. 桌面应用壳和窗口生命周期稳定化
2. 工作区对象模型正式收口
3. 最近工作区、固定工作区、恢复入口
4. 本地文件树与远程文件树的统一适配接口
5. 文本类文件编辑器补强
6. 文件创建、重命名、删除、外部打开、显示位置的正式交互
7. 基础设置页和本地数据目录说明

### 本轮必须补强的问题

1. 不再使用大量 `window.prompt / window.confirm` 作为主交互
2. 不再仅靠 `textarea` 充当编辑器
3. 工作区和文件状态不能只靠页面临时内存保存
4. 必须明确本地与远程文件适配的统一接口层

### 关键实现方案

#### 1. 对象模型先行

Sprint A 首先冻结以下正式对象：

1. `Workspace`
2. `ShellBinding`
3. `RecentWorkspaceState`
4. `FileEntry`
5. `EditorTab`

其中：

1. `Workspace` 使用既有规划中的统一字段
2. `RecentWorkspaceState` 单独记录最后打开文件、光标、展开目录和最近会话入口
3. `EditorTab` 用于后续多文件与脏状态能力扩展，Sprint A 至少预埋

#### 2. 文件适配层统一

本地与远程文件链路都应落到统一接口：

1. `listTree`
2. `readFile`
3. `writeFile`
4. `mkdir`
5. `rename`
6. `delete`
7. `reveal`
8. `openExternal`

其中：

1. 本地适配由 Electron Main 提供
2. 远程适配由 Cloud Adapter 提供
3. Renderer 不直接关心本地或远程差异，只消费统一结果

#### 3. 编辑器补强

Sprint A 不要求上完整 IDE 编辑器，但至少要补齐：

1. 文本类文件的稳定编辑体验
2. 脏状态提示
3. 保存失败提示
4. 切文件时未保存提醒
5. Markdown 实时预览继续保留
6. Office 文件继续走外部打开

#### 4. 恢复机制

Sprint A 必须补：

1. 最近工作区列表
2. 最近打开工作区恢复
3. 最近文件恢复
4. 关闭重开后恢复当前工作上下文

### 测试要求

至少完成以下验证：

1. 工作区 CRUD 测试
2. 本地文件适配测试
3. 编辑器保存与脏状态测试
4. 最近工作区恢复测试
5. 基础桌面构建验证

### 验收口径

Sprint A 结束时必须满足：

1. 三类工作区都能稳定打开
2. `local_temp / local_shell` 两类本地工作区可以稳定打开；`remote_shell` 仅预埋对象模型和入口，不作为本轮真实联通验收项
3. 文本类文件可以稳定编辑和保存
4. 关闭应用后能恢复最近工作区和文件
5. 文件操作不再依赖简陋弹窗作为唯一交互
6. 有 Sprint A 自动测试和一次提交

## Sprint B

### 目标

把本地智能体从“本地对话原型”做成真正可用的第一版本地 Runtime。

### 本轮唯一核心闭环

用户可以在本地工作区里稳定完成一次 `ask / plan / agent` 共创任务，并看到结构化运行过程、审批动作和最终产物。

### 范围

1. 本地 Runtime 协议重构
2. `ask / plan / agent` 三模式重构
3. `run / step / tool / artifact` 正式落模
4. 工具提议、审批、落盘闭环
5. 本地会话、运行、产物持久化
6. 本地 Shell 工作区升级、克隆与记忆入口对齐

### 本轮必须补强的问题

1. 不再把 JSON prompt 输出当成主要执行协议
2. 不再用“把最终文本切块”充当主要事件流
3. 运行记录必须可持久化、可查看、可恢复
4. agent 模式必须明确“计划、提议、审批、执行、产物”几个阶段

### 关键实现方案

#### 1. 正式运行状态机

Sprint B 必须把本地任务收口为状态机：

1. `created`
2. `planning`
3. `tool_pending`
4. `running`
5. `completed`
6. `failed`
7. `cancelled`

#### 2. 统一事件协议

前端只认统一事件，不再直接绑具体模型返回格式。最小事件集至少包含：

1. `run.created`
2. `run.state_changed`
3. `step.started`
4. `step.completed`
5. `message.delta`
6. `message.completed`
7. `tool.proposed`
8. `tool.approved`
9. `tool.rejected`
10. `artifact.created`
11. `run.completed`
12. `run.failed`

#### 3. 本地工具协议

Sprint B 至少正式支持：

1. `read_file`
2. `write_file_proposal`
3. `list_files`

其中：

1. 写文件必须经过审批
2. 工具调用和最终 artifact 要可追踪
3. 后续 patch/diff 可以在 Sprint B 先预埋，不必一次做满

#### 4. 会话与结果持久化

以下数据必须能落盘：

1. 会话元数据
2. 消息记录
3. run 记录
4. artifact 记录
5. 审批动作记录

### 测试要求

至少完成以下验证：

1. Runtime 协议测试
2. ask / plan / agent 三模式测试
3. 工具审批测试
4. 产物落盘测试
5. 会话恢复测试

### 验收口径

Sprint B 结束时必须满足：

1. 本地工作区中可以稳定完成一次真实共创任务
2. 运行过程有结构化事件，而不是纯文本拼接
3. 写文件提议必须审批，审批后正确落盘
4. run、artifact、session 可持久化查看
5. 有 Sprint B 自动测试和一次提交

## Sprint C

### 目标

把远程 Shell 工作区做成真正可持续协作的远程工作容器。

### 本轮唯一核心闭环

用户登录云端后，可以稳定打开一个自己有权访问的远程 Shell 工作区，继续查看文件、编辑文本、收发消息并恢复会话上下文。

### 范围

1. 云端登录、刷新、退出、当前用户
2. 远程实例选择与工作区绑定
3. 远程文件树、文本预览、文本保存、上传下载
4. 远程会话列表、消息同步、本地索引
5. 远程日志摘要和最近结果入口
6. 权限边界与错误提示

### 本轮必须补强的问题

1. 远程消息流不能只是一次性接线
2. 远程会话、本地索引、工作区恢复要打通
3. 普通用户只能看到自己的远程资源
4. 必须明确远程侧只做信息流，不伪造本地任务步骤

### 关键实现方案

#### 1. 远程工作区绑定模型

Sprint C 必须正式使用以下字段：

1. `remote_instance_id`
2. `remote_root_path`
3. `server_origin`
4. `account_id`

这四类字段必须纳入工作区恢复逻辑。

#### 2. 远程文件与会话双索引

远程链路至少维护两类状态：

1. 云端真实状态
2. 桌面端本地索引状态

用途分别是：

1. 云端真实状态负责显示真实文件和会话
2. 本地索引负责恢复最近打开会话、交接导出和最近结果入口

#### 3. 权限与错误路径

本轮必须把以下路径做清楚：

1. 未登录
2. token 失效
3. 无实例权限
4. 文件不存在
5. 会话不存在
6. 上传失败

### 测试要求

至少完成以下验证：

1. 登录和刷新测试
2. 远程工作区绑定测试
3. 远程文件读写测试
4. 远程消息流测试
5. 权限与 403 场景测试

### 验收口径

Sprint C 结束时必须满足：

1. 远程工作区可以稳定打开和恢复
2. 远程文件和远程会话状态一致
3. 普通用户无法访问非本人远程资源
4. 远程侧保持“信息流”定位，不假装成本地任务面板
5. 有 Sprint C 自动测试和一次提交

## Sprint D

### 目标

把桌面端收口成一个可演示、可安装、可定位问题的 `1.0` 候选版本。

### 本轮唯一核心闭环

用户可以完成一次从工作区共创到结果导出、技能启用、设置诊断和安装包验证的完整桌面产品流程。

### 范围

1. 远程技能中心补强
2. 设置、诊断、版本信息、日志导出
3. onboarding、错误空状态、异常恢复
4. 交接包和结果导出收口
5. 打包、版本元信息、发布校验
6. 桌面端自动化测试体系补齐

### 本轮必须补强的问题

1. 技能中心不能只停留在管理页
2. 设置和错误提示不能只为开发者服务
3. 打包、诊断、日志、版本信息必须形成正式产品化链路
4. 必须把桌面端测试体系补起来

### 关键实现方案

#### 1. 技能中心增强

Sprint D 至少补：

1. 安装结果反馈
2. 启停状态反馈
3. 卸载反馈
4. 失败诊断信息
5. 与当前远程工作区的关联提示

#### 2. 诊断与可交付性

至少补以下系统能力：

1. 版本信息展示
2. 本地数据目录定位
3. 诊断包导出
4. 更新检查入口
5. 构建产物校验

#### 3. 测试体系

Sprint D 必须建立桌面端第一版自动化测试矩阵：

1. 核心 Renderer 测试
2. 关键 IPC 测试
3. Runtime 集成测试
4. 远程适配层测试
5. 构建和打包验证

### 测试要求

至少完成以下验证：

1. 技能中心回归测试
2. 交接导出测试
3. 设置与诊断测试
4. 打包验证
5. 桌面端回归测试汇总

### 验收口径

Sprint D 结束时必须满足：

1. 技能中心具备基础可用性，不只是静态管理页
2. 交接、诊断、版本信息、日志导出形成完整链路
3. 能产出可安装包并完成基本验证
4. 桌面端已有第一版专属自动化测试体系
5. 有 Sprint D 自动测试和一次提交

## 执行顺序

后续严格按以下顺序推进：

1. Sprint A
2. Sprint B
3. Sprint C
4. Sprint D

任何时候都不允许出现以下情况：

1. Sprint A 未验收就继续做 Runtime 深水区
2. Sprint B 未验收就继续铺远程页面
3. Sprint C 未验收就继续做产品化包装

## 当前建议

后续第一步应直接启动 `Sprint A 补强`，重点把以下三件事做实：

1. 工作区正式对象模型
2. 文件适配层统一接口
3. 文本编辑和恢复链路

只要 `Sprint A` 做扎实，后面的 `Sprint B-D` 才有稳定底座。

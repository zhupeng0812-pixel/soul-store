---
id: desktop-001
title: Soul Desktop 1.0 Sprint B Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/plans/desktop/desktop-001-local-shell-persistence-and-memory-plan-v1.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/desktop/desktop-001-analysis-by-opus4.6.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 Sprint B 计划

> 迭代定位：`Sprint B / Alpha Co-Creation`
> 目标：完成本地临时工作区、本地 Shell 工作区和本地共创闭环

## Sprint 目标

Sprint B 必须让桌面端从“文件工作台”升级到“能和智能体一起工作的桌面客户端”。

本 sprint 完成后，用户应能够：

1. 在本地工作区中发起会话
2. 选择本地或兼容模型接口
3. 让智能体读取选中的文件并生成内容
4. 看到动作步骤流和敏感操作确认
5. 将结果保存回工作区

## 范围边界

### 纳入范围

1. D10-02 智能体共创会话
2. D10-03 任务执行与可控操作
3. D10-05 本地工作区与本地 Shell MVP
4. D10-01 的结果落盘增强

### 不纳入范围

1. 云端实例与远程聊天
2. 远程日志和远程文件
3. 云端技能目录
4. 本地智能体注册为云端 `Shell`
5. 关闭应用后继续运行的本地后台任务

## 需求拆解

### B-01 工作区与本地会话模型

功能要求：

1. 一个本地工作区下支持多个本地会话
2. 每个会话至少包含：
   - `conversation_id`
   - `workspace_id`
   - `title`
   - `workspace_type`
   - `shell_binding_type`
   - `model_profile_id`
   - `context_refs`
   - `created_at / updated_at`
3. 支持重命名会话
4. 支持固定文件到当前会话上下文

关键实现方案：

1. 会话元数据保存在本地存储
2. 消息内容与任务事件分开存储，避免未来远程 Shell 工作区耦合

### B-01A 本地 Shell 注册

功能要求：

1. 支持将本地临时工作区升级为本地 Shell 工作区
2. 升级时需填写 `shell_name`、描述和基础记忆策略
3. 升级后原有文件、会话和结果不能丢失
4. 支持从本地 Shell 工作区克隆出新的本地临时工作区

关键实现方案：

1. “注册为 Shell”是工作区升级，不是新建第二个工作区
2. 本地 Shell 的记忆与配置优先本地持久化，不等待云端对象模型
3. 本地 Shell 的持久化、克隆、降级和记忆文件结构以 `desktop-001-local-shell-persistence-and-memory-plan-v1.md` 为准

### B-02 本地模型接入

功能要求：

1. 至少支持两类接入：
   - 本地模型服务
   - OpenAI 兼容接口
2. 用户可创建多个模型配置
3. 每个配置至少包含：
   - `provider_type`
   - `base_url`
   - `model_name`
   - `api_key_ref`
   - `temperature`
4. 模型连通性需要有单独的检测动作

交互要求：

1. 模型配置失败时，错误要落到当前配置项，不要只弹全局 toast
2. 未配置模型时，聊天输入区显示明确引导

### B-03 任务事件流

功能要求：

1. 本地 Runtime 必须输出结构化事件流，而不是只输出最终文本
2. 首版事件协议统一按 `run / message / tool / artifact` 四类对象命名
3. 事件至少分为：
   - `run.created`
   - `run.mode_selected`
   - `run.planning_started`
   - `run.plan_ready`
   - `message.delta`
   - `message.completed`
   - `tool.proposed`
   - `tool.approved`
   - `tool.rejected`
   - `tool.started`
   - `tool.completed`
   - `tool.failed`
   - `artifact.created`
   - `run.completed`
   - `run.failed`
4. Renderer 根据事件流驱动右侧任务面板和消息区状态
5. 对写文件、删除文件、覆盖文件动作，必须先产生 `tool.proposed`

关键实现方案：

1. 统一本地 Runtime 事件协议，作为前端主协议；Sprint C 的远程消息仅映射其子集
2. `1.0` 不做真正检查点恢复，只保留任务上下文、错误原因和最近结果
3. 本地任务可视化是 `1.0` 的主闭环，不以远程服务端是否输出结构化步骤事件为前提

### B-04 文件写入与结果落盘

功能要求：

1. 智能体产物需支持“保存为新文件”和“覆盖已有文件”两种操作
2. 覆盖已有文件前必须展示差异摘要或变更说明
3. 支持将单次会话结果归档到 `outputs/` 子目录
4. 保存后，文件树和预览区自动刷新

### B-05 本地工作区安全边界

功能要求：

1. 首次授权本地工作区目录时，要明确告知可访问范围
2. 本地 Runtime 默认只有当前工作区访问权
3. 外部网络访问、本地 MCP 和自定义工具能力先默认关闭；`1.0.0` 不接入本地 MCP 执行链路
4. 危险动作必须由用户确认

## 客户端内协议

Sprint B 重点定义 `Renderer <-> Local Runtime` 协议。

### 请求类协议

| 协议名 | 请求内容 | 说明 |
| --- | --- | --- |
| `runtime.session.create` | `workspace_id + model_profile_id + title` | 创建本地会话 |
| `runtime.run.start` | `session_id + mode + message + context_refs` | 发起 ask / plan / agent 执行 |
| `runtime.tool.respond` | `run_id + tool_call_id + approve/reject + extra_args` | 响应待确认工具动作 |
| `runtime.run.cancel` | `run_id` | 取消当前执行 |
| `runtime.model.test` | 模型配置 | 测试连通性 |

### 事件类协议

| 事件名 | 关键字段 | 用途 |
| --- | --- | --- |
| `session.updated` | `session_id` | 会话元数据变更 |
| `run.created` | `run_id + mode` | 执行已创建 |
| `run.plan_ready` | `run_id + plan_summary` | Plan 结果就绪 |
| `message.delta` | `run_id + text` | 流式输出 |
| `tool.proposed` | `run_id + tool_call_id + summary + target` | 等待用户确认 |
| `tool.started` | `run_id + tool_call_id + progress` | 执行中 |
| `tool.completed` | `run_id + tool_call_id + result` | 完成 |
| `tool.failed` | `run_id + tool_call_id + error` | 失败 |
| `artifact.created` | `run_id + artifact_refs` | 新产物生成 |
| `run.completed` | `run_id + artifact_refs` | 任务结束 |

## 前后端协议

Sprint B 默认不依赖 `soulstore-core` 完成本地共创闭环。若用户已登录，仅允许做以下轻联动：

1. 读取当前用户信息用于设置页展示
2. 保持 access token 刷新能力

说明：

1. 本地临时工作区和本地 Shell 工作区闭环不等待云端 API 扩展
2. 会话摘要、固定消息、任务标签均由客户端本地实现

## 关键交互流

### 本地工作区共创主路径

1. 用户打开工作区
2. 选择一个模型配置
3. 把文件拖入会话上下文
4. 输入任务目标
5. Runtime 返回流式消息和动作提议
6. 用户确认写文件
7. 结果保存到 `outputs/` 或指定位置

### 文件覆盖确认

1. 智能体提出覆盖某文件
2. 任务面板显示目标路径、摘要和影响范围
3. 用户选择确认、另存为或取消
4. 确认后执行写入并刷新预览

## 关键实现方案

1. 本地 Runtime 独立进程化，避免模型调用阻塞 UI
2. 事件流优先于结果式接口，桌面端 UI 只认统一事件，不直接认模型返回
3. 本地工具边界先收窄到工作区文件读写，不提前打开系统级操作
4. 本地长任务不做后台 daemon，只做状态恢复和结果恢复
5. 本地 Shell 先作为本地持久化身份实现，不提前耦合云端注册链路
6. 本地任务执行区是 `1.0` 唯一需要完整步骤可视化的实现，不把远程消息流强拉成同等协议能力

## Exit Criteria

Sprint B 结束时必须满足：

1. 本地临时工作区可直接使用
2. 用户可在本地工作区完成聊天、读取文件、生成结果、写回文件
3. 支持将临时工作区升级为本地 Shell 工作区
4. 写入和覆盖动作有确认边界
5. 本地会话和结果可在重启后恢复

## 上游依赖与风险

1. 本地 Runtime 若能力边界失控，会直接拖累 1.0 范围
2. 模型配置若没有检测与错误分层，非程序员用户无法排障
3. 若事件流协议设计不稳，Sprint C 远程 Shell 工作区会重复重构消息区

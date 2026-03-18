---
id: desktop-001
title: Soul Desktop 1.0 Sprint D Plan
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
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 Sprint D 计划

> 迭代定位：`Sprint D / Beta Productization`
> 目标：完成技能中心、交接导出、安全审计和产品化收口

## Sprint 目标

Sprint D 关注的是“能否把前面三轮能力收成一个可交付产品”，而不是继续扩系统边界。

本 sprint 完成后，用户应能够：

1. 浏览和启用云端技能
2. 输出可交接的成果包
3. 获得可理解的安全与权限反馈
4. 导出诊断信息并完成版本更新

## 范围边界

### 纳入范围

1. D10-06 技能与 MCP 管理的云端部分
2. D10-08 协作交接与结果沉淀
3. D10-09 安全、权限、审计的产品化收口
4. D10-10 更新、诊断、onboarding 收口

### 不纳入范围

1. 企业策略云端配置 API
2. 多人协作权限模型
3. 本地智能体注册为云端实例
4. 技能市场商业化
5. 本地 MCP 执行链路
6. `PDF` 交接包导出

## 需求拆解

### D-01 技能中心

功能要求：

1. 展示官方技能、组织技能和当前远程实例已安装技能
2. 技能卡片需展示：
   - 名称
   - 描述
   - 状态
   - 版本
   - 依赖要求
   - 风险级别
3. 支持安装、卸载、启用、禁用远程实例技能
4. 对依赖不满足的技能，给出明确原因

前后端协议：

| 能力 | API | 说明 |
| --- | --- | --- |
| 技能目录 | `GET /skills` | 非 admin 仅看到 approved |
| 技能详情 | `GET /skills/{id}` | 展示详情 |
| 已安装技能 | `GET /instances/{instance_id}/skills` | 远程实例当前技能 |
| 安装技能 | `POST /instances/{instance_id}/skills` | 安装到实例 |
| 卸载技能 | `DELETE /instances/{instance_id}/skills/{skill_id}` | 卸载 |
| 启停与配置 | `PATCH /instances/{instance_id}/skills/{skill_id}` | 启用、禁用、配置 |

关键实现方案：

1. 技能中心优先服务远程实例，不在 `1.0.0` 硬做完整本地 MCP 市场
2. 对非技术用户，技能不是“脚本”，而是“能力卡片”
3. 技能依赖检查结果必须前置显示，不要等安装失败才暴露

### D-02 交接包与结果沉淀

功能要求：

1. 支持从当前会话导出交接包
2. 交接包至少包含：
   - 任务摘要
   - 会话节选
   - 关键文件清单
   - 结果产物清单
   - 下一步建议
3. 支持导出为 `Markdown + 文件夹`
4. 在远程 Shell 工作区下可选择把摘要或结果回写到远程工作区

关键实现方案：

1. `1.0` 交接包先做本地文件结构，不要求平台新增专门对象模型
2. 交接包摘要优先由客户端本地生成
3. 远程回写只复用现有远程文件 API

### D-03 安全、权限与审计收口

功能要求：

1. 所有权限错误统一转换成用户可理解的提示
2. 区分本地权限和云端权限：
   - 本地权限：目录、工具、网络访问
   - 云端权限：实例、文件、会话、技能
3. 导出诊断信息时默认脱敏 token、密钥、个人隐私
4. 敏感动作需在界面上保留明确记录

关键实现方案：

1. 做统一的错误码映射表，而不是每个页面自行翻译
2. 做统一的“动作记录面板”，显示最近敏感动作和处理结果
3. 企业策略云端下发不进 `1.0.0`，先使用内置默认策略

### D-04 更新、诊断与 onboarding 收口

功能要求：

1. 提供版本检查和更新提示
2. 提供诊断信息导出
3. 补完整新用户 onboarding
4. 对常见错误给出自助排障指引

交互要求：

1. 更新提示不能在任务执行过程中强制打断
2. 诊断导出入口放在设置页和错误态页面双入口
3. onboarding 应同时覆盖本地临时工作区、本地 Shell 工作区和远程 Shell 工作区

## 前后端协议

Sprint D 使用的云端协议主要集中在技能与远程文件：

1. 技能目录和实例技能 API
2. 远程文件 API 用于结果回写
3. 不引入新的桌面专属平台 API 作为 `1.0.0` 阻塞项

## 关键交互流

### 技能安装

1. 用户进入技能中心
2. 浏览技能卡片
3. 选择实例
4. 查看依赖检查结果
5. 安装并启用技能
6. 返回实例页看到技能已可用

### 导出交接包

1. 用户在会话页点击导出
2. 选择导出范围
3. 生成任务摘要
4. 复制关键产物
5. 导出到指定目录

### 权限不足

1. 用户尝试访问无权限实例或技能动作
2. 客户端识别 `403/404/503`
3. 显示清晰提示和建议动作

## 关键实现方案

1. 交接包结构标准化，便于未来升级为云端共享对象
2. 技能中心采用“目录页 + 实例安装页”的双层结构，不和聊天页混写
3. 更新、日志、诊断放在设置和错误态双入口，降低排障成本

## Exit Criteria

Sprint D 结束时必须满足：

1. 技能中心可浏览并安装远程实例技能
2. 用户可导出可读、可交接的成果包
3. 更新提示、诊断导出、onboarding 完整可用
4. 权限和异常提示口径统一

## 上游依赖与风险

1. 技能依赖校验若信息不完整，桌面端无法做清晰提示
2. 若交接包结构不稳定，后续共享模型难以复用
3. 如果更新和诊断最后才补，会拖累整个 1.0 收尾

---
id: desktop-001
title: Soul Desktop 1.0 Delivery Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/desktop/desktop-001-analysis-by-opus4.6.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md
  - docs/helps/documentation-process-spec.md
---

# Soul Desktop 1.0 需求拆解与 Sprint 规划

> 版本定位：`Soul Desktop 1.0.x`
> 文档角色：将 `desktop-001` 主需求拆成可执行的多 sprint 计划
> 说明：本文以需求拆解为主，不进入具体代码实现

## 目标

本计划文档解决四个问题：

1. 将过大的 `P0` 范围拆成 4 个可执行 sprint
2. 明确桌面端的协议边界：`Renderer / Main / Local Runtime / soulstore-core`
3. 列出可复用 API、需要扩展的能力和应延期的需求
4. 给出各 sprint 的交互闭环和关键实现方案，便于后续继续拆任务

交互基线以 [desktop-001-soul-desktop-interaction-plan-v1.md](./desktop-001-soul-desktop-interaction-plan-v1.md) 为准，尤其是“工作区 = 智能体容器”“远程实例 = 远程 Shell 工作区”“不做应用级本地/远程模式切换”这三条。

## 规划基线

为保证 sprint 可拆分，本文采用以下基线假设：

1. 桌面壳以 `Electron + Vue 3` 作为当前规划基线
2. 远程 Shell 工作区统一走 `Desktop -> soulstore-core API -> soul-agent sidecar`，`1.0` 不做桌面端直连 sidecar
3. 本地工作区采用“本地独立 Runtime 进程”方案，不将 Agent 逻辑直接塞入 Renderer
4. 本地长任务在 `1.0` 不要求关闭应用后继续运行；远程长任务由云端实例承载
5. 企业策略下发、桌面专属配置同步、多人实时协作均不作为 `1.0.0` 阻塞项

## 交付批次

`Soul Desktop 1.0` 按两批四个 sprint 推进。

| 批次 | Sprint | 定位 | 主要目标 |
| --- | --- | --- | --- |
| Batch 1 | Sprint A | Alpha 基础壳 | 建立桌面应用壳、工作区、文件、设置、安装恢复闭环 |
| Batch 1 | Sprint B | Alpha 共创闭环 | 完成本地临时工作区、本地 Shell 工作区与本地会话闭环 |
| Batch 2 | Sprint C | Beta 云端集成 | 接入登录、远程 Shell 工作区、远程文件、远程聊天与权限边界 |
| Batch 2 | Sprint D | Beta 产品化 | 接入技能中心、交接导出、安全审计、更新与诊断收口 |

## 模块与 Sprint 映射

| 需求模块 | Sprint A | Sprint B | Sprint C | Sprint D |
| --- | --- | --- | --- | --- |
| D10-01 工作区与文件管理 | 主实现 | 增强 | 远程工作区接入 | 收口 |
| D10-02 智能体共创会话 | 会话壳与草稿 | 主实现 | 远程会话接入 | 收口 |
| D10-03 任务执行与可控操作 | 交互预埋 | 主实现 | 远程任务映射 | 收口 |
| D10-04 远程协作模式 | 预留入口 | 不做 | 主实现 | 收口 |
| D10-05 本地工作区与本地 Shell | 配置壳 | 主实现 | 不做 | 收口 |
| D10-06 技能与 MCP | 入口占位 | 本地能力模型 | 远程数据接线 | 主实现 |
| D10-07 账号与设置 | 主实现 | 增强 | 云端联动 | 收口 |
| D10-08 协作交接 | 不做 | 本地导出基础 | 云端结果回写 | 主实现 |
| D10-09 安全与审计 | 本地权限基线 | 本地动作确认 | 云端权限复用 | 主实现 |
| D10-10 打包与交付 | 主实现 | 增强 | 增强 | 主实现 |

## 系统分层

`Soul Desktop 1.0` 按四层拆分：

1. `Renderer`
   - Vue 前端工作台
   - 负责界面、交互、状态展示、任务面板、文件预览
2. `Main Process`
   - Electron 主进程
   - 负责系统文件对话框、窗口生命周期、安全存储、更新、系统集成
3. `Local Runtime`
   - 本地智能体运行时
   - 负责本地模型调用、工具执行、事件流、任务状态
4. `Cloud Adapter`
   - 与 `soulstore-core` 的 API 客户端层
   - 负责鉴权、刷新 token、远程文件、聊天、实例、技能、用户信息

## 协议边界

### 客户端内协议

桌面端内部至少需要三类协议：

1. `Renderer <-> Main`
   - 工作区打开、最近记录、系统对话框、安全存储、更新、日志导出
2. `Renderer <-> Local Runtime`
   - 本地聊天请求、任务事件流、文件工具调用、模型状态
3. `Main <-> Local Runtime`
   - Runtime 生命周期、异常恢复、端口协商、环境校验

### 云端协议

桌面端与 `soulstore-core` 之间的协议以 HTTP + SSE 为主：

1. HTTP：登录、实例列表、文件读写、技能目录、用户资料
2. SSE：远程聊天流式返回
3. 认证：`JWT access token + refresh token`
4. 权限：完全复用服务端组织边界和资源归属规则

## 平台 API 依赖与缺口

### 可直接复用的 API

| 能力 | 现有 API | 1.0 使用方式 | 主要用途 |
| --- | --- | --- | --- |
| 登录与刷新 | `POST /auth/login` `POST /auth/refresh` `GET /auth/me` | 直接复用 | 云端登录、会话恢复、当前用户信息 |
| 个人信息 | `GET /users/me` `PATCH /users/me` | 直接复用 | 个人资料与基础设置 |
| 实例列表与详情 | `GET /shells/openclaw/list` `GET /shells/openclaw/{id}` | 直接复用 | 远程 Shell 工作区选择与详情展示 |
| 实例日志 | `GET /shells/openclaw/{id}/logs` | 直接复用 | 远程 Shell 工作区日志摘要 |
| 远程文件 | `GET/PUT/POST/PATCH/DELETE /openclaw/{instance_id}/files...` | 直接复用 | 列目录、读文件、写文件、建目录、移动、删除 |
| 聊天 | `POST /chat/send` `GET /chat/stream` `GET /chat/messages` `GET /chat/sessions` | 直接复用 | 远程会话与流式消息 |
| 会话标题 | `PATCH /chat/sessions/{session_key}` | 直接复用 | 远程会话重命名 |
| 技能目录 | `GET /skills` `GET /skills/{id}` | 直接复用 | 云端技能浏览 |
| 实例技能 | `GET/POST/PATCH/DELETE /instances/{instance_id}/skills...` | 直接复用 | 给远程 Shell 工作区对应实例安装或开关技能 |

### 需要客户端本地实现的能力

以下能力 `1.0` 不要求平台先补 API，应先在桌面端本地落地：

1. 工作区元数据：最近工作区、固定状态、资料区与输出区映射
2. 会话固定消息、任务摘要、阶段总结
3. 本地导出交接包
4. 本地工作区的模型配置、任务历史和结果恢复
5. 本地能力授权记录

### 需要扩展但不阻塞 1.0.0 的能力

| 能力 | 当前状态 | 建议处理 |
| --- | --- | --- |
| 企业策略下发 | 平台暂无桌面端策略 API | `1.0.0` 先用本地默认策略，`1.0.1+` 再补 |
| 桌面端云同步偏好 | 暂无独立 API | `1.0` 本地存储，后续如有需要再新建 |
| 会话摘要服务端化 | 当前无专门摘要 API | `1.0` 客户端本地生成 |
| 交接包云端对象模型 | 当前无专门对象 | `1.0` 先做本地导出，云端回写只复用现有文件与会话 |
| 远程任务结构化事件 | 当前远程聊天主要是消息流 | `1.0` 先做桌面端映射层，不阻塞聊天闭环 |

## 统一交互约束

所有 sprint 共享以下交互原则：

1. 左侧是工作对象，右侧是智能体，不反过来
2. 每次涉及写文件、批量修改、远程执行时，必须有确认层
3. 会话中区分三类信息：
   - 对话内容
   - 可执行动作
   - 可保存结果
4. 错误提示要区分：
   - 权限不足
   - 网络异常
   - 远程 Shell 工作区离线
   - 本地 Runtime 异常
5. 普通用户在远程 Shell 工作区下只能看到自己有权限访问的实例、会话和文件

## Sprint 交付概览

### Sprint A

目标：

- 完成桌面壳、工作区、本地文件、设置与安装恢复闭环

关键交付：

1. 桌面应用框架
2. 工作区与文件树
3. 文件预览与保存
4. 设置页与安全存储
5. 最近工作恢复

详细文档：`desktop-001-soul-desktop-1-0-plan-sprint-a.md`

### Sprint B

目标：

- 完成本地工作区闭环和本地 Shell MVP

关键交付：

1. 本地聊天会话
2. 任务步骤流与动作确认
3. 本地模型接入
4. 结果落盘与会话恢复

详细文档：`desktop-001-soul-desktop-1-0-plan-sprint-b.md`

### Sprint C

目标：

- 打通云端登录、远程 Shell 工作区、远程文件、远程聊天

关键交付：

1. JWT 登录与刷新
2. 远程 Shell 工作区列表与详情
3. 远程文件访问适配
4. 远程会话与 SSE 消息流
5. 权限与异常边界

详细文档：`desktop-001-soul-desktop-1-0-plan-sprint-c.md`

### Sprint D

目标：

- 完成技能中心、交接导出、安全审计和产品化收口

关键交付：

1. 云端技能目录与实例技能
2. 本地与云端交接包
3. 日志、更新、诊断
4. 安全策略与审计收口

详细文档：`desktop-001-soul-desktop-1-0-plan-sprint-d.md`

## 当前明确延期项

以下内容不进入 `Soul Desktop 1.0.0`：

1. 多人实时协同编辑
2. 企业策略云端可配置下发
3. 本地智能体注册成云端 `Shell` 的完整生命周期
4. `docx / xlsx / pptx` 的深度编辑器
5. 桌面端专属商业化插件市场

## 进入开发前需要锁定的决策

1. `Electron` 是否作为正式技术基线冻结
2. 本地 Runtime 是否复用现有 Python Agent 能力
3. `docx / xlsx / pptx` 在 `1.0.0` 的最小预览策略
4. 客户端日志、崩溃上报和自动更新的分发方案

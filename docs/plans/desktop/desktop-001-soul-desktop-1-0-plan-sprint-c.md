---
id: desktop-001
title: Soul Desktop 1.0 Sprint C Plan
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
# Soul Desktop 1.0 Sprint C 计划

> 迭代定位：`Sprint C / Beta Cloud Integration`
> 目标：打通云端登录、远程 Shell 工作区、远程文件和远程聊天

## Sprint 目标

Sprint C 要解决的是“桌面端如何成为 `soulstore-core` 的正式客户端”，而不是只做本地 AI 工具。

本 sprint 完成后，用户应能够：

1. 登录云端账号并保持会话
2. 看到自己有权限的远程 Shell 工作区
3. 浏览远程工作区文件
4. 上传本地资料到远程工作区
5. 在远程 Shell 工作区中聊天并消费 SSE 流
6. 看到明确的连接状态、最近结果入口与日志摘要
7. 在权限不足、实例离线、文件访问失败时得到明确反馈

## 范围边界

### 纳入范围

1. D10-04 远程智能体协作模式
2. D10-07 的云端登录与会话恢复
3. D10-09 的云端权限边界
4. D10-01 的远程工作区接入
5. D10-02 的远程会话接入

### 不纳入范围

1. 技能中心正式交付
2. 企业策略下发
3. 多人协作
4. 本地智能体注册为云端 `Shell`
5. 远程完整步骤流回放与远程审批流

## 需求拆解

### C-01 云端登录与 token 生命周期

功能要求：

1. 支持用户名密码登录
2. 支持 refresh token 自动续期
3. 支持退出登录并清理本地 token
4. 支持展示当前用户、组织、权限摘要

前后端协议：

| 能力 | API | 说明 |
| --- | --- | --- |
| 登录 | `POST /auth/login` | 获取 access token 和 refresh token |
| 刷新 | `POST /auth/refresh` | 自动续期 |
| 当前用户 | `GET /auth/me` | 登录态校验 |
| 资料 | `GET /users/me` | 资料页展示 |

关键实现方案：

1. 所有 token 只进入安全存储
2. API 客户端层统一处理 `401`，避免页面各自刷新 token

### C-02 远程 Shell 工作区列表与进入

功能要求：

1. `Workspaces` 页中的远程 Shell 工作区分组展示当前用户可见实例
2. 支持查看实例名称、状态、最近活动、基础说明
3. 支持进入实例详情并打开远程 Shell 工作区
4. 普通用户不得看到自己无权访问的实例

前后端协议：

| 能力 | API | 说明 |
| --- | --- | --- |
| 实例列表 | `GET /shells/openclaw/list` | 受组织和 owner scope 控制 |
| 实例详情 | `GET /shells/openclaw/{id}` | 获取实例详情 |
| 实例日志 | `GET /shells/openclaw/{id}/logs` | 展示日志摘要 |

交互要求：

1. 若实例 bridge 离线，应在远程 Shell 工作区卡片层就显示不可用
2. 若用户尝试进入无权限实例，应跳转为明确错误页，不做空白页

### C-03 远程工作区文件适配

功能要求：

1. 远程 Shell 工作区复用 Sprint A 的工作区 UI，不重新设计另一套文件页
2. 支持远程目录浏览、文件读取、文件写入、目录创建、重命名、删除
3. 支持本地文件上传到远程工作区
4. 支持远程文件下载到本地工作区

前后端协议：

| 能力 | API | 说明 |
| --- | --- | --- |
| 列目录/读文件 | `GET /openclaw/{instance_id}/files` | 可带 `path`、`stat`、`download` |
| 写文件 | `PUT /openclaw/{instance_id}/files/{path}` | 文件内容写入 |
| 建目录 | `POST /openclaw/{instance_id}/files/{path}` | 创建目录 |
| 改名/移动 | `PATCH /openclaw/{instance_id}/files/{path}` | body 中传 `new_path` |
| 删除 | `DELETE /openclaw/{instance_id}/files/{path}` | 删除文件或目录 |

关键实现方案：

1. 远程工作区不直连 sidecar，统一经 `soulstore-core` 代理
2. 本地工作区适配器和远程工作区适配器使用统一接口
3. 上传先写远程文件，再回填到会话附件列表

### C-04 远程聊天与消息流

功能要求：

1. 支持远程会话列表、会话历史、发送消息、流式回复
2. 支持上传附件后作为远程会话附件发送
3. 支持重命名远程会话
4. 远程消息区 UI 复用 Sprint B 的消息容器和运行状态区域
5. `1.0.0` 只要求展示消息流、连接状态、错误上下文、最近结果入口，不要求服务端输出本地等价的 `tool.*` 事件

前后端协议：

| 能力 | API | 说明 |
| --- | --- | --- |
| 发送消息 | `POST /chat/send` | 需传 `instance_id`、`message`、`session_key`、`attachments` |
| 流式消息 | `GET /chat/stream` | SSE，按 `instance_id + session_key` 建立 |
| 消息历史 | `GET /chat/messages` | 拉取会话消息 |
| 会话列表 | `GET /chat/sessions` | 实例维度分页 |
| 改标题 | `PATCH /chat/sessions/{session_key}` | 会话命名 |
| 删除会话 | `DELETE /chat/sessions/{session_key}` | 可选入口 |

协议约束：

1. 远程附件 `path` 必须是远程工作区相对路径
2. 远程聊天流优先消费 SSE 原始事件，再映射到桌面端消息流 UI
3. `1.0` 不要求服务端输出完整任务步骤事件，桌面端只对消息、错误、连接状态、最近结果入口做统一映射
4. 远程 UI 不伪造本地 `tool.proposed / tool.completed` 等细粒度步骤事件

### C-05 权限与异常边界

功能要求：

1. 普通用户只能看见服务端返回的可见实例和会话
2. 403 与 404 要分别处理：
   - 403：已知资源但权限不足
   - 404：资源不存在或不可见
3. 503 需明确提示“实例离线或桥接未连接”
4. 登录过期时自动刷新，失败后回登录页

## 前后端协议汇总

Sprint C 重点是桌面端与 `soulstore-core` 的正式协议收口。

### 协议约束

1. 所有远程 API 必须统一带 access token
2. 所有分页请求统一支持 `limit / offset`
3. 文件类错误不得只展示原始 HTML 或代理错误文本，应在客户端转换成可理解提示
4. 实例列表、详情、聊天、文件必须共享同一账号状态

## 关键交互流

### 远程 Shell 工作区打开主路径

1. 用户登录
2. 获取 `/auth/me`
3. 在 `Workspaces` 页加载远程 Shell 工作区分组
4. 选择实例
5. 拉取远程工作区根目录
6. 加载会话列表
7. 进入远程 Shell 工作区页

### 远程附件发送

1. 用户选择本地文件
2. 桌面端上传到远程工作区
3. 获取远程相对路径
4. 调用 `POST /chat/send`
5. 建立或复用 `GET /chat/stream`

### 实例离线

1. 请求聊天或文件 API
2. 若返回 `503`
3. 在远程 Shell 工作区页面显示“实例离线，稍后重试或联系管理员”
4. 保留当前输入与会话上下文

## 关键实现方案

1. 做统一 `Cloud Adapter` 层，屏蔽 token 刷新、错误码转换、SSE 管理
2. 做统一“远程工作区适配器”，让 UI 不感知底层是本地路径还是远程 API
3. 远程聊天不单独做新页面，直接复用 Sprint B 的会话容器，但只消费远程可得的信息流子集
4. `1.0` 远程 Shell 工作区只使用平台现有 API，不额外要求 sidecar 暴露外网接口

## Exit Criteria

Sprint C 结束时必须满足：

1. 用户可登录云端并保持会话
2. 用户可看到自己有权限的远程 Shell 工作区
3. 用户可浏览远程工作区并上传下载文件
4. 用户可在远程 Shell 工作区中聊天并稳定接收 SSE 消息
5. 用户可看到连接状态、最近结果入口和日志摘要
6. 权限不足、实例离线、token 过期等异常有清晰反馈

## 上游依赖与风险

1. `soulstore-core` 的远程文件代理性能会直接影响桌面体验
2. 若 SSE 在桌面端断线重连策略不稳，聊天体验会明显抖动
3. 如果服务端错误码语义不稳定，客户端会难以做好异常分层

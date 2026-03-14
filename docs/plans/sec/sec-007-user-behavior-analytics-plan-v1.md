---
id: sec-007
title: User Behavior Analytics Plan
type: plan
status: deferred
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-007-user-behavior-analytics-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md
  - docs/summary/release-1.0-status-summary-20260307.md
---

# 用户行为统计与使用信息采集实施计划

> 当前排期：`post-1.0.x`
> 状态说明：本计划已冻结为延期方案，不进入当前 `1.0.x` 迭代开发

> 目标：在不破坏现有业务链路的前提下，建立 SoulStore 的统一用户行为统计体系，并优先覆盖登录、访问、内容生产、部署、聊天、Playground 与 Token 使用。

## 0. 排期结论

本计划明确延期到 `1.0.x` 之后执行。

当前约束：

1. 不纳入当前 `1.0.x` 主线开发
2. 当前只保留需求与实施方案，作为后续版本输入
3. 待 `1.0.x` 主线收口后，再决定进入 `Release 1.1` 还是独立运营治理 Track

## 1. 计划结论

本次实施不建议“一步到位”做成全埋点平台，而是拆成三层：

1. 复用现有业务数据做基础统计
2. 在关键业务动作上补统一行为事件采集
3. 再建设管理员分析 API 和后台视图

这样做的原因很直接：

1. 当前项目已经有 `TokenUsage`、`ChatSession / ChatMessage / AgentRun`、`ModelTestSession / ModelTestMessage`、`DeployLog`、`SoulSyncEvent`
2. 如果从零开始做前端全埋点，会重复建设，且短期很难保证口径稳定
3. 先复用后补齐，能更快拿到首批 DAU、模块活跃度、部署成功率、Chat 活跃度、Playground 使用率

## 2. 现有数据资产梳理

### 2.1 可直接复用的数据源

当前可直接作为统计基础的表或能力：

1. `token_usages`
   - 已能按用户、实例、模型统计 Token 消耗
2. `chat_sessions`
   - 已能反映聊天会话创建和会话归属
3. `chat_messages`
   - 已能反映用户消息量、附件发送情况和聊天活跃度
4. `agent_runs`
   - 已能反映回复成功率、耗时、消息数与 usage
5. `model_test_sessions`
   - 已能反映 Playground 会话创建和用户归属
6. `model_test_messages`
   - 已能反映 Playground 消息、输入输出 Token、首 Token 时延、总时延、错误和成本
7. `deploy_logs`
   - 已能反映实例部署行为和执行结果
8. `soul_sync_events`
   - 已能反映灵魂同步活动
9. `dashboard/stats`
   - 已有面向管理首页的汇总口径，可复用部分聚合逻辑

### 2.2 现有数据不足的地方

当前无法统一回答的行为问题：

1. 登录成功率与失败率
2. 钉钉登录、刷新、登出等身份行为
3. 页面访问和模块访问量
4. 灵魂、模板、技能、OpenClaw 配置修改这类 CRUD 行为的统一统计
5. 管理后台治理动作的统一统计
6. 各行为的统一 `event_name / module / result_status / metadata` 模型

## 3. 总体架构

### 3.1 数据层分层

建议采用“两类数据、两类口径”：

1. 事实型业务数据
   - 继续沿用现有业务表
   - 适合做 Chat、Playground、Token、Deploy 等结果统计
2. 通用行为事件数据
   - 新增统一事件表
   - 适合做登录、访问、CRUD、后台操作、失败率、漏斗分析

### 3.2 推荐事件表

新增统一行为事件表，暂定命名：

1. `user_behavior_events`

首版字段建议：

1. `id`
2. `occurred_at`
3. `event_name`
4. `event_category`
5. `source`
6. `module`
7. `user_id`
8. `org_id`
9. `department_ids_snapshot`
10. `user_type`
11. `resource_type`
12. `resource_id`
13. `result_status`
14. `duration_ms`
15. `request_id`
16. `session_key`
17. `instance_id`
18. `metadata_json`

### 3.3 事件写入方式

首版建议以后端服务写入为主，前端埋点为辅。

原因：

1. 后端更靠近真实业务结果，能拿到 success / failed / rejected
2. 后端能拿到用户、组织、资源 ID、耗时等可信字段
3. 前端只适合补“页面访问”这类服务端天然拿不到的信息

## 4. 实施范围

### 4.1 P0 首批交付范围

首批只覆盖最有价值的行为：

1. 登录与身份行为
2. 页面访问与模块访问
3. 灵魂 / 模板 / 技能的创建和更新
4. OpenClaw 创建 / 更新 / 部署 / 停止 / 重启
5. Chat 会话 / 消息 / 回复结果
6. Playground 会话 / 消息 / 返回结果
7. Token 用量按用户 / 实例 / 模型聚合

### 4.2 P1 第二批交付范围

第二批再补：

1. 渠道配置与 `openclaw.json` 编辑行为
2. SSH 测试与命令执行统计
3. Shell / OpenClaw 文件管理行为
4. 组织、部门、角色、API Key 等后台治理行为
5. 页面停留时长与简单转化漏斗

## 5. 后端实施

### 5.1 Schema 与模型

新增内容：

1. `BehaviorEvent` SQLAlchemy Model
2. `BehaviorEventCreate` / `BehaviorEventListResponse`
3. `BehaviorSummaryResponse`
4. `BehaviorModuleSummaryResponse`
5. `BehaviorTrendResponse`

### 5.2 行为写入服务

新增行为统计服务，建议文件：

1. `app/services/behavior_analytics_service.py`

提供能力：

1. `record_event(...)`
2. `record_page_view(...)`
3. `record_login_result(...)`
4. `record_resource_action(...)`
5. `record_chat_result(...)`
6. `record_playground_result(...)`

要求：

1. 调用方式要轻量
2. 默认不抛异常阻塞主业务
3. 对敏感字段统一脱敏
4. 统一补全 `user_id / org_id / department_ids_snapshot / user_type`

### 5.3 业务接入点

首批接入建议如下。

#### Auth

在以下位置接入：

1. `POST /auth/login`
2. `POST /auth/refresh`
3. `POST /auth/dingtalk`
4. `POST /auth/logout`
5. `POST /auth/dingtalk/bind`
6. `DELETE /auth/dingtalk/bind`
7. `/users/me` 资料修改
8. `/users/me/password` 修改密码

#### Souls / Templates / Skills

在以下 API 接入：

1. `POST /souls`
2. `PATCH /souls/{id}`
3. `DELETE /souls/{id}`
4. `POST /souls/import`
5. `POST /souls/{id}/export`
6. `POST /souls/{id}/save-as-template`
7. `POST /templates`
8. `PATCH /templates/{id}`
9. `DELETE /templates/{id}`
10. `POST /templates/{id}/fork`
11. `POST /skills`
12. `PUT /skills/{id}`
13. `DELETE /skills/{id}`
14. `POST /skills/{id}/submit-review`
15. `POST /skills/{id}/review`
16. `POST /skills/{id}/deprecate`
17. `POST /skills/{id}/restore`

#### OpenClaw / Shell / ECS

在以下 API 接入：

1. `POST /shells`
2. `PUT /shells/{id}`
3. `DELETE /shells/{id}`
4. `POST /shells/openclaw`
5. `PUT /shells/openclaw/{id}`
6. `PATCH /shells/openclaw/{id}`
7. `POST /shells/openclaw/{id}/deploy`
8. `POST /shells/openclaw/{id}/stop`
9. `POST /shells/openclaw/{id}/restart`
10. `PUT /shells/openclaw/{id}/channels`
11. `PUT /shells/openclaw/{id}/openclaw-config`
12. `POST /ecs`
13. `PUT /ecs/{id}`
14. `DELETE /ecs/{id}`
15. `POST /ecs/{id}/ssh/test`
16. `POST /ecs/{id}/ssh/exec`

#### Chat

首批不建议单纯依赖事件表统计聊天，而是“事实表 + 事件表”双轨：

1. `chat_sessions` 统计会话数
2. `chat_messages` 统计用户消息数、附件次数
3. `agent_runs` 统计成功率和耗时
4. `user_behavior_events` 额外记录：
   - 发送消息动作
   - 实例离线导致的发送失败
   - 删除会话
   - 修改标题

#### Playground

首批继续复用：

1. `model_test_sessions`
2. `model_test_messages`

并补行为事件：

1. 创建会话
2. 删除会话
3. 发送消息
4. 返回成功 / 失败

### 5.4 聚合 API

新增管理员统计 API，建议前缀：

1. `/api/v1/behavior-analytics/overview`
2. `/api/v1/behavior-analytics/trends`
3. `/api/v1/behavior-analytics/modules`
4. `/api/v1/behavior-analytics/login`
5. `/api/v1/behavior-analytics/content`
6. `/api/v1/behavior-analytics/deployments`
7. `/api/v1/behavior-analytics/chat`
8. `/api/v1/behavior-analytics/playground`

聚合维度要求：

1. `days`
2. `org_id`
3. `department_id`
4. `user_id`
5. `module`
6. `resource_type`

### 5.5 权限

沿用 sec 权限约束：

1. 普通管理员仅可看本组织
2. 超级管理员可跨组织
3. 普通用户默认无行为统计访问权限

## 6. 前端实施

### 6.1 页面访问采集

前端只做轻量页面访问事件。

接入点：

1. `router.afterEach`

记录内容：

1. `route_name`
2. `route_path`
3. `module`
4. `referrer_route`
5. `source=web`

首版不要求：

1. 所有按钮点击事件
2. 精细停留时长
3. 完整页面曝光链路

### 6.2 管理端视图

建议新增独立管理页面：

1. `/monitoring/behavior`

页面分为四块：

1. 总览卡片
   - DAU
   - 登录成功率
   - 模块访问数
   - OpenClaw 部署成功率
2. 趋势图
   - 登录趋势
   - Chat 活跃趋势
   - Playground 使用趋势
3. 排行榜
   - 活跃组织
   - 活跃部门
   - 活跃用户
   - 高频模块
   - 高频模型
4. 明细表
   - 行为事件明细
   - 支持按用户、组织、模块、事件名筛选

### 6.3 与现有页面整合

首版建议尽量复用：

1. 现有 `TokenUsageView`
2. 现有 `DashboardView`
3. 现有监控卡片样式

策略：

1. `Dashboard` 继续保留“概览”
2. 新页面承载更偏运营的行为统计
3. 后续再决定是否将行为统计摘要回灌到 Dashboard

## 7. 隐私与脱敏

必须在服务层做统一脱敏。

默认禁止写入事件表的内容：

1. 聊天正文
2. 灵魂正文
3. 模板正文
4. 技能正文
5. `openclaw.json` 正文
6. API Key / secret / token
7. SSH 命令原文

允许入库的扩展信息：

1. 资源 ID
2. 资源类型
3. 模块
4. 成功 / 失败
5. 耗时
6. 是否有附件
7. 模型名
8. 部署动作类型

## 8. 里程碑

### M1. 事件基础设施

交付：

1. 事件表
2. 行为写入服务
3. 登录和页面访问采集

### M2. 核心业务接入

交付：

1. Souls / Templates / Skills 接入
2. OpenClaw / Shell / ECS 接入
3. Chat / Playground 与事件双轨口径接通

### M3. 聚合查询与管理端页面

交付：

1. 行为统计 API
2. `/monitoring/behavior` 页面
3. 趋势图、排行榜、筛选明细

### M4. P1 增强

交付：

1. 渠道配置 / `openclaw.json` 编辑行为
2. SSH 与文件管理行为
3. 页面停留时长和简单漏斗

## 9. 实施顺序

1. 文档：冻结 `sec-007` 需求与本计划
2. 后端：新增事件表与行为写入服务
3. 后端：接入 Auth、页面访问上报入口
4. 后端：接入 Souls / Templates / Skills / OpenClaw / ECS 核心动作
5. 后端：聚合现有 Chat、Playground、Token、Deploy 事实数据
6. 后端：提供行为统计 API
7. 前端：补路由访问采集
8. 前端：新增行为统计管理页面
9. 验证：后端测试、前端构建、统计口径抽样核验

## 10. 风险与约束

### 10.1 口径冲突

风险：

1. 行为事件数和业务事实数不一致

应对：

1. Chat、Playground、Token、Deploy 优先以事实表为准
2. 事件表更多承担“行为补充”和“跨模块统一口径”

### 10.2 采集过重

风险：

1. 每个 API 都同步写事件可能拖慢主链路

应对：

1. 事件写入服务默认失败不阻塞主业务
2. 优先单表写入
3. 后续需要时再异步化

### 10.3 隐私越界

风险：

1. 把正文、密钥或 SSH 明文写进事件表

应对：

1. 服务层统一脱敏
2. 文档和代码双重限制
3. 审查所有 `metadata_json` 的写入路径

## 11. 验收口径

1. 行为事件模型已经落地，并能统一记录登录、访问、内容生产、部署、聊天、Playground 等核心行为
2. 管理员能在一个独立统计页查看总览、趋势、排行和明细
3. 统计结果能按用户、组织、部门、模块进行筛选
4. Chat、Playground、Token、Deploy 统计优先复用现有事实数据，而不是重复造数
5. 事件系统默认不会入库聊天正文、灵魂正文、模板正文、技能正文、密钥和 SSH 命令原文

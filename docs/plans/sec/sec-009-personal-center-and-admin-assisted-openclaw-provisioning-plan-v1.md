---
id: sec-009
title: Personal Center And Admin Assisted OpenClaw Provisioning Plan
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/sec/sec-009-personal-center-and-admin-assisted-openclaw-provisioning-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-006-user-resource-overview-requirement.md
  - docs/plans/sec/sec-006-user-resource-overview-plan-v1.md
---

# 个人中心与管理员协助 OpenClaw 开通实施计划

> 目标：在 `soul-ui` 中落一个真正面向普通用户的个人中心，并补齐“用户创建 Soul -> 管理员开通实例 -> 用户开始聊天”的产品闭环。

## 1. 需求结论

本次实施包含五个交付点：

1. 新增个人中心入口、路由和首页聚合视图
2. 收编现有个人资料、API Key、Token 配额与“我的资源”能力
3. 新增普通用户侧实例申请模型与自助状态查看
4. 新增管理员处理申请、代用户创建并部署实例的后台入口
5. 收紧 `OpenClaw` 相关权限与默认角色，消除“接口允许、产品不允许”的不一致

## 2. 当前现状与目标差异

### 2.1 当前现状

1. 登录后首页是 `Dashboard`，普通用户和管理员共享同一入口。
2. `/profile` 已实现资料、密码、额度等最小能力，但不是完整个人中心。
3. “用户资源概览”已存在，但定位是管理员在 `/settings/users` 中查看别人。
4. `ECS` 仍由管理员维护。
5. `OpenClaw` 创建接口当前只要求登录，默认 `member` 角色仍包含 `shell:create / shell:update / shell:delete`。

### 2.2 目标状态

1. 普通用户登录后默认进入 `/me` 个人中心。
2. 普通用户在个人中心完成“资料 -> Soul -> 申请 -> 等待 -> 使用实例”闭环。
3. 管理员在后台处理申请并代用户交付实例。
4. 普通用户不再直接接触 `ECS` 和实例创建表单。
5. 后端权限与前端入口对齐，不再出现“UI 隐藏但接口仍可调用”的漏洞。

## 3. 后端改造

### 3.1 权限基线与默认角色修正

第一步先修正权限口径，否则前端改造没有真实边界。

#### 需要调整的点

1. `member` 默认权限删除：
   - `shell:create`
   - `shell:update`
   - `shell:delete`
   - `shell:deploy`
   - `shell:stop`
   - `shell:restart`
2. `member` 至少保留：
   - `shell:read`
   - `soul:*` 当前自助所需权限
   - `model:read`
3. 新增申请相关权限，推荐最小集合：
   - `instance_request:create`
   - `instance_request:read:self`
   - `instance_request:cancel:self`
   - `instance_request:read`
   - `instance_request:manage`

#### 涉及文件

1. `soulstore-core/seeds/seed.py`
2. 权限检查相关测试

### 3.2 `OpenClaw` API 权限收口

当前 `OpenClaw` 多数接口仍是 `Depends(get_current_user)`，这次要统一改造。

#### 需要显式加权限校验的接口

1. `POST /api/v1/shells/openclaw`
2. `PUT /api/v1/shells/openclaw/{id}`
3. `PATCH /api/v1/shells/openclaw/{id}`
4. `DELETE /api/v1/shells/{id}`
5. 渠道配置和 `openclaw.json` 修改接口
6. 日志读取接口是否开放给普通用户，需要在本次明确；若不开放，也应走权限校验

#### 实施口径

1. 读接口按“资源可见性 + `shell:read`”收口
2. 写接口按 `shell:update` 或管理员能力收口
3. 创建接口按 `shell:create` 收口
4. 部署、停止、重启继续按 `shell:deploy / shell:stop / shell:restart`

### 3.3 数据模型

本次建议新增一张实例申请表，并补充用户 onboarding 阶段字段。

#### 3.3.1 `instance_provision_requests`

建议字段如下：

1. `id`
2. `org_id`
3. `requester_id`
4. `processor_id`
5. `soul_id`
6. `target_instance_id`
7. `desired_instance_name`
8. `use_case`
9. `notes`
10. `status`
11. `rejection_reason`
12. `failure_reason`
13. `reviewed_at`
14. `delivered_at`
15. `created_at`
16. `updated_at`

约束建议：

1. 同一 `requester_id + soul_id` 只能有一条 active 状态申请
2. active 状态建议包含：
   - `submitted`
   - `reviewing`
   - `approved`
   - `provisioning`

#### 3.3.2 `users` onboarding 字段

建议增加：

1. `onboarding_stage`
2. `onboarding_updated_at`
3. 可选：`first_chat_completed_at`

不建议继续只靠单个 `onboarding_completed` 布尔值表达全流程。

### 3.4 API 设计

#### 3.4.1 自助侧接口

建议新增：

1. `GET /api/v1/users/me/personal-center`
   - 返回首页聚合数据
2. `GET /api/v1/users/me/resource-overview`
   - 返回本人资源清单
3. `GET /api/v1/users/me/provision-requests`
4. `POST /api/v1/users/me/provision-requests`
5. `GET /api/v1/users/me/provision-requests/{id}`
6. `POST /api/v1/users/me/provision-requests/{id}/cancel`

#### 3.4.2 管理侧接口

建议新增：

1. `GET /api/v1/provision-requests`
2. `GET /api/v1/provision-requests/{id}`
3. `PATCH /api/v1/provision-requests/{id}`
4. `POST /api/v1/provision-requests/{id}/provision`

#### 3.4.3 代用户创建实例的实现策略

推荐采用“申请单驱动交付”作为主路径：

1. 管理员在申请单详情中点击“创建并部署实例”
2. 后端内部复用现有 `create_openclaw_instance()` 服务
3. 新增可控的 `owner_id` 传参能力，但仅在管理员路径下允许
4. 交付完成后把 `target_instance_id` 回写到申请单

不推荐直接对普通创建接口开放任意 `owner_id`，否则容易留下越权面。

### 3.5 服务层与聚合逻辑

建议新增两个服务：

1. `personal_center_service`
   - 聚合用户首页摘要
   - 聚合 onboarding 状态
   - 组装个人中心资源摘要
2. `provision_request_service`
   - 申请创建、查询、取消、状态流转
   - 申请到实例的交付编排

### 3.6 迁移与兼容

上线迁移时需要处理历史数据。

最低要求：

1. 对已有 `OpenClaw` 实例的普通用户，自动推断 `onboarding_stage >= instance_ready`
2. 对已有 `Soul` 但无实例的用户，自动推断 `onboarding_stage = soul_ready`
3. 对无 `Soul` 的用户，落回 `not_started`
4. 更新 builtin `member` 角色权限时，应同步修复历史默认角色

## 4. 前端改造

### 4.1 路由与默认落点

#### 新增或调整

1. 新增 `/me` 个人中心路由
2. 普通用户访问 `/` 时自动跳转 `/me`
3. 管理员访问 `/` 保持 `Dashboard`
4. 普通用户访问 `/openclaw/create` 时跳回 `/me`
5. 侧边栏根据身份切分“个人中心”和“组织管理”

#### 涉及文件

1. `soul-ui/src/router/index.ts`
2. `soul-ui/src/components/layout/AppSidebar.vue`
3. `soul-ui/src/stores/auth` 或登录后跳转逻辑

### 4.2 个人中心页面结构

建议新增：

1. `soul-ui/src/views/me/PersonalCenterView.vue`
2. `soul-ui/src/components/personal-center/*`

页面建议分为以下区块：

1. 个人摘要卡
2. onboarding / 申请状态卡
3. 我的资源摘要
4. 我的实例列表
5. 我的 Soul 列表
6. 账号与安全
7. API Key / Token 配额

首版不必做成复杂的多级站点，单页分区或顶部 Tab 即可。

### 4.3 复用现有页面与组件

本次不应重复造太多资源管理页面。

推荐复用策略：

1. 个人资料能力复用现有 `ProfileView` 的表单逻辑
2. 个人资源概览复用 `UserResourceOverviewModal` 的数据结构与展示块，但抽成可复用面板
3. `Soul` 的创建和详情继续复用现有页面
4. `OpenClaw` 详情页继续复用现有页面，但普通用户看到的操作按钮应按权限自动裁剪

### 4.4 管理员申请处理页

建议新增后台页：

1. 路由：`/settings/provision-requests`
2. 页面能力：
   - 列表筛选
   - 状态筛选
   - 查看申请详情
   - 进入“代用户创建实例”动作
   - 查看交付结果

首版也可先把该能力放进 `/settings/users` 的用户详情弹窗中，但长期仍建议有独立列表页。

### 4.5 onboarding 交互调整

个人中心首页的 onboarding 卡应替代旧的“普通用户自己创建 ECS / OpenClaw”假设。

步骤建议如下：

1. 完善资料
2. 创建 Soul
3. 提交实例申请
4. 等待管理员交付
5. 开始聊天

管理员首页不需要走同一份引导文案。

## 5. 分阶段实施顺序

### Phase A：权限和数据底座

1. 新增申请表与迁移
2. 新增 onboarding 阶段字段
3. 修正 builtin `member` 权限
4. `OpenClaw` 写接口补权限校验

### Phase B：自助接口与聚合接口

1. 实现个人中心聚合接口
2. 实现 `/users/me/resource-overview`
3. 实现实例申请自助接口
4. 补后端测试

### Phase C：个人中心前端

1. 新增 `/me` 路由和页面
2. 收编现有 `/profile`
3. 补“我的资源 / 我的实例 / 额度 / API Key”首页块
4. 改普通用户登录后的默认落点

### Phase D：管理员处理闭环

1. 新增申请处理页
2. 打通申请单到实例创建/部署
3. 回写实例交付状态
4. 打通用户侧状态刷新

### Phase E：验收与收口

1. 回归权限、路由、接口
2. 验证普通用户无法再直接创建实例
3. 验证管理员可完成代开通闭环
4. 验证历史用户迁移后的 onboarding 状态

## 6. 测试与验收建议

### 6.1 后端

至少补以下测试：

1. `member` 无法调用 `POST /api/v1/shells/openclaw`
2. `member` 无法修改实例配置
3. `member` 可读取本人实例
4. 用户可创建、查看、取消自己的申请
5. 管理员可处理本组织申请
6. 管理员交付实例后，申请单正确回写 `target_instance_id`
7. onboarding 阶段迁移逻辑正确

### 6.2 前端

至少验证：

1. 普通用户登录后默认进入 `/me`
2. 管理员登录后默认进入 `/`
3. 普通用户侧边栏不出现“创建 OpenClaw”“ECS”“组织管理”
4. 个人中心能显示资料、资源、申请状态
5. 管理员处理申请后，普通用户刷新即可看到实例

### 6.3 手动链路

重点跑一条完整真实链路：

1. 新建普通用户
2. 用户首次登录
3. 用户创建 `Soul`
4. 用户提交实例申请
5. 管理员选择 `ECS` 并交付实例
6. 用户进入聊天

## 7. 风险与回滚

### 7.1 主要风险

1. 如果权限先收紧而个人中心未上线，普通用户短期会觉得“入口变少了但没有替代方案”
2. 如果只做前端个人中心，不改后端接口权限，风险依旧存在
3. 如果申请单状态设计过重，反而会拖慢 MVP 交付

### 7.2 回滚策略

1. 个人中心页面可以灰度给 `normal` 用户
2. 申请单闭环未完成前，允许管理员继续手工创建实例，但必须至少先完成权限和入口收口
3. 若申请单流程延期，最小 fallback 是：
   - 个人中心先展示“等待管理员分配实例”状态
   - 管理员继续从后台代创建
   - 交付后用户仍能在个人中心看到实例

## 8. 建议的最小落地版本

如果需要压缩首版范围，建议优先顺序如下：

1. 权限收口
2. `/me` 个人中心首页
3. 个人资源概览
4. onboarding 改成“创建 Soul -> 等待管理员”
5. 申请单最小模型
6. 管理员处理页

也就是说，首版最不能缺的不是“花哨页面”，而是：

1. 普通用户有清晰入口
2. 普通用户知道自己下一步做什么
3. 管理员知道如何把实例交付给用户
4. 后端权限和产品边界一致

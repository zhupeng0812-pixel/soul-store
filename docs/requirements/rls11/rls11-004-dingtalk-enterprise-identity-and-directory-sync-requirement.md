---
id: rls11-004
title: DingTalk Enterprise Identity and Directory Sync Requirement
type: requirement
status: draft
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-001-release-1-1-requirement.md
  - docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/drafts/exp/exp-001-dingtalk-sso-draft-legacy-20260305.md
  - docs/summary/release-1.0-status-summary-20260307.md
---

# 钉钉企业身份登录与组织通讯录同步需求说明书

> 本文档将原 `exp-001-dingtalk-sso-draft-legacy-20260305.md` 收敛为正式需求，并把范围从“扫码登录”扩展为“组织配置、通讯录同步、员工扫码登录”的完整闭环。

## 1. 背景

SoulStore 当前已经具备：

1. `organizations / departments / users` 的基础组织模型
2. `users.org_id`、`users.department_ids`、`users.role_ids` 的归属结构
3. `users.external_ids`、`organizations.external_ids`、`departments.external_ids` 这类第三方映射预留位
4. `POST /api/v1/auth/dingtalk`、绑定 / 解绑等钉钉登录基础代码

但当前实现仍停留在“全局配置 + 单次扫码登录”的半成品状态，和企业实际使用方式不匹配，主要问题是：

1. 钉钉配置仍是平台级全局配置，不支持“按组织配置自己的钉钉应用”
2. `POST /api/v1/orgs/{org_id}/sync-dingtalk` 仍是占位接口，组织架构与人员信息无法真正同步
3. 自动建号只会创建简单本地用户，无法保证组织归属、部门归属和离职回收闭环
4. 当前 `organizations.settings` 会直接回给前端，不能安全存放钉钉 `AppSecret`
5. 登录与组织同步没有统一起来，无法形成“先同步通讯录，再让员工扫码登录”的企业接入流程

因此，本需求要把钉钉主题从“扫码登录功能点”升级为“企业身份接入能力”。

## 2. 目标

本需求的目标是让企业管理员可以完成以下完整链路：

1. 在 SoulStore 中创建一个组织
2. 为该组织配置独立的钉钉应用 `AppKey / AppSecret / Redirect URI`
3. 将该组织在钉钉中的部门树和员工信息同步到 SoulStore
4. 让该组织员工通过钉钉扫码直接登录 SoulStore
5. 登录后的用户自动落到正确的 `org_id / department_ids`，并兼容当前用户体系

## 3. 核心原则

1. 钉钉接入从“平台级全局配置”改为“组织级配置”
2. 组织结构和用户归属继续复用现有 `organizations / departments / users` 主模型，不另起一套账号体系
3. 第三方标识继续优先写入 `external_ids`，不要求首版引入独立身份总表
4. 敏感凭据不得存入 `organizations.settings` 这类直接对外返回的字段
5. 首版优先完成“管理员手动触发全量同步 + 员工扫码登录”，不把增量回调和双向同步作为前置条件
6. 同步结果必须可审计、可追踪、可回滚到人工处理
7. 生产环境下，钉钉凭据的权威来源必须是“组织级配置数据”，而不是平台级环境变量

## 4. 关键术语

1. `synced_only`
   - 中文含义：仅允许已同步成员登录
   - 说明：只有已经完成通讯录同步，或已经完成账号绑定的成员才允许扫码登录
2. `auto_create_within_org`
   - 中文含义：允许组织内自动建号登录
   - 说明：未同步的新员工也可先扫码登录，系统会在当前组织下自动创建基础账号
3. `pending_sync`
   - 中文含义：待同步补全
   - 说明：用户已先登录并建号，但尚未经过正式通讯录同步补齐部门、在职状态等组织信息

## 5. 当前模型兼容性判断

从 `soulstore-core` 现状看，当前用户系统和本需求总体兼容，但需要补齐映射与同步层：

1. `organizations.external_ids` 可承接 `dingtalk_corp_id`
2. `departments.external_ids` 可承接 `dingtalk_dept_id`
3. `users.external_ids` 已承接 `dingtalk_union_id`、`dingtalk_open_id`，后续应补 `dingtalk_user_id`
4. `users.org_id` 和 `users.department_ids` 可以直接作为通讯录同步后的归属结果
5. `users.role_ids` 可继续用于给同步用户赋默认组织成员角色

但以下点需要明确修正：

1. 钉钉 `AppSecret` 不应放进 `organizations.settings`
2. 当前基于全局环境变量的登录流程不再适合多组织场景
3. 现有 `department_ids` 为 JSON 列表，首版可继续使用，但同步过程必须明确幂等更新规则

## 6. 业务场景

### 场景 1：组织管理员完成接入配置

1. 超级管理员或组织管理员创建组织
2. 在组织设置页配置钉钉应用信息
3. 平台验证配置有效性
4. 组织进入“钉钉已接入、待同步”状态

### 场景 2：管理员同步组织架构

1. 组织管理员手动触发一次全量同步
2. 平台从钉钉拉取部门树和员工信息
3. 平台将部门写入 `departments`，将员工写入 `users`
4. 管理员在 SoulStore 中看到同步结果、错误明细和统计摘要

### 场景 3：员工扫码登录

1. 员工在登录页选择目标组织或进入组织专属登录入口
2. 使用钉钉扫码授权
3. 平台按该组织的钉钉配置完成 `authCode -> accessToken -> user info`
4. 平台按 `unionId` 匹配同步用户或按组织登录策略建号
5. 登录成功后，用户获得正常 JWT 会话和组织内权限

### 场景 4：已有本地账号绑定钉钉

1. 组织内已有本地账号的员工登录 SoulStore
2. 在个人设置页绑定钉钉账号
3. 后续可用钉钉扫码直接登录
4. 解绑前必须保留可回退登录方式

## 7. 功能需求

### F1：组织级钉钉配置

1. 每个组织可独立配置一套钉钉应用参数：
   - `app_key`
   - `app_secret`
   - `redirect_uri`
   - `login_policy`
   - 可选扩展字段，如 `corp_id`、备注、启用状态
2. 组织管理员只能管理本组织的钉钉配置，超级管理员可跨组织查看和操作
3. `app_secret` 必须加密存储，前端只允许看掩码状态，不返回明文
4. 配置保存前必须提供“校验配置”能力，至少验证：
   - `AppKey / AppSecret` 可用
   - `redirect_uri` 与当前组织登录入口匹配
5. 同一组织首版只支持绑定一套钉钉企业内部应用

### F2：组织通讯录同步

1. 提供管理员手动触发的“全量同步”能力
2. 同步范围至少包括：
   - 组织外部标识
   - 部门树
   - 员工基础信息
   - 员工与部门关系
3. 同步必须以“upsert”方式工作：
   - 已存在映射则更新
   - 不存在映射则创建
4. 部门同步后，应写入：
   - `departments.org_id`
   - `departments.parent_id`
   - `departments.name`
   - `departments.external_ids.dingtalk_dept_id`
5. 用户同步后，应写入：
   - `users.org_id`
   - `users.department_ids`
   - `users.display_name / phone / email / avatar`
   - `users.external_ids.dingtalk_union_id`
   - `users.external_ids.dingtalk_open_id`
   - `users.external_ids.dingtalk_user_id`
6. 同步创建的新用户默认使用组织成员角色，不直接授予管理员权限
7. 同步不做物理删除；对于钉钉中已不存在的部门或员工，应标记为“已移除/已失效”，并提供后续人工处理入口
8. 首版必须有同步结果摘要：
   - 新增部门数
   - 更新部门数
   - 新增用户数
   - 更新用户数
   - 移除标记数
   - 失败明细
9. 同步过程必须增强可视化，至少包括：
   - 同步前确认提示，明确会发生“新增 / 更新 / 失效标记”
   - 同步中可见当前阶段和进度，不允许只有一个长时间无反馈的 loading
   - 同步完成后可查看本次任务详情，包括阶段时间线、统计摘要、失败明细

### F3：组织员工扫码登录

1. 登录页必须支持“组织维度”的钉钉登录，不再假设平台全局只有一套钉钉配置
2. 首版至少支持以下任一入口模式：
   - 登录页先选择组织，再初始化钉钉扫码
   - 组织专属登录入口携带 `org_id / org_slug`
3. 登录时，平台必须按目标组织找到对应的钉钉配置，而不是读取全局环境变量
4. 登录匹配以 `dingtalk_union_id` 为主键
5. 登录策略至少支持两种：
   - `synced_only`：仅允许已同步成员登录
   - `auto_create_within_org`：允许组织内自动建号登录
6. 自动创建时，用户必须归属到触发登录的目标组织，不允许落到空组织
7. 若用户已被标记为钉钉同步失效，则扫码登录应被拒绝并提示联系管理员
8. 已绑定钉钉身份的用户可直接扫码登录，无需输入用户名密码

未同步场景处理规则：

1. 若新员工尚未被管理员手动同步：
   - `synced_only`：拒绝登录，并提示管理员先同步通讯录
   - `auto_create_within_org`：允许登录，但只在目标组织下创建基础用户；`department_ids` 可为空，并标记为 `pending_sync`，即“待同步补全”
2. 若员工已离职但管理员尚未执行同步：
   - SoulStore 侧无法仅凭本地数据感知离职，不能主动阻断
   - 若钉钉侧账号已被停用，扫码授权会在钉钉侧失败
   - 若钉钉侧仍可授权，则在下一次通讯录同步前，该账号仍可能登录
3. 一旦通讯录同步发现该员工已不在目标组织内，系统必须将其标记为“已移除/已失效”，后续扫码登录应被拒绝

### F4：账号绑定与解绑

1. 已登录用户可在个人设置页绑定钉钉账号
2. 绑定时必须校验该 `unionId` 未被其他用户占用
3. 解绑前必须保证用户仍存在可回退登录方式，例如已设置密码
4. 解绑后只移除钉钉登录关系，不影响本地账号本身

### F5：审计与运维可见性

1. 以下动作必须记录审计日志：
   - 组织钉钉配置创建、修改、启用、停用
   - 同步触发、成功、失败
   - 扫码登录成功、失败
   - 绑定、解绑
   - 自动创建账号
2. 必须提供最近同步记录与错误摘要查询能力
3. 配置错误、同步失败、登录失败需有明确可排查错误，不允许静默失败
4. 同步失败时，管理员必须能在界面直接看到失败原因，而不是只能从服务端日志排查

## 8. 数据与权限要求

1. 继续复用当前 `users` 表作为统一账号主表
2. 继续复用当前 `departments` 表作为部门树主表
3. 首版不要求引入独立身份中台表，但需补齐表达式索引或等效查询优化：
   - `users.external_ids->>'dingtalk_union_id'`
   - `users.external_ids->>'dingtalk_user_id'`
   - `departments.external_ids->>'dingtalk_dept_id'`
4. 组织级钉钉凭据必须独立建模并加密存储，不得放进 `organizations.settings`
5. 只有本组织管理员或超级管理员可以查看和修改组织钉钉配置
6. 普通用户不得读取组织钉钉配置、同步日志明细或其他组织通讯录数据
7. 当前 `SOULSTORE_DINGTALK_*` 环境变量只允许保留为本地开发或迁移期兼容开关，不得作为正式多组织场景的主配置来源

## 9. 边界与非目标

1. 首版不做企业微信、飞书等多 SSO 提供方统一抽象
2. 首版不做钉钉事件回调驱动的实时增量同步
3. 首版不做双向同步，不把 SoulStore 的部门/人员修改反推钉钉
4. 首版不做复杂职位、角色、审批链映射，只做基础组织与人员同步
5. 首版不做移动端钉钉 SDK 深度集成，重点覆盖 Web 端扫码登录

## 10. 验收标准

1. 组织管理员可以为某个组织保存并验证独立的钉钉应用配置
2. 组织管理员可以手动触发一次全量通讯录同步，并在系统中看到同步后的部门树和员工记录
3. 同步用户在 SoulStore 中具有正确的 `org_id` 和 `department_ids`
4. 员工可以基于该组织的钉钉配置扫码登录 SoulStore
5. 登录后的员工自动归属正确组织，不会误落到其他组织或空组织
6. 绑定、解绑、同步、登录失败、自动建号等动作均可审计
7. 组织钉钉配置的 `AppSecret` 不会通过组织详情接口或前端接口明文返回

## 11. 风险与约束

1. 如果继续沿用平台级全局钉钉配置，会直接阻断多组织接入
2. 如果把密钥继续放入 `organizations.settings`，会形成高风险泄漏面
3. 如果只做扫码登录、不做组织同步，员工虽然能登录，但组织归属和部门信息会长期失真
4. 如果同步直接物理删除用户，容易破坏历史资源归属与审计链
5. 当前 `users.department_ids` 为 JSON 列表，首版可用，但同步实现必须做好幂等与性能控制

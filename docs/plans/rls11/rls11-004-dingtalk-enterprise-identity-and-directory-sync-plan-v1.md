---
id: rls11-004
title: DingTalk Enterprise Identity and Directory Sync Plan
type: plan
status: draft
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/requirements/rls11/rls11-001-release-1-1-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md
  - docs/drafts/exp/exp-001-dingtalk-sso-draft-legacy-20260305.md
---

# 钉钉企业身份登录与组织通讯录同步实施计划

> 当前判断：这项能力不能继续按“全局环境变量 + 单次扫码登录”演进，而应改成“组织级配置 + 通讯录同步 + 组织维度扫码登录”的完整方案。

## 1. 实施原则

1. 保持与当前 `users / departments / organizations` 主模型兼容
2. 登录与同步必须围绕“组织”这个边界统一设计
3. 敏感配置独立加密存储，不复用 `organizations.settings`
4. 首版先交付手动全量同步与 Web 扫码登录，避免一开始引入过多异步回调复杂度
5. 所有钉钉映射优先写入 `external_ids`，减少对既有用户系统的冲击
6. 对同步删除采取“失效标记”而不是物理删除

术语约定：

1. `login_policy=synced_only`
   - UI 文案：仅允许已同步成员登录
2. `login_policy=auto_create_within_org`
   - UI 文案：允许组织内自动建号登录
3. `external_ids.dingtalk_sync_status=pending_sync`
   - UI 文案：待同步补全

## 2. 现状与缺口

### 2.1 已有基础

1. [auth.py](/Users/damon/works2/soul-store/soulstore-core/app/api/auth.py) 已提供 `GET /auth/dingtalk/config`、`POST /auth/dingtalk`、绑定 / 解绑接口
2. [auth_service.py](/Users/damon/works2/soul-store/soulstore-core/app/services/auth_service.py) 已实现 `authCode -> token -> userInfo -> JWT`
3. [user_service.py](/Users/damon/works2/soul-store/soulstore-core/app/services/user_service.py) 已实现 `dingtalk_union_id` 查找、自动建号、绑定 / 解绑
4. [orgs.py](/Users/damon/works2/soul-store/soulstore-core/app/api/orgs.py) 已预留 `POST /orgs/{org_id}/sync-dingtalk`
5. `organizations / departments / users` 三张表都有 `external_ids`

### 2.2 明确缺口

1. 当前登录只支持平台级全局钉钉配置，不支持按组织配置
2. `sync-dingtalk` 仍是 stub，没有任何同步作业
3. 没有组织级钉钉配置存储模型
4. 没有同步任务表、同步日志、错误摘要
5. 没有“先选择组织再扫码”的登录交互
6. `users.external_ids->>'dingtalk_union_id'` 缺少索引
7. 当前 `SOULSTORE_DINGTALK_*` 环境变量模式与多组织目标冲突，只能视为过渡态

## 3. 目标架构

```text
                    +---------------------------+
                    |     soul-ui Web Login     |
                    |  org selector + DingTalk  |
                    +-------------+-------------+
                                  |
                                  v
                    +---------------------------+
                    |      soulstore-core       |
                    | auth + org config + sync  |
                    +------+------+-------------+
                           |      |
           org config CRUD |      | authCode / app token
                           |      v
                           |  DingTalk OpenAPI
                           |
                           v
                  PostgreSQL (orgs / depts / users /
                  org_dingtalk_configs / sync_jobs)
```

关键边界：

1. Core 是唯一和钉钉交互的服务
2. 钉钉配置按组织存储
3. 登录时先确定目标组织，再走该组织的扫码配置
4. 通讯录同步结果直接落回现有 `users / departments`

## 4. 数据模型方案

### 4.1 新表：`org_dingtalk_configs`

建议新增一张专用表，而不是把密钥放进 `organizations.settings`。

建议字段：

```text
org_dingtalk_configs
  id
  org_id                        # unique
  enabled
  app_key
  app_secret_encrypted
  redirect_uri
  login_policy                  # synced_only(仅允许已同步成员登录) / auto_create_within_org(允许组织内自动建号登录)
  corp_id                       # nullable, 校验后可回填
  last_verified_at
  last_verified_result_json
  created_by
  updated_by
  created_at
  updated_at
```

实现要求：

1. `org_id` 唯一
2. `app_secret` 复用现有 [crypto.py](/Users/damon/works2/soul-store/soulstore-core/app/utils/crypto.py) 加密能力
3. 对外响应只返回 `app_secret_masked` / `has_secret`
4. 生产路径统一从该表读取组织凭据；不再从全局环境变量决定登录行为

### 4.2 新表：`dingtalk_sync_jobs`

建议新增同步任务表：

```text
dingtalk_sync_jobs
  id
  org_id
  trigger_mode                  # manual / scheduled
  status                        # pending / running / success / failed / partial_success
  started_by
  started_at
  finished_at
  summary_json
  error_message
```

`summary_json` 至少包含：

1. `departments_created`
2. `departments_updated`
3. `users_created`
4. `users_updated`
5. `users_marked_removed`
6. `errors`
7. `stage / stage_label / progress_percent`
8. `timeline`
9. `department_samples / user_samples`

### 4.3 现有表补充约束与映射

1. `organizations.external_ids.dingtalk_corp_id`
2. `departments.external_ids.dingtalk_dept_id`
3. `users.external_ids.dingtalk_union_id`
4. `users.external_ids.dingtalk_open_id`
5. `users.external_ids.dingtalk_user_id`
6. `users.external_ids.dingtalk_sync_status`   # active / pending_sync / removed

建议新增表达式索引：

1. `users ((external_ids->>'dingtalk_union_id'))`
2. `users ((external_ids->>'dingtalk_user_id'))`
3. `departments ((external_ids->>'dingtalk_dept_id'))`
4. `organizations ((external_ids->>'dingtalk_corp_id'))`

## 5. 后端服务改造

### 5.1 `dingtalk_service.py` 拆分职责

当前文件只覆盖扫码登录需要的两个接口。建议扩展为三层职责：

1. `DingtalkOAuthClient`
   - `exchange_auth_code`
   - `get_user_info`
2. `DingtalkDirectoryClient`
   - 获取应用 access token
   - 获取部门列表
   - 获取部门用户列表
   - 获取用户详情
   - 需要时补充 `unionId` 解析
3. `DingtalkConfigVerifier`
   - 校验组织配置可用性

这里的接口名和参数以钉钉开放平台“企业内部应用 OAuth2、应用 access token、通讯录部门/用户接口”正式文档为准，代码层不要把当前草案里的 endpoint 当成永久契约。

### 5.2 新增 `org_dingtalk_service.py`

负责：

1. 组织钉钉配置 CRUD
2. 密钥加解密
3. 响应脱敏
4. 组织级权限校验

### 5.3 新增 `dingtalk_sync_service.py`

负责：

1. 创建同步任务
2. 获取部门树
3. 获取组织成员
4. 计算 upsert 和 removed 标记
5. 写入 `departments / users`
6. 写入 `dingtalk_sync_jobs`

## 6. API 设计

### 6.1 组织管理员接口

建议新增：

1. `GET /api/v1/orgs/{org_id}/dingtalk/config`
   - 返回组织钉钉配置脱敏视图
2. `PUT /api/v1/orgs/{org_id}/dingtalk/config`
   - 保存或更新组织钉钉配置
3. `POST /api/v1/orgs/{org_id}/dingtalk/config/verify`
   - 主动校验配置是否可用
4. `POST /api/v1/orgs/{org_id}/dingtalk/sync`
   - 触发一次手动全量同步
   - 返回任务记录，后续由前端轮询任务状态
5. `GET /api/v1/orgs/{org_id}/dingtalk/sync-jobs`
   - 查看最近同步任务
6. `GET /api/v1/orgs/{org_id}/dingtalk/sync-jobs/{job_id}`
   - 查看单个同步任务详情与进度
6. `GET /api/v1/orgs/{org_id}/dingtalk/sync-jobs/{job_id}`
   - 查看某次同步明细

### 6.2 公开登录接口

建议改造现有钉钉登录接口：

1. `GET /api/v1/auth/dingtalk/login-options`
   - 返回当前可用于扫码登录的组织列表或登录入口元数据
2. `GET /api/v1/auth/dingtalk/config?org_id=...`
   - 返回目标组织的公开扫码配置
3. `POST /api/v1/auth/dingtalk`
   - 请求体改为 `auth_code + org_id`

原因：

1. 多组织场景下，仅凭全局 `auth_code` 无法确定该用哪套 `AppKey / AppSecret`
2. 前端初始化扫码组件也必须知道目标组织的 `app_key / redirect_uri`
3. 环境变量不再是这条登录链路的主配置源

### 6.3 用户自助接口

继续保留并扩展：

1. `POST /api/v1/auth/dingtalk/bind`
2. `DELETE /api/v1/auth/dingtalk/bind`
3. `GET /api/v1/users/me`
   - 增补钉钉绑定状态字段

## 7. 同步算法

### 7.1 同步入口

1. 组织管理员触发 `POST /orgs/{org_id}/dingtalk/sync`
2. 生成 `dingtalk_sync_jobs` 记录
3. 首版可以同步执行；若耗时偏长，再切后台任务

### 7.2 部门同步

1. 以钉钉根部门为起点做 BFS/DFS 遍历
2. 按 `external_ids.dingtalk_dept_id` 查找本地部门
3. 找到则更新 `name / parent_id / sort_order / leader`
4. 找不到则创建
5. 对本次未出现的历史部门做“removed”标记或停用标记，不物理删除

### 7.3 用户同步

1. 汇总所有需要同步的钉钉成员
2. 优先按 `dingtalk_union_id` 查找用户
3. 若没有 `unionId` 映射，则按 `dingtalk_user_id + org_id` 辅助查找
4. 找到则更新资料与部门归属
5. 找不到则创建：
   - `type=normal`
   - `status=active`
   - `org_id=<target org>`
   - `role_ids=member`
   - `password_hash=""`
6. 对本次同步中缺失的历史钉钉用户：
   - 不物理删除
   - 标记 `external_ids.dingtalk_sync_status=removed`
   - 从部门归属中移除
7. 对通过扫码自动创建、但尚未进入通讯录同步结果的用户：
   - 标记 `external_ids.dingtalk_sync_status=pending_sync`，中文含义为“待同步补全”
   - 暂时允许 `department_ids=[]`
   - 在后续同步时补齐部门归属和资料

### 7.4 幂等与锁

1. 同一组织同一时间只能跑一个同步任务
2. 同步任务必须具备幂等性，重复执行不会产生重复部门或重复用户
3. 关键 upsert 建议放在事务中，必要时对 `org_dingtalk_configs` 或 `organizations` 行加锁

## 8. 登录与绑定规则

### 8.1 扫码登录规则

1. 前端必须先拿到组织级扫码配置
2. 后端按目标组织配置完成 `authCode` 换 token
3. 用 `unionId` 查找目标组织用户
4. 若找到且 `dingtalk_sync_status != removed`，直接登录
5. 若找不到：
   - `synced_only`：拒绝登录
   - `auto_create_within_org`：在该组织下自动建号
6. 自动建号产生的用户必须显式标记 `pending_sync`，即“待同步补全”，避免被误认为已完成通讯录对齐
7. 对于已被同步标记为 `removed` 的用户，直接拒绝扫码登录
8. 若组织启用了 `synced_only`，则“未同步新员工”必须等待管理员完成同步后才能登录

### 8.2 绑定规则

1. 已登录用户只能绑定自己所属组织的钉钉配置
2. 一个 `unionId` 只能绑定一个用户
3. 若绑定的 `unionId` 对应的是同步用户，应优先合并到同一用户，而不是创建第二个账号

## 9. 前端改造

### 9.1 组织设置页

新增“钉钉集成”区域，至少包含：

1. `AppKey`
2. `AppSecret`
3. `Redirect URI`
4. `login_policy`
5. `启用/停用`
6. `验证配置`
7. `立即同步`
8. 最近同步记录

### 9.2 登录页

当前登录页不能再只展示一个全局钉钉登录按钮，需改成：

1. 组织选择器 + 钉钉扫码入口
2. 或组织专属登录入口页

首版建议优先做“组织选择器 + 扫码”：

1. 对当前部署形态改动最小
2. 不依赖子域名或专属域名

### 9.3 个人设置页

补齐：

1. 当前钉钉绑定状态
2. 绑定时间
3. 解绑限制说明

## 10. 测试计划

1. 单元测试：
   - 组织钉钉配置加解密
   - 钉钉配置校验
   - `unionId` / `userId` 匹配逻辑
   - removed 标记逻辑
2. API 测试：
   - 组织级配置 CRUD
   - 组织级同步触发与结果查询
   - 组织维度扫码登录
   - 绑定 / 解绑
3. 联调测试：
   - 真实钉钉测试组织
   - 至少一棵多层部门树
   - 至少 3 类用户：已同步用户、未同步用户、已移除用户
4. 回归测试：
   - 原有密码登录不受影响
   - 非本组织用户不能读取或修改目标组织配置

## 11. 交付顺序

建议按以下顺序落地：

1. 数据迁移：新表、索引、响应脱敏字段
2. 组织配置 CRUD + 配置校验
3. 钉钉目录同步 service + 同步任务 API
4. 登录页组织维度扫码改造
5. 扫码登录与绑定逻辑切到组织级配置
6. 同步日志、审计和错误提示收尾

这个顺序的原因是：

1. 不先落组织级配置，后续同步和登录都无法成立
2. 不先落同步，员工扫码登录后的组织归属会持续失真
3. 登录页改造必须放在组织配置模型稳定之后

## 12. 环境变量退场策略

1. 现有 `SOULSTORE_DINGTALK_APP_KEY / APP_SECRET / REDIRECT_URI / AUTO_REGISTER` 只保留为：
   - 本地单组织开发联调
   - 数据迁移期的临时兼容
2. 正式多组织部署中，扫码登录和通讯录同步只读取数据库中的组织级配置
3. 迁移完成后，登录接口应优先校验 `org_dingtalk_configs`，而不是回退到全局环境变量

# DingTalk Docs Phase 2A Design V1

## 1. Goal

将 `dingtalk-docs` 从占位 skill 推进到最小可用阶段，交付：

- 文档/文件夹元信息查询
- 文件夹创建
- 受控文档覆写入口
- 文档委托授权升级最小闭环

不改变既有三层结构：

- `skill`
- `DingTalk gateway service`
- `钉钉应用 / 机器人配置`

## 2. Key Constraint

`soul-desktop` 已经有钉钉登录，但当前登录链路只解决“用户是谁”，不等价于“应用已经获得该用户的文档资源委托权限”。

因此 phase 2A 必须引入独立的文档权限升级，但不重复造第二套登录。

## 3. Scope

### 3.1 In Scope

- 复用现有桌面端钉钉登录身份
- gateway 持有文档委托授权状态
- gateway 生成 docs 权限升级链接
- gateway 处理 docs 授权回调并保存 `user_app_token`
- gateway 暴露最小 docs 内部 API
- `dingtalk-docs` skill 调 gateway，而不是直接调钉钉 OpenAPI

### 3.2 Out Of Scope

- 不做全量文档 OpenAPI 镜像
- 不做复杂全文搜索
- 不做批量文件上传/移动/权限管理
- 不做桌面端完整 UX 打磨
- 不做 calendar 权限升级

## 4. Identity And Authorization Model

### 4.1 Identity

桌面端继续复用现有钉钉登录身份，至少能稳定关联：

- `soul_user_id`
- `union_id`
- 可选 `staff_id`
- 可选 `corp_id`

### 4.2 Authorization

文档访问采用单独的 docs 委托授权状态机。

gateway 维护三类对象：

- `principal_ref`
  - 标识当前 Soul 用户与钉钉身份的映射
- `capability_set`
  - skill 侧稳定能力名，例如：
    - `docs.read_meta`
    - `docs.create_folder`
    - `docs.overwrite`
- `delegated_credential`
  - 保存 `user_app_token`、`refresh_token`、过期时间、scope、最近校验时间

skill 不关心钉钉原始 OAuth 细节，只关心：

- `authorized`
- `authorization_required`
- `authorization_expired`

## 5. Gateway Responsibilities

### 5.1 Authorization API

新增 docs 授权接口：

- `GET /api/v1/internal/docs/authorizations/status`
- `POST /api/v1/internal/docs/authorizations/start`
- `GET /api/v1/internal/docs/authorizations/{auth_request_id}`
- `GET /api/v1/dingtalk/docs/authorizations/callback`

职责：

- 判断当前用户对某个能力集合是否已授权
- 生成授权请求与 `auth_url`
- 接收钉钉回调
- 用授权码换取 `user_app_token`
- 保存和返回授权状态

### 5.2 Docs API

phase 2A 只新增最小 docs 能力：

- `GET /api/v1/internal/docs/resources/{resource_id}`
- `POST /api/v1/internal/docs/folders`
- `POST /api/v1/internal/docs/documents/{resource_id}/overwrite`

行为约束：

- 如果能力不需要委托权限，允许直接执行
- 如果能力需要委托权限但当前无有效授权，返回 `authorization_required`
- 如果授权已过期，返回 `authorization_expired`

## 6. Desktop Responsibilities

桌面端不保存钉钉委托 token，只负责：

- 接收 gateway 返回的 `authorization_required`
- 打开 gateway 提供的 `auth_url`
- 轮询授权状态
- 授权成功后重试原操作

桌面端不新增第二套“钉钉登录页”，而是做“docs 权限升级”轻量流程。

## 7. Skill Responsibilities

`dingtalk-docs` 负责：

- 将用户意图映射成 docs gateway 调用
- 在收到 `authorization_required` 时给出明确提示
- 在授权完成后重试
- 对覆写类操作做受控提示和参数约束

`dingtalk-docs` 不负责：

- 持有 token
- 处理 OAuth 回调
- 刷新 token
- 直接适配钉钉原始 API

## 8. State Model

授权状态只保留稳定的 5 个值：

- `missing`
- `pending`
- `granted`
- `expired`
- `revoked`

典型流转：

1. 初次访问 docs 能力时为 `missing`
2. 调用 `start` 后变为 `pending`
3. 用户完成授权后变为 `granted`
4. token 过期后变为 `expired`
5. 用户撤销或校验失败后变为 `revoked`

## 9. Storage Model

phase 2A 继续复用 gateway SQLite，不引入新数据库。

建议新增两张表：

- `docs_authorizations`
  - 当前有效授权状态
- `docs_authorization_requests`
  - 一次授权申请的开始、回调、完成、过期记录

审计仍复用 `audit_logs`。

## 10. Security Model

- 授权 URL 的 `state` 必须绑定：
  - `auth_request_id`
  - `soul_user_id`
  - `capability_set`
  - `expires_at`
- callback 必须校验 `state`
- token 只保存在 gateway
- skill 和桌面端都不接触 `client_secret`
- 覆写文档必须经能力门控，不允许越过授权状态直接写

## 11. Phase 2A Delivery Slice

第一刀交付顺序：

1. gateway docs 授权状态机
2. gateway docs 授权接口
3. gateway docs 最小内部 API（先返回受控占位或授权门控结果）
4. `dingtalk-docs` skill helper
5. desktop 权限升级触发和轮询

## 12. Testing Strategy

### 12.1 Gateway

- 授权状态机单元测试
- `start/status/callback` 接口测试
- docs API 在 `missing/pending/granted/expired` 下的返回测试

### 12.2 Desktop

- 授权链接打开与状态轮询测试
- 不影响现有钉钉登录测试

### 12.3 Live Smoke

- 发起一次真实 docs 授权
- 完成授权回调
- 查询一个真实文件或文件夹元信息

## 13. Risks

- 真实 docs OpenAPI 的权限点名称与调用约束还需要在接 adapter 时逐项对齐官方文档
- 某些 docs 写操作可能必须使用委托权限，不能回退到应用身份
- 桌面端授权 UX 还需要后续打磨，但不阻塞 phase 2A 的最小闭环

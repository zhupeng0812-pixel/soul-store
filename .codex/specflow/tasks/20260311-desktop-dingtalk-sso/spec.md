# 任务规格（Spec）
## 1. 任务信息
- 任务ID：20260311-desktop-dingtalk-sso
- 任务标题：实现 Electron 桌面端钉钉 SSO 桌面登录流
- 负责人：Codex
- 创建日期：2026-03-11

## 2. 背景与目标
### 2.1 背景
- 业务背景：`soul-ui` 已支持钉钉扫码登录，但 `soul-desktop` 仍依赖 renderer 侧直接初始化二维码并在本地页面处理回调，正式包没有稳定公网回调地址，无法作为长期可运维方案。
- 技术背景：`soulstore-core` 当前只提供公开钉钉配置查询和 `auth_code -> JWT` 登录能力，缺少面向 desktop 的登录事务、状态查询和安全换票接口。

### 2.2 目标
- 目标1：在 `soulstore-core` 提供 desktop 专用的钉钉登录事务接口，托管二维码初始化参数、授权完成状态和最终 token 交换。
- 目标2：在 `soul-ui` 提供可复用的 desktop 回调桥接页或登录页分流逻辑，回调成功后只回写 core 登录事务，不在浏览器侧落 JWT。
- 目标3：在 `soul-desktop` 将钉钉登录改为 `start -> poll -> exchange`，不再依赖本地页面直接接收 OAuth 回调。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `soulstore-core`
  - desktop 钉钉登录事务模型和 API
  - 授权完成、状态轮询、换票签发 JWT
  - 相关 schema、测试
- `soul-ui`
  - 登录页增加 desktop 模式分流
  - desktop 回调桥接页/逻辑
  - 相关类型与基础测试
- `soul-desktop`
  - 登录页改为 desktop 登录事务流
  - cloud bridge 接口扩展
  - 相关类型与测试

### 3.2 非目标（Out of Scope）
- 不改钉钉通讯录同步逻辑。
- 不改组织级钉钉配置管理页面的业务规则。
- 不引入新的第三方依赖或升级现有依赖。
- 不处理移动端或浏览器插件端的钉钉登录体验。

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 禁止数据库 Schema 变更：否
- 其他约束：
  - desktop 正式包不能依赖固定公网回调地址。
  - 不允许在浏览器桥接页暴露最终 JWT。
  - 需兼容现有 `soul-ui` web 登录流，不破坏原扫码登录。

## 5. 影响面分析
- 前端模块：
  - `soul-ui/src/views/auth/LoginView.vue`
  - `soul-ui/src/router/index.ts`
  - `soul-desktop/src/desktop/views/DesktopLoginView.vue`
  - `soul-desktop/src/desktop/api/desktop.ts`
  - `soul-desktop/electron/cloud-manager.mjs`
- 后端模块：
  - `soulstore-core/app/api/auth.py`
  - `soulstore-core/app/services/auth_service.py`
  - `soulstore-core/app/services/dingtalk_service.py`
  - 可能新增 desktop 登录事务 service / model
- 接口契约：
  - 新增 desktop 钉钉登录事务 start/status/complete/exchange 接口
  - 现有 `/api/v1/auth/dingtalk` 保持兼容
- 配置与部署：
  - web 侧仍使用组织配置中的 `redirect_uri`
  - desktop 依赖可访问的 web 回调页

## 6. 验收标准（Definition of Done）
- [ ] desktop 端可在不依赖本地回调地址的情况下完成钉钉扫码登录
- [ ] web 端原有钉钉扫码登录流程保持可用
- [ ] 浏览器桥接页不暴露 access token / refresh token
- [ ] `core / ui / desktop` 相关测试、类型检查和构建通过

## 7. 风险与缓解
- 风险：新增登录事务状态机可能引入过期、重复消费、跨设备窜用问题。
- 缓解：引入一次性 `poll_token/device_secret`、过期时间、完成后单次交换和状态校验。
- 风险：`soul-ui` 登录页逻辑已较复杂，desktop 分流容易影响现有 web 登录。
- 缓解：按 `state.flow` 或显式 query 参数分流，保留现有 web 主路径不变。

## 8. 里程碑
- M1：`core` 提供 desktop 登录事务 API 与测试
- M2：`soul-ui` 提供 desktop 回调桥接
- M3：`soul-desktop` 接入 start/poll/exchange，并完成联调验证

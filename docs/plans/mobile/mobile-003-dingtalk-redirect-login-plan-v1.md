---
id: mobile-003
title: Soul Mobile DingTalk Redirect Login Plan
type: plan
status: draft
track: mobile
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/mobile/mobile-003-dingtalk-redirect-login-requirement.md
  - docs/summary/mobile-002-phase2-refactor-summary-20260312.md
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md
---

# Soul Mobile 钉钉跳转登录实施计划

> 当前判断：移动端不能直接复用 Web 的“页面内扫码完成登录”模型，也不适合只在 App 内裸调 `POST /auth/dingtalk`。推荐方案是“后端事务启动 + HTTPS 回调桥 + App deep link 回流 + App 内 token 交换”。

## 1. 当前现状

### 1.1 移动端已有基础

1. [soul-mobile/src/api/auth.js](../../../soul-mobile/src/api/auth.js) 已有 `dingtalkLogin(authCode)` 和 `getDingtalkConfig()`
2. [soul-mobile/src/contexts/AuthContext.js](../../../soul-mobile/src/contexts/AuthContext.js) 已有 `loginWithDingtalk(authCode)`，并且登录后会拉 `/auth/me`、写入本地登录态
3. [soul-mobile/src/constants/config.js](../../../soul-mobile/src/constants/config.js) 已有 API 地址解析与 Expo `extra` 支撑

### 1.2 当前明确缺口

1. [soul-mobile/src/screens/LoginScreen.js](../../../soul-mobile/src/screens/LoginScreen.js) 没有钉钉入口
2. [soul-mobile/app.json](../../../soul-mobile/app.json) 没有 `scheme`、没有任何回调唤起配置
3. 代码中没有 `Linking`、没有回调 dedupe、没有冷启动 URL 恢复逻辑
4. 现有移动端 API 层只有“拿到 `authCode` 之后直接登录”的假设，没有事务启动和 `state` 校验
5. 当前仓库里只有桌面端已经做了“HTTPS 回调页桥接”的能力，移动端没有对应通道

## 2. 推荐目标流

推荐的首版链路如下：

```text
Soul Mobile
  -> POST /api/v1/auth/dingtalk/mobile/start
  -> 获取 app_key / redirect_uri / state / expires_at
  -> 唤起钉钉授权

DingTalk
  -> redirect 到 HTTPS 回调页（soul-ui 登录页或专用 callback bridge）

HTTPS 回调页
  -> 识别 mobile state
  -> deep link 回流到 soul-mobile
     soulmobile://auth/dingtalk?authCode=...&state=...

Soul Mobile
  -> 捕获 deep link
  -> POST /api/v1/auth/dingtalk/mobile/exchange
  -> 获取 access_token / refresh_token
  -> GET /api/v1/auth/me
  -> 进入首页
```

这样做的原因：

1. 当前钉钉配置和现有环境变量都偏向 HTTPS 回调，不适合直接把自定义 scheme 作为 DingTalk 的首版 redirect URI
2. JWT 不需要经过浏览器 URL
3. `state`、组织、过期时间、配置快照都可以放在后端事务里统一校验
4. 这个模型和当前 desktop 已经落地的事务式 DingTalk 流一致，复用心智成本低

## 3. 设计决策

### 3.1 是否集成原生 DingTalk SDK

结论：首版不做。

原因：

1. 当前项目是 Expo 应用，先走 redirect + deep link 方案更稳
2. 真正的前置缺口不是 SDK，而是事务态、回调桥和 App 回流
3. SDK 集成可以作为后续体验优化，不应阻塞首版能力落地

### 3.2 是否复用现有 `POST /auth/dingtalk`

结论：不直接作为首版主流程。

原因：

1. 它只适合“客户端已经拿到可信 `authCode`”的场景
2. 它没有移动端事务态、TTL、状态校验和配置快照保护
3. 它不足以支撑 HTTPS 回调页与移动 App 之间的桥接安全边界

### 3.3 是否复用 desktop 事务模型

结论：推荐复用思路，但不要求 1:1 复制 API。

建议做法：

1. 抽象出一个通用的 DingTalk 登录事务服务，区分 `desktop / mobile`
2. 或在现有 desktop 事务模型基础上，增补一个 `mobile` 通道
3. 不建议再做一套完全平行但相互复制的状态机

## 4. 改造范围

### 4.1 `soulstore-core`

需要做的事情：

1. 新增或扩展“移动端钉钉登录事务”接口
2. 支持服务端签发和校验移动端 `state`
3. 支持事务 TTL、组织校验、配置快照校验、重复消费保护
4. 返回 `TokenResponse` 供移动端直接登录
5. 审计登录来源为 `mobile`

推荐 API 形态：

1. `POST /api/v1/auth/dingtalk/mobile/start`
2. `POST /api/v1/auth/dingtalk/mobile/exchange`

其中：

1. `start` 负责生成事务、返回公开配置与 `state`
2. `exchange` 负责接收 App 回流的 `authCode + state` 并返回 JWT

### 4.2 `soul-ui`

需要做的事情：

1. 在现有登录回调页中识别 `mobile` 状态前缀，或新增一个专用 HTTPS callback bridge 页面
2. 对来自钉钉的 `authCode + state` 做最小处理
3. 尝试用 deep link 唤起 `soul-mobile`
4. App 未安装或唤起失败时，展示明确提示

推荐方向：

1. 优先复用现有登录回调页逻辑，避免额外新站点
2. 但要把 desktop 与 mobile 分支清晰隔离，避免回调页逻辑继续耦合

### 4.3 `soul-mobile`

需要做的事情：

1. 登录页新增钉钉入口、组织选择和处理中状态
2. App 配置增加 `scheme`
3. 接入 `Linking` 处理 deep link
4. 支持冷启动和热启动回调
5. 本地记录 in-flight 登录事务，防止重复消费
6. 登录成功后复用现有 `AuthContext` 完成 token 持久化与 `/auth/me`

## 5. 分阶段实施

### Phase 1：协议和事务设计

目标：把三端契约定清楚。

任务：

1. 明确 `mobile/start` 和 `mobile/exchange` 的请求 / 响应结构
2. 明确移动端 `state` 前缀与字段格式
3. 明确 HTTPS callback bridge 的 URL 形式
4. 明确 App deep link 形式，例如 `soulmobile://auth/dingtalk`
5. 明确多组织登录时 `org_id` 的传递与校验规则

产出：

1. API 契约
2. 状态机草图
3. Deep link 规范

### Phase 2：`soulstore-core` 事务支持

目标：后端具备移动端事务式登录能力。

任务：

1. 复用或扩展现有 DingTalk 事务模型
2. 增加移动端事务启动接口
3. 增加移动端 token 交换接口
4. 统一错误码与错误文案
5. 增加针对 mobile 通道的测试

重点校验：

1. 事务过期
2. 组织不匹配
3. 配置变更
4. 重复消费
5. 用户不存在或 inactive

### Phase 3：`soul-ui` HTTPS 回调桥

目标：把钉钉回调从网页稳定回流到 App。

任务：

1. 登录页或 callback bridge 页识别 mobile flow
2. 解析 `authCode + state`
3. 组装 deep link 并唤起 App
4. 处理未安装 App 或 deep link 失败的页面反馈

### Phase 4：`soul-mobile` 登录入口与回调处理

目标：App 完整接住这条链。

任务：

1. 登录页新增钉钉入口
2. 如有多组织，新增组织选择
3. 增加 `Linking` 监听与冷启动 URL 解析
4. 实现登录事务本地暂存与 dedupe
5. 调 `mobile/exchange`
6. 成功后复用现有 `AuthContext`

### Phase 5：真机联调和回归

目标：确保真实设备行为稳定。

任务：

1. iOS 真机冒烟
2. Android 真机冒烟
3. 热启动回调验证
4. 冷启动回调验证
5. 登录取消和失败提示验证
6. 用户名 / 密码登录回归

## 6. 关键风险

1. 钉钉开放平台对 redirect URI 的约束可能要求继续走 HTTPS，不适合直接回调自定义 scheme
2. Expo / React Native 在冷启动 deep link 收口上容易出现 race condition
3. App 回流后如果 URL 被重复分发，容易重复消费 `authCode`
4. 多组织登录如果只靠前端记忆，容易出现 org 漂移，所以必须有服务端事务态
5. 若后续还要支持桌面 / Web / 移动统一事务，当前实现过于分叉会导致维护成本上升

## 7. Open Questions

1. 首版是否要求未安装钉钉时提供浏览器降级，而不是仅提示安装钉钉
2. 首版是否需要支持个人设置页内“绑定钉钉”与移动端登录共用同一回调桥
3. `mobile` 通道应当完全复用现有 desktop 事务表，还是抽象成通用 `dingtalk_login_transactions`
4. 是否需要为移动端单独定义更短的事务 TTL

## 8. 建议的交付顺序

推荐按下面顺序落地：

1. 先定 API 和回调协议
2. 再做 `soulstore-core` 事务接口
3. 再做 `soul-ui` callback bridge
4. 最后做 `soul-mobile` 登录入口与 deep link 收口

原因：

1. 移动端 UI 不是最先阻塞项
2. 最先要稳定的是“回调能不能安全回到 App”
3. 只有协议和后端事务定了，移动端才不会返工

---
id: mobile-003
title: Soul Mobile DingTalk Redirect Login Requirement
type: requirement
status: draft
track: mobile
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/summary/mobile-001-phase1-alpha-summary-20260307.md
  - docs/summary/mobile-002-phase2-refactor-summary-20260312.md
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md
---

# Soul Mobile 钉钉跳转登录需求说明书

> 目标：让 `soul-mobile` 在真机 iOS / Android 上支持“从 App 发起钉钉授权，再回到 App 完成登录”的移动端登录闭环。本文档只定义需求，不包含实现代码。

## 1. 背景

当前 `soul-mobile` 的登录实现还停留在“用户名密码为主、钉钉接口预留”的阶段：

1. [soul-mobile/src/api/auth.js](../../../soul-mobile/src/api/auth.js) 已经预留了 `dingtalkLogin(authCode)` 和 `getDingtalkConfig()`，但仍是假设 App 已经直接拿到 `authCode`
2. [soul-mobile/src/contexts/AuthContext.js](../../../soul-mobile/src/contexts/AuthContext.js) 暴露了 `loginWithDingtalk(authCode)`，但当前登录页没有调用它
3. [soul-mobile/src/screens/LoginScreen.js](../../../soul-mobile/src/screens/LoginScreen.js) 只有用户名 / 密码表单，没有钉钉入口、组织选择、回调处理中状态
4. [soul-mobile/app.json](../../../soul-mobile/app.json) 当前没有 `scheme`、没有 deep link 配置，也没有任何 App 回调入口
5. [soul-mobile/src/constants/config.js](../../../soul-mobile/src/constants/config.js) 只负责 API 地址推导，没有钉钉回跳地址、回调来源和真机唤起链路的运行时配置
6. [soul-mobile/.env.example](../../../soul-mobile/.env.example) 虽然有 `EXPO_PUBLIC_DINGTALK_REDIRECT_URI=https://your-domain.com/auth/dingtalk`，但移动端当前没有把这个 HTTPS 回调真正接成“网页桥接后返回 App”

因此，移动端现在并不具备真正可用的钉钉登录能力。它缺的不是“再加一个按钮”，而是完整的移动端 OAuth 跳转闭环：

1. App 发起登录事务
2. 唤起钉钉授权
3. 钉钉跳回 HTTPS 回调页
4. HTTPS 回调页再把结果桥接回 App
5. App 用回调结果向 `soulstore-core` 换取 JWT

## 2. 目标

本需求的目标是让用户在 `soul-mobile` 中完成以下链路：

1. 在登录页点击“钉钉登录”
2. 如有必要，先选择目标组织
3. App 发起一次移动端钉钉登录事务
4. App 跳转到钉钉授权页或钉钉 App
5. 钉钉完成授权后跳到平台 HTTPS 回调页
6. HTTPS 回调页自动把 `authCode + state` 回流到 `soul-mobile`
7. `soul-mobile` 向 `soulstore-core` 换取 JWT 并完成登录
8. 成功后进入移动端首页；失败时给出明确提示并允许重试

## 3. 核心原则

1. 首版聚焦“真机跳转登录闭环”，不要求集成原生钉钉 SDK
2. 首版保留用户名 / 密码登录，钉钉登录是并列入口，不替换原有登录方式
3. 移动端回调必须支持 App 冷启动和前台热启动两种场景
4. 不允许在跳转 URL 中直接暴露平台 JWT，JWT 只能由 App 向 `soulstore-core` 安全换取
5. 组织维度登录必须和现有组织级钉钉配置体系兼容，不能退回平台级单一配置假设
6. 首版优先采用“HTTPS 回调桥 + App deep link 回流”的结构，避免直接依赖 DingTalk 对自定义 scheme 的原生重定向能力
7. 登录状态、失败原因、取消行为必须对用户可见，不允许静默失败

## 4. 当前实现基线

### 4.1 已有基础

1. 移动端已有 token 存储与登录态恢复机制，可直接复用 [soul-mobile/src/contexts/AuthContext.js](../../../soul-mobile/src/contexts/AuthContext.js)
2. 移动端已对接 `POST /api/v1/auth/login`、`POST /api/v1/auth/dingtalk`、`GET /api/v1/auth/me`
3. `soulstore-core` 已经有 Web 钉钉登录和组织级公开配置接口
4. `soul-ui` 登录页已经支持识别 `soulstore-desktop:` 状态并完成桌面端回调桥接，这证明“HTTPS 回调页作为桥”在当前仓库中是成立的能力形态

### 4.2 明确缺口

1. 移动端没有钉钉登录按钮和组织选择 UI
2. 移动端没有任何 `Linking` / deep link 收口逻辑
3. 移动端没有 App scheme 或 universal link 配置
4. 现有 `POST /api/v1/auth/dingtalk` 假设客户端已经稳定拿到 `authCode`，缺少移动端事务态、`state` 校验和回调来源约束
5. 当前 HTTPS 回调页不会识别“mobile flow”，也不会回流到 App
6. 没有冷启动回调恢复、重复消费去重、取消登录恢复等移动端特有处理

## 5. 用户场景

### 场景 1：用户通过钉钉登录进入 App

1. 用户打开 `soul-mobile`
2. 在登录页选择“钉钉登录”
3. 如存在多组织登录入口，用户先选择目标组织
4. App 发起钉钉登录事务并唤起授权
5. 授权成功后回到 App
6. App 自动完成登录并进入首页

### 场景 2：用户取消授权

1. 用户已跳转到钉钉授权页
2. 用户主动取消或关闭授权页
3. App 返回登录页
4. 页面展示“授权已取消”或等价提示
5. 用户可重新发起登录

### 场景 3：App 被系统回收后再通过回调唤起

1. 用户发起钉钉登录后，`soul-mobile` 退到后台
2. App 在后台被系统回收
3. 授权完成后，系统通过 deep link 重新唤起 App
4. App 能恢复本次登录流程并继续完成换 token

### 场景 4：组织维度登录

1. 用户所属企业有自己的钉钉组织配置
2. 用户在移动端选择对应组织
3. 后续回调与换 token 都绑定到该组织，不允许串组织登录

## 6. 功能需求

### F1：登录页新增钉钉登录入口

1. 登录页需同时支持：
   - 用户名 / 密码登录
   - 钉钉登录
2. 当平台存在多个可公开钉钉登录组织时，移动端必须支持组织选择
3. 当平台只有一套可公开配置时，可自动选中默认组织
4. 登录页需有明确的“跳转中 / 回调处理中 / 登录完成 / 登录失败”状态提示

### F2：移动端登录事务启动

1. 移动端在跳转钉钉前，必须先向后端申请一次移动端登录事务
2. 事务返回内容至少应包含：
   - `app_key`
   - `redirect_uri`
   - `state`
   - `expires_at`
   - `org_id`
   - `redirect`
3. 该事务必须具备过期控制与一次性消费约束
4. 移动端不得直接本地拼装不受后端约束的 `state`

### F3：HTTPS 回调桥接到 App

1. 钉钉开放平台配置的 `redirect_uri` 首版继续使用 HTTPS 页面
2. HTTPS 回调页必须识别“mobile flow”
3. HTTPS 回调页在拿到 `authCode + state` 后，应尝试唤起 `soul-mobile`
4. App 收到回调后，必须能识别：
   - `authCode`
   - `state`
   - 登录来源为 `mobile`
5. 若 App 未安装，HTTPS 页面需展示明确提示，而不是空白页

### F4：App 内完成 token 交换

1. `soul-mobile` 收到回调后，必须向 `soulstore-core` 进行一次安全的 token 交换
2. JWT 只能通过这次安全交换返回给 App，不允许直接出现在回跳 URL 中
3. 交换成功后：
   - 持久化 token
   - 拉取 `/auth/me`
   - 更新登录态
   - 跳转首页
4. 交换失败后：
   - 清理本次临时事务状态
   - 停留在登录页或安全的中间页
   - 给出可理解错误文案

### F5：冷启动 / 热启动回调处理

1. App 前台运行时收到 deep link，必须能即时接住并继续登录
2. App 冷启动时若启动 URL 带有钉钉回调参数，也必须能继续登录
3. 同一个 `authCode` 不得被重复消费
4. 失败后允许重试，但新的登录必须启动新的事务

### F6：安全与约束

1. `state` 必须由服务端签发并可校验
2. 登录事务必须有 TTL
3. 组织不匹配、配置变更、事务过期、重复消费都必须有明确错误返回
4. 移动端本地只缓存必要的短期事务状态，不缓存明文敏感配置
5. 登录成功后仍沿用现有 token 安全存储机制

### F7：兼容与回退

1. 用户名 / 密码登录行为不变
2. 未配置钉钉的环境中，登录页可隐藏钉钉入口
3. 若钉钉回调失败，用户仍可回到密码登录
4. 首版不要求设置页内绑定 / 解绑钉钉，只要求登录页完成“登录”这条主链路

## 7. 数据与接口要求

1. 移动端不得依赖硬编码 `AppKey` 完成登录，运行时配置应来自后端
2. 后端需提供面向移动端事务启动与 token 交换的接口，或在现有事务模型上扩展出移动端通道
3. 组织维度登录必须复用现有组织级钉钉配置，不新增“移动端单独一套组织配置”
4. 后端应保留登录审计能力，至少能区分 `web / desktop / mobile` 来源

## 8. 边界与非目标

1. 首版不要求集成原生钉钉 SDK
2. 首版不要求在设置页中支持钉钉绑定 / 解绑
3. 首版不要求支持 Web 平台的移动端同形态回调
4. 首版不要求支持未安装钉钉时的完整 H5 降级闭环
5. 首版不要求做扫码登录历史记录、多账号切换等增强体验

## 9. 验收标准

1. 在真机 iOS / Android 上，用户可以从登录页发起钉钉登录，并最终进入首页
2. App 前台 / 后台 / 冷启动三种回调场景都能完成登录
3. 多组织场景下，用户选择的组织会贯穿整个登录事务，不会串组织
4. 登录链路中不会通过 URL 明文返回 JWT
5. 取消授权、事务过期、组织不匹配、重复消费都能得到明确错误提示
6. 用户名 / 密码登录路径不受影响

## 10. 成功判定

如果满足以下条件，则认为本需求完成：

1. `soul-mobile` 登录页出现稳定可用的钉钉入口
2. 移动端能通过钉钉授权并回流到 App
3. `soulstore-core` 能安全完成移动端 token 交换
4. 真实设备上完成一次完整的授权登录冒烟验证

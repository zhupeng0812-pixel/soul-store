---
id: mobile-004
title: Soul Mobile DingTalk SDK App-First Login Plan
type: plan
status: draft
track: mobile
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/mobile/mobile-004-dingtalk-app-first-login-experience-requirement.md
  - docs/requirements/mobile/mobile-003-dingtalk-redirect-login-requirement.md
  - docs/tests/mobile/mobile-003-dingtalk-redirect-login-test-summary-20260312.md
  - docs/summary/mobile-003-dingtalk-redirect-login-summary-20260312.md
---

# Soul Mobile 钉钉 SDK App-First 登录实施计划

> 当前基线：`mobile-003` 已可用，真实设备人工验证通过。`mobile-004` 不再沿用“无 SDK App-first”路线，而是切到“钉钉官方登录 SDK 优先，H5 兜底”。

## 1. 目标

1. Android 优先接入钉钉官方登录 SDK
2. SDK 成功时直接在 App 内完成 Soul 登录
3. SDK 不可用或失败时自动回退到 `mobile-003` 的 H5 闭环
4. iOS 作为第二阶段单独推进

## 2. 路线决策

### 2.1 为什么改成 SDK-first

原因很明确：

1. 官方存在 Android / iOS 应用授权登录 SDK 文档，说明这是正式支持路线
2. 对“原生 App 优先吊起钉钉”的目标而言，SDK 方案比纯 H5 更贴合
3. 当前 `mobile-003` 已经把 fallback 链路做通，SDK 可以作为体验增强而不是成败单点

### 2.2 为什么 Android 先做

当前工程状态决定了优先级：

1. `[soul-mobile/android](/Users/damon/works2/soul-store/soul-mobile/android)` 已存在，可直接集成原生能力
2. `soul-mobile/ios` 当前不存在，iOS 接 SDK 前还需要先生成和维护原生工程
3. Android 更适合作为 `mobile-004` 的首个落地点

### 2.3 保留 fallback 的原因

即使接了 SDK，也不能删掉 `mobile-003`：

1. 未安装钉钉时仍需要可用登录路径
2. SDK 集成初期稳定性需要真实设备验证
3. Expo / 原生桥接问题不能影响线上登录成功率

## 3. 推荐架构

### 3.1 主链路

```text
Soul Mobile
  -> JS 登录入口
  -> RN 原生桥 / Expo 原生扩展
  -> DingTalk Login SDK
  -> 返回 authCode
  -> soulstore-core 登录接口
  -> 存储 token / 拉取 auth/me
  -> 进入首页
```

### 3.2 兜底链路

```text
Soul Mobile
  -> SDK 不可用 / 调起失败 / 用户取消
  -> 退回 mobile-003
  -> POST /auth/dingtalk/mobile/start
  -> H5 授权 + callback bridge
  -> POST /auth/dingtalk/mobile/exchange
  -> 进入首页
```

## 4. 服务端策略

推荐最小化后端改造。

### 4.1 首选方案

1. SDK 返回 `authCode`
2. App 继续传 `org_id`
3. 后端优先复用现有 `POST /api/v1/auth/dingtalk`

### 4.2 何时补专用接口

仅在以下情况再新增专用接口：

1. 需要区分 `mobile_sdk` 与其他来源
2. 需要单独记录审计或埋点
3. 需要对 SDK 错误码做专门映射

## 5. 改造范围

### 5.1 soul-mobile

Android Phase 1 需要完成：

1. 引入钉钉官方 Android 登录 SDK
2. 增加 React Native 原生桥接层或 Expo 原生扩展
3. 调整 Android 原生配置
4. 在 JS 层封装 `startDingtalkSdkLogin`
5. 登录页按“SDK 优先，H5 fallback”组织流程
6. 完成成功、取消、失败、fallback 四类状态处理

### 5.2 soulstore-core

最小改造优先：

1. 评估现有 `/auth/dingtalk` 是否足够承接 SDK `authCode`
2. 若足够，则不新增接口
3. 若不够，再补 `mobile sdk` 专用入口和日志

### 5.3 soul-ui

原则上不再承担主链路职责，只保留 fallback 支撑：

1. 继续保留现有 callback bridge
2. 保证 fallback 不回归
3. 如有必要补更明确的失败提示

### 5.4 iOS

作为第二阶段准备项：

1. 生成 `ios/` 工程
2. 接入官方 iOS 登录 SDK
3. 补 URL scheme / 回调处理
4. 完成与 Android 对齐的 JS 接口

## 6. 分阶段实施

### Phase 0：原生接入方案设计

目标：把 Android SDK 接入面梳理清楚。

任务：

1. 确认采用“直接维护原生工程”还是“Expo config plugin + prebuild”方案
2. 设计 JS API 形态，例如 `startDingtalkSdkLogin({ orgId })`
3. 明确 Android 回调流转和错误码映射
4. 明确 fallback 触发条件

产出：

1. Android 原生桥接设计
2. JS 层接口定义
3. fallback 状态机

### Phase 1：Android SDK 接入

目标：跑通 Android 主链路。

任务：

1. 集成官方 Android 登录 SDK
2. 完成原生桥接
3. 打通 App 内拿 `authCode`
4. 接上 Soul 登录态恢复
5. 保持现有用户名密码登录不回归

### Phase 2：Fallback 与交互收口

目标：把失败分支做稳。

任务：

1. SDK 不可用时自动回退 H5
2. 用户取消授权时给出明确提示
3. 登录页状态文案区分“正在打开钉钉 / 正在网页登录 / 正在登录”
4. 对关键链路补日志

### Phase 3：Android 真机回归

目标：确认 Android 可交付。

任务：

1. 已安装钉钉的主链路验证
2. 未安装钉钉的 fallback 验证
3. 异常中断和取消授权验证
4. release 包构建与安装验证

### Phase 4：iOS 规划或实施

目标：决定 iOS 是进入实现还是保留后续。

任务：

1. 生成并整理 `ios/` 工程
2. 评估 iOS SDK 接入成本
3. 若条件允许，再进入 iOS 实施

## 7. 关键风险

1. Expo 项目接入原生 SDK 后，开发和打包链路复杂度会上升
2. Android 回调与 Activity 配置若处理不当，容易出现登录完成但 App 收不到结果
3. SDK 合规要求若处理不完整，后续存在上线风险
4. iOS 当前没有原生工程，不能与 Android 同期承诺
5. 如果过早删除 H5 fallback，会直接降低可用性

## 8. 阶段门禁

1. Android SDK 主链路未跑通前，不进入 iOS 开发
2. Android SDK 主链路若稳定性不足，必须先保底 fallback，再考虑推广
3. H5 fallback 未通过回归，不允许把 SDK 路线合入主干

## 9. 官方来源

1. Android 应用授权登录接入流程：<https://dingtalk.apifox.cn/doc-3522093>
2. iOS 应用授权登录接入流程：<https://dingtalk.apifox.cn/doc-3522100>
3. Android 登录 SDK 合规指南：<https://dingtalk.apifox.cn/doc-3527329>

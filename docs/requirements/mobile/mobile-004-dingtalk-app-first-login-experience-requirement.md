---
id: mobile-004
title: Soul Mobile DingTalk SDK App-First Login Requirement
type: requirement
status: draft
track: mobile
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/mobile/mobile-003-dingtalk-redirect-login-requirement.md
  - docs/plans/mobile/mobile-003-dingtalk-redirect-login-plan-v1.md
  - docs/tests/mobile/mobile-003-dingtalk-redirect-login-test-summary-20260312.md
  - docs/summary/mobile-003-dingtalk-redirect-login-summary-20260312.md
---

# Soul Mobile 钉钉 SDK App-First 登录需求

## 1. 背景

`mobile-003` 已完成首版钉钉登录闭环，当前链路可用，但体验仍是 “Soul Mobile -> 钉钉 H5 / 回调桥 -> Soul Mobile”。如果要进一步提升体验，单靠无 SDK 的 H5 跳转已经接近上限，更合理的方向是接入钉钉官方移动端登录 SDK，让移动端优先走原生 App 授权能力。

## 2. 官方核对结论

基于 2026-03-12 对钉钉官方公开文档的核对，当前可确认的事实如下：

1. 钉钉官方有面向原生移动应用的登录 SDK 接入文档：
   - [Android应用授权登录接入流程](https://dingtalk.apifox.cn/doc-3522093)
   - [iOS 应用授权登录接入流程](https://dingtalk.apifox.cn/doc-3522100)
   - [Android登录SDK合规指南](https://dingtalk.apifox.cn/doc-3527329)
2. 这说明“原生 App 通过官方登录 SDK 接入钉钉授权登录”是官方明确支持的路线，比“无 SDK 直接拼接 OAuth URL”更适合作为 `mobile-004` 的主方向。
3. 针对无 SDK 方案，官方公开教程仍主要集中在 H5、第三方网站、钉钉内免登等场景，因此这类文档不应再作为 `mobile-004` 的主要依据。
4. 当前项目现实约束是：
   - `[soul-mobile/package.json](/Users/damon/works2/soul-store/soul-mobile/package.json)` 基于 Expo 54
   - `[soul-mobile/android](/Users/damon/works2/soul-store/soul-mobile/android)` 已存在
   - `soul-mobile/ios` 当前不存在
5. 因此 `mobile-004` 的合理落地顺序是：
   - Phase 1：Android SDK 优先
   - Phase 2：iOS SDK
   - 同时保留 `mobile-003` 的 H5 闭环作为 fallback

## 3. 决策

`mobile-004` 正式调整为 “钉钉登录 SDK 优先” 方案：

1. Android 优先接入官方登录 SDK
2. iOS 作为第二阶段，不阻塞 Android 首版落地
3. 当前 `mobile-003` 不废弃，继续作为未安装钉钉、SDK 失败或平台未覆盖时的兜底链路

## 4. 目标

1. 设备条件满足时，`soul-mobile` 优先使用钉钉官方登录 SDK 发起授权
2. App 在拿到 `authCode` 后直接完成 Soul 登录，不再强依赖浏览器回调桥
3. 当 SDK 路径不可用时，自动回退到 `mobile-003` 的 H5 登录链路
4. Android 首先达标，iOS 明确列为后续阶段

## 5. 用户体验目标

主链路：

```text
Soul Mobile
  -> 调起 DingTalk Login SDK
  -> DingTalk App / 官方授权承载页
  -> Soul Mobile 收到 authCode
  -> 调用 soulstore-core 登录
  -> 进入登录态
```

兜底链路：

```text
Soul Mobile
  -> SDK 不可用 / 失败
  -> 回退到 mobile-003 的 H5 登录链路
  -> HTTPS callback bridge
  -> 返回 soul-mobile
  -> 完成 exchange 登录
```

## 6. 范围

### In Scope

1. `soul-mobile` Android 端接入钉钉官方登录 SDK
2. `soul-mobile` 增加原生桥接或 Expo 原生扩展能力
3. `soul-mobile` 登录页增加 SDK 优先、H5 fallback 的分支控制
4. `soulstore-core` 适配 SDK 返回 `authCode` 的登录链路
5. 保留 `mobile-003` 的 H5 fallback

### Out of Scope

1. 在本阶段完全移除 H5 登录链路
2. 在 Android 首版之外同时完成 iOS SDK 落地
3. 继续把“无 SDK App-first”作为主要实现方向

## 7. 关键约束

1. Expo Go 不足以承载这类原生 SDK 集成，必须使用 prebuild / dev build / 原生工程构建链路
2. Android 首版需要尽量复用现有 `[soul-mobile/android](/Users/damon/works2/soul-store/soul-mobile/android)` 工程，避免先做无关重构
3. iOS 因当前没有原生工程，不能与 Android 同步承诺交付
4. 必须遵守官方 SDK 合规要求，尤其是隐私政策展示、用户同意时机和初始化约束
5. `mobile-003` 的 H5 登录闭环必须保留，不能因 SDK 接入导致登录成功率下降

## 8. 后端约束

推荐优先复用现有登录能力，而不是重新设计一整套后端协议：

1. 若 SDK 直接返回 `authCode`，优先评估复用现有 `POST /api/v1/auth/dingtalk`
2. 若需要区分来源、补审计或补错误映射，再评估新增 `mobile/sdk` 专用接口
3. `mobile-003` 的 `mobile/start -> mobile/exchange` 事务链路继续保留给 H5 fallback 使用

## 9. 验收标准

1. Android 设备安装钉钉且 SDK 路径可用时，点击“钉钉登录”优先走 SDK 授权链路
2. Android 设备未安装钉钉或 SDK 调用失败时，自动回退到 `mobile-003` 的 H5 链路，用户仍可成功登录
3. Android 真机至少完成一轮 SDK 主链路验证
4. Android 真机至少完成一轮 H5 fallback 验证
5. 失败场景有明确提示，不出现卡死、白屏或无响应
6. 本阶段若 iOS 未开发完成，必须在文档和交付说明中明确标注

## 10. 官方来源

1. Android 应用授权登录接入流程：<https://dingtalk.apifox.cn/doc-3522093>
2. iOS 应用授权登录接入流程：<https://dingtalk.apifox.cn/doc-3522100>
3. Android 登录 SDK 合规指南：<https://dingtalk.apifox.cn/doc-3527329>
4. 官方教程首页：<https://open.dingtalk.com/tutorial/>

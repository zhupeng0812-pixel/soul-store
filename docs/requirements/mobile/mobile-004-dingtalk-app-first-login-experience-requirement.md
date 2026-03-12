---
id: mobile-004
title: Soul Mobile DingTalk App-First Login Experience Requirement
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

# Soul Mobile 钉钉 App 优先唤起登录体验需求

## 1. 背景

`mobile-003` 已完成首版钉钉登录闭环，当前链路可用，但体验仍偏“App -> 钉钉 H5 -> 回调桥 -> App”。如果设备已安装钉钉，优先直接唤起钉钉 App 完成授权，再自动返回 `soul-mobile`，整体体验会更顺滑，也更接近用户预期。

## 2. 目标

1. 设备已安装钉钉时，优先唤起钉钉 App 进入授权链路
2. 授权完成后尽量无感地自动回跳 `soul-mobile`
3. 若唤起钉钉 App 失败，自动回退到当前 H5 登录链路
4. 在本阶段内不要求集成原生钉钉 SDK

## 3. 用户体验目标

理想链路：

```text
Soul Mobile
  -> 优先唤起 DingTalk App
  -> DingTalk 内完成授权
  -> 回调到 HTTPS bridge
  -> 自动返回 soul-mobile
  -> 完成 exchange 登录
```

兜底链路：

```text
Soul Mobile
  -> 无法唤起 DingTalk App
  -> 回退到现有 H5 授权页
  -> HTTPS bridge
  -> 返回 soul-mobile
```

## 4. 范围

### In Scope

1. `soul-mobile` 登录入口的“App-first”唤端策略
2. 钉钉已安装检测与失败回退策略
3. `soul-ui` 回调桥页的自动回跳与提示优化
4. 保持复用 `mobile-003` 已上线的后端事务接口

### Out of Scope

1. 原生钉钉 SDK 集成
2. 全量改写现有移动端钉钉登录事务模型
3. 替换当前 H5 链路为唯一登录方式

## 5. 约束

1. 必须以钉钉官方公开支持的授权与唤端能力为前提
2. 不得破坏当前已可用的 `mobile/start -> mobile/exchange` 登录闭环
3. H5 链路必须保留为 fallback

## 6. 验收标准

1. Android 设备安装钉钉时，点击“钉钉登录”优先进入钉钉 App 授权链路
2. 唤端失败时，自动回退到当前 H5 链路，用户仍可成功登录
3. 授权完成后能自动返回 `soul-mobile`
4. 完整链路支持至少一次 Android 真机验证通过
5. 失败场景有明确提示，不出现无响应或白屏

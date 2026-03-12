---
id: mobile-004
title: Soul Mobile DingTalk App-First Login Plan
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

# Soul Mobile 钉钉 App 优先唤起登录实施计划

> 当前基线：`mobile-003` 已可用，真实设备人工验证通过。下一步不是重写登录闭环，而是在不破坏现有链路的前提下，把体验从 “H5 可用” 提升到 “App-first 更顺滑”。

## 1. 目标

1. 优先唤起钉钉 App 完成授权
2. 授权完成后自动回跳 `soul-mobile`
3. 无法唤端时平滑回退到现有 H5 链路
4. 不在本阶段引入原生钉钉 SDK

## 2. 核心策略

### 2.1 双通道策略

保留两条链路：

1. 主链路：`App-first`
2. 兜底链路：当前 `H5 redirect + callback bridge`

这样做的原因：

1. 现有后端事务接口已经稳定，不需要重做
2. 唤端能力受设备、钉钉版本和官方约束影响，不能把登录成功率压在单一路径上
3. 回退到 H5 可以确保交付风险可控

### 2.2 优先验证官方支持能力

在真正开发前，先确认以下能力是否可稳定使用：

1. 钉钉是否提供公开可用的 App 唤起授权方式
2. 当前组织和应用配置是否允许该授权方式
3. Android 与 iOS 的行为是否一致

如果官方只支持通过 H5 或特定链接间接唤端，则按“可公开支持的方式”实现，不做私有或不可维护的 Hack。

## 3. 改造范围

### 3.1 soul-mobile

需要做的事情：

1. 在点击“钉钉登录”后优先判断是否存在可用的钉钉 App 唤起路径
2. 若存在，先走 App-first 链路
3. 若不存在或唤起失败，自动切回当前 H5 链路
4. 在 UI 上给出更明确的“正在打开钉钉 / 正在返回 App / 已回退到网页授权”提示

### 3.2 soul-ui

需要做的事情：

1. 回调桥页优化自动返回体验
2. 增加自动返回失败时的手动返回入口
3. 记录最小必要日志，便于定位唤端失败和回跳失败

### 3.3 soulstore-core

原则上不做大改，主要保持现有接口稳定：

1. 继续复用 `POST /api/v1/auth/dingtalk/mobile/start`
2. 继续复用 `POST /api/v1/auth/dingtalk/mobile/exchange`
3. 仅在确有必要时补字段或补日志

## 4. 分阶段实施

### Phase 0：能力确认

目标：确认“App-first”是否能以官方支持方式落地。

任务：

1. 核对钉钉官方 OAuth / 登录文档和移动端唤端约束
2. 在 Android 真机上验证可行的 DingTalk App 唤起方式
3. 明确 iOS 是否同步支持，若不支持则分平台降级

产出：

1. 可实现的唤端方式清单
2. Android / iOS 支持矩阵
3. 最终实施分支判断规则

### Phase 1：移动端 App-first 发起

目标：登录按钮优先走钉钉 App。

任务：

1. 封装钉钉唤端探测和打开逻辑
2. 保留 H5 回退
3. 将当前状态提示从“等待授权”细分为“正在打开钉钉 / 正在网页授权 / 正在返回 App”

### Phase 2：回调桥优化

目标：从回调页更快、更稳地回到 `soul-mobile`。

任务：

1. 自动回跳逻辑和重试逻辑优化
2. 增加手动返回按钮
3. 增加失败态说明

### Phase 3：联调与质量收口

目标：确认 App-first 不影响现有登录成功率。

任务：

1. Android 真机登录成功验证
2. Android 唤端失败后的 H5 fallback 验证
3. 已安装钉钉 / 未安装钉钉 两类场景验证
4. 现有用户名密码登录回归

## 5. 风险

1. 钉钉 App 唤端能力可能存在官方限制或租户配置依赖
2. 不同 Android ROM 对外部 App 跳转处理不一致
3. 即使成功唤起钉钉，也可能仍通过内置 H5 承载授权页
4. 若回调桥页处理不当，容易出现“已授权但未回到 App”的体验问题

## 6. 建议的验收顺序

1. 先验证 Android App-first 是否能稳定落地
2. 再补 iOS 适配或平台降级说明
3. 最后再评估是否有必要进一步引入原生钉钉 SDK

---
id: desktop-009
title: Soul Desktop DingTalk Desktop Login Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-11
updated: 2026-03-11
related_docs:
  - docs/requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md
  - docs/tests/desktop/desktop-009-dingtalk-desktop-login-acceptance-log-20260311.md
  - docs/summary/desktop-009-dingtalk-desktop-login-summary-20260311.md
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
module: auth-and-login
mainline_stage: delivery
source_tasks:
  - .codex/specflow/tasks/20260311-desktop-dingtalk-sso
---

# Soul Desktop 钉钉 SSO 登录流计划 V1

## 输入文档

1. `desktop-009-dingtalk-desktop-login-requirement.md`
2. `.codex/specflow/tasks/20260311-desktop-dingtalk-sso/spec.md`
3. `rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md`

## 实施顺序

1. 先补 `soulstore-core` Desktop 登录事务接口和数据约束。
2. 再补 `soul-ui` Desktop 固定回调桥页和登录页分流。
3. 最后接入 `soul-desktop` 的 `start -> poll -> exchange` 链路并完成三端验证。

## 核心实现点

### 1. Core 登录事务

1. 新增 Desktop 钉钉登录事务模型和 API。
2. 为事务增加过期、配置快照校验和一次性消费约束。
3. 补数据库迁移和服务端测试。

### 2. Web 回调桥页

1. 登录页支持 Desktop 模式分流。
2. 固定回调桥页只负责写回事务，不直接落最终 JWT。
3. 保持现有 Web 钉钉登录主路径兼容。

### 3. Desktop 登录流

1. Desktop 登录页发起 `start` 获取二维码参数。
2. 通过 `poll` 轮询事务状态。
3. 状态完成后调用 `exchange` 获取最终登录结果。
4. 保留旧 query callback 兜底，避免开发流立刻失效。

## 验证口径

1. `soulstore-core` 迁移执行成功，`tests/test_dingtalk_desktop_login.py` 通过。
2. `soul-ui` 构建通过，Desktop 回调桥页可完成授权回填。
3. `soul-desktop` `npm test` 与 `npm run build` 通过。

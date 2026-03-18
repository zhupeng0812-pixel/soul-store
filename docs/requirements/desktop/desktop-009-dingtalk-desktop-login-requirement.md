---
id: desktop-009
title: Soul Desktop DingTalk Desktop Login Requirement
type: requirement
status: draft
track: desktop
owner: codex
created: 2026-03-11
updated: 2026-03-11
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/plans/desktop/desktop-009-dingtalk-desktop-login-plan-v1.md
  - docs/tests/desktop/desktop-009-dingtalk-desktop-login-acceptance-log-20260311.md
  - docs/summary/desktop-009-dingtalk-desktop-login-summary-20260311.md
module: auth-and-login
mainline_stage: delivery
source_tasks:
  - .codex/specflow/tasks/20260311-desktop-dingtalk-sso
---

# Soul Desktop 钉钉 SSO 登录流需求

> 文档角色：把 Desktop 钉钉扫码登录从任务记录沉淀为正式需求链路。
> 适用范围：`soulstore-core`、`soul-ui`、`soul-desktop` 的 Desktop 钉钉登录闭环。

## 背景

此前 `soul-ui` 已支持钉钉扫码登录，但 `soul-desktop` 仍依赖 renderer 本地页面直接接回调。正式包没有稳定公网回调地址，这条链路无法作为可运维方案长期保留。

当前问题集中在三点：

1. Desktop 无法稳定使用固定的公网回调页。
2. 浏览器桥页不应直接暴露最终 JWT。
3. 需要兼容已有 Web 钉钉登录，不允许因为 Desktop 分流而破坏原扫码流程。

## 目标

1. 在 `soulstore-core` 提供 Desktop 专用的钉钉登录事务接口。
2. 在 `soul-ui` 提供 Desktop 固定回调桥页，只回填登录事务，不在浏览器落 JWT。
3. 在 `soul-desktop` 改为 `start -> poll -> exchange` 登录流，不依赖本地 callback 路由。

## 范围

### P0

1. `soulstore-core` 新增 `start / status / complete / exchange` 登录事务接口。
2. `soul-ui` 登录页支持 Desktop 分流，并提供固定回调桥页。
3. `soul-desktop` 登录页接入新的登录事务流。
4. 补齐核心测试、迁移和构建验证。

### 非目标

1. 不调整钉钉通讯录同步逻辑。
2. 不重做组织级钉钉配置管理。
3. 不扩散到移动端或浏览器插件端登录体验。

## 关键约束

1. 浏览器桥页不能暴露最终 JWT。
2. 登录事务必须具备过期和一次性消费约束。
3. Desktop 正式包不能依赖本地固定回调地址。

## 验收标准

- `soul-desktop` 可在不依赖本地回调地址的情况下完成钉钉扫码登录。
- `soul-ui` 原有 Web 钉钉登录路径保持可用。
- Desktop 登录事务完成后只能交换一次最终 token。
- 相关迁移、测试和构建通过。

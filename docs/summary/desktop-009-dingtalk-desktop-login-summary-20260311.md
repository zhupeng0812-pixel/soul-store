---
id: desktop-009
title: Soul Desktop DingTalk Desktop Login Summary
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-11
updated: 2026-03-11
related_docs:
  - docs/requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md
  - docs/plans/desktop/desktop-009-dingtalk-desktop-login-plan-v1.md
  - docs/tests/desktop/desktop-009-dingtalk-desktop-login-acceptance-log-20260311.md
module: auth-and-login
mainline_stage: delivery
source_tasks:
  - .codex/specflow/tasks/20260311-desktop-dingtalk-sso
---

# desktop-009 钉钉 Desktop 登录总结

## 交付结果

1. `soulstore-core` 新增 Desktop 钉钉登录事务接口和迁移。
2. `soul-ui` 新增 Desktop 固定回调桥页，改成只回填事务。
3. `soul-desktop` 已改为 `start -> poll -> exchange` 登录链路。

## 价值

1. Desktop 正式包不再依赖本地固定回调地址。
2. 浏览器桥页不再暴露最终 JWT。
3. Desktop 与 Web 钉钉登录路径完成分工，但仍保持兼容。

## 遗留与建议

1. 所有部署环境都必须先应用 `023` 迁移。
2. Electron 主进程改动后，开发态需要重启主进程做真实扫码验收。
3. `soul-ui` 现有 `IntroduceView` 测试基线失败应另行处理。

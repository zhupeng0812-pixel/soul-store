---
id: desktop-009-dingtalk-desktop-login-acceptance-log-20260311
title: Soul Desktop DingTalk Desktop Login Acceptance Log 2026-03-11
type: test
status: completed
track: desktop
owner: codex
created: 2026-03-11
updated: 2026-03-11
related_docs:
  - docs/requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md
  - docs/plans/desktop/desktop-009-dingtalk-desktop-login-plan-v1.md
  - docs/summary/desktop-009-dingtalk-desktop-login-summary-20260311.md
module: auth-and-login
mainline_stage: delivery
source_tasks:
  - .codex/specflow/tasks/20260311-desktop-dingtalk-sso
---

# desktop-009 钉钉 Desktop 登录验收记录 2026-03-11

## 范围

- `soulstore-core` Desktop 钉钉登录事务接口
- `soul-ui` Desktop 固定回调桥页
- `soul-desktop` `start -> poll -> exchange` 登录链路

## 功能验收

- [x] `soulstore-core` 已提供 `start / status / complete / exchange`
- [x] `soul-ui` Desktop 回调桥页只回填事务，不在浏览器侧落 JWT
- [x] `soul-desktop` 已切换为新的登录事务流
- [x] Desktop 保留旧 query callback 兜底兼容

## 技术验收

- [x] 新增数据库迁移 `023_dingtalk_desktop_logins.py`
- [x] 登录事务具备过期、配置快照校验和一次性消费约束
- [x] 未做无关重构和依赖升级

## 执行结果

- `cd soul-desktop && npm run build`：通过
- `cd soul-desktop && npm test`：通过
- `cd soul-ui && npm run build`：通过
- `cd soulstore-core && uv run --isolated --with-editable . alembic upgrade head`：通过
- `cd soulstore-core && uv run --isolated --with-editable . pytest tests/test_dingtalk_desktop_login.py -q`：通过

## 已知遗留

- `soul-ui` 现有 `IntroduceView` 测试基线失败与本次改动无关。
- 仍建议在重启后的 Electron 主进程里执行一次真实钉钉扫码 smoke。

## 结论

- 结论：通过
- 备注：代码、构建和核心回归已满足 Desktop 登录闭环要求。

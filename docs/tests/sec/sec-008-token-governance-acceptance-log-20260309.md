---
id: sec-008-test
title: Sec-008 Token Governance Acceptance Log
type: test
status: completed
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-llm-token-governance-plan-v1.md
  - docs/summary/sec-008-token-governance-summary-20260309.md
---

# sec-008 总体验收记录

## 文档定位

- 文档类型：`test`
- 适用范围：`sec-008`
- 目标：记录本次“一次性完整开发”后的整体验收结果

## 验收范围

- 当前方案：采用 `OpenClaw diagnostics / OTel -> SoulStore ingest -> 统一账本`
- 当前交付：统一账本、diagnostics ingest、session snapshot 对账、用户额度闭环、前端管理与监控页面
- 环境说明：OTel Collector 的外部部署属于环境配置项，仓库内代码与配置接入面已完成

## 核心验收项

1. `token_usages` 扩展为统一治理账本
2. diagnostics usage ingest 与 raw event 幂等处理生效
3. session snapshot ingest 与 reconciliation 生效
4. 用户额度 CRUD、预留、结算、阻断生效
5. `Playground` 与 `OpenClaw chat` 全部进入同一治理域
6. 前端额度与监控页面可构建
7. 权限控制未回归破坏

## 自动化验证

1. `cd soulstore-core && uv run alembic upgrade head`：通过
2. `cd soulstore-core && uv run python -m py_compile app/config.py app/main.py app/models/token_usage.py app/api/token_usage.py app/api/chat.py app/api/playground.py app/services/bridge_event_handler.py app/services/deploy_service.py app/services/token_governance_service.py`：通过
3. `cd soulstore-core && uv run pytest tests/test_token_governance.py -q`：`8 passed`
4. `cd soulstore-core && uv run pytest tests/test_phase7.py -q -k 'TokenUsage or send_message_validates_attachment_size or send_message_with_instance_not_found'`：`14 passed, 61 deselected`
5. `cd soulstore-core && uv run pytest tests/test_phase9.py -q -k 'playground'`：`9 passed, 38 deselected`
6. `cd soulstore-core && uv run pytest tests/test_access_control_mvp.py::test_normal_user_cannot_access_admin_management_endpoints -q`：`1 passed`
7. `cd soul-ui && npm run build`：通过

## 验收过程中确认的问题与处理

1. `/api/v1/shells/openclaw` 实际返回 `201`，修正了测试断言
2. reconciliation 默认容忍值过大，会吞掉 `10 tokens` 级别的真实偏差，已将默认值收紧为 `0`
3. 前端构建暴露了几个现成的 TS 未使用项与模板调用问题，已一并修正并完成构建

## 结论

1. `sec-008` 仓库内开发范围已一次性完成
2. `OpenClaw chat`、`Playground`、用户额度、监控与对账已形成完整闭环
3. 仓库内代码、自动化测试、权限回归和前端构建均已通过

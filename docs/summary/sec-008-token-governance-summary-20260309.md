---
id: sec-008
title: Sec-008 Token Governance Summary
type: summary
status: completed
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-llm-token-governance-plan-v1.md
  - docs/tests/sec/sec-008-token-governance-acceptance-log-20260309.md
---

# sec-008 Token Governance 总结

## 结果定位

本次 `sec-008` 已按“一次性完整开发”收口，仓库内已经完成：

1. 冻结 `OpenClaw diagnostics / OTel` 作为正式方向
2. 统一账本、diagnostics ingest、session snapshot 对账
3. 用户额度配置、预留、结算、阻断
4. `Playground` 与 `OpenClaw chat` 的统一治理
5. 前端监控页、个人额度页、用户额度配置页

## 已完成项

### 1. 文档链路

已形成完整链路：

1. `sec-008` 需求文档
2. `sec-008` 实施计划文档
3. `sec-008` 总体验收记录

并明确：

1. 不再把聊天消息帧里的 usage 当成正式依赖
2. 方案一是当前正式路线
3. session totals 只作为对账来源，不作为主记账源

### 2. 统一账本与 ingest

`token_usages` 已扩展为治理账本，并配套：

1. `token_usage_raw_events`
2. `user_token_quotas`
3. `user_token_reservations`
4. `openclaw_session_token_snapshots`

同时：

1. `record_token_usage()` 已支持多来源统一写账本
2. diagnostics usage 支持幂等 ingest
3. `legacy_bridge` 命中同一 run 时会被标记为 `replaced`
4. `/api/v1/token-usage/summary`、`/by-provider`、`/by-model` 已提供统一归口

### 3. 配额闭环

已完成：

1. 用户额度 CRUD
2. `chat.send` 配额预检与预留
3. `playground.send` 配额预检与预留
4. usage 到账后的预留结算
5. quota summary 与硬限额阻断

### 4. 前端交付

已完成：

1. Token 监控页增加 `provider / source / status / reconciliation`
2. 个人设置页增加额度摘要
3. 用户管理页增加额度配置入口与剩余额度列

### 5. OpenClaw 接入面

已完成：

1. 实例配置生成支持 diagnostics / OTel 导出
2. ingest API 已就绪
3. session snapshot 对账任务已就绪

外部仍需环境侧完成的只有：

1. 将真实 OpenClaw 实例的 OTel exporter 指向部署好的 Collector
2. 联调实例级 `serviceName / instance_id` 映射

## 开发中修复的真实问题

1. provider 聚合 SQL 在 PostgreSQL 下的 `GROUP BY` 表达式问题
2. `/api/v1/token-usage/my` 缺失 `_is_admin()` helper
3. reconciliation 默认容忍值过大导致偏差被吞掉
4. 前端构建中存在未使用导入与模板剪贴板调用问题

## 当前判断

当前可以明确认为：

1. 方案一的文档基线已经稳定
2. 统一账本、对账和用户额度闭环已经完成
3. `Playground` 绕过点已经被收口
4. 仓库内交付已经具备上线联调条件

需要区分的是：

1. 代码接入完成，不等于生产环境里的 Collector 已部署
2. 环境联调仍需真实 OpenClaw 实例配合验证 exporter 配置

## 下一步

1. 在部署环境完成 Collector 和实例 exporter 配置
2. 用真实 OpenClaw diagnostics 数据做联调验收
3. 观察首轮 reconciliation 与告警数据，按需要再做参数微调

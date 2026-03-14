---
id: sec-008
title: LLM Token Governance Plan
type: plan
status: completed
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md
  - docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md
---

# LLM Token 用量治理与用户配额实施计划

> 当前决策：采用方案一，即 `OpenClaw diagnostics / OTel -> SoulStore ingest -> 统一账本`
> 本文按“一次性完整交付”整理，记录本次开发的实施顺序、交付内容和完成状态

## 1. 实施原则

1. 不再把 Bridge 消息帧里的 usage 当成正式契约
2. `OpenClaw diagnostics / OTel` 是正式 usage 来源，session totals 只做对账
3. `OpenClaw` 与 `Playground` 必须进入同一账本与同一用户额度治理域
4. 额度控制必须落成 `预检 -> 预留 -> 结算 -> 对账` 的闭环
5. 历史统计必须以数据库聚合为主，不能继续依赖大窗口全量拉内存

## 2. 一次性交付范围

本次开发一次性覆盖以下内容：

1. 统一账本扩展
2. OpenClaw diagnostics usage ingest 与 raw event 留存
3. Gateway session totals 快照与对账
4. 用户额度、预留、结算、阻断
5. `chat.send` 与 `playground.send` 配额接入
6. Token 监控页、个人额度页、用户额度管理页
7. 自动化测试、构建验证与文档收口

## 3. 实施顺序

### 3.1 数据模型与迁移

1. 扩展 `token_usages`，补齐 `org_id / run_id / source_request_id / source_event_id / provider_id / model_id / source_type / record_status / usage_payload_raw / charged_tokens / quota_period_*`
2. 新增 `token_usage_raw_events`
3. 新增 `user_token_quotas`
4. 新增 `user_token_reservations`
5. 新增 `openclaw_session_token_snapshots`

### 3.2 后端能力

1. 重构统一记账入口，支持多来源幂等写账
2. 接入 `Playground` assistant usage 统一入账
3. 接入 `chat.send` 额度预检与预留
4. 接入 `Playground send` 额度预检与预留
5. 支持 diagnostics usage ingest，并在命中同一 `instance_id + session_key + run_id` 时替换 `legacy_bridge` 记录
6. 支持 session snapshot ingest 和对账结果查询
7. 启动后台 reconciliation loop
8. 在 OpenClaw 部署配置中补齐 diagnostics / OTel 导出配置

### 3.3 接口与前端

1. 扩展 `/api/v1/token-usage/summary`，补充 `provider / source / status` 分桶
2. 新增 `/by-provider`、`/by-model`
3. 新增 `/me/quota-summary`
4. 新增管理员额度 CRUD 接口
5. 新增 diagnostics ingest 和 session snapshot ingest 接口
6. 新增 reconciliation 查询接口
7. 更新监控页、个人设置页、用户管理页

## 4. 实际交付结果

以下内容已在仓库内完成：

1. 统一账本模型、迁移和治理服务已落地
2. `OpenClaw diagnostics / OTel` ingest、raw event 幂等处理、legacy bridge 替换逻辑已落地
3. session snapshot ingest 和对账接口、后台巡检循环已落地
4. 用户额度配置、预留、结算、阻断已接入 `chat.send` 与 `playground.send`
5. `Playground` 已完全进入统一账本
6. 监控页、个人设置页、用户管理页已补齐对应 UI
7. 自动化测试和前端构建已通过

## 5. 风险与处理

### 5.1 OpenClaw 官方 usage 来源

处理：

1. 以 diagnostics / OTel 为正式入口
2. 以 session totals 作为对账源
3. 保留 `legacy_bridge`，但只作为兼容与替换过渡记录

### 5.2 并发冲穿

处理：

1. 调用前做额度预检
2. 写入 `user_token_reservations`
3. usage 到账后按真实值结算

### 5.3 统计一致性

处理：

1. 汇总默认只统计 `record_status=recorded`
2. `replaced / released / expired` 单独出现在状态分桶
3. 对账偏差通过 reconciliation 接口和后台日志暴露

## 6. 完成标志

以下标志已全部满足：

1. 需求文档冻结为方案一
2. 统一账本和额度模型迁移完成
3. OpenClaw diagnostics ingest 与 session snapshot 对账完成
4. `chat.send` 与 `playground.send` 配额阻断完成
5. 前端额度管理与监控页面完成
6. 自动化测试、权限回归和前端构建通过
7. `requirement / plan / test / summary` 文档链路齐全

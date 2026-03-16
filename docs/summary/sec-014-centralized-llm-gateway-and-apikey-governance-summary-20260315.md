---
id: sec-014
title: Sec-014 Centralized LLM Gateway Summary
type: summary
status: completed
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
related_docs:
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/tests/sec/sec-014-centralized-llm-gateway-and-apikey-governance-acceptance-log-20260315.md
---

# sec-014 统一 LLM Gateway 开发总结

## 结果定位

本次 `sec-014` 已按 `Core + LiteLLM` 正式路线完成当前仓库范围内的一次性开发收口。当前形成的是：

1. `Core` 持有 client key、模型路由、配额、请求账本和 settlement 真源
2. `LiteLLM` 作为受控数据面，由 `Core` 统一转发
3. `OpenClaw` 托管实例、用户自建应用与用户自助接入页面统一收敛到 `Core URL + SoulStore LLM key`
4. 旧 `sec-008` usage ingest / snapshot / reconcile 正式退出正式计费链路

## Phase 0 到 5 完成情况

### Phase 0：决策归档与最小验证

已完成：

1. `Core + LiteLLM` 方案正式落档
2. 自 `2026-03-15` 起旧 `sec-008` usage 统计方式直接作废，只认网关账本
3. 完成仓库内联通验证与文档链路冻结

### Phase 1：控制面数据模型

已完成：

1. 新增 `llm_client_keys`
2. 新增 `llm_model_routes`
3. 新增 `llm_gateway_requests`
4. `token_usages` 扩展 `client_key_id / gateway_request_id / run_id`
5. 首期 upstream credential 真源继续复用现有 `model_providers.api_key_encrypted`

### Phase 2：Gateway MVP

已完成：

1. `/api/v1/llm-gateway/v1/models`
2. `/api/v1/llm-gateway/v1/chat/completions`
3. `/api/v1/llm-gateway/v1/responses`
4. `/api/v1/llm-gateway/v1/embeddings`
5. key 鉴权、endpoint/model 权限校验、quota 预检、请求账本、成功 settlement、失败释放、流式 usage 归集

### Phase 3：OpenClaw 托管模式迁移

已完成：

1. `OpenClaw` 新实例默认 `llm_access_mode=gateway`
2. 托管实例自动创建 managed `LLM client key`
3. 运行时配置切到平台网关 URL，不再向托管实例下发平台共享 provider key
4. 实例详情可查看受管 key、最后同步时间、同步错误
5. 旧 `sec-008` diagnostics / ingest / reconcile 正式停用

补充修正：

1. `chat.send` 恢复 quota 预检与 bridge 失败释放
2. `bridge_event_handler` 在 agent lifecycle 完结时恢复 reservation 回收
3. `playground.send` 补齐 quota 预检与 usage 入账

### Phase 4：用户自建应用接入

已完成：

1. 用户默认 key 自动初始化
2. 用户自助创建、轮换、吊销 `LLM client key`
3. `/me/llm-access` 提供 Base URL、支持端点、SDK 示例、最近调用
4. key 级 usage 统计与最近请求查询

### Phase 5：收口与清理

已完成：

1. `/api/v1/token-usage/ingest/openclaw/usage` 返回 `410`
2. `/api/v1/token-usage/ingest/openclaw/session-snapshots` 返回 `410`
3. `/api/v1/token-usage/reconcile` 返回 `410`
4. `/monitoring/tokens` 切换到 gateway 账本视角
5. 旧 usage hook 测试与实现口径同步切换到“legacy path disabled”

## 主要实现面

### 1. `soulstore-core`

已落地：

1. LLM 网关模型、schema、service、API 与迁移脚本
2. 组织级 published route 唯一性与模型发布名治理
3. gateway request ledger 到 `token_usages` settlement 的闭环
4. `llm_client_keys` 默认 key 初始化与 managed OpenClaw key 约束
5. OpenClaw 网关配置生成、同步状态落盘、实例归属 header 注入

### 2. `soul-ui`

已落地：

1. `Personal Center` 增加 `LLM 接入概览`
2. 新增 `/me/llm-access`
3. 新增 `/settings/llm-gateway`
4. `/monitoring/tokens` 升级为网关监控视图
5. `/openclaw/create` 与 `/openclaw/:id` 增加网关接入模式与状态展示

说明：

1. 上游 provider 凭据首期继续复用现有 `/settings/model-providers` 管理页
2. 新 `LLM Gateway` 治理台聚焦路由、请求、用户 key 与 key 级用量，而不是重复造一套 provider secret 真源

## 开发过程中修复的关键问题

1. gateway route 唯一性从“全局 published name”修正为“组织级 published name”
2. streaming gateway 在上游异常时补齐错误落盘与 quota release，避免错误请求被记为成功
3. `llm-client-keys` 一次性 secret 返回修正，避免轮换接口丢失 `key`
4. OpenClaw gateway mode 对测试环境兼容处理，避免无 managed key 的部署基线用例回归
5. `chat.send` / `playground.send` 的 quota 预检与 reservation 生命周期重新对齐到新网关架构

## 当前结论

当前可以明确认为：

1. `sec-014` 已成为正式 LLM 使用治理主线
2. 当前正式 usage 来源已经从旧 `sec-008` 迁移到 `LLM Gateway`
3. `OpenClaw` 托管模式、用户自建应用接入、用户自助 key 管理和监控页面已经进入同一治理域
4. 仓库内代码、关键自动化测试与前端构建均已通过

当前非阻断事项：

1. `pytest` 仍会打印现有 `python-jose` 的 `datetime.utcnow()` deprecation warning
2. `soul-ui build` 仍有既有 chunk size warning
3. workspace 中还有用户自己的 `soul-mobile` 与 `sec-008` 文档改动，未纳入本次主题提交

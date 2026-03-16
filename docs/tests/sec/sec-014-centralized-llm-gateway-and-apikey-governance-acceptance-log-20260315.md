---
id: sec-014-test
title: Sec-014 Centralized LLM Gateway Acceptance Log
type: test
status: completed
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
related_docs:
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/summary/sec-014-centralized-llm-gateway-and-apikey-governance-summary-20260315.md
---

# sec-014 总体验收记录

## 文档定位

- 文档类型：`test`
- 适用范围：`sec-014`
- 目标：记录 `Core + LiteLLM` 统一 LLM 网关方案在当前仓库中的一次性开发验收结果

## 验收范围

- `soulstore-core`：统一网关入口、client key 管理、模型路由、请求账本、usage settlement、OpenClaw 网关模式、旧 `sec-008` usage 链路停用
- `soul-ui`：个人中心 LLM 接入概览、`/me/llm-access`、`/settings/llm-gateway`、`/monitoring/tokens` 网关视图、OpenClaw 创建页和详情页接入模式
- 架构口径：`Core` 负责控制面与对外产品接口，`LiteLLM` 负责数据面与 provider 适配；上游 provider 凭据首期继续复用现有 `model_providers` 真源

## 核心验收项

1. `LLM client key` 生命周期与默认 key 自助初始化生效
2. `LLM model route` 发布名管理与组织级唯一性生效
3. `/api/v1/llm-gateway/v1/*` 统一入口完成鉴权、配额预检、请求账本和 usage 入账
4. `token_usages` 正式扩展为 gateway settlement 表，支持 `client_key_id / gateway_request_id / run_id`
5. 托管 `OpenClaw` 新实例默认切到平台网关模式，实例受管 key 与配置下发状态可见
6. 旧 `sec-008` 的 ingest / snapshot / reconcile 正式停用并返回 `410`
7. `soul-ui` 新增接入中心、治理台、监控台与 OpenClaw 网关模式界面，项目可构建

## 自动化验证

1. `cd soulstore-core && alembic upgrade head`：通过
2. `cd soulstore-core && python3 -m compileall app tests`：通过
3. `cd soulstore-core && pytest -q tests/test_llm_gateway.py tests/test_token_governance.py tests/test_chat_runtime_observability.py tests/test_sec008_followup.py tests/test_openclaw_deploy_baseline.py::test_generate_openclaw_config_uses_loopback_and_omits_control_ui -q`：通过
4. `cd soulstore-core && pytest -q tests/test_phase7.py -q -k 'send_message or TokenUsage or token_usage or quota'`：通过
5. `cd soulstore-core && pytest -q tests/test_phase9.py -q -k 'playground'`：通过
6. `cd soul-ui && npm run build`：通过

## 验收过程中确认的问题与处理

1. `chat.send` 的 quota 预检与 bridge 失败释放链路在演进中丢失，现已恢复，并与 gateway settlement 的 source 类型兼容
2. `playground.send` 原先没有 quota 预检与 usage 入账，现已补齐预留、成功入账与失败释放
3. `llm_model_routes.published_name` 的唯一性原先是全局级别，已改为 `org_id + published_name`
4. `llm-client-keys` 创建/轮换接口原先直接 `model_validate` 子类响应，会丢失一次性 secret；现已改为显式组装响应
5. 旧 `sec-008` 测试仍指向已下线的 legacy usage hook，已改为验证“legacy path disabled”的当前口径

## 结论

1. `sec-014` 在当前仓库范围内已完成 phase 0 到 phase 5 的开发收口
2. 正式 usage、quota 和计费口径已切到 `LLM Gateway` 请求生命周期，不再依赖旧 `OpenClaw` diagnostics / ingest / reconcile
3. 关键后端回归、迁移基线和前端构建已通过；当前遗留的仅是已有依赖告警与前端 chunk size 警告，不阻断本主题交付

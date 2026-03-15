---
id: sec-014
title: Centralized LLM Gateway And API Key Governance Plan
type: plan
status: active
track: sec
owner: damon
created: 2026-03-14
updated: 2026-03-15
related_docs:
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-token-diagnostics-collection-plan-v1.md
  - docs/plans/sec/sec-008-bridge-llm-hook-technical-note.md
  - docs/helps/openclaw-model-protocol-reference.md
---

# 统一 LLM 中转服务与 API Key 治理实施计划

> 当前决策：采用 `Core + LiteLLM`。  
> 当前口径：`Core` 负责控制面与对外产品接口，`LiteLLM` 负责数据面与 provider 适配。

## 1. 先固定的架构原则

无论最终选哪种技术方案，以下原则先冻结：

1. `Core` 是用户、组织、client key、上游凭据、配额和审计的唯一真源。
2. LLM 中转必须处于真正的调用路径内，不能继续只做“事后采集”。
3. `client key` 和 `upstream credential` 必须分层。
4. 托管 `OpenClaw` 应默认收敛到统一网关模式。
5. usage 正式口径必须来自网关请求生命周期和上游显式 usage。
6. `sec-008` 现有采集链路仅作为迁移期 fallback / reconciliation。
7. 当前正式数据面固定为 LiteLLM，不再把数据面技术选型作为主线待定项。

## 2. 当前实现为什么不够

当前仓库里，`sec-008` 已经解决了一部分“统一账本和用户额度”问题，但没有解决“统一调用入口”问题：

1. `token_usages` 仍然依赖 `OpenClaw` 侧事件、diagnostics 或 bridge hook 补采。
2. `deploy_service.py` 仍会把 provider key 注入 `OpenClaw` provider 配置。
3. 现有 `ApiKey` 是平台 API 身份代理，不是 LLM 专用 key 模型。
4. 用户自己开发应用时，仍可直接绕开平台访问 provider。
5. 当 provider usage 暴露不稳定时，平台没有真正的强控制点。

这意味着如果继续在当前链路上补丁式增强，只会把 `sec-008` 做得更复杂，而不是把问题本身消掉。

## 3. 正式方案

本主题正式采用：

1. `Core` 作为控制面
2. `LiteLLM` 作为数据面
3. SoulStore 自己的网关域名和 key 体系作为外部产品边界

职责拆分如下：

### 3.1 Core 职责

1. 用户、组织、权限、LLM client key、配额和审计真源
2. provider 凭据和模型路由真源
3. 正式 usage 账本和报表
4. `OpenClaw`、用户应用和后续其它 agent 的统一接入边界

### 3.2 LiteLLM 职责

1. 多 provider 协议适配
2. 上游请求转发
3. 流式返回
4. 标准化 OpenAI-compatible 数据面

### 3.3 当前不采用的方向

以下方案不进入当前主实施路线：

1. `Core` 全自研数据面
2. `Core + APISIX AI Gateway`
3. `Core + Kong AI Gateway`

它们保留为未来替换或扩展备选，但不影响当前实施。

## 4. 分阶段实施

### Phase 0：决策归档与最小验证

目标：

1. 把 `Core + LiteLLM` 固化为正式方案
2. 完成最小联通验证，确认基本链路可跑通

交付：

1. `sec-014` 需求与计划文档冻结
2. LiteLLM 部署方式和接入边界说明
3. 最小验证记录

### Phase 1：控制面数据模型

目标：

1. 建立新的 key、路由和凭据模型
2. 让 `Core` 成为唯一真源

建议改动：

1. 新增 `llm_client_keys`
2. 新增 `llm_upstream_credentials`
3. 新增 `llm_model_routes`
4. 新增 `llm_gateway_requests`
5. 评估是否扩展 `token_usages` 作为正式 settlement 表，或在 `llm_gateway_requests` 基础上派生

说明：

1. 不建议继续把 LLM gateway key 直接塞进现有 `api_keys`，否则会混淆平台管理 API 和 LLM 调用 API 语义。
2. LiteLLM 所需的虚拟 key、provider 映射和路由配置，不作为平台真源；平台真源仍在 Core 数据库。

### Phase 2：Gateway MVP

目标：

1. 提供统一 OpenAI-compatible 入口
2. 完成正式 usage 入账和配额预检

最低交付：

1. Core 对外提供 `models / chat / responses / embeddings`
2. Core 完成 key 鉴权、配额预检和上下文注入
3. Core 将请求转发到 LiteLLM
4. Core 归一化 LiteLLM 返回的 usage、错误和 request metadata
5. 流式返回
6. 审计日志

### Phase 3：OpenClaw 托管模式迁移

目标：

1. 让托管 `OpenClaw` 默认走平台网关
2. 不再给托管实例下发平台共享 provider key

最低交付：

1. `deploy_service.py` 支持生成网关模式 provider 配置
2. `instance -> gateway` 的归属上下文字段约定
3. 托管模式灰度开关
4. 与 `sec-008` 账本做双写对账
5. 托管模式下不再向实例下发平台共享 provider key

### Phase 4：用户自建应用接入

目标：

1. 让用户可在个人中心管理自己的 LLM key
2. 让平台外部应用也走统一 URL

最低交付：

1. 用户 key 管理界面和 API
2. OpenAI-compatible SDK 接入示例
3. key 级 usage 查询
4. 基于 Core 网关的调用示例，而不是直接暴露 LiteLLM 原始入口

### Phase 5：收口与清理

目标：

1. 降低历史直连模式权重
2. 把正式口径完全收敛到网关

最低交付：

1. 直连 provider 模式降级为兼容路径
2. `sec-008` 的 diagnostics / hook / bridge 采集只保留 fallback / reconciliation 角色
3. 托管模式默认新建实例全部走网关
4. LiteLLM 管理面只保留平台内部访问路径

## 5. LiteLLM 接入原则

### 5.1 不把 LiteLLM 直接当产品边界

要求：

1. 最终用户使用的是 SoulStore 网关 URL 和 SoulStore client key。
2. LiteLLM 可以部署在内网或受控网络中，不直接暴露为普通用户入口。
3. Core 保持对请求上下文、账本和审计的最终控制。

### 5.2 Core 与 LiteLLM 的边界

要求：

1. Core 负责认证、授权、配额、审计、账本、实例归属和用户归属。
2. LiteLLM 负责 provider 协议适配、模型转发、流式转发。
3. LiteLLM 的 provider 配置变更应由 Core 驱动，不应形成第二套人工操作真源。

### 5.3 请求上下文透传

要求：

1. Core 向 LiteLLM 转发时要携带稳定 `request_id`。
2. Core 内部要保留 `client_key_id / user_id / org_id / source_type / instance_id / session_key / run_id`。
3. 即便 LiteLLM 不原生理解这些业务字段，Core 也要在自身账本中完整落盘。

## 6. 迁移策略

迁移不建议一次性切全量，建议三步走：

1. `新建实例默认走网关，存量实例保持原样`
2. `存量实例灰度切换，并做 usage 双写/对账`
3. `完成稳定性验证后，再逐步停用托管模式下的 provider 直连`

迁移期要特别观察：

1. usage 是否双计或漏记
2. 流式返回是否出现兼容性回归
3. `OpenClaw` 工具调用、推理链和模型切换是否受影响

## 7. 风险与应对

### 风险 1：多协议兼容面比预估复杂

应对：

1. 首期强收敛到 OpenAI-compatible
2. provider-native 仅按真实需求逐步补

### 风险 2：新网关成为性能瓶颈

应对：

1. 把控制面和数据面职责分开
2. 预留水平扩容和无状态部署能力
3. LiteLLM 和 Core 都按独立服务扩容，不把所有逻辑堆进单进程

### 风险 3：迁移期账本口径冲突

应对：

1. 网关账本作为新真源
2. `sec-008` 旧链路只做对账和兜底

### 风险 4：用户 key 与平台 API key、LiteLLM key 语义混淆

应对：

1. 明确拆分数据模型
2. 不复用现有 `api_keys` 作为 LLM 正式 key 模型
3. LiteLLM 内部 key 仅作为平台内部实现细节，不作为对外主 key 模型

## 8. 第一批实施项

基于当前已定案的 `Core + LiteLLM`，第一批直接进入开发的事项如下：

1. 冻结 `llm_client_keys / llm_upstream_credentials / llm_gateway_requests` 数据模型
2. 明确 LiteLLM 的部署形态、配置来源和与 Core 的调用边界
3. 先实现 `models / chat / responses / embeddings` 四类入口
4. 先让托管 `OpenClaw` 的新实例走统一网关模式
5. 再补用户自建应用接入和控制台能力

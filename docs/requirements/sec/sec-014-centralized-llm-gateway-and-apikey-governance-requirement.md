---
id: sec-014
title: Centralized LLM Gateway And API Key Governance Requirement
type: requirement
status: approved
track: sec
owner: damon
created: 2026-03-14
updated: 2026-03-15
related_docs:
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-token-diagnostics-collection-plan-v1.md
  - docs/plans/sec/sec-008-bridge-llm-hook-technical-note.md
  - docs/plans/sec/sec-014-litellm-sdk-integration-technical-note-v1.md
  - docs/helps/openclaw-model-protocol-reference.md
---

# 统一 LLM 中转服务与 API Key 治理需求

> 版本定位：`post-1.0.x / release-1.1 candidate`
> 本轮目标：把 LLM 权限、上游 key 管理和 usage 统计的控制点前移到 `Core` 中转层，替代当前“各处直连 provider + 事后补采 usage”的模式。

## 背景

当前项目已经进入多租户、多用户并存阶段，但 LLM 调用仍处于“调用链路分散、secret 下发分散、usage 统计补采”的状态。

现实问题主要有五类：

1. `OpenClaw` 实例、`Playground`、实例级模型配置、用户自建应用都可能直接持有或消费上游 LLM API Key。
2. 现有 `ApiKey` 只表达“访问 SoulStore 平台 API 的代理身份”，不能表达 LLM 专属的模型权限、配额、路由和应用归属。
3. `sec-008` 已经尝试做 usage 治理，但当前真实实现仍依赖 `openclaw_diagnostics`、`legacy_bridge`、`bridge_llm_hook` 等多条链路，且 provider 覆盖并不稳定。
4. `ModelProvider` / `InstanceModel` 当前会把 provider key 进一步下发到 `OpenClaw` 运行时配置，导致平台 secret 被扩散到实例侧。
5. 用户自己开发应用时，没有一个统一的 `Core URL + user key` 接入面，只能绕开平台直接调用各家 provider。

因此，单纯继续补“usage 采集和对账”已经不够。治理点必须前移到 LLM 请求真正发出的地方，也就是平台自己的中转层。

## 当前现状梳理

### A. 已有基础

当前仓库已经具备一些可复用基础：

1. `soulstore-core/app/services/llm_adapter.py` 已支持 `openai-completions`、`openai-responses`、`anthropic-messages`、`google-generative-ai`、`ollama` 等协议适配。
2. `model_providers`、`models`、`instance_models` 已具备模型目录、provider 配置、实例模型绑定等元数据基础。
3. `api_keys` 已支持用户 API Key、权限子集、`X-API-Key` / `Bearer` 认证。
4. `token_usages`、`user_token_quotas`、`user_token_reservations` 已具备统一账本和配额模型基础。
5. `deploy_service.py` 已能为 `OpenClaw` 生成多 provider / 多 model 配置。

### B. 结构性缺口

这些基础还不足以支撑“统一 LLM 中转治理”，主要缺口如下：

1. 平台没有单独的“LLM 客户端 key”模型，导致 LLM 网关 key 与平台管理 API key 语义混杂。
2. 上游 provider 凭据和下游调用者凭据没有分层，无法做到“用户只拿到 Core key，不拿到 provider key”。
3. usage 统计依赖 `OpenClaw` 内部事件和 hook，属于“事后采集”，而不是“调用点内生记录”。
4. 没有统一的网关 URL，`OpenClaw` 与用户应用仍然各走各的 provider base URL。
5. 没有以 `org / user / client_key / source / provider / model` 为核心的权限和路由治理层。
6. 管理员无法对某个用户或某个 key 做即时 revoke、模型禁用、按应用归属限额等治理动作。
7. `OpenClaw` 托管模式下，实例运行时仍会接触到上游 provider key，不符合平台集中管控目标。

## 实施决策

本主题在 `2026-03-15` 确认采用以下正式方向：

1. `Core` 作为控制面，负责用户、组织、LLM client key、upstream credential、权限、配额、审计和正式账本。
2. `LiteLLM` 以 `Python SDK / Router` 的形式内嵌到 `Core` 运行时，负责统一 provider 协议适配和上游调用。
3. 对外统一暴露 SoulStore 自己的网关入口，不把 LiteLLM 直接当作最终产品边界。
4. 当前主路径不再采用独立 LiteLLM Proxy / `4000` 端口转发。
5. 托管 `OpenClaw` 的默认目标形态为“调用 SoulStore 网关”，而不是继续直连 provider。

说明：

1. `Core + LiteLLM` 是当前正式方案，不再把“自研数据面 vs LiteLLM 数据面”作为主线待定项。
2. `LiteLLM Proxy`、`APISIX / Kong`、`Core 全自研数据面` 仅保留为未来替换或扩展备选，不进入当前主实施路线。

## 目标

本需求必须满足以下目标：

1. 建立统一的 LLM 中转服务，由 `Core` 统一管理上游 provider 凭据和下游接入 key。
2. 每个用户默认拥有一个自己的 LLM 客户端 key，并可按规则申请更多 key。
3. `OpenClaw` 托管实例和用户自建应用都通过平台提供的统一 URL 和 key 调用 LLM。
4. 把 usage 统计的正式来源切换为“中转层请求生命周期”，而不是继续依赖 `OpenClaw` 内部事件。
5. 支持按 `org / user / client_key / source / provider / model / instance` 做权限控制和 usage 归口。
6. 让管理员可以做即时的启停、封禁、换 key、模型白名单和配额治理。
7. 在托管模式下，不再把上游 provider key 分发给 `OpenClaw` 实例运行时。
8. 自 `2026-03-15` 起，旧 usage 统计方式直接作废，正式计费与治理口径只认 `Core LLM Gateway` 账本。

## 非目标

本文件不覆盖：

1. 对外商业计费、发票和 ERP 对账
2. 按部门、项目、成本中心的复杂分账
3. 首期覆盖全部多模态能力，例如图像、音频、视频、Batch
4. 彻底重写 `OpenClaw` 或替换 `OpenClaw` 产品形态
5. 提示词内容留存分析、模型效果评测平台
6. 首期支持所有 provider 的原生 SDK 入口

说明：

1. 首期优先覆盖文本类主链路，即 `chat / responses / embeddings` 和流式返回。
2. 更复杂的多模态和 provider-native 兼容面可在后续迭代追加。

## 核心产品判断

### 1. 治理点必须前移到“真正发起上游调用”的位置

如果仍然沿用 `sec-008` 那种“调用完成后再从 OpenClaw 内部补采 usage”的做法，平台仍然会面临：

1. usage 来源不稳定
2. provider 覆盖不完整
3. 权限和阻断只能事后发生
4. 用户应用仍可绕开平台

因此本需求明确：治理点必须前移到 `Core LLM Gateway`。

### 2. 必须区分“客户端 key”和“上游 provider 凭据”

这是本需求里必须冻结的边界：

1. 用户和应用使用的是平台发放的 `client key`
2. 平台对接 provider 使用的是平台内部保管的 `upstream credential`
3. 两者不得复用同一层数据模型和同一层暴露语义

### 3. `OpenClaw` 托管模式应默认切到统一网关模式

托管模式下，平台已经负责实例配置、部署和桥接，因此没有理由继续把 provider key 扩散到实例侧。

结论：

1. 托管 `OpenClaw` 应优先改为调用 `Core LLM Gateway`
2. 直连 provider 模式即便因迁移短暂存在，也不再进入正式 usage 和计费口径

### 4. usage 结算必须继续依赖显式 usage，不能回退到字符估算

即使引入中转层，也不能拿字符数、消息长度或本地 tokenizer 估算替代正式扣减。

结论：

1. 正式扣减必须依赖上游响应中的显式 usage
2. 上游不返回 usage 的链路只能记为异常或兼容链路，不能作为正式记账口径

### 5. 首期外部契约应优先收敛到 OpenAI-compatible 接口

当前 `OpenClaw` 和用户侧应用的接入成本必须控制住。首期如果同时暴露 OpenAI、Anthropic、Gemini 等多套原生契约，会显著提高网关复杂度。

结论：

1. 首期统一外部契约优先支持 `OpenAI-compatible` 接口
2. 若某些 provider / runtime 必须保留原生协议，再作为后续扩展能力

### 6. 正式架构采用 `Core + LiteLLM Python SDK / Router`

当前决策下，各层职责必须清晰拆分：

1. `Core` 负责身份、权限、配额、审计、账本、模型路由真源和对外产品接口。
2. `LiteLLM` 负责多 provider 适配、路由、重试 / fallback、流式转发和统一请求形态。
3. `Core` 不把治理职责下沉给 LiteLLM。
4. `LiteLLM` 不直接暴露给最终用户作为平台边界，也不是一套单独对外服务。

## 术语定义

### LLM Client Key

平台发给用户、应用或实例的调用凭据，用于访问 `Core LLM Gateway`。它表达“谁可以通过平台调用什么”，不表达 provider 原始 secret。

### Upstream Credential

平台内部保存的上游 provider 凭据，例如 OpenAI、Anthropic、Gemini、DashScope 等 API Key 或等价凭据。它只存在于平台控制面或中转面，不直接暴露给下游。

### Managed Gateway Mode

指 `OpenClaw` 或用户应用只认识 SoulStore 暴露的统一 LLM 网关地址和 client key，不再直接访问各个 provider。其底层数据面由 LiteLLM 承接。

### Direct Provider Mode

历史兼容模式。实例或应用仍直接访问 provider，但不再进入平台正式 usage、计费和审计口径。

## 角色与典型场景

### 场景 1：管理员配置平台级 LLM 能力

1. 管理员录入或轮换平台上游 provider 凭据
2. 管理员定义模型目录、别名、路由策略和租户可见范围
3. 平台向普通用户发放默认 LLM client key

### 场景 2：普通用户使用托管 OpenClaw

1. 用户在聊天页或 `OpenClaw` 实例中发起请求
2. `OpenClaw` 通过平台统一 URL 和实例/用户 client key 调用
3. 平台在调用点完成权限检查、配额预检、上游转发和 usage 入账

### 场景 3：用户自建应用接入平台 LLM 能力

1. 用户在个人中心创建或申请额外的 client key
2. 用户自己的脚本、服务或本地应用使用平台 URL + key 调用
3. 使用量按 key、用户和应用归属被统一统计

### 场景 4：管理员治理与审计

1. 管理员可以立即禁用某个 key、某类模型或某个用户
2. 管理员可以查看某个 key 的调用明细、错误率和 token 消耗
3. 配额超限时，平台在真正发起上游请求前阻断

## 功能需求

### F1. 统一 LLM Gateway 接口

平台必须提供统一的 LLM 调用入口。

最低要求：

1. 平台提供稳定的 `base_url` 供 `OpenClaw` 与用户应用使用。
2. 首期必须支持以下接口族：
   - `GET /v1/models`
   - `POST /v1/chat/completions`
   - `POST /v1/responses`
   - `POST /v1/embeddings`
3. 首期必须支持流式返回。
4. 响应链路必须能保留或补充稳定的 `request_id`。
5. 当上游返回显式 usage 时，网关必须把 usage 写入正式账本。
6. 首期网关数据面采用 LiteLLM，但对外契约、鉴权和审计口径由 `Core` 统一定义。

### F2. LLM Client Key 模型

平台必须有独立的 LLM client key 治理能力。

最低要求：

1. 每个活跃用户默认应拥有一个可用的 LLM client key。
2. 用户可申请额外 key，管理员可审批、创建、禁用或吊销。
3. 每个 key 至少具备以下字段：
   - 归属 `org_id / user_id`
   - `name / status / expires_at`
   - `allowed_endpoints`
   - `allowed_providers / allowed_models`
   - `source_type`
   - `notes / last_used_at`
4. key 必须支持立即 revoke。
5. key 仅在创建时回显一次明文。

### F3. Upstream Credential 管理

平台必须统一保管上游 provider 凭据。

最低要求：

1. 上游 provider 凭据必须由 `Core` 统一保存和轮换。
2. 托管 `OpenClaw` 运行时不再直接持有 provider 明文 secret。
3. 平台至少支持：
   - 平台共享凭据
   - 组织级专用凭据
4. 用户 BYOK 可作为后续扩展，但不要求首期强制上线。
5. `LiteLLM` 所需的 provider 凭据装配、缓存失效和刷新必须由 `Core` 控制，不允许形成第二套人工维护入口。

### F4. 模型目录、别名与路由策略

平台必须提供统一的模型治理层。

最低要求：

1. 客户端请求的模型名可以是平台统一别名，不要求与上游 provider 原名完全一致。
2. 平台能够把一个模型别名路由到指定 provider / model。
3. 平台能够配置用户、组织、key 可访问的 provider / model 白名单。
4. 平台必须保留请求时命中的真实 provider / model 快照，供 usage、审计和排障使用。
5. 重试、fallback、权重路由可作为首期增强项，但数据模型必须为此预留。
6. LiteLLM 内部模型名、provider 前缀和平台展示别名必须解耦，平台别名不能直接等同于 LiteLLM 原始模型标识。

### F5. 统一 usage 账本

平台必须把 LLM 请求本身作为正式 usage 账本来源。

最低要求：

1. 每次经过网关的正式请求都必须生成可追溯记录。
2. 记录维度至少包括：
   - `org / user / client_key`
   - `source_type`
   - `instance_id / session_key / run_id`
   - `provider / model`
   - `prompt_tokens / completion_tokens / total_tokens`
   - `latency / status / error_type`
3. 账本必须支持按 `user / key / source / provider / model / instance` 汇总。
4. 现有 `token_usages` 可复用或升级，但正式 usage 账本必须完全以网关链路为准，旧采集链路不得继续写入正式 settlement。
5. LiteLLM 返回的 usage、错误和 request metadata 必须被 Core 归一化后再进入正式账本。

### F6. 配额与权限控制

平台必须能在网关层完成权限与额度治理。

最低要求：

1. 请求进入上游前必须完成 key 校验、模型白名单校验和预算预检。
2. 支持至少三层治理：
   - 组织级
   - 用户级
   - client key 级
3. 配额超限时，必须在发起上游请求前阻断。
4. 平台应支持硬限额和预警阈值。

### F7. OpenClaw 接入要求

托管 `OpenClaw` 必须能切换到平台统一网关模式。

最低要求：

1. `deploy_service` 生成的托管配置应支持“使用 Core 统一 LLM Gateway”。
2. 托管模式下，`openclaw.json` 不再需要逐个 provider 的原始 key。
3. 请求链路必须把 `instance_id / session_key / run_id / owner` 等归属信息带到平台网关侧。
4. 托管 `OpenClaw` 不再允许继续依赖旧 usage 统计方式；未切到网关的直连实例不进入正式计费范围。
5. 托管模式下，OpenClaw 只需要感知 SoulStore 网关地址和实例/用户级 client key，不直接感知 LiteLLM 部署细节。

### F8. 用户自建应用接入

平台必须支持“用户自己开发应用，也统一走 Core URL + key”。

最低要求：

1. 用户可以创建带应用标签的 key。
2. 平台可以按 key 维度追踪该应用的 usage。
3. 平台提供足够稳定的 OpenAI-compatible 接口，便于复用现有 SDK。
4. 同一用户的多个应用 key 必须能独立 revoke 和独立统计。

### F9. 审计与观测

最低要求：

1. key 创建、轮换、吊销、权限调整必须进入审计日志。
2. 上游 provider 凭据变更必须进入审计日志。
3. 网关必须暴露基础观测指标，至少包括：
   - 请求量
   - token 用量
   - 成功率
   - 延迟
   - 上游错误分布
4. 管理员必须能查看失败请求和超额阻断记录。

### F10. 安全基线

最低要求：

1. 前端页面和普通用户 API 不得返回 provider 原始 secret。
2. 托管实例配置文件不应包含平台共享 provider key。
3. key 必须支持过期时间、即时禁用和最小权限范围。
4. 平台必须对异常 token 激增、异常错误率或滥用行为提供告警基础。
5. LiteLLM 调试能力或内部运行时观测如被启用，必须只对平台内部开放，不对普通用户暴露。

### F11. 兼容与迁移

最低要求：

1. 自 `2026-03-15` 决策生效起，`sec-008` 的 diagnostics / hook / bridge usage 统计链路不再作为正式口径。
2. 存量实例可以分批切换到网关，但正式 usage、配额和计费从切换窗口开始只认网关账本，不做双写、不做对账。
3. 任何绕过网关的调用都视为未纳管调用，不能进入正式 billing、quota 和审计报表。

## 数据与接口要求

本轮至少需要冻结以下数据边界：

1. `LLM client key`
2. `upstream credential`
3. `model route / alias`
4. `gateway request ledger`
5. `gateway usage settlement`

接口边界至少需要覆盖：

1. 用户侧 key CRUD
2. 管理员侧 provider 凭据和路由配置
3. LLM 统一调用入口
4. usage / quota / audit 查询入口

## 最低验收标准

1. 托管 `OpenClaw` 与用户自建应用都能通过同一套 `Core URL + client key` 调用 LLM。
2. 托管模式下，`OpenClaw` 不再需要持有平台共享 provider 明文 key。
3. 平台能对同一用户的不同 key 做独立 revoke、独立权限和独立 usage 统计。
4. 对至少三类 provider / protocol 组合，网关都能拿到稳定的显式 usage 并入账。
5. 用户或 key 超额时，平台能在真正发起上游请求前阻断。
6. 管理员能按 `user / key / source / provider / model / instance` 维度查看 usage。
7. 自切换窗口开始，旧 usage 统计方式已停用，正式治理口径只来自网关账本。
8. `Core + LiteLLM` 的职责边界清晰落地，普通用户不直接接触 LiteLLM 运行时细节和 provider secret。

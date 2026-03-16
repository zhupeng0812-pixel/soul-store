---
id: sec-014-s4
title: 平台网关请求链路技术说明
type: technical-note
status: active
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
parent: sec-014
related_docs:
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/plans/sec/sec-014-litellm-sdk-integration-technical-note-v1.md
  - docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md
  - docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md
---

# 平台网关请求链路技术说明

## 1. 目的

本文只解释当前 `dev-llmgateway` 分支里，平台网关请求是如何真正流过代码的。

重点回答：

1. 请求从哪里进入 `Core`
2. `LLM client key` 如何鉴权
3. 发布模型名如何解析成真实上游模型
4. 请求如何进入 LiteLLM Python SDK / Router
5. usage、错误和账本如何落盘
6. `OpenClaw` 平台网关模式是如何接入这条链路的

## 2. 核心结论

当前实现的本质是：

1. `Core` 暴露 OpenAI-compatible 网关入口
2. `Core` 负责鉴权、来源约束、模型发布路由、额度预检、请求账本和正式 usage 账本
3. `LiteLLM` 以内嵌 Python SDK 的方式负责真正的 provider 调用
4. 对于 `chat/completions` 与 `responses`，网关当前是“按平台路由重写 model 后，基本透传 payload”
5. `OpenClaw` 平台网关模式并不是直连 provider，而是通过 `platform` provider 指向 `Core` 的 `/api/v1/llm-gateway/v1`

## 3. 代码入口

### 3.1 API 路由注册

平台网关路由注册在：

1. `soulstore-core/app/api/router.py`
2. `api.include_router(llm_gateway_router)`

对外实际路径前缀是：

1. `/api/v1/llm-gateway/v1/models`
2. `/api/v1/llm-gateway/v1/chat/completions`
3. `/api/v1/llm-gateway/v1/responses`
4. `/api/v1/llm-gateway/v1/embeddings`

### 3.2 网关入口文件

核心入口文件是：

1. `soulstore-core/app/api/llm_gateway.py`

其中最重要的处理函数是：

1. `_get_gateway_context()`
2. `_proxy_non_stream_request()`
3. `_proxy_stream_request()`
4. `proxy_chat_completions()`
5. `proxy_responses()`
6. `proxy_embeddings()`

## 4. 整体架构图

```mermaid
flowchart LR
    A[OpenClaw / External App / Playground] --> B[Core LLM Gateway API]
    B --> C[LLM Client Key Verification]
    C --> D[Published Model Route Resolution]
    D --> E[Quota Reservation]
    E --> F[Gateway Request Ledger]
    F --> G[LiteLLM Python SDK / Router]
    G --> H[Provider API]
    H --> G
    G --> I[Normalize Response / Usage / Error]
    I --> J[LLM Gateway Request Update]
    I --> K[Token Usage Ledger]
    I --> A
```

## 5. 非流式请求链路

### 5.1 步骤说明

以 `POST /api/v1/llm-gateway/v1/chat/completions` 为例：

1. 请求进入 `proxy_chat_completions()`
2. 若 `stream=false`，进入 `_proxy_non_stream_request()`
3. 通过 `_get_gateway_context()` 提取并校验 `LLM client key`
4. 读取请求体 JSON，取出 `model`
5. 用 `normalize_gateway_model_name()` 处理 `platform/<published_name>` 这种模型名
6. 用 `resolve_gateway_route_or_404()` 把 `published_name` 解析成 `ResolvedLLMRoute`
7. 校验 key 是否允许访问该 endpoint 与 model
8. 通过 `enforce_quota()` 做额度预检与 reservation
9. 创建一条 `llm_gateway_requests`，状态初始为 `pending`
10. 将请求里的 `model` 替换为 `route.litellm_model`
11. 调用 `litellm_runtime_service.invoke_non_stream()`
12. 从返回体提取 usage
13. 更新 `llm_gateway_requests`
14. 派生写入正式 `token_usages`
15. 将响应体返回给调用方

### 5.2 时序图

```mermaid
sequenceDiagram
    participant Client as Client
    participant Gateway as Core Gateway API
    participant Auth as LLM Client Key Service
    participant Route as Route Service
    participant Quota as Token Governance
    participant Runtime as LiteLLM Runtime
    participant Provider as Upstream Provider
    participant Ledger as Gateway / Usage Ledger

    Client->>Gateway: POST /v1/chat/completions
    Gateway->>Auth: verify_llm_client_key()
    Auth-->>Gateway: client_key + user context
    Gateway->>Route: resolve_route_for_model(published_name)
    Route-->>Gateway: ResolvedLLMRoute
    Gateway->>Quota: reserve_user_quota()
    Quota-->>Gateway: reservation ok
    Gateway->>Ledger: create llm_gateway_requests(pending)
    Gateway->>Runtime: invoke_non_stream(payload with rewritten model)
    Runtime->>Provider: litellm.acompletion()/aresponses()
    Provider-->>Runtime: response + usage
    Runtime-->>Gateway: LiteLLMInvocationResult
    Gateway->>Ledger: finalize gateway request
    Gateway->>Ledger: create token_usages
    Gateway-->>Client: OpenAI-compatible response
```

## 6. 流式请求链路

流式链路与非流式的前半段相同，差异在于：

1. 入口走 `_proxy_stream_request()`
2. `payload["stream"]` 被强制设为 `True`
3. 对 `chat/completions` 自动补 `stream_options.include_usage = true`
4. 调用 `litellm_runtime_service.invoke_stream()`
5. `Core` 在 `event_stream()` 中一边向客户端透传 SSE chunk，一边解析最后的 usage block
6. 流结束后，再统一更新 `llm_gateway_requests` 与 `token_usages`

对应实现文件：

1. `soulstore-core/app/api/llm_gateway.py`
2. `soulstore-core/app/services/llm_gateway_service.py`

### 6.1 流式时序图

```mermaid
sequenceDiagram
    participant Client as Client
    participant Gateway as Core Gateway API
    participant Runtime as LiteLLM Runtime
    participant Provider as Upstream Provider
    participant Ledger as Gateway / Usage Ledger

    Client->>Gateway: POST /v1/chat/completions stream=true
    Gateway->>Ledger: create llm_gateway_requests(pending)
    Gateway->>Runtime: invoke_stream()
    Runtime->>Provider: streaming call
    loop stream chunks
        Provider-->>Runtime: SSE chunk
        Runtime-->>Gateway: bytes / chunk object
        Gateway-->>Client: SSE passthrough
    end
    Gateway->>Gateway: parse final usage block
    Gateway->>Ledger: finalize gateway request
    Gateway->>Ledger: create token_usages
```

## 7. 鉴权与来源约束

### 7.1 LLM client key 校验

`LLM client key` 的核心逻辑在：

1. `soulstore-core/app/services/llm_client_key_service.py`

关键行为：

1. key 以 `slk_` 前缀区分
2. 存储层使用 `sha256(key)` 做查找
3. 只接受 `status=active` 且未过期的 key
4. 每次成功验证都会更新 `last_used_at`

### 7.2 OpenClaw managed key 约束

如果 key 的 `source_type = openclaw_managed`，则网关会额外要求：

1. 请求头必须带 `X-SoulStore-Instance-Id`
2. 该 `instance_id` 必须和 key 的 `metadata_json.instance_id` 一致
3. `X-SoulStore-Source-Type` 只能是空或 `openclaw`

目的：

1. 防止实例专用 key 被拿去冒充外部应用调用
2. 保证 `OpenClaw` 实例级账本可追溯

## 8. 模型路由原理

### 8.1 发布模型名与真实模型名

平台网关对外暴露的是 `published_name`，例如：

1. `dashscope/qwen3.5-plus`
2. `vertex/google/gemini-3.1-flash-lite-preview`
3. `platform/dashscope/qwen3.5-plus` 这种 `OpenClaw` 侧包装名

在 `Core` 内部，路由解析由：

1. `soulstore-core/app/services/llm_model_route_service.py`

来完成，输出 `ResolvedLLMRoute`，其中包含：

1. `published_name`
2. `litellm_model`
3. `provider_id / provider_name`
4. `model_id / model_name`
5. `config`

### 8.2 `platform/` 前缀兼容

`OpenClaw` 平台网关模式下，模型名可能长这样：

1. `platform/dashscope/qwen3.5-plus`

网关会先用 `normalize_gateway_model_name()` 去掉最前面的 `platform/`，再按剩余发布名查路由。

这一步在：

1. `soulstore-core/app/services/llm_gateway_service.py`

## 9. LiteLLM Runtime 原理

### 9.1 核心职责

LiteLLM runtime 代码在：

1. `soulstore-core/app/services/litellm_runtime_service.py`

它负责：

1. 根据 `ResolvedLLMRoute` 找到目标 provider / model
2. 检查该 provider 的 `api_type` 是否支持当前 endpoint
3. 组装 LiteLLM 调用参数
4. 调用 `litellm.acompletion()` / `litellm.aresponses()` / `litellm.aembedding()`
5. 将异常映射为平台统一错误

### 9.2 为什么说当前网关是“payload 基本透传”

关键点在：

1. `_build_chat_kwargs()`
2. `_build_responses_kwargs()`

它们的实现都是：

1. 先生成通用 kwargs
2. 再把请求体里除 `model` 之外的字段直接 `update()` 进去
3. 最后只重写 `model`

这意味着：

1. 只要调用方发送的是 OpenAI-compatible 的标准 payload
2. 包括 `messages[].content[]`、`image_url`、`input_image`
3. 当前网关就会把这些字段继续传给 LiteLLM

这也是为什么当前 `qwen3.5-plus` 的 `data:image/png;base64,...` 图片理解请求已经能成功跑通。

### 9.3 通用参数注入

`_build_common_kwargs()` 里当前会统一注入：

1. `timeout`
2. `max_retries`
3. `drop_params`
4. `extra_headers.X-Request-Id`
5. `api_base`
6. `api_key`
7. `custom_llm_provider`

这里的设计意图是：

1. 让 provider 配置、超时、地区、OpenAI-compatible 兼容信息都收口在 runtime
2. 让 API 层不要直接分叉到不同 provider 逻辑

## 10. Usage 与账本

### 10.1 两层账本

当前有两层：

1. `llm_gateway_requests`
2. `token_usages`

分工：

1. `llm_gateway_requests` 是请求级账本，记录 request id、source、model、status、latency、usage payload
2. `token_usages` 是正式结算口径，承接 quota 与统计

### 10.2 usage 提取

usage 提取逻辑在：

1. `extract_usage()`
2. `parse_sse_usage_block()`

当前行为：

1. `chat/completions` 优先读 `usage.prompt_tokens / completion_tokens / total_tokens`
2. `responses` 优先读 `usage.input_tokens / output_tokens / total_tokens`
3. SSE 模式下从最后的 `data:` block 中解析 usage

### 10.3 图片 usage 现状

当前账本虽然仍是 token 主模型，但 `usage_payload_raw` 会保留上游原始 usage 细节。

这意味着：

1. 如果上游返回 `prompt_tokens_details.image_tokens`
2. 这类字段会随 `usage_payload_raw` 保存在 `llm_gateway_requests`
3. 也会进入 `token_usages.usage_payload_raw`

在 2026-03-15 的本地联调中，`dashscope/qwen3.5-plus` 的图片理解请求已经记录到：

1. `prompt_tokens_details.text_tokens`
2. `prompt_tokens_details.image_tokens`

## 11. OpenClaw 平台网关模式如何接入

### 11.1 配置生成位置

核心代码在：

1. `soulstore-core/app/services/deploy_service.py`

### 11.2 关键原理

平台网关模式下，`generate_openclaw_config()` 会：

1. 生成一个统一的 `platform` provider
2. `baseUrl` 指向 `Core` 的 `/api/v1/llm-gateway/v1`
3. `apiKey` 使用实例绑定的 `managed llm client key`
4. `headers` 中注入：
   - `X-SoulStore-Source-Type: openclaw`
   - `X-SoulStore-Instance-Id`
   - 可选 `X-SoulStore-Owner-Id`
   - 可选 `X-SoulStore-Org-Id`
5. 所有发布模型都挂在这个统一 `platform` provider 下

### 11.3 OpenClaw 接入图

```mermaid
flowchart LR
    A[OpenClaw Instance] --> B[platform provider in openclaw.json]
    B --> C[Core /api/v1/llm-gateway/v1]
    C --> D[Route Resolution]
    D --> E[LiteLLM Runtime]
    E --> F[DashScope / Vertex / DeepSeek / Step ...]
```

## 12. 图片请求在当前链路中的位置

对图片理解，要区分两件事：

1. `OpenClaw` 或外部应用是否已经发送了 OpenAI-compatible 图片 payload
2. `Core` 是否需要帮调用方把本地文件转换成图片 payload

当前实现的真实边界是：

1. 如果调用方已经发的是标准 `image_url` / `data:image/...;base64,...`
2. 网关当前能够透传这类 payload 给 LiteLLM 与上游模型
3. 当前网关并没有额外实现“本地文件路径 -> base64 / URL”的转换层

因此，当前平台网关的图片能力更准确地说是：

1. 已经支持标准 OpenAI-compatible 图片 payload 的透传调用
2. 但尚未把图片能力完整收口为显式的治理能力与产品契约

## 13. 当前仍未补齐的部分

即便主链路已经通了，当前仍有几块没有完全产品化：

1. `/v1/models` 当前没有显式返回 `supports_image_input`
2. 发布模型配置还没有把 image 能力单独治理成正式字段
3. 远程图片 URL 的可达性、下载超时和大小限制策略还不完善
4. 监控页还没有 image 请求专门维度
5. 账本虽能保留原始 image token 细节，但还没有更正式的多模态治理字段

## 14. 建议的后续阅读顺序

如果要继续沿代码走查，建议按这个顺序看：

1. `app/api/llm_gateway.py`
2. `app/services/llm_gateway_service.py`
3. `app/services/llm_model_route_service.py`
4. `app/services/litellm_runtime_service.py`
5. `app/services/llm_client_key_service.py`
6. `app/services/deploy_service.py`

这样能从“入口 -> 治理 -> 路由 -> 数据面 -> OpenClaw 接入”完整串起来。

## 15. OpenClaw 渠道插件差异

### 15.1 飞书与钉钉不是同一条模型调用链

虽然飞书和钉钉都作为 `OpenClaw` 渠道插件运行，但它们收到渠道消息后进入模型调用的方式并不相同。

#### 飞书

飞书走的是 OpenClaw 内部 reply pipeline：

1. 飞书插件将消息组装成内部 `ctxPayload`
2. 创建 `reply dispatcher`
3. 调用 `core.channel.reply.dispatchReplyFromConfig()`

这意味着飞书不会自己构造 `POST /v1/chat/completions` 请求，也不依赖 OpenClaw 本地 Gateway HTTP endpoint 是否打开。

#### 钉钉

钉钉插件走的是“本地 Gateway HTTP bridge”：

1. 入站消息仍然来自 DingTalk Stream WebSocket
2. 插件把消息转成 OpenAI-compatible `chat/completions` 请求
3. 直接请求本地 OpenClaw Gateway：
   `POST http://127.0.0.1:18789/v1/chat/completions`
4. 再把流式 chunk 回写到钉钉 AI Card

所以钉钉会额外依赖：

1. `dingtalk-connector` 插件已安装成功
2. OpenClaw 本地 Gateway 已开启 `gateway.http.endpoints.chatCompletions.enabled`

### 15.2 为什么钉钉不是直接打 Core

当前钉钉插件不是直接请求 `Core /api/v1/llm-gateway/v1/chat/completions`，而是先请求实例内的 OpenClaw Gateway。

这样设计的直接原因是：

1. 插件作者复用了 OpenClaw 自己的 agent/session/memory 路由能力
2. 通过 `X-OpenClaw-Agent-Id` 与 `user=sessionKey`，让本地 Gateway 继续负责 agent 选择、会话承接和上下文归属
3. OpenClaw 再依据实例模型配置，把请求转到平台网关模式下的 `platform/*` provider

所以在平台网关模式下，钉钉的真实链路是：

```mermaid
flowchart LR
    A[DingTalk Stream WebSocket] --> B[dingtalk-connector]
    B --> C[Local OpenClaw Gateway /v1/chat/completions]
    C --> D[OpenClaw platform model]
    D --> E[Core /api/v1/llm-gateway/v1]
    E --> F[LiteLLM Runtime]
    F --> G[Upstream Provider]
```

### 15.3 平台侧需要为钉钉补的治理项

由于钉钉这条链路依赖本地 Gateway HTTP endpoint，平台除了生成 `platform provider` 外，还需要额外保证：

1. 启用钉钉渠道时自动补齐 `gateway.http.endpoints.chatCompletions.enabled = true`
2. 渠道配置页暴露钉钉插件真实支持的关键参数，而不是只有 `client_id / client_secret`
3. 外部插件安装不要直接使用正式 `openclaw.json` 做首次校验，应通过 bootstrap config 先完成安装

上述三点已在当前本地实现中补齐。

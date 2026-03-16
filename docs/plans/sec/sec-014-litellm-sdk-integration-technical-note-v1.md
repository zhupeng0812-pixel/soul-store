---
id: sec-014-s1
title: LiteLLM Python SDK Integration Technical Note
type: technical-note
status: active
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
parent: sec-014
related_docs:
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/plans/sec/sec-008-token-governance-technical-note.md
---

# sec-014 LiteLLM Python SDK 集成技术说明

> 目标：把 `LiteLLM` 从“外置 Proxy/4000 端口”方案，收敛为“直接内嵌到 `soulstore-core` 的 Python SDK / Router”方案，并明确后续代码重构边界。

## 1. 当前结论

`sec-014` 后续不再把 LiteLLM 当作一套独立的 HTTP 代理服务来接入，而是采用：

1. `soulstore-core` 直接引入 `litellm` Python SDK
2. `Core` 在进程内构建 LiteLLM `Router` 或直接调用 SDK
3. `Core` 自己承担网关入口、鉴权、额度预检、账本、审计和错误语义
4. 不再把 `127.0.0.1:4000` 或等价 `LiteLLM Proxy` 作为正式调用主路径

一句话理解：

`LiteLLM` 只负责“把不同 provider 调通”，`Core` 负责“把平台治理做完整”。

## 2. 为什么撤销外置 Proxy 路线

当前仓库和本轮验收已经暴露出外置 Proxy 路线的几个硬问题：

1. `Core` 代码当前通过 `litellm_base_url` 做 HTTP 转发，这意味着主链路额外依赖一个独立进程和端口。
2. LiteLLM 进程未启动时，用户拿着合法 `LLM client key` 也只能得到不透明的 `503`，问题定位成本高。
3. 只要 LiteLLM 是独立服务，就必须继续解决“配置下发、同步状态、健康检查、端口可达性、代理环境污染、灰度升级”。
4. provider credential 的真源本来就在 `Core` 数据库，再复制一份给独立 Proxy，会天然形成双真源或伪双真源。
5. 当前阶段真正的难点不在“再起一个代理”，而在“把权限、路由、账本、OpenClaw 接入模式收敛到一个稳定边界”。

因此，本轮明确收敛：

1. `LiteLLM Proxy` 不作为正式架构主路径
2. 不再围绕 `4000` 端口设计控制面、UI 和运维流程
3. `Core` 直接以 SDK 方式持有 LiteLLM 运行时

## 3. 官方依据与可利用能力

本方案只基于 LiteLLM 官方文档中的 Python SDK 能力，不基于第三方封装。

官方文档表明：

1. LiteLLM 支持直接作为 Python SDK 使用，应用代码可直接 `import litellm` 并通过 SDK 发起调用。
2. LiteLLM 提供 `Router`，可基于 `model_list` 做路由、重试、fallback 和负载分配。
3. LiteLLM 提供回调机制，可把请求事件接到 Langfuse、Lunary、MLflow、Athina 等观测系统。

对 SoulStore 的意义是：

1. 我们不需要先部署 Proxy，才能享受多 provider 统一封装。
2. 我们可以把路由和 retry/fallback 能力留在 `Core` 内部，而不是把治理边界交给另一套服务。
3. 回调能力可以作为补充观测，但正式 usage 账本仍由 `Core` 自己落盘。

参考：

1. LiteLLM Python SDK: `https://docs.litellm.ai/docs/#litellm-python-sdk`
2. LiteLLM Router: `https://docs.litellm.ai/docs/routing`
3. LiteLLM Callbacks: `https://docs.litellm.ai/docs/observability/custom_callback`

## 4. 推荐落地架构

### 4.1 请求链路

正式调用路径固定为：

1. 客户端调用 `Core /api/v1/llm-gateway/v1/*`
2. `Core` 完成 `client key` 鉴权、模型权限校验、额度预检、请求上下文注入
3. `Core` 根据 `llm_model_routes` 解析 `published_name -> provider model`
4. `Core` 从 `model_providers` 读取并解密上游凭据，构建 LiteLLM 运行时参数
5. `Core` 在进程内调用 LiteLLM SDK / Router
6. `Core` 归一化响应、流式事件、usage、错误和 request metadata
7. `Core` 写入 `llm_gateway_requests + token_usages`
8. `Core` 把最终结果返回给客户端

### 4.2 组件职责

`Core API`：

1. 对外协议
2. key 鉴权
3. 配额预检与超限阻断
4. 请求账本
5. 用户 / 组织 / 实例归属

`LiteLLM Runtime`：

1. provider 协议适配
2. 路由、重试、fallback
3. 流式上游调用
4. 标准化返回结构

`Core Ledger`：

1. usage 归一化
2. 失败原因归档
3. settlement 入账
4. 审计与监控聚合

## 5. SDK 集成子方案对比

在“SDK 内嵌”前提下，仍有三种实现方式：

### 方案 A：直接调用 LiteLLM SDK

做法：

1. `chat / responses` 直接调用 LiteLLM 异步 SDK
2. `embeddings` 直接调用 LiteLLM embedding 能力
3. 路由、fallback、重试主要由 SoulStore 自己控制

优点：

1. 最直观，最容易和现有 `llm_gateway.py` 对接
2. 每个端点的请求组装和错误处理最可控
3. 便于逐步替换当前 `httpx -> litellm_base_url` 代码

缺点：

1. 路由和 fallback 逻辑容易重新写回 `Core`
2. provider 组合一多，调用分支会很快膨胀
3. 复用 LiteLLM 自带路由能力不充分

### 方案 B：统一使用 LiteLLM Router

做法：

1. 在 `Core` 内按 `model_list` 构建 Router
2. 主链路尽量统一走 Router
3. `published_name -> route params -> Router` 成为主要转发逻辑

优点：

1. 路由、重试、fallback 能力集中
2. 更符合“平台模型别名 -> provider model”治理模型
3. 后续要做权重、可用区、主备模型切换时扩展更顺

缺点：

1. 需要先设计运行时配置物化和缓存失效
2. 某些 provider 特性或特殊端点可能仍要绕开 Router
3. 首轮重构跨度比方案 A 大

### 方案 C：混合模式

做法：

1. 文本主链路优先走 Router
2. 对 Router 表达不好的特殊端点，再用 LiteLLM 直接 SDK 调用
3. `Core` 统一封装成 `litellm_runtime_service`

优点：

1. 兼顾治理一致性和落地弹性
2. 能保住统一别名 / 路由 / fallback 设计
3. 遇到边角 provider 时不用为了“统一”而硬拗

缺点：

1. 抽象层设计要克制，避免再次长成“半个自研网关”
2. 测试矩阵会比单一路径更大

### 当前推荐

推荐采用 `方案 C：混合模式`，但实现节奏按下面两步走：

1. 先用直接 SDK 替换当前 `HTTP -> litellm_base_url`，把外置 Proxy 依赖拿掉
2. 再把文本主链路逐步收敛到 LiteLLM Router，保留少量直调能力处理边角端点

这样可以先修正架构方向，再逐步提高路由能力，而不是一次性重写所有网关逻辑。

## 6. Core 内部建议的模块边界

建议在 `soulstore-core` 内新增或重构以下模块：

### 6.1 `litellm_runtime_service.py`

职责：

1. 屏蔽 LiteLLM SDK 调用细节
2. 提供 `chat / responses / embeddings / stream` 统一入口
3. 负责把 Core 路由对象转换成 LiteLLM 调用参数
4. 负责 LiteLLM Router 的懒加载、缓存和失效

### 6.2 `litellm_runtime_config_service.py`

职责：

1. 从 `model_providers` 解密 provider credential
2. 从 `llm_model_routes` 生成 LiteLLM `model_list`
3. 对组织级 / 全局级 runtime config 做版本化
4. 在 provider 或路由变更后触发缓存失效

### 6.3 `llm_gateway_service.py`

保留职责：

1. `request_id`、上下文解析、权限校验
2. 账本创建和收口
3. usage 归一化
4. 配额 reserve / commit / release

不再承担：

1. `build_litellm_url()`
2. `build_litellm_headers()`
3. 对独立 LiteLLM HTTP 服务的转发

## 7. 配置项收敛建议

主路径不再依赖：

1. `SOULSTORE_LITELLM_BASE_URL`
2. `SOULSTORE_LITELLM_API_KEY`

保留或新增的配置应偏向“运行时行为”，而不是“代理地址”，例如：

1. `SOULSTORE_LITELLM_TIMEOUT_SECONDS`
2. `SOULSTORE_LITELLM_ENABLE_VERBOSE_LOG`
3. `SOULSTORE_LITELLM_CALLBACKS_ENABLED`

原则：

1. 配置只控制 LiteLLM 在 `Core` 内如何运行
2. 不再让配置文件承担“指向另一套核心服务”的职责

## 8. 数据模型映射

建议固定以下映射关系：

1. `llm_client_keys`：谁在调用
2. `model_providers`：平台持有的 provider credential 真源
3. `llm_model_routes`：平台模型别名、对外启停、默认 provider model、运行参数
4. `llm_gateway_requests`：请求级账本
5. `token_usages`：正式 settlement

其中：

1. `published_name` 是对外稳定模型名
2. `litellm_model` 退化为“LiteLLM 运行时模型标识”，不再暗示必须经过外置 LiteLLM 服务
3. `provider_name + model_name + extra_params` 共同决定 LiteLLM 最终调用参数

## 9. 流式返回与 usage 处理原则

1. `Core` 必须在流式请求开始前先创建 `llm_gateway_requests`。
2. 对流式事件，`Core` 需要包装 LiteLLM 返回流并在结束时收口 usage。
3. 如果上游显式给出 usage，就按显式 usage 入账。
4. 如果某条兼容链路拿不到显式 usage，这条请求可以成功返回，但不能进入正式 settlement 口径。
5. LiteLLM callbacks 可以补充 trace、latency、调试信息，但不能替代正式账本。

## 10. 对 Soul UI 的影响

由于不再存在外置 LiteLLM Proxy，`soul-ui` 的治理台口径也要同步调整：

1. 不再展示“LiteLLM 同步状态”
2. 改为展示“LiteLLM 运行时配置”或“当前生效路由”
3. 管理员关注点从“是否推送到外部代理成功”改为“当前 Core 内部生效的 runtime version 是什么”
4. 用户侧接入文案继续只暴露 SoulStore Gateway URL 和 `LLM client key`

## 11. 重构优先级

建议按下面顺序推进代码改造：

1. `pyproject.toml` 增加 `litellm` 依赖
2. 新增 `litellm_runtime_service`
3. 把 `llm_gateway.py` 从 `httpx -> litellm_base_url` 改成直接调用 runtime service
4. 移除主路径上的 `litellm_base_url / litellm_api_key`
5. 为 `model_providers -> LiteLLM runtime config` 增加缓存和失效
6. 补齐流式、错误、quota release、usage 入账测试

## 12. 最低验收标准

完成本轮重构后，至少应满足：

1. 本地不启动任何 LiteLLM Proxy 进程时，`Core` 仍可直接完成 provider 调用。
2. 用户使用默认 `LLM client key` 时，不再依赖 `127.0.0.1:4000`。
3. 一个模型路由更新后，`Core` 能在运行时拿到新配置，而不是要求手工同步到另一套服务。
4. 网关失败时，错误信息能明确区分“provider 调用失败”和“本地运行时配置错误”。
5. `OpenClaw` 和用户自建应用继续只感知 SoulStore Gateway URL，不感知 LiteLLM 内部实现。

## 13. 参考资料

1. LiteLLM Python SDK: `https://docs.litellm.ai/docs/#litellm-python-sdk`
2. LiteLLM Router: `https://docs.litellm.ai/docs/routing`
3. LiteLLM Custom Callback: `https://docs.litellm.ai/docs/observability/custom_callback`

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
  - docs/plans/sec/sec-014-litellm-sdk-integration-technical-note-v1.md
  - docs/plans/sec/sec-014-gateway-request-lifecycle-technical-note-v1.md
  - docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md
  - docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md
  - docs/helps/openclaw-model-protocol-reference.md
---

# 统一 LLM 中转服务与 API Key 治理实施计划

> 当前决策：采用 `Core + LiteLLM Python SDK / Router`。  
> 当前口径：`Core` 负责控制面、对外产品接口、正式账本和审计；`LiteLLM` 以 Python SDK / Router 的形式内嵌到 `Core` 运行时，负责 provider 协议适配、重试 / fallback 和流式转发。  
> 当前补充：不再以独立 `LiteLLM Proxy` 或 `127.0.0.1:4000` 端口作为主调用路径。

## 1. 先固定的架构原则

无论最终选哪种技术方案，以下原则先冻结：

1. `Core` 是用户、组织、client key、上游凭据、配额和审计的唯一真源。
2. LLM 中转必须处于真正的调用路径内，不能继续只做“事后采集”。
3. `client key` 和 `upstream credential` 必须分层。
4. 托管 `OpenClaw` 应默认收敛到统一网关模式。
5. usage 正式口径必须来自网关请求生命周期和上游显式 usage。
6. 自 `2026-03-15` 起，`sec-008` 现有 usage 采集链路直接作废，不再作为 fallback / reconciliation / 双账本来源。
7. 当前正式 provider 适配层固定为 `LiteLLM Python SDK / Router`，不再把“外置 LiteLLM Proxy vs SDK 内嵌”作为主线待定项。

## 2. 当前实现为什么不够

当前仓库里，`sec-008` 已经解决了一部分“统一账本和用户额度”问题，但没有解决“统一调用入口”问题：

1. `token_usages` 仍然依赖 `OpenClaw` 侧事件、diagnostics 或 bridge hook 补采。
2. `deploy_service.py` 仍会把 provider key 注入 `OpenClaw` provider 配置。
3. 现有 `ApiKey` 是平台 API 身份代理，不是 LLM 专用 key 模型。
4. 用户自己开发应用时，仍可直接绕开平台访问 provider。
5. 当 provider usage 暴露不稳定时，平台没有真正的强控制点。
6. 当前 `llm_gateway.py` 仍按 `litellm_base_url` 通过 HTTP 转发，请求路径依赖额外的 LiteLLM 进程和端口。
7. 这条外置代理路径已经在本地验收中暴露出问题：`Core` 能启动，但 LiteLLM 进程未运行时，用户调用只会得到不透明的 `503`，而不是一个完整闭环的网关能力。
8. 只要 LiteLLM 仍是独立服务，就必须额外解决“配置同步、健康检查、灰度升级、端口可达性、代理环境污染”等问题，复杂度高于当前阶段收益。

这意味着如果继续在当前链路上补丁式增强，只会把 `sec-008` 做得更复杂，而不是把问题本身消掉。

## 3. 正式方案

本主题正式采用：

1. `Core` 作为控制面和对外产品边界
2. `LiteLLM Python SDK / Router` 作为 `Core` 内嵌的 provider 适配运行时
3. SoulStore 自己的网关域名和 key 体系作为唯一外部调用边界

职责拆分如下：

### 3.1 Core 职责

1. 用户、组织、权限、LLM client key、配额和审计真源
2. provider 凭据和模型路由真源
3. 正式 usage 账本和报表
4. `OpenClaw`、用户应用和后续其它 agent 的统一接入边界
5. 将 `model_providers + llm_model_routes` 物化为 LiteLLM 运行时配置
6. 对 LiteLLM 返回的 usage、错误和 request metadata 做归一化并写入正式账本

### 3.2 LiteLLM SDK / Router 职责

1. 多 provider 协议适配
2. 按 `model_list` / alias 做路由、重试和 fallback
3. 流式返回与统一响应结构
4. 在 `Core` 进程内承接各类 provider SDK / HTTP 细节

### 3.3 当前不采用的方向

以下方案不进入当前主实施路线：

1. `LiteLLM Proxy` 独立部署并通过 `4000` 端口转发，作为主调用路径
2. `Core` 全自研数据面
3. `Core + APISIX AI Gateway`
4. `Core + Kong AI Gateway`

它们保留为未来替换或扩展备选，但不影响当前实施。

## 4. 分阶段实施

### Phase 0：决策归档与最小验证

目标：

1. 把 `Core + LiteLLM Python SDK / Router` 固化为正式方案
2. 明确废止外置 `LiteLLM Proxy / 4000` 主路径
3. 形成一份能指导代码重构的技术说明

交付：

1. `sec-014` 需求与计划文档冻结
2. LiteLLM SDK 接入边界与运行时装配说明
3. 当前 `4000` 路径问题归因记录

### Phase 1：控制面数据模型

目标：

1. 建立新的 key、路由和凭据模型
2. 让 `Core` 成为唯一真源

建议改动：

1. 新增 `llm_client_keys`
2. 首期复用现有 `model_providers` 作为 upstream credential 真源，不再复制一套 `llm_upstream_credentials` 表
3. 新增 `llm_model_routes`
4. 新增 `llm_gateway_requests`
5. 扩展 `token_usages` 作为正式 settlement 表，并保留 `llm_gateway_requests` 作为请求级账本

说明：

1. 不建议继续把 LLM gateway key 直接塞进现有 `api_keys`，否则会混淆平台管理 API 和 LLM 调用 API 语义。
2. 首期 upstream credential 继续沿用 `model_providers.api_key_encrypted` 作为 Core 真源，避免在同一轮里再拆第二套 secret 表。
3. LiteLLM 运行时所需的 provider 映射、alias 和路由配置，由 `Core` 在进程内按需物化，不再维护外置代理专用配置真源。

### Phase 2：Gateway MVP

目标：

1. 提供统一 OpenAI-compatible 入口
2. 完成正式 usage 入账和配额预检

最低交付：

1. Core 对外提供 `models / chat / responses / embeddings`
2. Core 完成 key 鉴权、配额预检和上下文注入
3. Core 通过 LiteLLM Python SDK / Router 在进程内完成上游调用，不再经由独立 HTTP Proxy
4. Core 归一化 LiteLLM 返回的 usage、错误和 request metadata
5. 流式返回
6. 审计日志与清晰错误透出

### Phase 3：OpenClaw 托管模式迁移

目标：

1. 让托管 `OpenClaw` 默认走平台网关
2. 不再给托管实例下发平台共享 provider key

最低交付：

1. `deploy_service.py` 支持生成网关模式 provider 配置
2. `instance -> gateway` 的归属上下文字段约定
3. 托管模式灰度开关
4. 停用 `sec-008` 的 diagnostics / hook / bridge usage 写入路径
5. 托管模式下不再向实例下发平台共享 provider key

### Phase 4：用户自建应用接入

目标：

1. 让用户可在个人中心管理自己的 LLM key
2. 让平台外部应用也走统一 URL

最低交付：

1. 用户 key 管理界面和 API
2. OpenAI-compatible SDK 接入示例
3. key 级 usage 查询
4. 基于 Core 网关的调用示例，而不是直接暴露 LiteLLM 原始入口或内部运行时细节

### Phase 5：收口与清理

目标：

1. 降低历史直连模式权重
2. 把正式口径完全收敛到网关

最低交付：

1. 直连 provider 模式降级为兼容路径
2. `sec-008` 的 diagnostics / hook / bridge usage 采集正式停用，不再写入正式账本
3. 托管模式默认新建实例全部走网关
4. 移除主路径对 `litellm_base_url / litellm_api_key` 的依赖

## 5. LiteLLM SDK 接入原则

### 5.1 不把 LiteLLM Proxy 当产品边界

要求：

1. 最终用户使用的是 SoulStore 网关 URL 和 SoulStore client key。
2. `Core` 主调用路径不依赖额外的 LiteLLM HTTP 端口或独立代理进程。
3. Core 保持对请求上下文、账本和审计的最终控制。
4. 即便后续为了运维或调试短暂启用 LiteLLM Proxy，它也只能是平台内部工具，不是正式产品边界。

### 5.2 Core 与 LiteLLM SDK 的边界

要求：

1. Core 负责认证、授权、配额、审计、账本、实例归属和用户归属。
2. LiteLLM SDK / Router 负责 provider 协议适配、路由、重试 / fallback、流式转发。
3. LiteLLM 运行时配置由 Core 驱动，不应形成第二套人工维护真源。

### 5.3 运行时配置物化

要求：

1. `model_providers` 是 provider 凭据真源，LiteLLM 只消费运行时解密后的临时配置。
2. `llm_model_routes` 是平台模型别名真源，LiteLLM Router 只消费物化后的 `model_list / alias / params`。
3. 路由和凭据更新后，必须能触发 LiteLLM 运行时缓存失效和重建，而不是推送到另一套独立服务。

### 5.4 请求上下文与账本

要求：

1. Core 在调用 LiteLLM SDK 前生成稳定 `request_id`。
2. Core 内部保留 `client_key_id / user_id / org_id / source_type / instance_id / session_key / run_id`。
3. LiteLLM 回调或观测插件只作为补充，不作为正式 usage 账本真源。
4. 即便 LiteLLM 不原生理解这些业务字段，Core 也要在自身账本中完整落盘。

### 5.5 多模态落地边界

`sec-014` 的多模态能力评估见 [docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md](docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md)。当前计划先固定以下边界：

1. `文字 + embeddings` 是一期主路径。
2. `图片理解` 作为第一批多模态扩展，但必须让平台网关 API 本身支持 OpenAI-compatible 的结构化图片输入，可被 `OpenClaw`、playground 和外部应用统一复用。
3. `图片生成 / 语音转写 / TTS` 在数据模型上提前留口，但不阻塞网关一期上线。
4. `实时语音 / Live API` 不纳入 `sec-014` 第一批承诺范围。

图片理解专项设计见 [docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md](docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md)。

平台网关请求的实际代码链路、请求账本与 `OpenClaw -> Core Gateway -> LiteLLM` 关系，见 [docs/plans/sec/sec-014-gateway-request-lifecycle-technical-note-v1.md](docs/plans/sec/sec-014-gateway-request-lifecycle-technical-note-v1.md)。

## 6. Soul UI 模块与交互设计

### 6.1 信息架构原则

1. `LLM client key`、平台管理 `api_key`、上游 `provider credential` 在前端信息架构中必须明确拆开，不能继续共用同一套页面语义。
2. 普通用户主要从 `/me`、`/profile`、`/chat`、`/openclaw/:id` 进入 LLM 使用场景；管理员主要从 `/settings/*` 和 `/monitoring/tokens` 进入治理场景。
3. `sec-014` 的前端目标不是新造一套后台，而是在现有 `soul-ui` 页面上补齐“LLM 接入中心、治理台、监控台、OpenClaw 网关模式”四类模块。
4. 对普通用户，页面语言要强调“统一 URL + SoulStore LLM Key + 使用量/额度可见”；对管理员，页面语言要强调“路由、凭据、配额、审计、运行时状态”。
5. 当前 `/settings/apikeys` 保持平台 API key 语义，不作为 `LLM client key` 的正式入口。

### 6.2 普通用户模块

#### 模块 A：个人中心 LLM 接入概览

基于现有 `/me` 页面扩展一个 `LLM 接入概览` 卡片，至少展示：

1. 默认 `LLM client key` 状态
2. 当前计费周期 `quota / used / remaining`
3. 最近一次调用时间和最近活跃来源
4. 快捷操作：`查看接入信息`、`创建额外 Key`、`轮换默认 Key`

这个卡片应与现有 token 配额卡片并排或上下相邻，避免用户还需要跳到后台设置页才能知道如何接入平台网关。

#### 模块 B：用户自助 LLM 接入中心

建议新增独立页面，例如 `/me/llm-access`，作为普通用户正式入口。页面至少拆成四块：

1. `我的 LLM Keys`
2. `接入说明`
3. `用量与额度`
4. `最近调用记录`

其中 `我的 LLM Keys` 需要支持：

1. 展示系统默认 key 与用户额外 key 的区分
2. 展示 `name / key_prefix / status / created_at / last_used_at / source_tag`
3. 创建额外 key
4. 吊销 key
5. 轮换默认 key
6. 首次创建后仅展示一次完整 secret

其中 `接入说明` 需要直接给出：

1. SoulStore Gateway Base URL
2. 支持的 OpenAI-compatible 端点
3. `curl` 示例
4. Python / TypeScript SDK 示例
5. `OpenClaw` 托管实例接入说明链接

说明：

1. 首期不建议把 `LLM client key` 挂到 `/profile` 中，`/profile` 继续聚焦账号资料即可。
2. 如果后续需要“申请额外 key”的审批流，仍以该页面为唯一入口，首期可先实现为自助创建。

#### 模块 C：用户视角用量与额度

现有个人中心已经有 quota summary 能力，但 `sec-014` 需要补成更接近“网关账本”的用户视图：

1. 按 key 查看 usage
2. 按模型查看 usage
3. 按来源查看 usage，例如 `openclaw / external_app / playground`
4. 查看最近失败请求和失败原因
5. 从用量视图直接跳转到“哪一个 key 在消耗”

### 6.3 管理员治理模块

#### 模块 D：LLM Gateway 治理台

建议新增独立管理页，例如 `/settings/llm-gateway`，而不是继续把治理能力分散到多个旧页面。该页建议包含以下标签页：

1. `上游凭据`
2. `模型发布`
3. `运行时配置`
4. `网关健康度`

页面职责建议如下：

1. `上游凭据`：首期继续复用现有 `/settings/model-providers` 管理 provider credential 的生命周期、启停、备注和最后校验时间
2. `模型发布`：围绕“已配置模型”管理 `published_name / 是否对外启用 / provider model / 默认路由参数`
3. `运行时配置`：展示当前 `Core` 物化后的 LiteLLM runtime 视图、缓存版本、最近重建时间、最近校验错误
4. `网关健康度`：展示请求量、错误率、上游超时、运行时构建异常等平台级指标

说明：

1. 现有 `/settings/model-providers` 更接近“模型目录/Provider 管理”，后续可以作为 `LLM Gateway 治理台` 的下层资源页保留，但不建议继续承担全部网关治理入口职责。
2. 在 SDK 内嵌路线下，不再需要单独展示“LiteLLM 同步状态”，因为不存在一套独立代理服务等待 Core 推送配置。

#### 模块 E：用户级 LLM 权限与额度治理

基于现有 `/settings/users` 和 `UserResourceOverviewModal`，增加 `LLM` 维度的管理区块，至少包含：

1. 用户默认 key 状态
2. 用户额外 key 数量
3. 当前额度、已用量、是否超限
4. 允许访问的模型集合或策略组
5. 最近失败原因与风控状态

管理员侧至少需要支持：

1. 冻结或恢复某个用户的 LLM 调用权限
2. 调整额度
3. 查看并吊销某个用户的指定 key
4. 查看 key 近 7 天使用情况

#### 模块 F：LLM 网关监控台

现有 `/monitoring/tokens` 已有基础统计，但 `sec-014` 需要把它升级为正式网关监控页。建议新增以下筛选维度和明细能力：

1. `client_key`
2. `user`
3. `org`
4. `source_type`
5. `instance_id`
6. `route / provider / model`
7. `status`
8. 时间范围

页面至少新增或强化以下视图：

1. 网关请求总量、总 tokens、错误率、流式请求占比
2. 按 key 排行
3. 按用户排行
4. 按来源排行
5. 最近失败请求列表
6. 单次请求明细抽屉，能看到 `request_id`、归属上下文、usage、错误摘要

### 6.4 OpenClaw 相关模块

#### 模块 G：OpenClaw 创建页的网关模式配置

基于现有 `/openclaw/create`，增加 `LLM 接入模式` 区块，并把平台网关模式设为默认值：

1. `平台网关模式（默认）`
2. `兼容直连模式（仅迁移期/管理员可见）`

当选择平台网关模式时，页面应：

1. 显示将使用的 Gateway Base URL
2. 显示实例归属上下文将如何注入
3. 显示该实例可选模型列表来自平台发布模型，而不是用户手填 provider 名称
4. 隐藏或折叠原始 provider key 输入区域

#### 模块 H：OpenClaw 详情页的 LLM 接入状态

基于现有 `/openclaw/:id`，增加单独的 `LLM 接入` 区域或标签页，至少展示：

1. 当前实例接入模式
2. 生效中的 gateway route / default model
3. 关联的 `client key` 或服务身份
4. 最近使用量快照
5. 迁移状态与最后一次配置下发结果

这样管理员在看实例详情时，可以直接判断它是否还处于历史直连模式，而不必去追查部署参数。

### 6.5 关键交互设计

#### 交互 1：默认 Key 首次交付

1. 用户第一次进入 `LLM 接入中心` 时，若已有系统默认 key，则展示 `key_prefix`、状态和“查看接入说明”。
2. 如果默认 key 尚未生成，则在页面首屏直接触发初始化动作，避免用户先理解一堆治理术语。

#### 交互 2：创建额外 Key

1. 用户点击 `创建额外 Key`
2. 填写 `名称 / 用途备注 / 可选过期时间`
3. 创建成功后弹窗一次性展示完整 secret
4. 用户关闭弹窗后只能再看到 `prefix` 和元数据

说明：

1. MVP 阶段先不做复杂的双 secret 轮换窗口。
2. 如果后续确实有零停机诉求，再追加 `rotate with grace period`。

#### 交互 3：接入外部应用

1. 用户在 `接入说明` 模块复制 Base URL
2. 选择 `curl / Python / TypeScript / OpenAI SDK` 示例
3. 一键复制带有自己 key 的示例片段
4. 调用成功后，最近调用记录自动出现首条请求

#### 交互 4：OpenClaw 切换到平台网关模式

1. 管理员在创建实例时默认选中平台网关模式
2. 对存量实例，在详情页显示“切换到平台网关”入口
3. 切换前提示：将停止向实例下发共享 provider key
4. 切换后在实例详情页展示网关接管状态和旧统计链路停用状态

#### 交互 5：管理员排查超量或异常调用

1. 在监控页按 `user / client_key / instance_id` 筛选
2. 打开请求明细抽屉查看具体 usage、错误和归属上下文
3. 必要时跳转到用户页直接吊销 key 或调整额度

### 6.6 前端实施拆分

建议按以下顺序落地 `soul-ui`：

1. `Iteration A`：个人中心 `LLM 接入概览` + `/me/llm-access` + 用户自助 key 管理与接入说明
2. `Iteration B`：`/monitoring/tokens` 增强为网关监控视图 + `/settings/users` 增加 LLM 权限/额度治理
3. `Iteration C`：新增 `/settings/llm-gateway`，承接上游凭据、模型发布和 LiteLLM 运行时配置
4. `Iteration D`：`/openclaw/create` 和 `/openclaw/:id` 补齐网关模式配置、迁移状态和实例级 LLM 接入信息

## 7. 迁移策略

迁移不再采用“新旧 usage 双写 / 对账”模式，正式口径只认网关账本。建议按以下方式切换：

1. `新建实例默认走网关，并在创建链路上禁止旧 usage 统计方式`
2. `存量实例按批次切到网关；一旦切换，旧 usage 采集立即停用，不做双写`
3. `完成存量实例切换后，关闭托管模式下的 provider 直连入口`

迁移期要特别观察：

1. 是否还有请求绕过网关
2. 流式返回是否出现兼容性回归
3. `OpenClaw` 工具调用、推理链和模型切换是否受影响

## 8. 风险与应对

### 风险 1：多协议兼容面比预估复杂

应对：

1. 首期强收敛到 OpenAI-compatible
2. provider-native 仅按真实需求逐步补

### 风险 2：新网关成为性能瓶颈

应对：

1. 保持 `API / 账本 / LiteLLM runtime builder` 的代码边界清晰，不把治理逻辑散落到 provider 适配层
2. 预留水平扩容和无状态部署能力
3. 优先通过 Core 实例横向扩容解决吞吐，不再把“再挂一个 LiteLLM Proxy 服务”当默认扩容手段

### 风险 3：迁移期账本口径冲突

应对：

1. 直接废止旧 usage 统计方式，避免双账本并存
2. 正式 usage、配额和计费只认网关账本

### 风险 4：用户 key 与平台 API key、provider credential 语义混淆

应对：

1. 明确拆分数据模型
2. 不复用现有 `api_keys` 作为 LLM 正式 key 模型
3. LiteLLM 运行时配置仅作为平台内部实现细节，不作为对外主 key 模型

## 9. 发布前待办

以下事项在 `sec-014` 合并到 `main` 后，仍需作为发布前待办继续跟踪，不应被误判为已完全收口：

### 待办 1：`/v1/models` OpenAI 兼容口径补齐

当前平台网关的 `/v1/models` 返回的是平台自定义发布模型结构，便于治理台和用户接入页展示，但并不完全等同于 OpenAI 官方模型列表结构。

待办要求：

1. 评估是否要将 `/api/v1/llm-gateway/v1/models` 收敛为 OpenAI 兼容返回格式，至少明确 `id / object / owned_by` 等基础字段口径。
2. 如果短期不做完全兼容，则需要在接入文档中明确声明 `/v1/models` 是“平台治理视图”，不能假定所有 OpenAI SDK 的 `models.list()` 逻辑可直接复用。
3. 在补齐兼容时，同时评估是否把 `input_modalities / output_modalities / supports_image_input` 作为扩展字段显式返回，避免客户端只能依赖试错判断模型能力。

### 待办 2：图片请求的配额预占用模型补强

当前配额预检主要依据 `requested_max_tokens`、模型默认 reservation 和用户 quota 配置，尚未显式计入图片 prompt 在上游侧展开后的 token 成本。

待办要求：

1. 为多模态请求补充预估策略，至少把图片输入的保守 token 预算纳入 reservation，避免用户在接近硬限额时继续大量发送 image-heavy 请求。
2. 为 `text-only`、`text+image(data url)`、`text+image(remote url)` 三类请求分别补充 quota smoke test。
3. 在监控和账本视图中增加图片 token 的可见性，便于核对“预占用 vs 实际结算”偏差。

### 待办 3：合并到 `main` 后的集成回归

当前 `dev-llmgateway` 开发期间，`main` 已新增 `client release management` 相关提交。虽然常规 merge 不会自动回退 `main` 上已存在的提交，但在分支整合阶段仍需把这部分作为显式回归项。

待办要求：

1. 合并完成后，重新核对 `client release management` 相关路由、页面和后端接口没有被 `sec-014` 改动意外影响。
2. 以“平台网关 + OpenClaw + 用户自建应用 + client release management 共存”为口径做一次冒烟。
3. 避免通过不带历史的手工拣选或覆盖式提交流程整合 `sec-014`，统一使用可追溯的分支 merge 方式。

### 待办 4：外部渠道插件安装链路上线前加固

当前 `dingtalk-connector` 走的是“部署时按需安装”的外部插件链路，已通过 bootstrap config 解决了“未安装插件先触发配置校验”的死锁，但上线后仍需继续加固安装稳定性。

待办要求：

1. 将插件 spec 固定到明确版本，例如 `@dingtalk-real-ai/dingtalk-connector@0.7.x`，避免直接跟随 `latest` 引入上游行为漂移。
2. 评估将 `plugins install` 超时从当前 `300s` 调整为更保守的生产值，并区分“首次冷安装”和“已缓存热安装”两类超时策略。
3. 为生产服务器补充 npm registry / DNS / TLS / egress 连通性预检，避免部署时才暴露网络问题。
4. 强化“已安装”判定逻辑。当前仅检查 `openclaw.plugin.json` 文件存在，仍可能把半安装状态误判为可用；上线前应补一个更强的 probe。
5. 控制并发部署与重复安装竞争，避免多次重部署同时写同一实例 `extensions/` 目录造成脏状态。

## 10. 第一批实施项

基于当前已定案的 `Core + LiteLLM Python SDK / Router`，第一批直接进入开发的事项如下：

1. 冻结 `llm_client_keys / model_providers / llm_model_routes / llm_gateway_requests` 数据模型边界
2. 落地 LiteLLM SDK runtime builder，明确配置来源、缓存失效和与 Core 的调用边界
3. 先实现 `models / chat / responses / embeddings` 四类入口
4. 先让托管 `OpenClaw` 的新实例走统一网关模式
5. `soul-ui` 先交付 `/me/llm-access`、个人中心 LLM 接入概览和网关接入说明
6. 同步停用 `sec-008` 的旧 usage 写入链路，避免双账本
7. 再补管理员治理台、监控台和 OpenClaw 迁移界面

---
id: sec-008
title: LLM Token Governance Requirement
type: requirement
status: approved
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md
  - docs/summary/release-1.0-status-summary-20260307.md
  - docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md
  - docs/archives/summary/legacy-phase-7-sprint-5-implementation-summary.md
---

# LLM Token 用量治理与用户配额需求

> 版本定位：`Release 1.0.x`
> 文档角色：将原 `P10-04` 中与 LLM Token 用量、用户额度、治理统计相关的部分单独收敛为独立需求
> 适用范围：`soulstore-core`、`soul-ui`、`OpenClaw` 聊天链路、`Playground`、后台监控、用户设置、用户管理页

## 背景

SoulStore 当前已经有一部分 Token 相关能力，但还停留在“能看到部分消耗”的阶段，没有形成真正可治理的闭环。

目前已存在的基础包括：

1. 已有 `token_usages` 表和 `/api/v1/token-usage/*` 接口
2. `OpenClaw` Bridge 事件处理器已经能从 `agent` 生命周期结束事件中提取 usage 并写入 Token 记录
3. `agent_runs` 已保存 `provider / model / usage_json`
4. 后台已有 Token 统计页面，能看总量、按模型、按用户、按实例的基础汇总
5. `Playground` 路径也已经能拿到模型 usage，但仍保存在 `model_test_messages`，没有并入统一 Token 账本

但从治理视角看，现状仍有明显缺口：

1. 只能“统计部分数据”，还不能“限制、分配、阻断”
2. `token_usages` 缺少 `provider`、`org_id`、稳定的来源字段，无法完成更精确归口
3. 用户归属依赖进程内 `session_registry`，在多 worker 或进程重启下存在归属丢失风险
4. 统计接口当前把窗口内记录拉到内存汇总，数据量上来后性能不可接受
5. 没有统一的“用户额度”模型，管理员不能稳定分配预算，前端也没有剩余额度视图
6. 如果只覆盖 `OpenClaw` 聊天，不覆盖 `Playground` 等其它 LLM 入口，用户可以绕过配额

因此需要把“LLM Token 用量治理与用户配额”作为独立主题冻结下来，避免后续在统计、阻断、前端展示和权限口径上继续分散演进。

## 当前现状梳理

### A. 已落地能力

1. 当前项目里存在一条“按事件帧消费 usage”的本地假设链路，但这不是已被官方文档确认的 OpenClaw 契约
2. Core 已兼容 `inputTokens / outputTokens` 和 `promptTokens / completionTokens` 两类 usage 字段
3. `token_usages` 已记录 `instance_id`、`user_id`、`session_key`、`model`、`prompt_tokens`、`completion_tokens`、`total_tokens`
4. `agent_runs` 已额外保存 `provider` 和 `usage_json`
5. 后台可看最近 N 天的总量、按模型分布、按用户排行、按实例排行

### B. 关键缺口

1. `token_usages` 没有 `provider`，同名模型跨供应商时会混在一起
2. `token_usages` 没有 `org_id` 快照，用户或实例删除后历史聚合会变脆
3. `token_usages` 没有 `run_id` 或等价幂等键，重复事件可能导致重复计费或重复统计
4. 归属链路优先依赖内存映射，而不是数据库中的稳定 owner 关系
5. 没有“额度预检 -> 调用 -> 结算 -> 告警 -> 阻断”的闭环
6. 没有用户自助视图，当前 `token-usage` 仍然是后台监控能力
7. `Playground` Token 消耗没有接入同一账本，额度治理不闭环

### C. 官方资料确认结论

根据 OpenClaw 官方文档，当前更可靠的事实是：

1. 官方文档没有把“聊天消息事件帧内携带 token usage”定义为稳定对外契约
2. 官方明确说明，UI 里的 token 计数来自 Gateway 的 session store 字段，例如 `inputTokens`、`outputTokens`、`totalTokens`、`contextTokens`
3. 官方明确提供 diagnostics / OpenTelemetry 导出能力，可输出 `model.usage` 诊断事件、`openclaw.tokens` 指标和 `openclaw.model.usage` span
4. 官方还提供 `/status`、`/usage`、`/usage cost`、`openclaw status --usage` 等 usage 观察面
5. 其中 `openclaw status --usage` 属于 provider usage / quota snapshot，更适合看供应商窗口或额度，不适合作为每次请求的精确记账来源

因此，本需求后续的正式方案不应再以“消息帧自带 usage”作为唯一前提。

## 实施决策

本主题确定采用方案一作为当前正式落地方向：

1. `OpenClaw` 实例开启 `diagnostics / OTel` 导出
2. SoulStore 侧建设统一 ingest 与账本归口链路
3. Gateway session totals 作为对账与补偿观察面
4. 不以聊天消息帧里的 usage 作为正式依赖

说明：

1. 方案二 `OpenResponses HTTP` 保留为后续增强选项
2. 若未来网络形态允许 Core 直接访问 Gateway HTTP，再评估是否把 Web Chat 切换到方案二

## 目标

本需求必须满足以下目标：

1. 建立统一、可追溯的 LLM Token 账本，而不是只保留零散统计结果
2. 稳定统计 `OpenClaw` 的 Token 消耗，并保留 provider、model、user、instance 维度
3. 为管理员提供用户额度分配能力，并支持阈值告警与超额阻断
4. 为用户提供“预算、已用量、剩余额度、重置时间”的可见性
5. 形成统一的汇总口径，支持按 provider、model、user、OpenClaw 实例归口统计
6. 让未来新增的 LLM 调用入口能够接入同一治理体系，而不是再造一套账本

## 非目标

本文件不覆盖：

1. 完整商业计费系统和真实对外收费
2. 按人民币/美元结算的财务账单
3. API 速率限制的完整设计细节
4. prompt / response 正文内容的留存分析
5. 对历史无 usage 数据的精确回溯补算
6. 按部门、项目、成本中心做复杂分账

说明：

1. API 限流和 Token 配额在治理上相邻，但本文件聚焦 Token 用量与额度闭环
2. 费用字段可以预留，但不是首批验收核心

## 设计判断

这是本需求里我认为必须先固定下来的几个判断。

### 1. 预算和阻断必须依赖“显式 usage”，不能默认靠字符数估算

原因：

1. 文本长度估算可以做观测兜底，但不能作为配额扣减依据
2. 一旦用估算值参与扣减，管理员看到的已用量和真实模型消耗会长期漂移
3. provider/model 维度的统计也会失真

结论：

1. 预算扣减以模型或 OpenClaw 上报的显式 usage 为准
2. 当 usage 缺失时，应记录异常和缺失率，而不是静默按文本长度估算扣减

### 2. 必须建设“统一账本”，不能让 OpenClaw 和 Playground 各记各的

原因：

1. 只管 OpenClaw 不管 Playground，用户可以绕过额度
2. 后台看到的总 Token 使用会天然不完整
3. 后续如果再接技能执行、后台任务、API 代理调用，也会重复造轮子

结论：

1. 当前实现以 `OpenClaw` 为主采集对象，但账本模型必须从一开始支持多来源
2. `Playground` 必须与 `OpenClaw` 一并纳入同一治理域，不能形成配额绕过口

### 3. 归口必须同时保存“原始维度”和“规范化维度”

原因：

1. `OpenClaw` 上报的是字符串级 `provider / model`
2. 平台自身又有 `model_providers / models` 目录表
3. 运行时使用的模型不一定总能和目录表一一匹配

结论：

1. 账本中既要保存 `provider_raw / model_raw`
2. 也要尽可能保存 `provider_id / model_id` 这类规范化关联
3. 匹配不上时允许规范化字段为空，但原始值不可丢

### 4. 硬性额度阻断不能只靠“事后累计”，必须有预检和结算

原因：

1. 如果只在请求完成后写 usage 再判断，用户已经把额度花出去了
2. 并发请求下，多个请求可能同时通过检查，导致月度配额被一次性冲穿

结论：

1. 调用前必须做额度预检
2. 调用后必须按真实 usage 结算
3. 若需要严格硬阻断，应支持预留量或等价的并发保护机制

### 5. 用户归属必须以稳定 owner 关系为准，不能只依赖进程内注册表

原因：

1. 进程内内存映射在多 worker、重启、异常切换时不可靠
2. 归属一旦丢失，用户配额和用户统计都会失真

结论：

1. 事件消费时应能从持久化会话或等价稳定关系反查 `user_id`
2. 内存注册表可以保留为加速层，但不能成为唯一归属来源

## 术语定义

### Token 用量记录

指一次 LLM 调用完成后产生的一条原始账本记录，至少包含谁发起、调用了哪个 provider/model、消耗了多少 token、归属到哪个实例或来源。

### 用户额度

指平台对某个用户在特定结算周期内可使用的 Token 总量上限。

### Playground

指平台内置的“模型调试 / 对比测试”能力，即用户不经过 `OpenClaw` 实例，直接在后台选择某个模型进行对话测试的模块。

### 归口统计

指在统一账本基础上，按固定维度汇总出稳定指标。本需求首批必须支持：

1. `provider`
2. `model`
3. `user`
4. `openclaw_instance`

### 额度周期

建议使用“月度”作为首个稳定周期。周期起止时间采用统一配置时区，不按用户个人时区漂移。

## 功能需求

### F1. 统一 LLM Token 账本

平台必须存在一套统一的 Token 原始账本。

最低要求：

1. 账本要能复用并扩展现有 `token_usages`，不建议再平行新增第二套主账本
2. 每条记录至少要包含：
   - `org_id`
   - `user_id`
   - `instance_id`（如适用）
   - `source_type`
   - `session_key`（如适用）
   - `run_id` 或等价幂等键
   - `provider_raw`
   - `model_raw`
   - `provider_id`（可空）
   - `model_id`（可空）
   - `prompt_tokens`
   - `completion_tokens`
   - `total_tokens`
   - `usage_payload_raw`
   - `record_status`
   - `created_at`
3. 历史记录在用户、实例、模型被删除后仍可继续参与统计
4. 账本应支持幂等写入，避免事件重放造成重复扣减

推荐补充字段：

1. `api_key_id` 或等价调用主体快照
2. `source_request_id`
3. `cost_usd_snapshot`
4. `quota_period`
5. `charged_tokens`

### F2. OpenClaw Token 消耗采集

`OpenClaw` 是本需求的首要采集对象。

#### F2.1 采集来源

官方资料下，`OpenClaw` 的 Token 采集应分为三层来源，并明确主次：

第一优先级：

1. `diagnostics` / OpenTelemetry 导出的模型使用事件
2. 例如 `model.usage`、`openclaw.tokens`、`openclaw.model.usage`

第二优先级：

1. Gateway session store / session API 中的会话累计字段
2. 例如 `inputTokens`、`outputTokens`、`totalTokens`、`contextTokens`

第三优先级：

1. provider usage / quota snapshot
2. 例如 `openclaw status --usage`

约束说明：

1. 第一优先级适合做精确记账和维度归口
2. 第二优先级适合做会话级对账和实例总量校验
3. 第三优先级只适合做供应商窗口观测，不适合直接做单次调用记账
4. 若项目后续通过真实插件源码或抓包确认某类事件帧稳定携带 usage，可作为补充来源，但不是当前官方依据

#### F2.2 实例级统计口径

在 SoulStore 里，一个 OpenClaw 实例通常对应一个独立 Gateway 进程或独立接入单元。

因此实例级 Token 统计建议采用以下口径：

1. 每个 OpenClaw 实例启用独立 diagnostics exporter，并在 exporter 资源标签中带上 SoulStore `instance_id`
2. 以 diagnostics 导出的 `provider / model / sessionKey / sessionId / tokens.*` 作为实例内原始明细来源
3. 以 session store 的累计 `totalTokens` 作为会话级校验来源
4. SoulStore 聚合时，按 `instance_id + provider + model + session_key` 归口

这意味着：

1. 不需要依赖聊天消息帧里直接出现 usage
2. 也不建议通过解析聊天正文来估算 Token

#### F2.3 归属链路

每条 `OpenClaw` Token 记录必须稳定归属到真实发起者。

最低要求：

1. 归属主体是“实际发起调用的用户”，不是实例拥有者
2. 对 API Key 发起的调用，应归属到 API Key 所属用户
3. 事件处理时应优先通过稳定的会话归属关系反查 `user_id`
4. 内存注册表命中失败时，不得直接放弃用户归属
5. 若最终仍无法归属用户，必须写入 `record_status=orphaned` 或等价状态，供后台排查

补充说明：

1. 若采集来源是 diagnostics / OTel，则归属需要将 `sessionKey / sessionId` 与 SoulStore 的用户会话映射关联起来
2. 若 OpenClaw 自身只提供 session 级 totals，则需要按采集周期做增量计算，并把增量归属到会话当前 owner

#### F2.4 幂等与重复事件

最低要求：

1. 同一 `run_id` 或等价事件键的 usage 不能重复落账
2. 重试写入不能导致重复扣减用户额度
3. 若 `run_id` 缺失，应有降级幂等键策略，例如 `instance_id + session_key + created_window + usage_hash`

说明：

1. 当采集源是 diagnostics 事件时，可优先使用官方事件 id、span id 或等价唯一键
2. 当采集源是 session totals 增量时，应对“同一采集窗口”做幂等保护

#### F2.5 缺失 usage 的处理

最低要求：

1. `OpenClaw` 调用完成但没有 usage 时，允许保留 AgentRun 和异常记录
2. 没有显式 usage 的记录默认不计入硬额度扣减
3. 后台必须能看到 usage 缺失率，避免平台误以为“消耗为 0”

### F3. 其它 LLM 入口必须接入同一治理域

虽然本需求首要解决 `OpenClaw`，但其它 LLM 入口不得游离在治理体系外。

最低要求：

1. `Playground` 产生的 `token_input / token_output` 必须并入统一账本
2. 其它未来 LLM 入口至少要标记 `source_type`
3. 若某个 LLM 入口尚未纳入账本，则不得宣称平台已具备完整 Token 配额治理

推荐 `source_type`：

1. `openclaw_chat`
2. `playground`
3. `background_task`
4. `system_test`

### F4. 用户额度模型

平台必须支持用户级 Token 额度分配。

#### F4.1 配额主体

当前实现主体为“用户月度额度”。

最低要求：

1. 每个用户都能得到一个有效额度策略
2. 管理员可以为单个用户设置显式额度
3. 未单独设置时，可继承组织默认额度或平台默认额度
4. 应支持“无限制”模式

说明：

1. 当前实现优先做用户额度
2. 组织总池、部门池、项目池不属于本需求首批范围

#### F4.2 周期与重置

最低要求：

1. 当前实现采用月度额度
2. 每月在统一配置时区的月初重置
3. 未用完额度默认不结转到下月
4. 接口需返回当前周期开始、结束和下次重置时间

我建议：

1. 平台先统一使用单一 `quota_timezone`
2. 不做 per-user 时区，避免月结口径混乱

#### F4.3 阈值与状态

最低要求：

1. 支持 `warning_threshold`，默认 `80%`
2. 支持 `hard_limit_threshold`，默认 `100%`
3. 支持额度状态：
   - `normal`
   - `warning`
   - `exhausted`
4. 管理员可查看用户当前状态

### F5. 额度预检、预留与结算

这是本需求能否真正“阻断超额调用”的关键。

#### F5.1 调用前预检

最低要求：

1. 在 `OpenClaw chat.send` 和 `Playground send` 之前执行额度检查
2. 当用户已耗尽额度时，调用必须被明确阻断
3. 阻断响应需返回：
   - 当前预算
   - 已用量
   - 剩余额度
   - 重置时间

#### F5.2 并发保护

最低要求：

1. 不允许多个并发请求轻易把月度额度一起冲穿
2. 系统需要支持“预留量”或等价保护机制
3. 预留量与实际 usage 之间的差额需在调用完成后结算

我的判断：

1. 如果只做“读已用量 -> 放行 -> 完成后写 usage”，高并发下不成立
2. 当前实现即使先按基础模式运行，也要保留预留/结算机制的扩展位

#### F5.3 调用后结算

最低要求：

1. 当真实 usage 到达后，按真实 token 扣减
2. 若预留量大于真实 usage，应释放差额
3. 若真实 usage 大于预留量，应补扣差额
4. 若调用失败但 provider 已返回 usage，仍应按真实 usage 记账
5. 若调用失败且无 usage，只记失败事件，不扣减额度

### F6. 统计与归口

平台必须在统一账本上提供可治理的统计能力。

#### F6.1 首批归口维度

必须支持以下维度：

1. `provider`
2. `model`
3. `user`
4. `openclaw_instance`

并且需要满足：

1. `provider + model` 必须可联合统计
2. `model` 不能只靠模型名字符串做唯一口径
3. `user` 维度指真实发起者，不是实例拥有者
4. `openclaw_instance` 维度指实际执行请求的实例

#### F6.2 查询能力

最低要求：

1. 支持按时间窗口查询：`7d / 30d / 90d / 自定义区间`
2. 支持按组织范围过滤
3. 支持按 provider、model、user、instance 过滤
4. 支持总量、调用次数、prompt、completion、total 的聚合
5. 支持日趋势

推荐补充：

1. 支持 `source_type` 过滤
2. 支持“未知 provider / 未归属用户 / 缺失 usage”异常分桶

#### F6.3 性能要求

最低要求：

1. 聚合统计不得通过“把整个时间窗口记录全拉到内存”完成
2. 热点聚合必须走数据库聚合、预聚合表或等价方案
3. 后台统计页在中等数据量下应可稳定打开，而不是依赖偶然低数据量

### F7. 管理端与用户端展示

#### F7.1 管理端

管理员至少要能在以下位置看到 Token 治理能力：

1. 用户管理页：查看并编辑用户额度
2. 用户详情页：查看预算、已用量、剩余额度、当前状态
3. Token 监控页：按 provider、model、user、instance 汇总和钻取
4. 告警/通知中心：看到达到阈值和超额阻断事件

#### F7.2 用户端

普通用户至少要能在个人设置页看到：

1. 当前额度
2. 本周期已用量
3. 剩余额度
4. 使用进度
5. 下次重置时间
6. 最近若干条用量记录

### F8. 权限、审计与告警

最低要求：

1. 配额配置能力属于后台治理权限，不向普通用户开放
2. 用户只能查看自己的额度与自己的用量
3. 管理员可查看本组织用户的额度与用量
4. 超级管理员可跨组织查看
5. 额度变更必须进入审计日志
6. 达到阈值和超额阻断必须可进入通知/告警链路

权限建议：

1. 查询监控用量：`monitor:read`
2. 管理用户额度：`quota:*`

### F9. 数据迁移与兼容

最低要求：

1. 现有 `token_usages` 历史记录应继续可读
2. 旧记录缺少 `provider`、`org_id` 等字段时，允许以 `unknown` 或空值保留
3. 若能从 `agent_runs` 可靠回填 provider/model，可做一次性补全
4. 回填失败的历史数据不得伪造

## 归口口径说明

为了避免后续实现时每个接口各自解释，这里先把口径固定下来。

### 1. provider 归口

建议口径：

1. 首选 `provider_id`
2. 若无规范化映射，则退化到 `provider_raw`
3. 汇总展示时可同时返回 `provider_id`、`provider_name`、`provider_raw`

### 2. model 归口

建议口径：

1. 首选 `model_id`
2. 若无规范化映射，则退化到 `model_raw`
3. 跨 provider 的同名模型默认不合并

### 3. user 归口

建议口径：

1. 永远归属到真实请求发起人
2. API Key 请求归属到所属用户
3. 不归属到实例 owner，也不归属到管理员代管者

### 4. OpenClaw 实例归口

建议口径：

1. 归属到实际执行请求的实例
2. 即使实例后续更换 provider/model，历史记录仍保留当时的 provider/model 快照

## 典型场景

### 场景 1：OpenClaw 聊天成功

1. 用户发起 `chat.send`
2. Core 在发送前完成额度预检和必要预留
3. OpenClaw 通过 diagnostics / OTel 导出本次运行的 usage 事件
4. Core ingest 服务幂等写入 Token 账本
5. Core 结算真实 usage
6. 若达到 80%，发送告警
7. 若达到或超过 100%，后续新请求被阻断

### 场景 2：OpenClaw 有回复但 usage 缺失

1. AgentRun 仍保存
2. Token 账本写异常状态记录或缺失指标
3. 后台可见 usage 缺失率
4. 本次默认不参与硬配额扣减

### 场景 3：Playground 调用

1. 用户在 Playground 发起模型调用
2. 与 OpenClaw 使用同一套额度预检
3. 完成后将 `token_input / token_output` 写入统一账本
4. 在汇总视图中可按 `source_type` 区分来自 Playground

### 场景 4：管理员配置额度

1. 管理员在用户管理页设置某用户月度额度
2. 配额变更写入审计日志
3. 用户个人设置页可立即看到新额度与剩余额度

## 验收标准

1. `OpenClaw` 成功调用后，可稳定落下一条具备 `provider / model / user / instance` 维度的 Token 记录
2. 同一 `run_id` 的重复事件不会造成重复统计和重复扣减
3. API Key 发起的调用会归属到所属用户，并纳入其额度
4. 管理员可为用户配置月度额度，并查看已用量和剩余额度
5. 用户超额后，新的 LLM 调用会被明确阻断，而不是调用完成后才发现超额
6. 后台至少可按 `provider / model / user / openclaw_instance` 进行统计归口
7. `Playground` Token 消耗进入同一账本，否则本需求不视为闭环完成
8. 用户只能看自己的用量，管理员只能看本组织范围，超级管理员才可跨组织
9. 统计接口不再依赖把全部窗口数据加载到内存中计算
10. 历史旧数据即使缺少新字段，也不会因升级而不可查询

## 风险与开放问题

### 1. usage 缺失风险

如果 `OpenClaw` 或 provider 不返回 usage，硬额度会出现天然盲区。

建议：

1. 把“usage 缺失率”作为平台健康指标
2. 不要用文本长度默认替代真实 usage 扣减

### 2. 多 worker 归属风险

当前用户归属链路如果继续只依赖进程内注册表，多 worker 下仍会有丢失风险。

建议：

1. 用持久化会话 owner 作为稳定归属主链路
2. 内存注册表只作为缓存加速

### 3. 并发冲穿风险

如果没有预留/结算机制，严格硬限额并不成立。

建议：

1. 当前实现即纳入预检 + 预留 + 结算的闭环设计

### 4. quota 周期时区

如果未来需要跨时区组织，月度重置时间会引发解释差异。

建议：

1. 当前实现统一平台时区
2. 后续再评估是否升级为 org 级时区

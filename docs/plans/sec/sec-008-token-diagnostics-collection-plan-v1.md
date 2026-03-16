---
id: sec-008-s1
title: OpenClaw Token Diagnostics 采集落地补充计划
type: plan
status: active
track: sec
owner: damon
created: 2026-03-13
updated: 2026-03-14
experiment_date: 2026-03-13
parent: sec-008
related_docs:
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-llm-token-governance-plan-v1.md
  - docs/plans/sec/sec-008-token-governance-technical-note.md
  - docs/summary/sec-008-token-governance-summary-20260309.md
---

# OpenClaw Token Diagnostics 采集落地补充计划

## 1. 背景

sec-008 在 2026-03-09 已完成统一账本、ingest API、用户额度、对账巡检等全部仓库内代码。上线后发现 **token 用量统计始终为零**。

经排查确认：

1. **正式链路（diagnostics / OTel）完全未接通**：`openclaw_diagnostics_enabled` 默认 `False`，生产环境也没有部署 OTel Collector，OpenClaw 实例不导出 diagnostics 数据，Core ingest API 收不到任何 usage event。
2. **兼容链路（legacy_bridge）已确认失效**：OpenClaw 的 `agent lifecycle end` 事件 payload 不携带 `usage` 字段。`bridge_event_handler._finalize_agent_run()` 中 `data.get("usage")` 始终为空，代码走 else 分支只释放 reservation 而不记录任何 token。
3. **chat.send 未接入配额预检**：`app/api/chat.py` 没有调用 `reserve_user_quota`，导致即使 usage 能记录也没有 reservation 可以 settle。

本计划聚焦于把正式 diagnostics 链路从头到尾接通，使 token 统计在生产环境真正可用。

## 1.1 实验验证结果（2026-03-13）

在本地 OpenClaw 实例（id=ab7b3b0c-5f1c-4c37-ba22-7d7ee8cc55bc）上进行了实机验证，发现多项关键假设需要修正：

### 已确认的事实

1. **仅支持 `http/protobuf` 协议**：`diagnostics-otel` 插件代码（`/app/extensions/diagnostics-otel/src/service.ts`）中对 protocol 有显式判断，`protocol !== "http/protobuf"` 时直接 return。配置中写 `"http/json"` 会导致插件不初始化。**本计划原假设的 `http/json` 不可行**。

2. **插件 npm 依赖未预装**：官方 Docker 镜像（`ghcr.io/openclaw/openclaw:latest`）包含 `diagnostics-otel` 插件源码但未安装 12 个 `@opentelemetry/*` npm 依赖。容器首次启用需执行 `npm install --production`，否则报 `Cannot find module '@opentelemetry/api'`。**部署流程必须包含依赖安装步骤**。

3. **OTel SDK 可以正常启动和发送请求**：安装依赖后，插件成功加载，NodeSDK 正常初始化，向配置的 endpoint 发出 `/v1/metrics` POST 请求。

4. **OTLP span 属性字段名已确认**（来自插件源码 `recordModelUsage()` 方法）：
   - Span name: `openclaw.model.usage`
   - `openclaw.sessionKey` — 会话标识
   - `openclaw.tokens.input` / `openclaw.tokens.output` / `openclaw.tokens.total` — token 计数
   - `openclaw.provider` — 模型提供商
   - `openclaw.model` — 模型名
   - Metric counters: `openclaw.tokens`, `openclaw.cost.usd`

### 已确认的阻塞性问题（2026-03-14 追加实验）

5. **`model.usage` 诊断事件在 CLI 和 bridge 路径均不触发**：在同一实例上分别通过 CLI（`openclaw agent`）和 bridge（Core `chat.send` API → bridge → gateway）发送聊天，模型成功返回 usage 数据（`promptTokens: 11879`），但 OTLP probe 仅收到 Content-Length=0 的空导出。

6. **根因已定位：`model.usage` 仅在 channel reply 模块中发射**。通过在编译后的 JS 代码中注入 debug 日志，确认以下事实：
   - `emitDiagnosticEvent({ type: "model.usage", ... })` 调用位于 6 个 code-split chunks 中：`reply-*.js`、`discord-*.js`、`auth-profiles-*.js`、`config-*.js`、`model-selection-*.js`
   - 发射前有双重守卫：`isDiagnosticsEnabled(cfg) && hasNonzeroUsage(usage)`
   - **这 6 个 chunk 在 CLI/bridge agent 运行时均不会被加载**（注入的 debug 日志无一触发）
   - 这些 chunk 属于 **channel messaging reply flow**（Telegram/Discord/LINE/Slack 等平台的 webhook 回复流程）
   - CLI agent 和 bridge/gateway WebSocket agent 的回复走**不同的代码路径**，不经过 channel reply 模块

7. **Bridge 连接问题已定位**：`replaced by new connection` 的根因是**两个客户端同时使用同一个 `bridge_token` 连接**。bridge 连接池以 `instance_id`（从 bridge_token 反查数据库）为 key，新连接替换旧连接导致互相踢的死循环。排除竞争客户端后连接稳定。

### 结论：OTel diagnostics 方案（Scheme C）对 SoulStore bridge 聊天路径不可行

`model.usage` 诊断事件是 OpenClaw 为 **messaging channel**（Telegram、Discord 等）设计的，bridge/gateway WebSocket 代理请求不经过 channel reply 流程，因此**永远不会发射 `model.usage` 事件**。

这不是配置问题，而是 OpenClaw 架构层面的限制。除非 OpenClaw 项目在 gateway agent 处理路径中也添加 `model.usage` 事件发射，否则 OTel 方案无法用于 SoulStore 的 token 统计。

### 对本计划的影响

| 原假设 | 修正 |
|--------|------|
| 使用 `http/json` 避免 protobuf 依赖 | **必须使用 `http/protobuf`**，Core 需引入 protobuf 解析 |
| OpenClaw 默认即可导出 OTel | **需安装 npm 依赖**，建议构建自定义镜像或在 entrypoint 中补装 |
| OTLP 数据格式需要猜测 | **属性字段名已确认**，来自插件源码 |
| `model.usage` 事件在聊天时触发 | **仅限 channel reply 路径（Telegram/Discord 等）**，CLI/bridge 路径不触发 |
| Scheme C（Core 内嵌 OTLP 接收端）可行 | **不可行**，需要替代方案（见 §10）|

## 2. 目标

1. OpenClaw 聊天成功后，Core 的 `token_usages` 表能稳定落下 `source_type=openclaw_diagnostics` 且 `record_status=recorded` 的记录
2. 前端 Token 监控页和个人额度页能看到真实的 token 消耗数据
3. 额度预检、预留、结算闭环在 chat.send 路径上真正生效
4. 不依赖任何外部独立 Collector 进程，降低部署复杂度

## 3. 当前架构回顾

```
用户 → Core chat.send → Bridge → OpenClaw Gateway
                                       │
                              (diagnostics / OTel)
                                       ↓
                              外部 OTel Collector  ← 【不存在】
                                       ↓
                              归一化脚本            ← 【不存在】
                                       ↓
                              Core ingest API       ← 【已就绪，无人调用】
                                       ↓
                              token_usages          ← 【空表】
```

sec-008 原方案将 "Collector 接收 OTel" 和 "Core 写账本" 分成两段，意图是让 Core 不直接依赖 OTel SDK。但这带来了一个实际部署难题：需要额外部署 OTel Collector + 归一化转发脚本，运维成本高且当前不具备。

## 4. 方案选型

### 方案 A：部署独立 OTel Collector（原方案）

在 ECS 上部署 OTel Collector 容器，接收 OpenClaw 的 OTLP 数据，配置 pipeline 提取 model usage spans/metrics，转换后调用 Core ingest API。

- 优点：架构标准、可观测性扩展性好
- 缺点：需要额外部署 Collector、编写 pipeline 配置和转换脚本、需要 Collector → Core 的网络连通、引入新的运维对象
- 结论：**暂不采用**。当前实例规模小、运维资源有限，引入完整 Collector 链路的 ROI 不划算

### 方案 B：OpenClaw 实例内嵌轻量 exporter，直接推送到 Core

在每个 OpenClaw 实例所在的 Docker 网络中，运行一个轻量 sidecar 或脚本，监听 OpenClaw 的 OTLP 导出，提取 usage 后直接调用 Core ingest API。

- 优点：不需要独立 Collector
- 缺点：仍然需要一个中间进程来解析 OTLP 协议
- 结论：**不采用**。本质上还是在做轻量版 Collector

### 方案 C：Core 直接内嵌 OTLP HTTP 接收端

Core 增加一个 OTLP HTTP 接收端点（`/v1/traces` 或 `/v1/logs`），直接接收 OpenClaw 发来的 OTLP 数据，在 Core 进程内完成 usage 提取和入账。

- 优点：零额外组件，OpenClaw 直接推送到 Core，复用现有网络连通（OpenClaw 本来就通过 bridge 和 Core 通信）
- 缺点：Core 需要能解析 OTLP protobuf 格式（OpenClaw 仅支持 `http/protobuf`）；Core 承担了 Collector 的角色
- 结论：**采用此方案**

### 方案 C 的可行性分析

1. **网络连通已具备**：OpenClaw bridge 插件已经通过 WebSocket 连接到 Core，说明 OpenClaw 容器可以访问 Core 的 HTTP 端点。只需要把 diagnostics 的 OTLP endpoint 指向 Core 的地址即可。

2. **OTLP protobuf 格式可用 Python 解析**：~~原假设 OpenClaw 支持 `http/json`，实验证明仅支持 `http/protobuf`~~。Core 需引入 `opentelemetry-proto` Python 包来解析 protobuf 格式的 `ExportTraceServiceRequest`。该包仅包含 `.proto` 生成的 Python 类，轻量且无运行时依赖。

3. **Core 已有完整的入账逻辑**：`ingest_openclaw_usage_event()` 已经实现了幂等、归属、替换、入账的全部逻辑，新端点只需要把 OTLP JSON 中的 usage 信息提取出来，调用已有的 ingest 函数。

4. **部署配置自动化已具备**：`deploy_service.py` 的 `generate_openclaw_config()` 已经有完整的 diagnostics 配置生成逻辑，只需要设置正确的 endpoint 和 protocol。

## 5. 实施内容

### 5.1 Core 新增 OTLP HTTP 接收端点

在 `soulstore-core/app/api/token_usage.py`（或新建 `otlp_receiver.py`）中增加：

```
POST /api/v1/otlp/v1/traces
POST /api/v1/otlp/v1/metrics
POST /api/v1/otlp/v1/logs
```

**协议**：`http/protobuf`（OpenClaw 唯一支持的 OTLP 导出协议）。

**新增依赖**：`opentelemetry-proto`（仅 protobuf 消息定义，~1MB，无运行时依赖）。

逻辑：

1. 接收 protobuf body（`Content-Type: application/x-protobuf`），使用 `opentelemetry.proto.collector.trace.v1.ExportTraceServiceRequest` 反序列化
2. 遍历 `resource_spans`，从 `resource.attributes` 中提取 `service.name`（格式为 `openclaw-gateway:<instance_id>`），解析出 `instance_id`
3. 过滤 span name 为 `openclaw.model.usage` 的 span
4. 从 span attributes 中提取已确认的字段：
   - `openclaw.provider` → provider
   - `openclaw.model` → model
   - `openclaw.tokens.input` → input_tokens
   - `openclaw.tokens.output` → output_tokens
   - `openclaw.tokens.total` → total_tokens
   - `openclaw.sessionKey` → session_key
5. 生成唯一 `event_id`（优先使用 `span_id`，无则按 `instance_id + session_key + trace_id` 构造）
6. 调用已有的 `quota_svc.ingest_openclaw_usage_event()` 入账
7. 返回标准 OTLP 响应（`{}`，状态码 200）

鉴权：复用 `X-Ingest-Token` header 或从 OTLP headers 中读取 `Authorization`。

关键实现要求：

- 只提取 span name 为 `openclaw.model.usage` 的 span，忽略其他 trace 数据
- `/v1/metrics` 和 `/v1/logs` 端点直接返回 200（目前不需要从 metrics/logs 提取数据，但必须响应以避免 OpenClaw SDK 重试/报错）
- 提取逻辑应容忍字段缺失，缺失时记录 warning 而非报错
- 非 usage 类型的 OTLP 数据直接返回 200（丢弃），避免 OpenClaw 重试

### 5.2 配置调整

#### 5.2.1 Core 环境变量

生产环境 `.env` 中需要新增或修改：

```env
# 启用 diagnostics 配置注入
OPENCLAW_DIAGNOSTICS_ENABLED=true

# OTLP endpoint 指向 Core 自身的接收端点
# 注意：这个 URL 是从 OpenClaw 容器内部访问 Core 的地址
OPENCLAW_DIAGNOSTICS_OTLP_ENDPOINT=http://<core_host>:<core_port>/api/v1/otlp

# 协议必须为 http/protobuf（OpenClaw 唯一支持的 OTLP 协议）
OPENCLAW_DIAGNOSTICS_OTLP_PROTOCOL=http/protobuf

# ingest token，用于 OTLP 接收端鉴权
TOKEN_GOVERNANCE_INGEST_TOKEN=<生成一个随机 token>
```

**新增 Python 依赖**：`opentelemetry-proto`，用于 Core 解析 protobuf 格式的 OTLP 请求。

#### 5.2.2 deploy_service.py 调整

当前 `generate_openclaw_config()` 在 `diagnostics_enabled=True` 时已经能正确注入配置。需要确认：

1. `diagnostics.otel.endpoint` 使用的 URL 是 OpenClaw 容器能访问到的 Core 地址
2. `diagnostics.otel.protocol` 保持默认 `http/protobuf`（**不可改**，OpenClaw 仅支持此协议）
3. OTLP 端点需要支持 OpenClaw 可能附加的 headers（如 `Authorization: Bearer <ingest_token>`）

需要在 diagnostics 配置中增加 `headers` 字段，将 ingest token 传入：

```python
config["diagnostics"] = {
    "enabled": True,
    "otel": {
        "enabled": True,
        "endpoint": settings.openclaw_diagnostics_otlp_endpoint.strip(),
        "protocol": "http/protobuf",  # 唯一支持的协议，硬编码
        "serviceName": f"...",
        "headers": {
            "X-Ingest-Token": settings.token_governance_ingest_token,
        },
        # ...
    },
}
```

#### 5.2.3 OpenClaw 镜像 npm 依赖安装

**问题**：官方 OpenClaw 镜像未预装 `diagnostics-otel` 插件的 npm 依赖（12 个 `@opentelemetry/*` 包）。启用插件时会报 `Cannot find module '@opentelemetry/api'`。

**解决方案**（任选其一）：

A. **自定义镜像（推荐）**：在 `deploy_service.py` 构建 ACR runtime 镜像时，增加一步 `RUN cd /app/extensions/diagnostics-otel && npm install --production`。这已有 ACR 镜像构建的基础设施支持。

B. **容器启动脚本**：在 docker-compose 或 ECS 任务定义中使用 entrypoint wrapper，在 `openclaw gateway` 启动前先 `npm install`。缺点：每次启动都要安装，增加启动时间。

C. **Volume 挂载 node_modules**：首次手动安装后将 `node_modules` 挂载为 volume。缺点：版本管理麻烦。

### 5.3 chat.send 接入配额预检

在 `app/api/chat.py` 的 `send_message()` 中，发送 bridge 请求之前加入配额预检：

```python
from app.services import token_governance_service as quota_svc

# 在 bridge_pool.send_and_wait 之前
try:
    reservation, summary = await quota_svc.reserve_user_quota(
        db,
        user_id=current_user.id,
        org_id=current_user.org_id,
        source_type="chat_openclaw",
        source_request_id=request_id,
        instance_id=instance.id,
        session_key=session_key,
        provider=model_ctx.get("provider"),
        model=model_ctx.get("model"),
        model_max_tokens=model_ctx.get("max_tokens"),
    )
except quota_svc.QuotaLimitExceededError as exc:
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={
            "message": "Token quota exceeded",
            "used": exc.summary.used_tokens,
            "budget": exc.summary.monthly_budget_tokens,
            "reset_at": exc.summary.period_end.isoformat(),
        },
    )
```

### 5.4 清理 legacy_bridge 兼容链路

确认 lifecycle end 不携带 usage 后，`_finalize_agent_run()` 中的 token 记录分支已经是死代码。处理方式：

1. 保留 `_finalize_agent_run()` 函数本身，因为它还负责 `save_agent_run`（保存 agent 运行记录）和释放 reservation
2. 移除 `usage` 相关的 token 记录逻辑（`record_token_usage` 调用），因为 usage 永远为空
3. 保留 reservation 释放逻辑，但注意：reservation 释放应该由 diagnostics usage 到账后的 `settle_reservation_for_usage()` 完成，而不是由 lifecycle end 事件触发。如果 lifecycle end 先到达而 diagnostics usage 后到达，过早释放 reservation 会导致 settle 找不到对应 reservation

这里存在一个时序问题需要处理：
- lifecycle end 事件通过 bridge WebSocket **即时**到达
- diagnostics usage 通过 OTLP HTTP **可能有延迟**到达
- 如果 lifecycle end 提前释放 reservation，diagnostics 到账时 settle 会找不到 reservation

处理方式：lifecycle end 事件不再主动释放 reservation，改为依赖 reservation TTL 自然过期 + diagnostics usage 到账时 settle。reservation TTL 当前默认 1800 秒（30 分钟），足够覆盖 diagnostics 延迟。

### 5.5 OTLP 数据格式（已确认）

> 以下字段名来自插件源码 `recordModelUsage()` 方法，已通过代码审查确认。

**Traces — span attributes（主要数据源）：**

Token usage 作为名为 `openclaw.model.usage` 的 trace span 发出，protobuf 格式。反序列化后结构等价于：

```
resource.attributes:
  service.name = "openclaw-gateway:<instance_id>"

span:
  name = "openclaw.model.usage"
  attributes:
    openclaw.provider      = "google"          # 模型提供商
    openclaw.model         = "gemini-2.5-flash" # 模型名
    openclaw.tokens.input  = 1234              # 输入 token 数
    openclaw.tokens.output = 567               # 输出 token 数
    openclaw.tokens.total  = 1801              # 总 token 数
    openclaw.sessionKey    = "session-xxx"      # 会话标识
  traceId = "..."
  spanId  = "..."
```

**Metrics（辅助，暂不需要解析）：**

- Counter: `openclaw.tokens`（按 provider/model 维度）
- Counter: `openclaw.cost.usd`
- Histogram: duration

**Logs（暂不需要解析）：**

插件也可能通过 logs 发出部分诊断事件，但 token usage 主要通过 traces 发出。

**解析策略**：仅解析 `/v1/traces` 中 span name 为 `openclaw.model.usage` 的 span。`/v1/metrics` 和 `/v1/logs` 端点接收但丢弃，返回 200。

> **注意**：以上是 protobuf 序列化后的结构。Core 使用 `opentelemetry-proto` 包的 `ExportTraceServiceRequest.FromString(body)` 反序列化，然后按上述字段名遍历提取。

### 5.6 环境变量与网络连通

OpenClaw 容器需要能访问 Core 的 HTTP 端口。当前部署模型：

- Core 运行在某台机器上（或容器中）
- OpenClaw 实例运行在 ECS 上的 Docker 容器中
- bridge 插件通过 WebSocket 连接到 Core（`core_bridge_ws_url`）

所以 OpenClaw 容器已经能通过网络到达 Core。`OPENCLAW_DIAGNOSTICS_OTLP_ENDPOINT` 应设置为与 `core_bridge_ws_url` 同网段的 HTTP URL，例如：

- 如果 bridge URL 是 `ws://10.0.1.5:8000/ws/bridge`
- 则 OTLP endpoint 应为 `http://10.0.1.5:8000/api/v1/otlp`

## 6. 实施顺序

### Step 0：验证 bridge 路径是否触发 `model.usage` 事件（阻塞性验证）

在实施任何代码前，必须先确认 bridge/channel 路径能触发 `model.usage` 诊断事件。

方法：
1. 启动 Core + OpenClaw 本地环境，确保 bridge 稳定连接
2. 启动 `otlp-probe.py` 监听
3. 通过 Soul UI 或 Core API 发送一条聊天消息（走 bridge 路径）
4. 观察 probe 是否收到包含 `openclaw.model.usage` 的 traces 请求

如果不触发，需要排查原因后再决定是否继续本方案。

### Step 1：Core 新增 OTLP 接收端点

新增文件或在现有文件中添加路由，实现 OTLP protobuf 解析和 usage 提取。这一步可以先用单元测试验证解析逻辑，不依赖真实 OpenClaw。

前置条件：`pip install opentelemetry-proto`（加入 `pyproject.toml`）

交付物：
- `app/api/otlp_receiver.py`（或在 `token_usage.py` 中增加）
- OTLP protobuf 解析和 usage 提取逻辑（使用 `opentelemetry.proto.collector.trace.v1` 包）
- 单元测试（构造 protobuf 测试数据验证提取逻辑）

### Step 2：chat.send 接入配额预检

修改 `app/api/chat.py`，在发送前调用 `reserve_user_quota`，发送失败时释放 reservation。

交付物：
- `chat.py` 配额预检集成
- 单元测试

### Step 3：配置与部署调整

1. 确认 `app/config.py` 默认值 `openclaw_diagnostics_otlp_protocol` 保持 `http/protobuf`（已正确）
2. 修改 `deploy_service.py`，在 diagnostics 配置中注入 `headers`（ingest token）
3. 修改 ACR runtime 镜像构建，增加 `npm install --production` 安装 OTel 依赖
4. 生产环境 `.env` 配置 `OPENCLAW_DIAGNOSTICS_ENABLED=true` 和对应 endpoint
5. 重新部署实例使新的 `openclaw.json` 生效

交付物：
- 配置变更
- 部署验证

### Step 4：联调验证

1. 在一台 OpenClaw 实例上发一条聊天消息
2. 观察 Core 的 OTLP 接收端点日志，确认收到 OTLP 数据
3. 检查 `token_usage_raw_events` 和 `token_usages` 表，确认 usage 正确入账
4. 检查前端 Token 监控页，确认数据可见
5. 如果 Step 1 中格式假设有误，根据实际数据调整解析逻辑

交付物：
- 联调验证记录

### Step 5：清理 legacy_bridge

1. 移除 `_finalize_agent_run()` 中的 `record_token_usage` 调用
2. 调整 reservation 释放策略（改为不在 lifecycle end 时释放）
3. 保留 `save_agent_run` 逻辑

交付物：
- 代码清理

## 7. 风险

### ~~7.1 OTLP 数据格式不确定~~ → 已解决

~~OpenClaw diagnostics 导出的 OTLP JSON 具体结构，在没有真实数据前存在假设风险。~~

**已通过源码审查确认字段名**（见 §5.5）。实验中也确认了 OTel SDK 可以正常发出请求。剩余风险仅在于 protobuf 序列化的实际 wire format，这由 `opentelemetry-proto` 标准库处理，不应有问题。

### ~~7.2 OpenClaw 是否真的支持 http/json protocol~~ → 已解决（不支持）

**实验确认：仅支持 `http/protobuf`**。Core 必须引入 `opentelemetry-proto` Python 包。方案已在 §5.1 和 §5.2.1 中调整。

### 7.3 OTLP 端点并发和性能

如果实例较多或 diagnostics sampleRate 为 1.0，OTLP 端点可能收到大量非 usage 类 trace/log 数据（metrics heartbeat 约每 60s 一次）。

缓解：端点对非 usage 数据快速返回 200，不做任何持久化操作。protobuf 反序列化性能极高。如果并发过高可后续加限流。

### 7.4 diagnostics usage 与 lifecycle end 的时序

diagnostics usage 可能晚于 lifecycle end 到达，导致 reservation settle 窗口问题。

缓解：reservation TTL 为 30 分钟，足够覆盖。diagnostics 到账时 `settle_reservation_for_usage()` 能正确找到未结算的 reservation。

### 7.5 [新] `model.usage` 事件可能不在 bridge 路径触发

**最高风险**。实验中 CLI `openclaw agent` 命令成功完成聊天但未触发 `model.usage` 诊断事件。如果 bridge/channel 路径也不触发，整个 diagnostics 方案将失效。

缓解：
1. 优先进行 bridge 路径的实验验证（需要 Core 运行并稳定接受 bridge 连接）
2. 如果确认不触发，需要排查 OpenClaw 插件的 `onDiagnosticEvent` 回调是否在所有代码路径中都被调用，可能需要向 OpenClaw 项目反馈或 patch
3. 备选方案：从 metrics 中提取（`openclaw.tokens` counter 每次 model 调用都会递增），但 metrics 是累加值而非单次用量，提取逻辑更复杂

### 7.6 [新] OpenClaw 镜像 npm 依赖缺失

官方镜像未预装 diagnostics-otel 的 12 个 `@opentelemetry/*` 依赖。

缓解：在 ACR runtime 镜像构建步骤中添加 `npm install`（见 §5.2.3）。已有 ACR 镜像构建基础设施（`deploy_service.py` 中的 `build_acr_runtime_image`）。

## 8. 已有代码资产

以下已有代码可在实施中直接复用：

- `app/utils/token_governance_validation.py` — 已有 OTLP JSON 解析逻辑（提取 `resourceSpans`），字段名匹配 OpenClaw 插件输出（`openclaw.tokens.input` 等）。需要改造为支持 protobuf 输入，但字段提取逻辑可复用。
- `app/services/token_governance_service.py` — `ingest_openclaw_usage_event()` 已实现完整的幂等入账逻辑。
- `app/api/token_usage.py` — 已有 `POST /ingest/openclaw/usage` 和 `POST /ingest/openclaw/session-snapshots` 端点，鉴权使用 `X-Ingest-Token`。
- `openclaw-local/otlp-probe.py` — 实验用 OTLP HTTP 探针，可用于后续验证。

## 10. 替代方案（OTel 路径失效后）

鉴于 §1.1 的实验结论，`model.usage` 诊断事件在 bridge/gateway WebSocket agent 路径不触发，Scheme C 不可行。需要寻找替代方案获取 token usage。

### 方案 D：从 bridge agent 事件中提取 usage（已有基础设施）

回顾 bridge 事件链路：agent 运行后会通过 bridge WebSocket 发送 `event=agent` 和 `event=chat` 帧。虽然 `lifecycle end` 事件不携带 usage，但可能存在其他事件（如 `agent.run.complete`、`chat.complete`）携带 usage 信息。

**行动**：在 Core 的 `bridge_event_handler.py` 中临时记录所有收到的 bridge 事件 payload，确认是否有任何帧包含 token usage。

### 方案 E：通过 OpenClaw Gateway HTTP API 查询 session usage

官方文档确认 Gateway 提供两类可查询 session token 的接口：

1. Gateway WebSocket RPC：`sessions.list`
2. Gateway HTTP API：`POST /tools/invoke`，可调用 `sessions_list` / `session_status`

这些接口能读取 session store 中的累计 token 快照（如 `inputTokens`、`outputTokens`、`totalTokens`、`contextTokens`），但不是每次模型调用的独立 usage ledger API。

**2026-03-14 结论：暂不采用。**

原因：
1. 本地真实实例验证表明，这类接口只能读到 Gateway 已经落进 session store 的 usage 快照。
2. 对 `deepseek/google/vertex` 等部分 provider，确实能查到非零 token totals。
3. 但对当前 `dashscope/glm-5` 路径，`sessions.list` 仍表现为 `totalTokensFresh=false` 或缺失有效 token totals。
4. 因此，即使通过 bridge-plugin 或 Core 主动查询 gateway API，也**不能保证完整收集**；如果 OpenClaw 自己没有把 usage 写入 session store，这条链路同样无能为力。
5. 该方案可保留为辅助诊断手段，但不满足 sec-008 对统一、稳定、正式记账口径的要求。

**保留结论**：
1. 官方确实有 API 面可查 session usage snapshot
2. 但它不能作为当前正式采集方案

### 方案 F：LLM API 代理拦截（最可靠）

在 OpenClaw 和 LLM API 之间插入一个 HTTP 代理，拦截模型请求和响应，直接从 API 响应中提取 usage 信息。

**实现**：
1. 修改 OpenClaw 配置中的 provider `baseUrl`，指向 Core 的代理端点
2. Core 新增 LLM API 代理端点，透传请求到真实 LLM API，从响应中提取 `usage` 字段
3. 提取后调用 `ingest_openclaw_usage_event()` 入账

- 优点：不依赖 OpenClaw 内部事件机制，直接从 LLM API 层面获取最准确的 usage 数据
- 缺点：增加请求延迟（多一跳）；需要处理各种 LLM API 格式（OpenAI、Google 等）；需要维护 session 映射

### 方案 G：请求 OpenClaw 项目在 gateway agent 路径添加 `model.usage` 事件

向 OpenClaw 项目提交 issue 或 PR，请求在 gateway/bridge agent 执行路径中也发射 `model.usage` 诊断事件。这是最正统的解法，但依赖上游项目接受。

### 推荐优先级

1. **方案 D**（最快验证）：先检查现有 bridge 事件是否已携带 usage，只需添加日志，无代码改动
2. **方案 F**（最可靠但工作量大）：API 代理拦截
3. **方案 G**（长期方案）：等待上游支持
4. **方案 E**（已验证但暂不采用）：只能读取 gateway 已有 session 快照，provider 覆盖不完整

## 12. bridge llm_output hook 实施结果（2026-03-14）

### 原理

利用 OpenClaw plugin SDK 的 `llm_output` hook，在每次 LLM 调用完成后获取 usage 数据，通过 bridge WebSocket 直接上报给 Core。

`llm_output` hook 在部分 provider 路径上可以工作，能够绕过 `model.usage` 诊断事件仅限 channel reply 的限制。

### 实现变更

**Plugin 侧（soul-bridge-plugin）：**
- `src/index.ts`：新增 `api.on('llm_output', handler)` hook 注册，提取 usage 数据并构造 `token.usage` event 帧，通过 `service.sendToBridge()` 发送给 Core
- `src/bridge-service.ts`：新增 `sendToBridge(data)` 公开方法，供 hook handler 向 Core 发送自定义帧

**Core 侧（soulstore-core）：**
- `app/services/bridge_event_handler.py`：新增 `_handle_token_usage()` 处理 `event="token.usage"` 帧，调用 `record_token_usage()` 持久化到 `token_usages` 表

### 帧格式

Plugin → Core bridge WebSocket:
```json
{
  "type": "event",
  "event": "token.usage",
  "payload": {
    "runId": "run-xxx",
    "sessionKey": "session-xxx",
    "provider": "step",
    "model": "step-3.5-flash",
    "usage": {
      "inputTokens": 12079,
      "outputTokens": 73,
      "cacheReadTokens": 0,
      "cacheWriteTokens": 0,
      "totalTokens": 0
    }
  }
}
```

### 验证

两次测试消息均成功记录 token usage：

| 测试 | 模型 | Input Tokens | Output Tokens | Session Key | source_type |
|------|------|-------------|---------------|-------------|-------------|
| 1 | step-3.5-flash | 12,079 | 73 | sec008-test | bridge_llm_hook |
| 2 | step-3.5-flash | 12,081 | 207 | sec008-test-2 | bridge_llm_hook |

### 2026-03-14 晚间补充验证：方案存在 provider 缺口

在本地真实实例 `5780a0f2-d9cf-46f2-a5ea-022620a5383b` 上继续验证后，确认 `llm_output hook` 方案**不能作为统一正式口径**，因为它对 provider 存在明显缺口。

#### 实测现象

1. 同一实例默认模型切到 `dashscope/glm-5` 后，聊天成功，但 `/api/v1/token-usage/summary` 不再增长。
2. 在同一实例上强制切换到 `deepseek/deepseek-chat` 后，再发消息，Token 账本立即恢复增长。
3. OpenClaw 容器日志中，`dashscope/glm-5` 运行时未出现 `[soul-bridge] token.usage reported`，说明该 provider 路径下 `llm_output` hook 没有产出可用 usage 上报。
4. 进一步直接检查容器内 session 文件：
   - `dashscope/glm-5` assistant message 的原始 `usage` 为 `{input: 0, output: 0, totalTokens: 0}`
   - `deepseek/deepseek-chat` assistant message 的原始 `usage` 为非零值，例如 `input: 8528, output: 1, totalTokens: 11921`

#### 结论修正

1. `llm_output hook` 不是“所有代码路径都稳定可用”的正式方案，它仍然依赖 OpenClaw 在对应 provider/runtime 路径里返回**显式且非零**的 usage。
2. 对 `dashscope/glm-5` 这类当前返回 `usage=0` 的路径，Core 无法按照 sec-008 要求进行正式记账，因为需求已明确禁止用字符数或估算值替代真实 usage。
3. 因此，`llm_output hook` 只能降级为：
   - 对已验证 provider 的**兼容采集链路**
   - 用于维持部分模型可见性的**临时 fallback**
4. 它不能再被视为 sec-008 的“最终解决方案”。

### 当前对代码的处理判断

本轮本地修复中，以下部分值得保留：

1. 插件侧对 `inputTokens/outputTokens/promptTokens/completionTokens/totalTokens` 等 usage 字段别名的兼容
2. Core 侧对同类字段别名的宽松解析
3. 对应回归测试

原因：

1. 这部分加固对 `deepseek/google/step` 等已验证 provider 是真实增益
2. 它修复的是“字段别名解析不全”的实现缺口
3. 它**不能解决** `dashscope/glm-5` 的零 usage 问题，但也不会引入新的记账风险

### 对后续方案选型的影响

1. 需要把 `llm_output hook` 从主方案降级为兼容链路
2. 下一轮优先考虑**不依赖 OpenClaw 当前 provider usage 透出质量**的方案
3. 更值得继续推进的方向仍是：
   - LLM API 代理拦截响应中的 usage
   - 请求 OpenClaw 上游修复 provider 路径中的 usage 暴露
4. Gateway / session store 查询可保留为辅助诊断手段，但暂不作为正式采集方案

### 优势（仅限兼容链路场景）

1. **零额外基础设施**：不需要 OTel Collector、protobuf 依赖、npm 安装步骤
2. **复用已有通道**：通过 bridge WebSocket 传输，无需新的网络连接或端口
3. **实时性高**：LLM 调用完成后立即上报，无 OTLP export 批次延迟
4. **对部分 provider 已经可用**：在 `deepseek/google/step` 等已验证路径上可以产出真实 usage

## 11. 不在本计划范围内

1. 完整 OTel Collector 部署（方案 A）——暂不需要
2. session snapshot 对账链路的接通——依赖单独的 session API 采集，与本计划独立
3. Playground 路径——已在 sec-008 原方案中接通
4. 前端 UI 调整——已在 sec-008 原方案中完成，无需修改

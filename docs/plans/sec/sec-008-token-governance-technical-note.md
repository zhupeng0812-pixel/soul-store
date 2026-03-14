# sec-008 Token 治理技术说明

> 适用范围：`sec-008`
> 目标：说明当前实现里，SoulStore 如何从 `OpenClaw` 实例统计 token 消耗，并把它归口到统一账本
> 当前结论：正式统计链路基于 `OpenClaw diagnostics / OTel -> SoulStore ingest -> token_usages`，`legacy_bridge` 仅保留为兼容链路

## 1. 一句话结论

当前实现里，`OpenClaw` 实例的 token 消耗不是依赖聊天消息帧直接记账，而是按下面两条链路工作：

1. 正式链路：`OpenClaw diagnostics / OTel -> ingest/openclaw/usage -> token_usage_raw_events + token_usages`
2. 对账链路：`Gateway session totals -> ingest/openclaw/session-snapshots -> reconcile`

补充说明：

1. `legacy_bridge` 仍然保留，但只是兼容旧事件格式，不能再视为正式口径
2. 用户额度扣减最终依赖统一账本里的 `recorded` 记录，不依赖文本长度估算

## 2. 正式统计链路

### 2.1 实例侧如何打开 diagnostics

OpenClaw 配置由部署服务生成。在生成 `openclaw.json` 时，如果平台开启了 diagnostics 相关配置，就会自动给实例注入 `diagnostics-otel` 插件和 OTLP 导出配置。

核心代码在：

1. `soulstore-core/app/services/deploy_service.py`
2. 关键逻辑：`generate_openclaw_config()`

当前实现做了几件事：

1. 给 `plugins.allow` 加入 `diagnostics-otel`
2. 给 `plugins.entries` 加入 `diagnostics-otel: { enabled: true }`
3. 设置 `diagnostics.otel.endpoint`
4. 设置 `diagnostics.otel.serviceName = <prefix>:<instance_id>`
5. 设置 `traces / metrics / logs / sampleRate`

`serviceName` 带上 `instance_id` 是一个关键约定，因为后续 ingest 侧需要知道这条 usage 属于哪台 OpenClaw 实例。

核心代码摘录：

```python
diagnostics_enabled = (
    settings.openclaw_diagnostics_enabled
    and bool(settings.openclaw_diagnostics_otlp_endpoint.strip())
)
if diagnostics_enabled:
    allow.append("diagnostics-otel")
    entries["diagnostics-otel"] = {"enabled": True}
    config["diagnostics"] = {
        "enabled": True,
        "otel": {
            "endpoint": settings.openclaw_diagnostics_otlp_endpoint.strip(),
            "serviceName": f"{settings.openclaw_diagnostics_service_name_prefix}:{instance.id}",
        },
    }
```

## 2.2 平台侧如何接收 usage

SoulStore 当前没有把 Collector 直接嵌进 Core，而是把“Collector 接收 OTel”与“Core 写账本”分成两段：

1. Collector 负责接收 OpenClaw 发来的 OTel 数据
2. Collector 或中间转换脚本把 usage 归一化
3. Core 通过 `/api/v1/token-usage/ingest/openclaw/usage` 接口入账

这样做的好处是：

1. Core 不直接依赖 OTel SDK/协议细节
2. ingest 接口天然支持幂等和重放
3. 后续 Collector、脚本、日志导出格式都可以替换

核心接口在：

1. `soulstore-core/app/api/token_usage.py`
2. 路由：`POST /api/v1/token-usage/ingest/openclaw/usage`

接口收到一批 usage events 后，会逐条调用 `ingest_openclaw_usage_event()`。

核心代码摘录：

```python
@router.post("/ingest/openclaw/usage")
async def ingest_openclaw_usage(body, db):
    for item in body.events:
        await quota_svc.ingest_openclaw_usage_event(
            db,
            event_id=item.event_id,
            instance_id=item.instance_id,
            session_key=item.session_key,
            run_id=item.run_id,
            provider=item.provider,
            model=item.model,
            prompt_tokens=item.prompt_tokens,
            completion_tokens=item.completion_tokens,
            total_tokens=item.total_tokens,
        )
```

## 2.3 usage 是怎么落到账本的

真正的核心逻辑在：

1. `soulstore-core/app/services/token_governance_service.py`
2. 关键函数：`ingest_openclaw_usage_event()`

这个函数做了五件关键事情：

### A. 幂等判断

先查：

1. `token_usage_raw_events.event_id`
2. `token_usages.source_event_id`

如果这条事件已经入过账，就直接返回，避免重复扣减。

### B. 反查用户归属

通过 `resolve_chat_owner()` 用：

1. `instance_id`
2. `session_key`
3. `run_id`

去反查持久化的 `chat_sessions` 和 `agent_runs`，最终定位到 `user_id / org_id`。

这一步很关键，因为它让 diagnostics usage 能从“实例事件”变成“某个用户的 token 消耗”。

### C. 替换旧的 bridge 兼容记录

如果同一个：

1. `instance_id`
2. `session_key`
3. `run_id`

已经存在 `source_type=legacy_bridge` 且 `record_status=recorded` 的记录，那么正式 diagnostics usage 到账后，会把旧记录改成 `replaced`，避免重复统计。

### D. 原始事件落盘

先把原始 usage 保存到 `token_usage_raw_events`，保留：

1. `event_id`
2. `trace_id / span_id`
3. `provider / model`
4. `session_key / session_id / run_id`
5. `payload_json`

这样后续排查 Collector、归属和幂等问题时，有原始事件可查。

### E. 统一账本入账

然后再调用 `create_token_usage_record()`，把这条 usage 写进主账本 `token_usages`。

核心代码摘录：

```python
usage = existing_usage or await create_token_usage_record(
    db,
    org_id=resolved_org_id,
    instance_id=instance_id,
    user_id=resolved_user_id,
    session_key=session_key,
    run_id=run_id,
    source_event_id=event_id,
    provider=provider,
    model=model or "unknown",
    source_type="openclaw_diagnostics",
    record_status="recorded",
    prompt_tokens=prompt_tokens,
    completion_tokens=completion_tokens,
    charged_tokens=total,
    usage_payload_raw=payload_json,
    created_at=observed_at,
)
```

## 2.4 主账本里到底存什么

`token_usages` 是统一主账本，核心字段在：

1. `instance_id`
2. `user_id`
3. `org_id`
4. `session_key`
5. `run_id`
6. `source_request_id`
7. `source_event_id`
8. `provider / provider_id`
9. `model / model_id`
10. `source_type`
11. `record_status`
12. `prompt_tokens / completion_tokens / total_tokens / charged_tokens`
13. `usage_payload_raw`
14. `quota_period_start / quota_period_end`

这里有几个字段需要特别说明：

1. `source_event_id` 用于事件级幂等
2. `charged_tokens` 用于对账和额度扣减，优先于 `total_tokens`
3. `record_status` 用于区分 `recorded / replaced / released / expired`
4. 统计接口默认只统计 `record_status=recorded`

## 3. 对账链路

正式 usage 入账以后，还需要第二条链路做校验：`OpenClaw session totals`。

### 3.1 session snapshot 入库

平台提供接口：

1. `POST /api/v1/token-usage/ingest/openclaw/session-snapshots`

它把 Gateway session 累计字段保存到 `openclaw_session_token_snapshots`，包括：

1. `instance_id`
2. `session_key`
3. `provider / model`
4. `input_tokens / output_tokens / total_tokens`
5. `observed_at`

### 3.2 reconcile 是怎么算的

核心函数：

1. `token_governance_service.reconcile_latest_session_snapshots()`

计算逻辑：

1. 取每个 `instance_id + session_key` 的最新 snapshot
2. 在 `token_usages` 中汇总同一实例、同一会话下 `source_type in ('openclaw_diagnostics', 'legacy_bridge')` 且 `record_status='recorded'` 的 `charged_tokens`
3. 计算 `diff = snapshot_total_tokens - ledger_total_tokens`
4. 给出 `balanced / under_recorded / over_recorded`

这条链路解决的是：

1. diagnostics 漏采
2. 重复记账
3. 归口异常

而不是直接替代主记账源。

## 4. 兼容链路：legacy_bridge

为了兼容旧 OpenClaw bridge 事件格式，当前仍保留一条过渡链路：

1. `bridge_event_handler.py`
2. 监听 `agent lifecycle end`
3. 如果 payload 里带了 `usage.inputTokens / outputTokens`
4. 就写一条 `source_type=legacy_bridge` 的 `token_usages`

这条链路的作用只有两个：

1. 在 diagnostics 还没完全接通前，平台不至于完全失去 token 统计
2. diagnostics 正式到达后，可以把旧记录替换为 `replaced`

所以它的定位是兼容链路，不是正式来源。

## 5. 额度和前端，简要说明

这部分不是本文重点，只做简述。

### 5.1 配额闭环

平台现在已经把 token 统计接到额度闭环上：

1. `chat.send` 发送前预留额度
2. `playground.send` 发送前预留额度
3. usage 到账后通过 `settle_reservation_for_usage()` 结算
4. 超额时直接返回 `429`

### 5.2 前端使用方式

前端主要消费三类数据：

1. Token 监控页：看 `provider / model / source / status / reconciliation`
2. 用户管理页：配置用户月度额度
3. 个人设置页：看自己的预算、已用、预留和剩余

## 6. 关键代码索引

最值得看的文件如下：

1. `soulstore-core/app/services/deploy_service.py`
   作用：给 OpenClaw 实例生成 diagnostics / OTel 配置
2. `soulstore-core/app/api/token_usage.py`
   作用：提供 usage ingest、snapshot ingest、reconcile、quota 接口
3. `soulstore-core/app/services/token_governance_service.py`
   作用：真正的归属、幂等、入账、预留结算、对账核心逻辑
4. `soulstore-core/app/models/token_usage.py`
   作用：定义统一账本、raw event、quota、reservation、snapshot 五类核心模型
5. `soulstore-core/app/services/bridge_event_handler.py`
   作用：保留 `legacy_bridge` 兼容链路
6. `soulstore-core/app/api/chat.py`
   作用：OpenClaw chat 发送前预留额度
7. `soulstore-core/app/api/playground.py`
   作用：Playground 请求预留额度，完成后把 usage 写入统一账本
8. `soulstore-core/app/main.py`
   作用：启动后台 reconciliation loop

## 7. 当前实现的边界

当前实现已经把仓库内逻辑打通，但仍有两个边界要明确：

1. Core 已支持 diagnostics ingest，但实际生产环境仍需要外部 Collector 把 OTel 数据送进来
2. `serviceName:<instance_id>` 是当前实例归属的重要约定，部署时不能改乱

如果后续要排查 “为什么某个 OpenClaw 实例没有 token 记录”，优先按下面顺序看：

1. 该实例的 `openclaw.json` 是否真的启用了 diagnostics
2. Collector 是否收到对应 instance 的 traces/logs
3. ingest 接口是否收到了 usage events
4. `token_usage_raw_events` 是否有原始事件
5. `token_usages` 是否成功写成 `recorded`
6. `reconcile` 是否提示 `under_recorded`

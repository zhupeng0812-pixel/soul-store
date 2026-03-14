---
id: sec-008-real-validation
title: Sec-008 Real OpenClaw Validation Guide
type: test
status: draft
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-008-llm-token-governance-requirement.md
  - docs/plans/sec/sec-008-llm-token-governance-plan-v1.md
  - docs/tests/sec/sec-008-token-governance-acceptance-log-20260309.md
---

# sec-008 真实 OpenClaw 联调验证指南

## 目标

验证真实 OpenClaw 实例发出的 diagnostics / OTel usage 能被 SoulStore 正确归口，并且 session snapshot 对账能反映真实偏差。

## 前置条件

### 1. SoulStore Core 配置

至少需要以下环境变量：

```bash
export SOULSTORE_OPENCLAW_DIAGNOSTICS_ENABLED=true
export SOULSTORE_OPENCLAW_DIAGNOSTICS_OTLP_ENDPOINT=http://<collector-host>:4318
export SOULSTORE_OPENCLAW_DIAGNOSTICS_OTLP_PROTOCOL=http/protobuf
export SOULSTORE_OPENCLAW_DIAGNOSTICS_SERVICE_NAME_PREFIX=openclaw-gateway
export SOULSTORE_TOKEN_GOVERNANCE_INGEST_TOKEN=<ingest-secret>
```

### 2. Collector 配置

仓库已提供样例配置：

```bash
deploy/otel/token-governance-collector.yaml
```

用途：

1. 接收 OpenClaw OTLP traces / logs
2. 将原始 OTLP JSON 落到本地文件
3. 便于用验证脚本抽取 usage 后再写入 SoulStore ingest API

## 验证脚本

仓库已提供脚本：

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py --help
```

支持：

1. 从 OTel JSON 导出中抽取 usage
2. 将 usage batch 写入 SoulStore ingest
3. 将 session snapshot batch 写入 SoulStore ingest
4. 查询 reconciliation 结果

## 验证步骤

### 步骤 1：启动 Collector

使用任意可用的 `otel/opentelemetry-collector-contrib` 镜像启动，并挂载：

1. [token-governance-collector.yaml](/Users/damon/works2/soul-store/deploy/otel/token-governance-collector.yaml)
2. 一个可写目录到 `/var/lib/otel`

确保 Collector 暴露：

1. `4317` for OTLP gRPC
2. `4318` for OTLP HTTP

### 步骤 2：部署或重载 OpenClaw 实例

让实例拿到包含 diagnostics 配置的新 `openclaw.json`，重点确认：

1. `plugins.allow` 包含 `diagnostics-otel`
2. `diagnostics.otel.endpoint` 指向 Collector
3. `diagnostics.otel.serviceName` 形如 `openclaw-gateway:<instance_id>`
4. `sampleRate=1.0`

### 步骤 3：制造一条真实聊天请求

建议：

1. 从 SoulStore UI 进入某个 OpenClaw 实例聊天页
2. 发送一条短消息，等待回复完成
3. 记录 `instance_id`、`session_key`、发送时间窗口

### 步骤 4：确认 Collector 已收到 usage 数据

检查 Collector 输出目录中是否出现新的 `openclaw-traces.jsonl` 或 `openclaw-logs.jsonl` 数据。

如果没有数据：

1. 先看 Collector 容器日志
2. 再检查 OpenClaw diagnostics endpoint 是否可达
3. 再检查实例配置中的 `serviceName` 和 endpoint

### 步骤 5：从 OTel 导出中抽取 usage

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py extract-usage \
  --otel-file /path/to/openclaw-traces.jsonl \
  --output /tmp/openclaw-usage.json
```

如果 `service.name` 没有带出实例 id，可手工补默认实例：

```bash
uv run python scripts/token_governance_validate.py extract-usage \
  --otel-file /path/to/openclaw-traces.jsonl \
  --default-instance-id <instance-id> \
  --output /tmp/openclaw-usage.json
```

期望结果：

1. 输出文件中有 `events`
2. 每个 event 至少带 `instance_id / provider / model / session_key / total_tokens`

### 步骤 6：把 usage 写入 SoulStore

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py ingest-usage \
  --file /tmp/openclaw-usage.json \
  --base-url http://127.0.0.1:8000 \
  --ingest-token <ingest-secret>
```

期望结果：

1. 返回 `ingested > 0` 或 `deduped > 0`
2. 监控页能看到 `openclaw_diagnostics` 来源记录

### 步骤 7：写入 session snapshot

从真实 Gateway session 视图或接口拿到一条会话 totals，整理成：

```json
{
  "snapshots": [
    {
      "snapshot_id": "manual-20260309-001",
      "instance_id": "<instance-id>",
      "session_key": "<session-key>",
      "provider": "openai",
      "model": "gpt-4o-mini",
      "input_tokens": 12,
      "output_tokens": 34,
      "total_tokens": 46,
      "observed_at": "2026-03-09T14:00:00Z"
    }
  ]
}
```

写入：

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py ingest-snapshots \
  --file /tmp/openclaw-snapshots.json \
  --base-url http://127.0.0.1:8000 \
  --ingest-token <ingest-secret>
```

### 步骤 8：检查对账结果

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py reconcile \
  --base-url http://127.0.0.1:8000 \
  --username admin \
  --password admin123 \
  --instance-id <instance-id> \
  --only-mismatched
```

期望结果：

1. diagnostics usage 与 snapshot totals 一致时，返回空数组或无偏差
2. 若 snapshot totals 大于 ledger，则应返回 `under_recorded`
3. 若 ledger 大于 snapshot totals，则应返回 `over_recorded`

## 验收判断

满足以下条件即可认为真实联调通过：

1. Collector 能收到真实 OpenClaw diagnostics traces / logs
2. 抽取脚本能生成合法 usage batch
3. usage ingest 成功写入 `openclaw_diagnostics`
4. 用户归属、provider、model、instance 维度归口正确
5. session snapshot ingest 成功
6. reconciliation 结果与真实 session totals 一致

## 常见问题

### 1. `extract-usage` 输出为空

优先排查：

1. Collector 里是否真的收到了 traces / logs
2. `serviceName` 是否包含 `instance_id`
3. usage attrs 是否在 span attrs / event attrs / log body 里

### 2. ingest 成功但用户归属为空

优先排查：

1. 对应 `session_key` 是否在 SoulStore 聊天链路中创建
2. `chat_sessions.instance_id + session_key` 是否能反查到 owner

### 3. reconciliation 一直有偏差

优先排查：

1. diagnostics usage 是否漏写
2. snapshot 是否来自同一个会话与时间窗口
3. 是否同时存在 `legacy_bridge` 和 `openclaw_diagnostics` 重复计入

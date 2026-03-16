---
id: sec-008-s2
title: Token Usage 采集方案：bridge llm_output hook 技术说明
type: technical-note
status: active
track: sec
owner: damon
created: 2026-03-14
parent: sec-008
related_docs:
  - docs/plans/sec/sec-008-token-diagnostics-collection-plan-v1.md
  - docs/plans/sec/sec-008-token-governance-technical-note.md
---

# Token Usage 采集方案：bridge llm_output hook 技术说明

## 1. 背景与动机

sec-008 token 治理体系在 2026-03-09 完成了统一账本、ingest API、用户额度等全部仓库内代码，但上线后 **token 用量始终为零**。

经 2026-03-13 ~ 2026-03-14 连续两天的实机排查，依次排除了以下方案：

| 方案 | 排除原因 |
|------|----------|
| OTel diagnostics（Scheme C） | `model.usage` 诊断事件仅在 channel reply 模块（Telegram/Discord/LINE/Slack webhook）中发射，bridge/gateway WebSocket agent 不经过该代码路径 |
| Bridge 事件提取（Scheme D） | 完整帧 dump 确认所有 bridge 事件（含 `agent lifecycle end`）均不携带 usage 字段 |
| Legacy bridge 兼容链路 | `_finalize_agent_run()` 中 `data.get("usage")` 始终为空，代码只释放 reservation |

最终采用 **Scheme E：利用 OpenClaw plugin SDK 的 `llm_output` hook**，在 soul-bridge 插件中捕获每次 LLM 调用的 usage 数据，通过已有的 bridge WebSocket 通道上报给 Core。

## 2. 核心原理

### 2.1 为什么 `llm_output` hook 能感知 token usage

OpenClaw 内部有两套截然不同的 usage 报告机制，它们处于代码架构的不同层级：

```
┌─────────────────────────────────────────────────────────┐
│  OpenClaw 代码架构                                       │
│                                                         │
│  ┌─────────────────────────────────────────────┐        │
│  │  上层：Channel Reply Modules                 │        │
│  │  (reply-*.js, discord-*.js, ...)             │        │
│  │                                              │        │
│  │  emitDiagnosticEvent("model.usage", ...)     │  ← ✗  │
│  │  仅 Telegram/Discord/LINE/Slack 回复流程加载   │       │
│  └──────────────────┬──────────────────────────┘        │
│                     │ 调用                               │
│  ┌──────────────────▼──────────────────────────┐        │
│  │  底层：Plugin SDK / Model Auth Layer         │        │
│  │  (plugin-sdk/model-auth-*.js)                │        │
│  │                                              │        │
│  │  hookRunner.runLlmOutput({ usage, ... })     │  ← ✓  │
│  │  所有 LLM 调用完成后都会触发                    │       │
│  └──────────────────────────────────────────────┘        │
└─────────────────────────────────────────────────────────┘
```

**关键区别**：

- **`model.usage` 诊断事件**：位于上层 channel reply 模块，编译后分布在 6 个 code-split chunks 中。这些模块仅在处理消息平台（Telegram/Discord 等）的 webhook 回复时加载。CLI agent、bridge WebSocket agent 走的是完全不同的执行路径，**不会加载这些模块**。

- **`llm_output` hook**：位于底层 plugin-sdk 的模型调用层（`model-auth-*.js`）。无论请求来源（CLI、bridge、channel webhook），最终都要经过 plugin-sdk 调用 LLM API，因此 `llm_output` hook **在所有代码路径中都会触发**。

### 2.2 源码依据

`llm_output` hook 的调用点位于 OpenClaw 编译后的 `/app/dist/plugin-sdk/model-auth-abhaIeeH.js`：

```javascript
// LLM 调用完成后，构造 usage 数据
if (hookRunner?.hasHooks("llm_output"))
  hookRunner.runLlmOutput({
    runId: params.runId,
    sessionId: params.sessionId,
    provider: params.provider,
    model: params.modelId,
    assistantTexts,           // LLM 输出文本
    lastAssistant,            // 最后一条 assistant 消息
    usage: getUsageTotals()   // ← 完整的 token 用量
  }, {
    agentId: hookAgentId,
    sessionKey: params.sessionKey,
    sessionId: params.sessionId,
    workspaceDir: params.workspaceDir,
    messageProvider: params.messageProvider ?? void 0,
    trigger: params.trigger,
    channelId: params.messageChannel ?? params.messageProvider ?? void 0
  })
```

Hook 注册通过 OpenClaw 的 plugin API 完成，插件在 `register(api)` 阶段通过 `api.on('llm_output', handler)` 或 `api.registerHook('llm_output', handler)` 注册回调。

### 2.3 `llm_output` hook 数据结构

**Event 对象**（第一个参数）：

| 字段 | 类型 | 说明 |
|------|------|------|
| `runId` | string | 当前 agent run ID |
| `sessionId` | string | 内部 session ID |
| `provider` | string | 模型提供商（如 `"step"`、`"google"`） |
| `model` | string | 模型名（如 `"step-3.5-flash"`） |
| `assistantTexts` | string[] | LLM 输出文本片段 |
| `lastAssistant` | object | 最后一条 assistant 消息对象 |
| `usage` | object | token 用量（见下） |

**Usage 对象**：

| 字段 | 类型 | 说明 |
|------|------|------|
| `input_tokens` / `input` | number | 输入 token 数 |
| `output_tokens` / `output` | number | 输出 token 数 |
| `cache_read_input_tokens` / `cacheRead` | number | 缓存读取 token 数 |
| `cache_creation_input_tokens` / `cacheWrite` | number | 缓存写入 token 数 |
| `total_tokens` / `total` | number | 总 token 数 |

> 字段名存在两种命名风格（snake_case 和 camelCase），取决于 LLM provider 的 API 响应格式。实现中两种都做了兼容。

**Context 对象**（第二个参数）：

| 字段 | 类型 | 说明 |
|------|------|------|
| `agentId` | string | agent 标识 |
| `sessionKey` | string | 会话 key（对应 Core 的 session_key） |
| `workspaceDir` | string | 工作目录 |
| `trigger` | string | 触发来源 |

## 3. 完整数据流

```
用户 ──→ Core chat.send API ──→ Bridge WS ──→ OpenClaw Gateway
                                                    │
                                          ┌─────────▼──────────┐
                                          │  Agent 执行 LLM 调用 │
                                          └─────────┬──────────┘
                                                    │
                                          ┌─────────▼──────────┐
                                          │  plugin-sdk 层       │
                                          │  hookRunner          │
                                          │    .runLlmOutput()   │
                                          └─────────┬──────────┘
                                                    │ 触发 hook
                                          ┌─────────▼──────────┐
                                          │  soul-bridge plugin  │
                                          │  llm_output handler  │
                                          │                      │
                                          │  构造 token.usage 帧  │
                                          └─────────┬──────────┘
                                                    │ bridgeClient.send()
                                          ┌─────────▼──────────┐
                                          │  Bridge WebSocket    │
                                          │  (已有连接通道)       │
                                          └─────────┬──────────┘
                                                    │
                                  ┌─────────────────▼────────────────┐
                                  │  Core bridge_event_handler.py     │
                                  │  _handle_event()                  │
                                  │    → event="token.usage"          │
                                  │    → _handle_token_usage()        │
                                  └─────────────────┬────────────────┘
                                                    │
                                  ┌─────────────────▼────────────────┐
                                  │  record_token_usage()             │
                                  │  → token_usages 表                │
                                  │    source_type = "bridge_llm_hook"│
                                  └──────────────────────────────────┘
```

### 3.1 Bridge WebSocket 帧格式

soul-bridge plugin 向 Core 发送的自定义事件帧：

```json
{
  "type": "event",
  "event": "token.usage",
  "payload": {
    "runId": "run-xxx",
    "sessionKey": "agent:main:session-xxx",
    "provider": "step",
    "model": "step-3.5-flash",
    "usage": {
      "inputTokens": 12079,
      "outputTokens": 73,
      "cacheReadTokens": 0,
      "cacheWriteTokens": 0,
      "totalTokens": 12152
    }
  }
}
```

> 注意：`sessionKey` 可能带有 OpenClaw 的 `agent:main:` 前缀，Core 侧通过 `_normalize_session_key()` 自动去除。

## 4. 涉及的代码变更

### 4.1 soul-bridge-plugin（OpenClaw 侧）

**`src/bridge-service.ts`** — 新增 `sendToBridge()` 公开方法：

```typescript
/** Send a frame to Core via the bridge WebSocket (used by hook handlers). */
sendToBridge(data: unknown): boolean {
  if (this.stopped || !this.bridgeClient?.isReady()) {
    return false;
  }
  return this.bridgeClient.send(data);
}
```

**`src/index.ts`** — 扩展 PluginAPI 接口并注册 hook：

1. 扩展 `PluginAPI` 接口，增加 `on` 和 `registerHook` 可选方法
2. 在 `register()` 中注册 `llm_output` hook handler
3. Handler 提取 usage 数据，构造 `token.usage` 事件帧，通过 `service.sendToBridge()` 发送

### 4.2 soulstore-core（Core 侧）

**`app/services/bridge_event_handler.py`** — 新增 `_handle_token_usage()` 函数：

1. 在 `_handle_event()` 中增加 `event_name == "token.usage"` 分支
2. `_handle_token_usage()` 提取 usage 数据，通过 `resolve_chat_owner()` 查找用户归属
3. 调用 `record_token_usage()` 持久化到 `token_usages` 表，`source_type` 标记为 `"bridge_llm_hook"`

## 5. 已知问题与风险

### 5.1 每次 LLM 调用产生一条记录（非每轮对话）

`llm_output` hook 在**每次 LLM API 调用**后触发，而一轮 agent 对话可能包含多次 LLM 调用（初始回复 + tool use 后的后续调用）。这意味着：

- 一次用户消息可能产生 N 条 `token_usages` 记录（N = LLM 调用次数）
- 这实际上比 `model.usage` 诊断事件（同样是每次 LLM 调用触发一次）更细粒度
- **这是预期行为**：细粒度记录便于审计，总量通过 SUM 聚合即可

### 5.2 幂等性不足

当前 `_handle_token_usage()` 使用 `source_event_id = f"llm-hook:{instance_id}:{run_id}"` 作为事件标识。如果同一个 `run_id` 内有多次 LLM 调用，它们会生成相同的 `source_event_id`。

**影响**：如果 `record_token_usage()` 内部没有做幂等检查（允许重复 `source_event_id`），可能导致重复记录。

**建议修复**：在 `source_event_id` 中加入更细粒度的标识，例如在 hook payload 中添加序号或时间戳：

```python
source_event_id = f"llm-hook:{instance_id}:{run_id}:{timestamp_ms}"
```

### 5.3 bridge 断连期间的 usage 丢失

如果 LLM 调用完成时 bridge WebSocket 恰好断连（`bridgeClient.isReady() == false`），`sendToBridge()` 返回 `false`，该次 usage 数据会**静默丢失**。

**影响**：bridge 断连期间的 token 使用不会被记录。

**当前缓解**：
- bridge 有自动重连机制（retry config: baseMs=1000, maxMs=30000），断连窗口通常很短
- LLM 调用本身需要网络，如果网络故障，LLM 调用大概率也会失败

**未来改进方向**：
- 在插件侧添加小型内存队列，断连时暂存 usage 帧，重连后批量发送
- 或将 usage 写入 OpenClaw 本地文件，由 session snapshot 对账链路兜底

### 5.4 subagent 的 usage 归属

OpenClaw agent 可以 spawn subagent，subagent 的 LLM 调用也会触发 `llm_output` hook。Hook context 中的 `agentId` 区分了主 agent 和 subagent，但当前实现**不区分 agentId**，所有 usage 都归入同一个 `session_key`。

**影响**：不影响总量准确性（总 token 数正确），但无法按 agent 维度拆分。

**未来改进方向**：将 `agentId` 存入 `usage_payload_raw` 或单独字段。

### 5.5 hook 执行特性

- **执行模式**：fire-and-forget（并行执行），错误被 catch 不影响主流程
- **返回值**：void，不能修改 LLM 输出
- **错误处理**：hook 内部异常由 OpenClaw 在 warn 级别记录
- **性能影响**：hook handler 中仅做对象构造和 WebSocket send，无 I/O 阻塞

### 5.6 OpenClaw 版本兼容性

`llm_output` hook 和 `api.on()` / `api.registerHook()` 注册方式依赖 OpenClaw plugin SDK 的特定版本。当前在 `ghcr.io/openclaw/openclaw:latest`（截至 2026-03-14）上验证通过。

**风险**：OpenClaw 升级后 hook API 签名或 usage 字段名可能变化。

**缓解**：
- 代码中对 `api.on` 和 `api.registerHook` 都做了兼容检测
- Usage 字段兼容了 snake_case 和 camelCase 两种命名
- 插件日志会明确输出 hook 是否注册成功

## 6. 与现有 token 治理体系的关系

### 6.1 source_type 分类

| source_type | 来源 | 状态 |
|-------------|------|------|
| `playground` | Soul UI Playground 直接调用 | 正常工作 |
| `openclaw_diagnostics` | OTel diagnostics 链路 | 不可用（见 §1） |
| `legacy_bridge` | bridge lifecycle end 事件 | 不可用（usage 始终为空） |
| **`bridge_llm_hook`** | **本方案：llm_output hook** | **正常工作** |

### 6.2 与配额预检的集成

当前 `chat.send` API 尚未接入配额预检（`reserve_user_quota`）。接入后，token 扣减流程为：

1. `chat.send` → `reserve_user_quota()` 创建 reservation
2. LLM 调用完成 → `llm_output` hook → `token.usage` 帧 → `record_token_usage()` 写入实际用量
3. reservation 可通过 TTL 自然过期或由 settlement 逻辑处理

### 6.3 与 legacy_bridge 的共存

`_finalize_agent_run()` 中的 usage 分支仍然存在（作为死代码），因为 `lifecycle end` 事件 payload 永远不携带 usage。**建议后续清理**：移除该分支中的 `record_token_usage` 调用，避免混淆。

## 7. 部署注意事项

### 7.1 插件部署

soul-bridge-plugin 编译产物（`dist/`）通过 volume 挂载到 OpenClaw 容器的 `/app/plugins/soul-bridge/`。更新插件后需要**重启 OpenClaw 容器**使变更生效。

验证 hook 注册成功的日志：
```
[plugins] [soul-bridge] llm_output hook registered
[gateway] [soul-bridge] llm_output hook registered
```

### 7.2 Core 侧

Core 使用 `--reload` 模式运行时，修改 `bridge_event_handler.py` 后会自动重载。生产环境需要重启 Core 进程。

### 7.3 验证方法

1. 通过 Core API 发送一条聊天消息
2. 检查 OpenClaw 容器日志中是否出现 `[soul-bridge] token.usage reported`
3. 查询 `token_usages` 表确认记录：
   ```sql
   SELECT source_type, model, prompt_tokens, completion_tokens, session_key, created_at
   FROM token_usages
   WHERE source_type = 'bridge_llm_hook'
   ORDER BY created_at DESC
   LIMIT 10;
   ```

## 8. 下一步建议

### 8.1 短期（必要）

1. **幂等性修复**（§5.2）：在 `source_event_id` 中加入时间戳或序号，避免同一 run 内多次 LLM 调用产生重复 ID
2. **清理 legacy_bridge 死代码**（§6.3）：移除 `_finalize_agent_run()` 中永远不会执行的 `record_token_usage` 分支
3. **chat.send 接入配额预检**：在发送前调用 `reserve_user_quota()`，实现额度闭环

### 8.2 中期（推荐）

4. **断连重试机制**（§5.3）：在 soul-bridge plugin 中增加小型内存队列，bridge 断连时暂存 usage 帧
5. **subagent usage 维度标记**（§5.4）：在 `token.usage` 帧中加入 `agentId`，便于按 agent 维度分析
6. **生产环境部署与验证**：将更新后的 soul-bridge-plugin 发布到所有 OpenClaw 实例

### 8.3 长期（可选）

7. **session snapshot 对账**：定期从 OpenClaw session store 读取累计 usage，与 `token_usages` 表交叉校验
8. **向 OpenClaw 上游反馈**：提交 issue 建议在 gateway agent 路径也发射 `model.usage` 诊断事件，使 OTel 方案恢复可行
9. **cache token 计费策略**：当前仅记录 `cacheReadTokens` / `cacheWriteTokens`，未纳入计费。需根据各 provider 定价策略制定折算规则

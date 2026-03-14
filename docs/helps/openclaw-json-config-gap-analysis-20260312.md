# openclaw.json 配置差距分析

日期：2026-03-12
对比基准：[OpenClaw Configuration Reference](https://docs.openclaw.ai/gateway/configuration-reference)
分析对象：实例 `38b09a64` 的 `openclaw.json`（由 `deploy_service.py:generate_openclaw_config()` 生成）

---

## 1. 概览

### 1.1 官方完整顶层结构

```
channels  agents  session  messages  talk  tools  skills
plugins   browser ui       gateway   hooks canvasHost
discovery models  commands env
```

### 1.2 当前配置已覆盖的顶层段

```
models  agents  gateway  plugins  commands  env
```

### 1.3 未覆盖的顶层段（共 10 个）

| 段 | 是否有安全默认值 | 是否需要关注 |
|----|:---:|:---:|
| `session` | 有 | **建议配置** |
| `tools` | 有 | **建议配置** |
| `messages` | 有 | 可选 |
| `browser` | 有 | 可选 |
| `ui` | 有 | 可选 |
| `hooks` | 有 | 可选 |
| `skills` | 有 | 可选 |
| `canvasHost` | 有 | 低优 |
| `discovery` | 有 | 低优 |
| `talk` | 有 | 低优 |
| `channels` | 有 | 按需（渠道接入时必配） |

---

## 2. 已有字段逐项分析

### 2.1 `models` — 模型提供商

**当前配置：**

```json
{
  "mode": "merge",
  "providers": {
    "step":     { "apiKey": "${…}", "baseUrl": "…", "api": "openai-completions", "models": […] },
    "vertex":   { "apiKey": "${…}", "baseUrl": "…", "api": "openai-completions", "models": […] },
    "deepseek": { "apiKey": "${…}", "baseUrl": "…", "api": "openai-completions", "models": […] }
  }
}
```

| 字段 | 当前值 | 官方默认 | 评估 |
|------|--------|----------|------|
| `mode` | `"merge"` | `"merge"` | ✅ 正确 |
| `providers.*.apiKey` | `${ENV_VAR}` | — | ✅ 使用环境变量占位，符合最佳实践 |
| `providers.*.baseUrl` | 已配置 | — | ✅ |
| `providers.*.api` | `"openai-completions"` | — | ✅ 已修复（刚刚修复了 deepseek 缺失此字段的 bug） |
| `providers.*.models[].id` | 已配置 | — | ✅ |
| `providers.*.models[].contextWindow` | 已配置 | — | ✅ |
| `providers.*.models[].maxTokens` | 已配置 | — | ✅ |
| `providers.*.models[].cost` | 已配置 | — | ✅ |
| `providers.*.models[].reasoning` | 已配置 | — | ✅ |
| `providers.*.models[].input` | 已配置 | — | ✅ |

**缺失字段：**

| 字段 | 官方说明 | 建议 |
|------|----------|------|
| `providers.*.auth` | 认证方式 | 可选，默认 Bearer token，当前已足够 |
| `providers.*.headers` | 自定义请求头 | 可选，特定代理场景才需要 |
| `bedrockDiscovery` | AWS Bedrock 自动发现 | 不需要 |

**结论：models 段配置完整，无需改动。**

---

### 2.2 `agents` — 代理配置

**当前配置：**

```json
{
  "defaults": {
    "model": { "primary": "deepseek/deepseek-chat" },
    "workspace": "/home/node/.openclaw/workspace",
    "compaction": { "mode": "safeguard" },
    "maxConcurrent": 4,
    "subagents": { "maxConcurrent": 8 }
  },
  "list": [
    { "id": "main", "default": true, "subagents": { "allowAgents": ["*"] } }
  ]
}
```

| 字段 | 当前值 | 官方默认 | 评估 |
|------|--------|----------|------|
| `model.primary` | `"deepseek/deepseek-chat"` | — | ✅ |
| `model.fallbacks` | **未设置** | `[]` | ⚠️ **建议添加** |
| `workspace` | `/home/node/.openclaw/workspace` | `~/.openclaw/workspace` | ✅ |
| `compaction.mode` | `"safeguard"` | `"safeguard"` | ✅ |
| `maxConcurrent` | `4` | `3` | ✅ 略高于默认，可接受 |
| `subagents.maxConcurrent` | `8` | `1` | ⚠️ 远高于默认值 |
| `timeoutSeconds` | **未设置** | `600` | ⚠️ **建议显式设置** |
| `contextTokens` | **未设置** | `200000` | 可选 |
| `thinkingDefault` | **未设置** | `"low"` | 可选 |
| `mediaMaxMb` | **未设置** | `5` | 可选 |
| `imageMaxDimensionPx` | **未设置** | `1200` | 可选 |
| `skipBootstrap` | **未设置** | `false` | 可选 |
| `contextPruning` | **未设置** | — | ⚠️ **建议配置**（长会话优化） |
| `heartbeat` | **未设置** | — | 可选 |
| `sandbox` | **未设置** | `mode: "non-main"` | ⚠️ 见下文分析 |

**重点缺失项：**

#### 2.2.1 `model.fallbacks` — 模型回退链

当前只有 `primary`，没有 `fallbacks`。当 DeepSeek API 不可用时，agent 将直接失败。

```json
// 建议
"model": {
  "primary": "deepseek/deepseek-chat",
  "fallbacks": ["step/step-3.5-flash", "vertex/google/gemini-3.1-flash-lite-preview"]
}
```

**代码影响**：`deploy_service.py` 的 `generate_openclaw_config()` 只写 `primary`，需要新增 fallback 逻辑。

#### 2.2.2 `timeoutSeconds` — Agent 执行超时

官方默认 600 秒（10 分钟）。对于通过 SoulStore 聊天触发的请求，建议根据场景显式设置，避免长时间挂起。

```json
// 建议
"timeoutSeconds": 300
```

#### 2.2.3 `contextPruning` — 上下文裁剪

长会话场景下，上下文会无限膨胀导致 token 成本飙升。建议启用：

```json
// 建议
"contextPruning": {
  "mode": "cache-ttl",
  "ttl": "1h",
  "keepLastAssistants": 3,
  "minPrunableToolChars": 50000
}
```

#### 2.2.4 `sandbox` — 沙箱配置

官方默认 `mode: "non-main"`（非 main agent 使用沙箱）。但当前 OpenClaw 在 Docker 容器内运行，容器本身就是隔离层。建议显式关闭：

```json
// 建议（容器化部署场景）
"sandbox": { "mode": "off" }
```

如果不显式关闭，OpenClaw 会尝试在容器内启动 Docker sandbox，但容器内没有 docker CLI 会导致沙箱功能失败。

---

### 2.3 `gateway` — 网关配置

**当前配置：**

```json
{
  "port": 18789,
  "mode": "local",
  "bind": "loopback",
  "auth": { "mode": "token", "token": "${OPENCLAW_GATEWAY_TOKEN}" },
  "reload": { "mode": "off", "debounceMs": 300 }
}
```

| 字段 | 当前值 | 官方默认 | 评估 |
|------|--------|----------|------|
| `port` | `18789` | `18789` | ✅ |
| `mode` | `"local"` | `"local"` | ✅ |
| `bind` | `"loopback"` | `"loopback"` | ✅ |
| `auth.mode` | `"token"` | `"token"` | ✅ |
| `auth.token` | `${ENV}` | — | ✅ |
| `reload.mode` | `"off"` | — | ✅ 适合容器化部署 |
| `auth.rateLimit` | **未设置** | 有默认值 | 可选 |
| `controlUi` | **未设置** | `enabled: true` | ⚠️ **建议显式配置** |
| `trustedProxies` | **未设置** | `[]` | 可选 |

**重点缺失项：**

#### 2.3.1 `controlUi` — 控制面板配置

当前未设置，官方默认 `enabled: true`。意味着 OpenClaw Control UI 在容器内是启用的，但由于 `bind: loopback`，外部无法访问——这实际上是安全的。

如果未来需要通过反代暴露 Control UI，必须显式配置 `allowedOrigins`：

```json
// 建议：不需要 UI 时显式关闭
"controlUi": { "enabled": false }

// 或需要 UI 时配置 origin 白名单
"controlUi": {
  "enabled": true,
  "allowedOrigins": ["https://your-domain.com"]
}
```

**绝对不要使用** `dangerouslyAllowHostHeaderOriginFallback: true`。

---

### 2.4 `plugins` — 插件配置

**当前配置：**

```json
{
  "load": { "paths": ["/app/plugins/soul-bridge"] },
  "entries": { "soul-bridge": { "config": { … } } }
}
```

| 字段 | 当前值 | 官方默认 | 评估 |
|------|--------|----------|------|
| `load.paths` | 已配置 | `[]` | ✅ |
| `entries` | 已配置 | `{}` | ✅ |
| `allow` | **未设置** | `[]` | ⚠️ **建议添加** |
| `enabled` | **未设置** | `true` | ✅ 默认值 OK |

**重点缺失项：**

#### 2.4.1 `plugins.allow` — 插件信任名单

官方文档明确建议显式声明受信任插件。当前日志中也有警告：

```
[plugins] plugins.allow is empty; discovered non-bundled plugins may auto-load: soul-bridge
```

```json
// 建议
"allow": ["soul-bridge"]
```

**代码影响**：`deploy_service.py` 目前只在 diagnostics 场景填写 `plugins.allow`，建议默认始终输出。

---

### 2.5 `commands` — 命令配置

**当前配置：**

```json
{ "native": "auto", "nativeSkills": "auto" }
```

| 字段 | 当前值 | 官方默认 | 评估 |
|------|--------|----------|------|
| `native` | `"auto"` | `"auto"` | ✅ |
| `nativeSkills` | `"auto"` | — | ✅ |
| `text` | **未设置** | `true` | ✅ 默认值 OK |
| `bash` | **未设置** | `false` | ✅ 默认值 OK（安全） |
| `config` | **未设置** | `false` | ✅ 默认值 OK（不允许通过聊天改配置） |
| `debug` | **未设置** | `false` | ✅ 默认值 OK |
| `restart` | **未设置** | `false` | ✅ 默认值 OK |
| `useAccessGroups` | **未设置** | `true` | ✅ 默认值 OK |

**结论：commands 段配置合理，无需改动。**

---

### 2.6 `env` — 环境变量

**当前配置：**

```json
{ "DEEPSEEK_API_KEY": "sk-7af53314fba6496480761386bac9cb14" }
```

| 问题 | 说明 |
|------|------|
| ⚠️ **明文 API key** | `env` 段内直接写入了 DeepSeek API key 明文 |
| ⚠️ **其他 provider 缺失** | step、vertex 的 API key 未写入 `env` |

`env` 段的作用是供 OpenClaw 内部做 `${VAR}` 替换。当前 `providers.deepseek.apiKey` 已经是 `${DEEPSEEK_API_KEY}`，所以需要 `env` 段提供值。但 step 和 vertex 的 key 直接通过 Docker 的 `runtime.env` 注入，也能生效。

**建议**：统一走 Docker `env_file` 注入，`openclaw.json` 的 `env` 段不写明文 key，或者 `env` 段也全部用占位：

```json
// 不需要 env 段，所有 ${VAR} 由 Docker env_file 注入
// 如果需要 env 段，也用占位而非明文
```

---

## 3. 缺失但建议配置的顶层段

### 3.1 `session` — 会话管理（建议配置）

当前完全使用默认值。官方默认：

```json
{
  "scope": "per-sender",
  "dmScope": "main",
  "reset": { "mode": "daily", "atHour": 4, "idleMinutes": 60 },
  "maintenance": { "mode": "warn", "pruneAfter": "30d", "maxEntries": 500 }
}
```

| 字段 | 官方默认 | 建议 | 理由 |
|------|----------|------|------|
| `dmScope` | `"main"` | `"per-peer"` | SoulStore 每个 chat session 应独立上下文 |
| `reset.mode` | `"daily"` | `"idle"` | 按空闲时间重置比固定每天 4 点更合理 |
| `reset.idleMinutes` | `60` | `120` | 2 小时空闲后重置 |
| `maintenance.mode` | `"warn"` | `"enforce"` | 自动清理过期会话，防止磁盘增长 |
| `maintenance.pruneAfter` | `"30d"` | `"7d"` | 容器化实例不需要保留 30 天历史 |

```json
// 建议配置
"session": {
  "dmScope": "main",
  "reset": {
    "mode": "idle",
    "idleMinutes": 120
  },
  "maintenance": {
    "mode": "enforce",
    "pruneAfter": "7d",
    "maxEntries": 200
  }
}
```

---

### 3.2 `tools` — 工具配置（建议配置）

当前完全使用默认值。官方默认 `profile: "coding"`。

| 字段 | 官方默认 | 建议 | 理由 |
|------|----------|------|------|
| `profile` | `"coding"` | 按实例用途设置 | 通用聊天实例不需要 coding 工具 |
| `exec.timeoutSec` | `1800` | `300` | 容器内执行 30 分钟太长 |
| `exec.backgroundMs` | `10000` | `5000` | 缩短后台任务窗口 |
| `web.search.enabled` | `true` | `true` | 保持 |
| `web.fetch.enabled` | `true` | `true` | 保持 |
| `loopDetection.enabled` | `false` | `true` | **建议开启**，防止 agent 循环调用 |

```json
// 建议配置
"tools": {
  "profile": "coding",
  "exec": {
    "timeoutSec": 300,
    "backgroundMs": 5000
  },
  "loopDetection": {
    "enabled": true,
    "warningThreshold": 10,
    "criticalThreshold": 20,
    "globalCircuitBreakerThreshold": 30
  }
}
```

---

### 3.3 `browser` — 浏览器配置（可选）

当前使用默认值（`enabled: true`）。在容器内没有安装 Chrome/Chromium 的情况下，浏览器工具实际无法使用。

```json
// 建议：如果镜像内没有浏览器，显式关闭
"browser": { "enabled": false }
```

---

### 3.4 `ui` — UI 配置（可选）

可以为 agent 设置名称和头像，提升聊天体验。

```json
// 建议
"ui": {
  "assistant": {
    "name": "Soul"
  }
}
```

此字段可由 SoulStore 根据 Soul 的 identity 动态生成。

---

### 3.5 `messages` — 消息配置（可选）

对于纯 API/Bridge 模式（不接入 WhatsApp/Telegram 等渠道），大部分 messages 配置无关。但有一个通用字段值得注意：

| 字段 | 官方默认 | 建议 |
|------|----------|------|
| `queue.mode` | `"collect"` | 保持默认 |
| `queue.debounceMs` | `1000` | 保持默认 |
| `responsePrefix` | `"🦞"` | 可设为 `""` 去除前缀 |

---

## 4. 代码生成器改进建议

以下是 `deploy_service.py:generate_openclaw_config()` 需要改进的点：

### 4.1 P0 — 建议立即修复

| # | 改进项 | 当前状态 | 建议 |
|---|--------|----------|------|
| 1 | `plugins.allow` | 仅 diagnostics 时填写 | **始终输出** `["soul-bridge"]` |
| 2 | `env` 段明文 key | 部分 key 明文写入 | 统一用 Docker env_file 注入，`env` 段不输出明文 |
| 3 | `model.fallbacks` | 未生成 | 根据实例绑定的模型列表生成 fallback 链 |

### 4.2 P1 — 建议短期补齐

| # | 改进项 | 当前状态 | 建议 |
|---|--------|----------|------|
| 4 | `session` 段 | 未生成 | 添加默认 session 配置（reset/maintenance） |
| 5 | `tools` 段 | 未生成 | 添加默认 tools 配置（timeout/loopDetection） |
| 6 | `agents.defaults.timeoutSeconds` | 未设置 | 显式设置，默认 300 |
| 7 | `agents.defaults.sandbox` | 未设置 | 容器化场景显式设为 `"off"` |
| 8 | `browser.enabled` | 未设置（默认 true） | 无浏览器镜像时设为 `false` |
| 9 | `gateway.controlUi` | 未设置 | 非 UI 暴露场景设为 `enabled: false` |

### 4.3 P2 — 建议中长期优化

| # | 改进项 | 当前状态 | 建议 |
|---|--------|----------|------|
| 10 | `contextPruning` | 未生成 | 提供可选开关，默认 `cache-ttl` |
| 11 | `ui.assistant.name` | 未生成 | 根据 Soul identity 动态生成 |
| 12 | `maxConcurrent` 动态化 | 固定 4/8 | 根据实例硬件规格动态计算 |
| 13 | `tools.profile` 可选 | 未生成 | 支持按实例用途选择 profile |

---

## 5. 当前配置 vs 官方建议对照总表

| 配置项 | 当前值 | 官方推荐/默认 | 状态 |
|--------|--------|---------------|:----:|
| `models.mode` | `"merge"` | `"merge"` | ✅ |
| `models.providers.*.api` | `"openai-completions"` | 按 provider | ✅ |
| `models.providers.*.apiKey` | `${ENV}` 占位 | env 或 SecretRef | ✅ |
| `agents.defaults.model.primary` | 已配置 | — | ✅ |
| `agents.defaults.model.fallbacks` | **缺失** | `[]` | ⚠️ |
| `agents.defaults.workspace` | 已配置 | `~/.openclaw/workspace` | ✅ |
| `agents.defaults.compaction` | `"safeguard"` | `"safeguard"` | ✅ |
| `agents.defaults.maxConcurrent` | `4` | `3` | ✅ |
| `agents.defaults.subagents.maxConcurrent` | `8` | `1` | ⚠️ |
| `agents.defaults.timeoutSeconds` | **缺失** | `600` | ⚠️ |
| `agents.defaults.contextPruning` | **缺失** | — | ⚠️ |
| `agents.defaults.sandbox` | **缺失** | `"non-main"` | ⚠️ |
| `gateway.port` | `18789` | `18789` | ✅ |
| `gateway.bind` | `"loopback"` | `"loopback"` | ✅ |
| `gateway.auth` | token + env | token | ✅ |
| `gateway.reload.mode` | `"off"` | — | ✅ |
| `gateway.controlUi` | **缺失** | `enabled: true` | ⚠️ |
| `plugins.allow` | **缺失** | `[]` | ⚠️ |
| `plugins.load.paths` | 已配置 | — | ✅ |
| `plugins.entries` | 已配置 | — | ✅ |
| `commands.native` | `"auto"` | `"auto"` | ✅ |
| `session` | **整段缺失** | 有默认值 | ⚠️ |
| `tools` | **整段缺失** | 有默认值 | ⚠️ |
| `browser` | **整段缺失** | `enabled: true` | ⚠️ |
| `ui` | **整段缺失** | — | 可选 |
| `env` | 含明文 key | 建议用 Docker env | ⚠️ |

---

## 6. 建议的完整配置模板

以下是结合官方最佳实践和当前架构的建议完整配置：

```json5
{
  // ─── 模型 ───
  models: {
    mode: "merge",
    providers: {
      deepseek: {
        apiKey: "${DEEPSEEK_API_KEY}",
        baseUrl: "https://api.deepseek.com",
        api: "openai-completions",
        models: [
          { id: "deepseek-chat", name: "DeepSeek Chat", contextWindow: 128000, maxTokens: 8192 }
        ]
      }
      // ... 其他 providers
    }
  },

  // ─── 代理 ───
  agents: {
    defaults: {
      model: {
        primary: "deepseek/deepseek-chat",
        fallbacks: ["step/step-3.5-flash"]
      },
      workspace: "/home/node/.openclaw/workspace",
      compaction: { mode: "safeguard" },
      maxConcurrent: 4,
      subagents: { maxConcurrent: 4 },
      timeoutSeconds: 300,
      sandbox: { mode: "off" },
      contextPruning: {
        mode: "cache-ttl",
        ttl: "1h",
        keepLastAssistants: 3
      }
    },
    list: [
      { id: "main", default: true, subagents: { allowAgents: ["*"] } }
    ]
  },

  // ─── 会话 ───
  session: {
    dmScope: "main",
    reset: { mode: "idle", idleMinutes: 120 },
    maintenance: { mode: "enforce", pruneAfter: "7d", maxEntries: 200 }
  },

  // ─── 工具 ───
  tools: {
    profile: "coding",
    exec: { timeoutSec: 300 },
    loopDetection: { enabled: true }
  },

  // ─── 浏览器 ───
  browser: { enabled: false },

  // ─── 网关 ───
  gateway: {
    port: 18789,
    mode: "local",
    bind: "loopback",
    auth: { mode: "token", token: "${OPENCLAW_GATEWAY_TOKEN}" },
    reload: { mode: "off", debounceMs: 300 },
    controlUi: { enabled: false }
  },

  // ─── 插件 ───
  plugins: {
    allow: ["soul-bridge"],
    load: { paths: ["/app/plugins/soul-bridge"] },
    entries: {
      "soul-bridge": {
        config: {
          bridge: {
            url: "${CORE_BRIDGE_WS_URL}",
            token: "${SOULSTORE_BRIDGE_TOKEN}",
            userId: "${INSTANCE_ID}"
          },
          gateway: {
            url: "ws://127.0.0.1:18789",
            token: "${OPENCLAW_GATEWAY_TOKEN}",
            clientId: "bridge-${INSTANCE_SHORT_ID}"
          },
          retry: { baseMs: 1000, maxMs: 30000, maxAttempts: 0 }
        }
      }
    }
  },

  // ─── 命令 ───
  commands: { native: "auto", nativeSkills: "auto" }

  // 注意：不再需要 env 段，所有 ${VAR} 由 Docker env_file 注入
}
```

---

## 7. 参考资料

- [OpenClaw Configuration Guide](https://docs.openclaw.ai/gateway/configuration)
- [OpenClaw Configuration Reference](https://docs.openclaw.ai/gateway/configuration-reference)
- [OpenClaw Security](https://docs.openclaw.ai/gateway/security)
- [OpenClaw Sandboxing](https://docs.openclaw.ai/gateway/sandboxing)
- [OpenClaw Plugins](https://docs.openclaw.ai/tools/plugin)
- 项目内参考：`docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md`

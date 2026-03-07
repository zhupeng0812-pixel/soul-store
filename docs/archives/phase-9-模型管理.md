# Phase 9：模型管理

> 目标：建立统一的模型供应商与模型目录管理体系，支持接入任意供应商和模型，在 OpenClaw 实例创建/编辑阶段从模型库中多选模型并指定默认模型，生成准确的 openclaw.json 配置。

---

## 现状分析

当前系统在创建 OpenClaw 实例时：
- 前端硬编码了 4 个供应商预设（Google / Anthropic / OpenAI / DeepSeek）及其模型列表
- 后端 `deploy_service.py` 硬编码了 `PROVIDER_BASE_URLS` 和 `BUILTIN_PROVIDERS`
- 每个 OpenClaw 实例只能配置**一个供应商 + 一个模型**（`model_provider` + `model_name`）
- 模型缺少能力描述（reasoning、vision、input modality）、费用、context window 等元信息
- 不同 org 共享同一套供应商配置，无法隔离

### 痛点
1. 新增供应商/模型需改代码 + 重新部署
2. 单模型配置无法满足 OpenClaw 多模型场景（主模型 + 备用模型 + 特化模型）
3. 模型费用、能力等信息缺失，无法做用量成本核算
4. 供应商 API Key 管理分散在每个实例中，无法复用

---

## 数据模型设计

### M1. `model_providers` 表 — 模型供应商

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID PK | |
| `org_id` | UUID FK → organizations | 所属组织（NULL = 全局/系统级） |
| `name` | VARCHAR(64) | 供应商唯一标识，如 `anthropic`、`stepfun`、`ollama-local` |
| `display_name` | VARCHAR(128) | 显示名称，如 "Anthropic Claude" |
| `api_type` | VARCHAR(32) | API 协议类型，枚举见下方 |
| `base_url` | TEXT | API 基础地址，如 `https://api.anthropic.com` |
| `api_key_encrypted` | TEXT | 加密存储的默认 API Key（可选，实例级可覆盖） |
| `is_builtin` | BOOLEAN | 是否系统内置供应商（不可删除） |
| `enabled` | BOOLEAN | 是否启用 |
| `config` | JSONB | 供应商级扩展配置（如自定义 headers、超时等） |
| `created_at` | TIMESTAMPTZ | |
| `updated_at` | TIMESTAMPTZ | |

**唯一约束**: `(org_id, name)` — 同一组织内供应商标识不重复（`org_id IS NULL` 时为全局唯一）。

**`api_type` 枚举值**（对应 OpenClaw 支持的协议）：

| 值 | 说明 |
|----|------|
| `anthropic-messages` | Anthropic Messages API |
| `openai-completions` | OpenAI Chat Completions（兼容协议，大多数供应商适用） |
| `openai-responses` | OpenAI Responses API |
| `google-generative-ai` | Google Generative AI |
| `ollama` | Ollama 本地部署 |
| `bedrock-converse-stream` | AWS Bedrock |

### M2. `models` 表 — 模型目录

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID PK | |
| `provider_id` | UUID FK → model_providers | 所属供应商 |
| `model_id` | VARCHAR(128) | 模型标识符，如 `claude-sonnet-4-20250514`、`step-3.5-flash` |
| `display_name` | VARCHAR(128) | 显示名称，如 "Claude Sonnet 4" |
| `description` | TEXT | 模型简介 |
| `reasoning` | BOOLEAN | 是否支持推理/思考模式 |
| `input_modalities` | VARCHAR[] | 输入模态，如 `["text", "image", "audio"]` |
| `output_modalities` | VARCHAR[] | 输出模态，如 `["text"]` |
| `context_window` | INTEGER | 上下文窗口大小（tokens） |
| `max_tokens` | INTEGER | 最大输出 tokens |
| `cost_input` | NUMERIC(10,6) | 输入单价（$/1M tokens） |
| `cost_output` | NUMERIC(10,6) | 输出单价（$/1M tokens） |
| `cost_cache_read` | NUMERIC(10,6) | 缓存读取单价（$/1M tokens，可选） |
| `cost_cache_write` | NUMERIC(10,6) | 缓存写入单价（$/1M tokens，可选） |
| `enabled` | BOOLEAN | 是否启用 |
| `sort_order` | INTEGER | 排序权重（小值靠前） |
| `config` | JSONB | 扩展配置（如 top_p / temperature 默认值等） |
| `created_at` | TIMESTAMPTZ | |
| `updated_at` | TIMESTAMPTZ | |

**唯一约束**: `(provider_id, model_id)` — 同一供应商下模型标识不重复。

### M3. `instance_models` 关联表 — 实例×模型多对多

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID PK | |
| `instance_id` | UUID FK → shells.id | OpenClaw 实例 |
| `model_id` | UUID FK → models.id | 关联的模型 |
| `is_default` | BOOLEAN | 是否为该实例的默认（主）模型 |
| `api_key_encrypted` | TEXT | 实例级 API Key 覆盖（NULL 则使用供应商默认 Key） |
| `config` | JSONB | 实例级模型参数覆盖（如自定义 temperature 等） |
| `sort_order` | INTEGER | 在该实例内的排序 |
| `created_at` | TIMESTAMPTZ | |

**约束**:
- `(instance_id, model_id)` UNIQUE — 同一实例不重复关联同一模型
- 业务约束：每个实例最多一个 `is_default = true` 的记录

---

## API 设计

### P1. 模型供应商 CRUD

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/model-providers` | 创建供应商 |
| `GET` | `/api/v1/model-providers` | 列出供应商（支持 `?enabled=true` 过滤） |
| `GET` | `/api/v1/model-providers/{id}` | 获取供应商详情 |
| `PUT` | `/api/v1/model-providers/{id}` | 更新供应商 |
| `DELETE` | `/api/v1/model-providers/{id}` | 删除供应商（内置的不允许删除） |
| `POST` | `/api/v1/model-providers/{id}/test` | 测试供应商连通性（用 API Key 发简单请求） |

**创建/更新请求体**:
```json
{
  "name": "stepfun",
  "display_name": "阶跃星辰",
  "api_type": "openai-completions",
  "base_url": "https://api.stepfun.com/v1",
  "api_key": "sk-xxx",
  "enabled": true,
  "config": {}
}
```

### P2. 模型 CRUD

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/model-providers/{provider_id}/models` | 创建模型 |
| `GET` | `/api/v1/model-providers/{provider_id}/models` | 列出某供应商下所有模型 |
| `GET` | `/api/v1/models` | 全局模型列表（跨供应商，支持分页/搜索） |
| `GET` | `/api/v1/models/{id}` | 获取模型详情 |
| `PUT` | `/api/v1/models/{id}` | 更新模型 |
| `DELETE` | `/api/v1/models/{id}` | 删除模型 |

**创建请求体**:
```json
{
  "model_id": "step-3.5-flash",
  "display_name": "Step 3.5 Flash",
  "reasoning": false,
  "input_modalities": ["text"],
  "output_modalities": ["text"],
  "context_window": 262144,
  "max_tokens": 8192,
  "cost_input": 1.00,
  "cost_output": 4.00,
  "cost_cache_read": 0.10,
  "cost_cache_write": 0,
  "enabled": true,
  "sort_order": 0,
  "config": {}
}
```

**全局模型列表 `GET /api/v1/models` 响应**:
```json
[
  {
    "id": "uuid",
    "model_id": "claude-sonnet-4-20250514",
    "display_name": "Claude Sonnet 4",
    "provider": {
      "id": "uuid",
      "name": "anthropic",
      "display_name": "Anthropic Claude"
    },
    "reasoning": false,
    "input_modalities": ["text", "image"],
    "context_window": 200000,
    "max_tokens": 8192,
    "cost_input": 3.00,
    "cost_output": 15.00,
    "enabled": true
  }
]
```

### P3. 实例模型配置

| 方法 | 路径 | 说明 |
|------|------|------|
| `PUT` | `/api/v1/shells/openclaw/{id}/models` | 批量设置实例关联的模型列表 |
| `GET` | `/api/v1/shells/openclaw/{id}/models` | 获取实例当前关联的模型列表 |

**批量设置请求体**（整体替换）:
```json
{
  "models": [
    {
      "model_id": "uuid-of-model-record",
      "is_default": true,
      "api_key": null,
      "config": {}
    },
    {
      "model_id": "uuid-of-another-model",
      "is_default": false,
      "api_key": "sk-override-xxx",
      "config": {}
    }
  ]
}
```

---

## OpenClaw 实例创建流程变更

### 当前流程
```
Step 1: 基本信息（name, ecs_id, soul_id）
Step 2: 模型配置（单一供应商 + 单一模型 + API Key）
Step 3: 确认创建
```

### 新流程
```
Step 1: 基本信息（name, ecs_id, soul_id）
Step 2: 模型选择（从模型库多选模型，指定默认模型，可选覆盖 API Key）
Step 3: 确认创建
```

**Step 2 交互设计**:
1. 展示所有已启用供应商及其模型列表（树形或分组卡片）
2. 用户勾选需要的模型（checkbox 多选）
3. 在已选模型中点选一个作为默认模型（radio）
4. 每个已选模型可展开设置实例级 API Key 覆盖（留空则使用供应商默认 Key）
5. 右侧或底部实时展示已选模型摘要

### openclaw.json 生成逻辑变更

**现状**：`deploy_service.py` 的 `generate_openclaw_config()` 只生成单个 provider + 单个 model。

**改造后**：
- 遍历 `instance_models` 关联表，按 provider 分组
- 每个 provider 生成一个 provider 配置项，包含该供应商下被选中的所有模型
- `agents.defaults.model.primary` 设为 `is_default=true` 的模型全名（`provider_name/model_id`）
- API Key 优先级：`instance_models.api_key_encrypted` > `model_providers.api_key_encrypted`

**生成示例**:
```json
{
  "models": {
    "mode": "merge",
    "providers": {
      "anthropic": {
        "apiKey": "sk-ant-xxx",
        "baseUrl": "https://api.anthropic.com",
        "models": [
          {
            "id": "claude-sonnet-4-20250514",
            "name": "Claude Sonnet 4",
            "reasoning": false,
            "input": ["text", "image"],
            "cost": { "input": 3.0, "output": 15.0, "cacheRead": 0.3, "cacheWrite": 3.75 },
            "contextWindow": 200000,
            "maxTokens": 8192
          }
        ]
      },
      "stepfun": {
        "apiKey": "sk-step-xxx",
        "baseUrl": "https://api.stepfun.com/v1",
        "api": "openai-completions",
        "models": [
          {
            "id": "step-3.5-flash",
            "name": "Step 3.5 Flash",
            "reasoning": false,
            "input": ["text"],
            "cost": { "input": 1.0, "output": 4.0, "cacheRead": 0.1, "cacheWrite": 0 },
            "contextWindow": 262144,
            "maxTokens": 8192
          }
        ]
      }
    }
  },
  "agents": {
    "defaults": {
      "model": {
        "primary": "anthropic/claude-sonnet-4-20250514"
      }
    }
  }
}
```

---

## 模型测试

### 设计思路

当前系统的聊天功能通过 OpenClaw 实例的 bridge 连接间接调用 LLM API，无法在实例创建前验证模型可用性。模型测试模块在 Core 后端直接调用各供应商 API，提供两个层次的测试能力：

1. **API 单点测试**：创建/配置供应商和模型时，快速验证连通性
2. **模型 Playground**：独立的轻量聊天界面，直接与模型对话测试效果

### T1. API 单点测试

在创建或编辑供应商/模型时，发送一个最简请求验证 API Key、Base URL、模型 ID 是否可用。

#### 测试级别

**供应商级测试** — 验证 API Key + Base URL 可达：
- `anthropic-messages`：调用 `POST /v1/messages`，发送 `{"model":"claude-haiku-3-20250506","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}`
- `openai-completions`：调用 `POST /chat/completions`，发送 `{"model":"gpt-4o-mini","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}`
- `google-generative-ai`：调用 `POST /models/gemini-2.0-flash:generateContent`
- `ollama`：调用 `GET /api/tags`（列出本地模型）
- `bedrock-converse-stream`：调用 STS GetCallerIdentity 验证凭证

**模型级测试** — 验证特定模型 ID 可调用：
- 使用该模型发送一个最简 completion 请求（`max_tokens=1`，消息 "hi"）
- 验证模型 ID 是否被供应商识别、是否有权限调用

#### API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/model-providers/{id}/test` | 测试已保存供应商的连通性 |
| `POST` | `/api/v1/model-providers/test-connection` | 测试未保存的供应商配置（创建前预检） |
| `POST` | `/api/v1/models/{id}/test` | 测试已保存模型的可用性 |
| `POST` | `/api/v1/models/test-completion` | 测试未保存的模型配置（创建前预检） |

**预检请求体**（未保存时使用）:
```json
// POST /api/v1/model-providers/test-connection
{
  "api_type": "openai-completions",
  "base_url": "https://api.stepfun.com/v1",
  "api_key": "sk-xxx"
}

// POST /api/v1/models/test-completion
{
  "provider_id": "uuid-or-null",
  "api_type": "openai-completions",
  "base_url": "https://api.stepfun.com/v1",
  "api_key": "sk-xxx",
  "model_id": "step-3.5-flash"
}
```

**测试响应**:
```json
{
  "success": true,
  "latency_ms": 423,
  "first_token_ms": 210,
  "message": "连接成功，模型响应正常",
  "response_preview": "Hello",
  "error": null,
  "tested_at": "2026-03-04T10:30:00Z"
}
```

失败时：
```json
{
  "success": false,
  "latency_ms": 1502,
  "first_token_ms": null,
  "message": "认证失败",
  "response_preview": null,
  "error": {
    "code": "invalid_api_key",
    "detail": "Incorrect API key provided: sk-xxx...xxx."
  },
  "tested_at": "2026-03-04T10:30:01Z"
}
```

#### 后端实现：LLM 适配层

新增 `app/services/llm_adapter.py`，封装对各协议的直接调用：

```python
class LLMAdapter:
    """统一的 LLM API 调用适配器，支持各协议的直连调用。"""

    async def test_connection(
        self, api_type: str, base_url: str, api_key: str
    ) -> TestResult:
        """供应商级连通性测试。"""

    async def test_completion(
        self, api_type: str, base_url: str, api_key: str, model_id: str
    ) -> TestResult:
        """模型级单点测试（max_tokens=1）。"""

    async def chat_completion(
        self, api_type: str, base_url: str, api_key: str, model_id: str,
        messages: list[dict], max_tokens: int = 4096, stream: bool = True,
        **kwargs,
    ) -> AsyncIterator[str] | str:
        """完整聊天请求，支持流式输出。用于 Playground。"""
```

适配器内部按 `api_type` 分发：

| api_type | HTTP 调用方式 | 认证 Header |
|----------|-------------|-------------|
| `anthropic-messages` | `POST {base_url}/v1/messages` | `x-api-key: {api_key}`, `anthropic-version: 2023-06-01` |
| `openai-completions` | `POST {base_url}/chat/completions` | `Authorization: Bearer {api_key}` |
| `openai-responses` | `POST {base_url}/responses` | `Authorization: Bearer {api_key}` |
| `google-generative-ai` | `POST {base_url}/models/{model}:streamGenerateContent` | `?key={api_key}` 或 `Authorization: Bearer {api_key}` |
| `ollama` | `POST {base_url}/api/chat` | 无认证 |
| `bedrock-converse-stream` | AWS SDK `converse_stream()` | AWS Signature V4 |

使用 `httpx.AsyncClient` 发送请求，统一超时 30s，流式使用 `aiter_lines()`。

#### 前端交互

**创建供应商时**：
- 填写 API Key + Base URL 后，旁边出现「测试连接」按钮
- 点击后调用 `POST /model-providers/test-connection`（预检，不需要先保存）
- 测试中显示 loading spinner，完成后展示结果标签（成功/失败 + 延迟）

**创建模型时**：
- 填写 Model ID 后，旁边出现「测试模型」按钮
- 点击后调用 `POST /models/test-completion`
- 展示结果：成功（含 response_preview + 延迟）/ 失败（含错误详情）

**供应商管理列表**：
- 每行操作栏增加「测试」按钮，调用 `POST /model-providers/{id}/test`
- 测试结果以状态标签展示（上次测试时间 + 结果）

### T2. 模型 Playground（模型聊天测试）

独立的聊天界面，绕过 OpenClaw 实例，由 Core 后端直接调用 LLM API 进行对话。用于：
- 新增模型后快速验证对话效果
- 对比不同模型在相同 prompt 下的表现
- 调试模型参数（temperature、max_tokens 等）

#### 数据模型

复用现有 `chat_messages` 表结构，通过 `instance_id = NULL` + 新字段区分 Playground 消息：

**M4. `model_test_sessions` 表 — Playground 会话**

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID PK | |
| `user_id` | UUID FK → users | 创建者 |
| `model_record_id` | UUID FK → models | 使用的模型（models 表记录） |
| `title` | VARCHAR(256) | 会话标题（自动取首条消息摘要） |
| `params` | JSONB | 对话参数快照：`{ temperature, max_tokens, top_p, system_prompt }` |
| `message_count` | INTEGER | 消息数（冗余，方便列表展示） |
| `deleted_at` | TIMESTAMPTZ | 软删除 |
| `created_at` | TIMESTAMPTZ | |
| `updated_at` | TIMESTAMPTZ | |

**M5. `model_test_messages` 表 — Playground 消息**

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID PK | |
| `session_id` | UUID FK → model_test_sessions | 所属会话 |
| `role` | VARCHAR(16) | `user` / `assistant` / `system` |
| `content` | TEXT | 消息内容 |
| `token_input` | INTEGER | 本次请求输入 tokens（从 API 响应获取） |
| `token_output` | INTEGER | 本次请求输出 tokens |
| `latency_ms` | INTEGER | 请求耗时 |
| `first_token_ms` | INTEGER | 首 token 耗时（TTFT） |
| `error` | TEXT | 如果调用失败，记录错误信息 |
| `created_at` | TIMESTAMPTZ | |

#### API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/playground/sessions` | 创建 Playground 会话 |
| `GET` | `/api/v1/playground/sessions` | 列出当前用户的会话 |
| `GET` | `/api/v1/playground/sessions/{id}` | 获取会话详情（含消息历史） |
| `DELETE` | `/api/v1/playground/sessions/{id}` | 删除会话 |
| `POST` | `/api/v1/playground/sessions/{id}/send` | 发送消息（触发 LLM 调用） |
| `GET` | `/api/v1/playground/sessions/{id}/stream` | SSE 流式响应 |

**创建会话请求**:
```json
{
  "model_id": "uuid-of-model-record",
  "title": "测试 Claude 写代码能力",
  "params": {
    "system_prompt": "You are a helpful assistant.",
    "temperature": 0.7,
    "max_tokens": 4096,
    "top_p": 1.0
  }
}
```

**发送消息请求**:
```json
{
  "message": "用 Python 写一个快速排序",
  "params_override": {
    "temperature": 0.3
  }
}
```

**发送消息响应**:
```json
{
  "message_id": "uuid",
  "session_id": "uuid"
}
```

#### 调用流程

```
Frontend                          Core Backend                     LLM Provider
   │                                  │                                │
   ├─ POST /playground/send ─────────►│                                │
   │  { message }                     │                                │
   │                                  ├─ 1. 持久化 user message         │
   │                                  ├─ 2. 查 model_test_sessions      │
   │                                  │    → 获取 model + provider 信息  │
   │                                  ├─ 3. 查历史 messages             │
   │                                  │    → 构建 messages 数组          │
   │                                  ├─ 4. 解密 API Key               │
   │                                  │    (instance_level > provider)  │
   │                                  ├─ 5. LLMAdapter.chat_completion ─►│
   │                                  │    stream=true                  │
   │◄─ SSE /playground/stream ────────┤◄── streaming tokens ───────────┤
   │  event: playground.token         │                                │
   │  data: { delta }                 │                                │
   │  ...                             │                                │
   │  event: playground.message       ├─ 6. 持久化 assistant message    │
   │  data: { full_content,           │    + token usage + latency     │
   │          token_input,            │                                │
   │          token_output,           │                                │
   │          latency_ms,             │                                │
   │          first_token_ms }        │                                │
   │                                  │                                │
```

#### SSE 事件格式

```
event: playground.token
data: {"delta": "def ", "session_id": "uuid"}

event: playground.token
data: {"delta": "quick_sort", "session_id": "uuid"}

...

event: playground.message
data: {
  "message_id": "uuid",
  "session_id": "uuid",
  "content": "def quick_sort(arr):\n    ...",
  "token_input": 128,
  "token_output": 256,
  "latency_ms": 2340,
  "first_token_ms": 380
}

event: playground.error
data: {"session_id": "uuid", "error": "Rate limit exceeded", "code": "rate_limit"}
```

#### 前端 Playground 页面 `/playground`

**布局**：左右分栏

**左栏 — 会话列表 + 参数配置**:
- 会话列表：按时间倒序，显示标题、模型名、消息数、创建时间
- 新建会话按钮
- 当前会话参数面板：
  - 模型选择下拉（从模型目录筛选已启用模型，按供应商分组）
  - System Prompt 文本框
  - Temperature 滑块（0-2，步长 0.1）
  - Max Tokens 数字输入
  - Top P 滑块（0-1，步长 0.05）

**右栏 — 对话区**:
- 消息列表（Markdown 渲染，代码高亮，复制按钮）
- 每条 assistant 消息底部显示性能指标：
  - `TTFT: 380ms | 耗时: 2.3s | 输入: 128 tok | 输出: 256 tok`
- 流式打字效果（复用现有 chat 模块的流式渲染逻辑）
- 底部输入框 + 发送按钮
- 支持停止生成（取消 SSE 连接 + 后端中止请求）

**模型切换**:
- 切换模型时创建新会话（不同模型的消息格式/上下文不混用）
- 或提供「用同一 prompt 测另一模型」的快捷操作（复制当前会话的 system_prompt + 首条用户消息，创建新会话）

**对比模式（可选增强）**:
- 并排展示两个会话，同时向两个模型发送相同消息
- 直观对比不同模型的输出质量、速度、token 消耗

---

## 前端页面设计

### F1. 模型供应商管理页 `/settings/model-providers`

- 列表展示所有供应商：名称、API 类型、Base URL、模型数量、启用状态、上次测试结果
- 操作：新增、编辑、删除、测试连通性、启用/禁用
- 内置供应商（anthropic / openai / google / deepseek）预置但允许编辑 API Key 和 Base URL
- 新增/编辑表单中嵌入「测试连接」按钮，保存前即可预检

### F2. 模型目录管理页 `/settings/models`

- 按供应商分组展示所有模型
- 每个模型展示：名称、模型 ID、能力标签（reasoning / vision / audio）、context window、费用、启用状态
- 操作：新增、编辑、删除、启用/禁用、测试模型
- 新增/编辑表单中嵌入「测试模型」按钮，保存前即可验证模型 ID 有效性
- 支持快速搜索/过滤

### F3. 实例创建 Step 2 改造

- 替换当前的 radio 供应商选择 + 单模型下拉
- 改为：按供应商分组的模型多选面板
- 已选模型列表支持拖拽排序、设置默认、设置实例级 API Key
- 至少选择一个模型，且必须指定一个默认模型

### F4. 实例详情页模型配置 Tab

- 展示当前实例关联的模型列表
- 支持增减模型、切换默认模型、修改实例级 API Key
- 修改后触发重新生成 openclaw.json 并提示是否重新部署

### F5. 模型 Playground 页面 `/playground`

- 左右分栏布局：左栏会话列表 + 参数配置，右栏对话区
- 模型选择下拉（按供应商分组）、System Prompt、Temperature / Max Tokens / Top P 参数面板
- 对话区支持 Markdown 渲染、代码高亮、流式打字效果
- 每条 assistant 消息展示性能指标（TTFT、耗时、输入/输出 tokens）
- 支持停止生成、清空对话、导出对话

---

## 数据迁移策略

### 迁移脚本（Alembic 013）

1. 创建 `model_providers`、`models`、`instance_models` 三张表
2. 初始化内置供应商数据：

```python
builtin_providers = [
    {
        "name": "anthropic",
        "display_name": "Anthropic Claude",
        "api_type": "anthropic-messages",
        "base_url": "https://api.anthropic.com",
        "is_builtin": True,
    },
    {
        "name": "openai",
        "display_name": "OpenAI",
        "api_type": "openai-completions",
        "base_url": "https://api.openai.com/v1",
        "is_builtin": True,
    },
    {
        "name": "google",
        "display_name": "Google Gemini",
        "api_type": "google-generative-ai",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "is_builtin": True,
    },
    {
        "name": "deepseek",
        "display_name": "DeepSeek",
        "api_type": "openai-completions",
        "base_url": "https://api.deepseek.com",
        "is_builtin": True,
    },
]
```

3. 初始化常用模型数据（每个内置供应商的主力模型）
4. 迁移现有 OpenClaw 实例的模型配置：
   - 根据 `openclaw_instances.model_provider` 匹配 `model_providers`
   - 根据 `openclaw_instances.model_name` 匹配或创建 `models` 记录
   - 创建 `instance_models` 关联（`is_default=true`）
   - 迁移 `api_key_encrypted` 到 `instance_models` 或 `model_providers`

### 兼容性

- `openclaw_instances` 表保留 `model_provider`、`model_name`、`api_key_encrypted` 字段（标记废弃，保留一个版本后移除）
- `deploy_service.py` 的 `generate_openclaw_config()` 优先读 `instance_models`，fallback 到旧字段
- 前端创建/编辑页面切换到新模型选择 UI，旧 radio 选择器移除

---

## 实现任务清单

### 后端

| 编号 | 任务 | 优先级 |
|------|------|--------|
| B1 | 创建 `ModelProvider`、`Model`、`InstanceModel` SQLAlchemy 模型 | P0 |
| B2 | Alembic 迁移脚本：建表 + 内置数据 + 旧数据迁移 | P0 |
| B3 | 模型供应商 CRUD 服务层 + API 端点 | P0 |
| B4 | 模型 CRUD 服务层 + API 端点 | P0 |
| B5 | 实例模型关联 API（批量设置 + 查询） | P0 |
| B6 | 改造 `generate_openclaw_config()` 支持多 provider 多 model | P0 |
| B7 | 改造 OpenClaw 创建接口，支持 `model_ids` 参数 | P1 |
| B8 | `LLMAdapter` 适配层：封装各协议的直连调用（httpx） | P0 |
| B9 | 供应商连通性测试 + 模型单点测试 API（含未保存预检） | P0 |
| B10 | Playground 数据模型（`model_test_sessions` + `model_test_messages`） | P0 |
| B11 | Playground 会话 CRUD + 发送消息 API | P0 |
| B12 | Playground SSE 流式推送（复用 SSE Manager 模式） | P0 |
| B13 | 权限控制：模型管理仅 admin/superadmin，模型列表 + Playground 所有用户可读/用 | P1 |
| B14 | 单元测试 | P1 |

### 前端

| 编号 | 任务 | 优先级 |
|------|------|--------|
| F1 | 模型供应商管理页（CRUD + 创建时测试连接） | P0 |
| F2 | 模型目录管理页（CRUD + 分组展示 + 创建时测试模型） | P0 |
| F3 | 改造实例创建 Step 2（多模型选择 + 默认模型） | P0 |
| F4 | 实例详情页模型配置 Tab | P1 |
| F5 | API 客户端函数 + TypeScript 类型定义 | P0 |
| F6 | Playground 页面（会话管理 + 参数面板 + 对话区 + 流式渲染） | P0 |
| F7 | Playground SSE 客户端 + 停止生成 | P0 |

---

## 接口 Schema 汇总

### ModelProvider 相关

```typescript
// 创建/更新供应商
interface ModelProviderCreate {
  name: string              // 唯一标识
  display_name: string
  api_type: ApiType
  base_url: string
  api_key?: string          // 可选默认 API Key
  enabled?: boolean         // 默认 true
  config?: Record<string, any>
}

// 供应商响应
interface ModelProviderResponse {
  id: string
  org_id: string | null
  name: string
  display_name: string
  api_type: string
  base_url: string
  has_api_key: boolean      // 不返回实际 Key，只标识是否已配置
  is_builtin: boolean
  enabled: boolean
  model_count: number       // 关联的模型数量
  config: Record<string, any>
  created_at: string
  updated_at: string
}

type ApiType =
  | 'anthropic-messages'
  | 'openai-completions'
  | 'openai-responses'
  | 'google-generative-ai'
  | 'ollama'
  | 'bedrock-converse-stream'
```

### Model 相关

```typescript
// 创建/更新模型
interface ModelCreate {
  model_id: string          // 模型标识，如 "claude-sonnet-4-20250514"
  display_name: string
  description?: string
  reasoning?: boolean       // 默认 false
  input_modalities?: string[] // 默认 ["text"]
  output_modalities?: string[] // 默认 ["text"]
  context_window?: number
  max_tokens?: number
  cost_input?: number       // $/1M tokens
  cost_output?: number
  cost_cache_read?: number
  cost_cache_write?: number
  enabled?: boolean         // 默认 true
  sort_order?: number       // 默认 0
  config?: Record<string, any>
}

// 模型响应（含供应商信息）
interface ModelResponse {
  id: string
  provider_id: string
  provider: { id: string; name: string; display_name: string }
  model_id: string
  display_name: string
  description: string | null
  full_name: string         // 计算字段: "{provider.name}/{model_id}"
  reasoning: boolean
  input_modalities: string[]
  output_modalities: string[]
  context_window: number | null
  max_tokens: number | null
  cost_input: number | null
  cost_output: number | null
  cost_cache_read: number | null
  cost_cache_write: number | null
  enabled: boolean
  sort_order: number
  config: Record<string, any>
  created_at: string
  updated_at: string
}
```

### InstanceModel 相关

```typescript
// 批量设置请求
interface InstanceModelsSet {
  models: {
    model_id: string        // models 表的 UUID
    is_default: boolean
    api_key?: string | null  // 实例级覆盖
    config?: Record<string, any>
  }[]
}

// 实例模型列表响应
interface InstanceModelResponse {
  id: string
  model: ModelResponse      // 嵌套完整模型信息
  is_default: boolean
  has_api_key: boolean      // 是否有实例级 Key
  config: Record<string, any>
  sort_order: number
}
```

### 模型测试相关

```typescript
// 供应商连通性预检（未保存时）
interface ProviderTestConnectionRequest {
  api_type: string
  base_url: string
  api_key: string
}

// 模型单点预检（未保存时）
interface ModelTestCompletionRequest {
  provider_id?: string | null  // 已保存的供应商 UUID（与下方三字段二选一）
  api_type?: string
  base_url?: string
  api_key?: string
  model_id: string             // 模型标识符
}

// 测试结果
interface TestResult {
  success: boolean
  latency_ms: number
  first_token_ms: number | null
  message: string
  response_preview: string | null  // 成功时返回模型输出的前 100 字符
  error: { code: string; detail: string } | null
  tested_at: string
}
```

### Playground 相关

```typescript
// 创建 Playground 会话
interface PlaygroundSessionCreate {
  model_id: string            // models 表 UUID
  title?: string
  params?: {
    system_prompt?: string
    temperature?: number      // 默认 0.7
    max_tokens?: number       // 默认 4096
    top_p?: number            // 默认 1.0
  }
}

// 会话响应
interface PlaygroundSessionResponse {
  id: string
  user_id: string
  model: ModelResponse        // 嵌套模型信息
  title: string | null
  params: Record<string, any>
  message_count: number
  created_at: string
  updated_at: string
}

// 发送消息
interface PlaygroundSendRequest {
  message: string
  params_override?: {         // 本次请求临时覆盖参数
    temperature?: number
    max_tokens?: number
    top_p?: number
  }
}

// Playground 消息响应
interface PlaygroundMessageResponse {
  id: string
  session_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  token_input: number | null
  token_output: number | null
  latency_ms: number | null
  first_token_ms: number | null
  error: string | null
  created_at: string
}

// SSE 事件
type PlaygroundSSEEvent =
  | { event: 'playground.token'; data: { delta: string; session_id: string } }
  | { event: 'playground.message'; data: PlaygroundMessageResponse }
  | { event: 'playground.error'; data: { session_id: string; error: string; code: string } }
```

---

## 非功能需求

1. **安全**：API Key 使用 `encrypt_credential()` 加密存储，API 响应中不返回明文 Key；LLM 适配层调用时解密，不落日志
2. **性能**：模型列表接口支持缓存（模型元数据变更频率低）；LLM 适配层使用 httpx 连接池复用
3. **向后兼容**：旧版 OpenClaw 实例在迁移前后行为不变
4. **超时控制**：API 单点测试超时 15s，Playground 聊天超时 120s，SSE keepalive 25s
5. **审计**：供应商和模型的增删改记录操作日志
6. **速率限制**：单点测试接口限流（每用户每分钟 10 次），防止滥用供应商 API 配额

---

## 后续扩展（不在本期范围）

- 模型健康监控：定期探测供应商可用性，自动标记不可用模型
- 自动 fallback：实例运行时主模型失败自动切换备用模型（需 OpenClaw 侧支持）
- 用量成本核算：结合 `token_usages` 表和模型费用信息，按实例/组织维度统计成本
- 模型版本管理：跟踪模型版本变更、弃用通知
- Playground 对比模式：并排两个模型同时对话，直观对比输出质量和性能
- Playground 预设 prompt 库：保存常用测试 prompt 模板，一键复用

---

## 实现总结（Phase 9 完成状态）

> 最后更新：2026-03-04（含后续建议全量实现）

### 已完成任务

#### 后端（soulstore-core）

| 任务 | 状态 | 实现文件 |
|------|------|----------|
| B1 SQLAlchemy 模型 | ✅ 完成 | `app/models/model_provider.py`（ModelProvider / Model / InstanceModel）<br>`app/models/model_test.py`（ModelTestSession / ModelTestMessage）<br>`app/models/model_health.py`（ModelProviderHealthLog / SystemPromptTemplate）|
| B2 Alembic 迁移 013 | ✅ 完成 | `alembic/versions/013_model_management.py`<br>建 5 张表 + 4 个内置供应商 + 8 个内置模型 + 历史实例迁移 |
| B2+ Alembic 迁移 014 | ✅ 完成 | `alembic/versions/014_model_enhancements.py`<br>`model_provider_health_logs` + `system_prompt_templates` + `cost_usd` 列 + `last_check_at/ok` 列 |
| B3 供应商 CRUD 服务 + API | ✅ 完成 | `app/services/model_provider_service.py`<br>`app/api/model_providers.py` |
| B4 模型 CRUD 服务 + API | ✅ 完成 | `app/services/model_service.py`<br>`app/api/models.py` |
| B5 实例模型关联 API | ✅ 完成 | `PUT/GET /api/v1/models/instances/{id}/models`<br>整体替换语义，含嵌套模型信息响应 |
| B6 改造 openclaw.json 生成 | ✅ 完成 | `deploy_service.generate_openclaw_config()` 支持 `instance_models` 参数<br>多 provider 多 model 格式；fallback 到旧逻辑（向后兼容） |
| B7 改造 OpenClaw 创建接口 | ✅ 完成 | 前端创建流程改为多模型选择并在创建后调用关联 API |
| B8 LLMAdapter 适配层 | ✅ 完成 | `app/services/llm_adapter.py`<br>支持 OpenAI Chat Completions / OpenAI Responses / Anthropic / Google / Ollama 五种协议<br>连通性测试 + 流式聊天 |
| B9 供应商/模型连通性测试 API | ✅ 完成 | `POST /model-providers/{id}/test`<br>`POST /model-providers/test-connection`<br>`POST /models/{id}/test`<br>`POST /models/test-completion` |
| B10 Playground 数据模型 | ✅ 完成 | `model_test_sessions` + `model_test_messages`（含 `cost_usd` 列） |
| B11 Playground 会话 CRUD + 发送消息 | ✅ 完成 | `app/services/playground_service.py`<br>`app/api/playground.py`（含 cost_usd 自动计算） |
| B12 Playground SSE 流式推送 | ✅ 完成 | `app/services/playground_sse.py`<br>基于 asyncio.Queue per-session 队列，25s keepalive |
| B13 权限控制 | ✅ 完成 | 模型管理 CRUD 限 admin/superadmin；模型列表 + Playground 所有登录用户可用 |
| B14 供应商健康监控 | ✅ 完成 | `app/services/health_monitor_service.py`<br>`app/api/health_monitor.py`<br>`POST /model-providers/{id}/probe`<br>`GET /model-providers/{id}/health-logs`<br>`POST /model-providers/probe-all` |
| B15 System Prompt 模板库 | ✅ 完成 | `app/services/system_prompt_service.py`<br>`app/api/system_prompts.py`<br>全量 CRUD `/api/v1/system-prompt-templates` |
| B16 单元测试 | ✅ 完成 | `tests/test_phase9.py`，**47 用例全部通过** |

#### 前端（soul-ui）

| 任务 | 状态 | 实现文件 |
|------|------|----------|
| F1 供应商管理页 | ✅ 完成 | `src/views/settings/ModelProviderListView.vue`<br>CRUD + 健康状态图标 + 单点探测 + 批量探测按钮 |
| F2 模型目录管理页 | ✅ 完成 | `src/views/settings/ModelListView.vue`<br>按供应商分组 + CRUD + 多维过滤（reasoning / modality / provider / 搜索） |
| F3 实例创建 Step 2 改造 | ✅ 完成 | `src/views/openclaw/OpenClawCreateView.vue`<br>多选 + Radio 默认模型 + 实例级 API Key 输入 |
| F4 实例详情模型配置 Tab | ✅ 完成 | `src/views/openclaw/OpenClawDetailView.vue`<br>新增「模型配置」Tab：展示 / 添加 / 移除 / 设为默认 |
| F5 API 客户端 + TypeScript 类型 | ✅ 完成 | `src/api/modelProviders.ts` / `models.ts` / `playground.ts`<br>`src/api/healthMonitor.ts` / `systemPrompts.ts`<br>`src/types/index.ts`（含所有新增类型） |
| F6 Playground 页面 | ✅ 完成 | `src/views/playground/PlaygroundView.vue`<br>左右分栏、会话列表、参数面板、SSE 流式打字 |
| F7 Playground 增强 | ✅ 完成 | 导出 MD、费用展示（cost_usd）、System Prompt 模板下拉、对比模式（双栏并排） |

### 偏差 / 未完成项

| 编号 | 描述 | 影响 |
|------|------|------|
| Bedrock | LLMAdapter 未实现 `bedrock-converse-stream`（AWS Bedrock）协议 | AWS Bedrock 供应商可配置但无法连通测试；需 `aioboto3` 依赖 + Sig V4 认证，复杂度高，延后处理 |

---

## 后续建议

> ✅ 标注「已实现」的建议均已在本期 Phase 9 完成开发。

### 优先级 P0（核心功能补齐）

#### ✅ 建议 1：完成 `generate_openclaw_config()` 多模型改造（已实现）

**背景**：`deploy_service.py` 的 `generate_openclaw_config()` 目前仍读取 `openclaw_instances.model_provider` 和 `model_name` 旧字段，未从 `instance_models` 多 provider 读取。

**改造要点**：
```python
# 伪代码
async def generate_openclaw_config(instance):
    # 1. 读 instance_models，按 provider 分组
    im_list = await model_svc.get_instance_models(db, instance.id)
    providers_map = {}  # provider_name -> {apiKey, baseUrl, api, models[]}
    default_model_full_name = None

    for im in im_list:
        model = im.model
        provider = model.provider
        # API Key 优先级：instance_level > provider_level
        api_key = decrypt_if_set(im.api_key_encrypted) or decrypt_if_set(provider.api_key_encrypted)
        ...
        if im.is_default:
            default_model_full_name = f"{provider.name}/{model.model_id}"

    # 2. 向后兼容：若 instance_models 为空，fallback 到旧字段
    if not im_list:
        return _legacy_generate(instance)
    ...
```

**兼容策略**：`instance_models` 为空时 fallback 到旧逻辑，迁移脚本已为存量实例创建关联记录，因此升级后旧实例自动使用新逻辑。

---

#### ✅ 建议 2：实例详情模型配置 Tab（F4）（已实现）

**背景**：当前用户创建实例后若需修改模型配置（增删模型、切换默认、更新 API Key），只能通过 API 操作，体验差。

**建议实现**：在 `OpenClawDetailView.vue` 增加「模型配置」Tab：
- 展示当前关联模型列表（含 is_default、has_api_key 状态）
- 支持「添加模型」（从模型目录多选）、「移除」、「设为默认」、「编辑实例级 API Key」
- 保存时调用 `PUT /api/v1/models/instances/{id}/models`
- 提示「配置已变更，是否重新生成 openclaw.json？」

---

### 优先级 P1（体验完善）

#### ✅ 建议 3：Playground 对话导出（已实现）

**背景**：用户在 Playground 测试完一段对话后，希望保存对话内容（用于 prompt 调优记录、分享给同事）。

**建议实现**：
- 「导出」按钮 → 生成 Markdown 格式对话记录（含 system prompt、参数快照、每条消息及性能指标）
- 可选：导出为 JSON（方便程序化处理）

---

#### ✅ 建议 4：Playground System Prompt 模板库（已实现）

**背景**：反复测试不同模型时，经常需要输入相同的 System Prompt（如"你是一个代码助手"）。

**建议实现**：
- 在 Playground 参数面板中增加「System Prompt 模板」下拉，从预设列表快速填入
- 管理员可在设置中维护 System Prompt 模板库
- 数据库新增 `system_prompt_templates` 表（`id, name, content, created_by`）

---

#### ✅ 建议 5：模型搜索与过滤增强（已实现）

**背景**：随着接入模型增多，模型目录页需要更强的过滤和对比能力。

**建议实现**：
- 模型目录页增加多维过滤：按 `reasoning`、`input_modalities`、`context_window` 范围筛选
- 增加「模型对比」视图：选 2-3 个模型并排展示所有字段差异（类似价格比较表）

---

### 优先级 P2（平台能力扩展）

#### ✅ 建议 6：模型健康监控（已实现）

**背景**：供应商 API 可用性随时变化（维护窗口、限流、网络抖动），需要主动监控。

**建议实现**：
- 后台定时任务（每 15 分钟）对所有启用供应商执行连通性探测
- 结果存入 `model_provider_health_logs` 表（`provider_id, checked_at, latency_ms, success, error`）
- 供应商管理列表展示「可用性」小图标（近 24h 探测状态）
- 不可用超过阈值时发告警通知（邮件 / Webhook）

---

#### ✅ 建议 7：用量成本核算（已实现）

**背景**：每条 Playground 消息已记录 `token_input / token_output`，结合模型 `cost_input / cost_output` 可计算费用。

**建议实现**：
- 在 `model_test_messages` 写入时计算 `cost_usd`（`token_input * cost_input / 1M + token_output * cost_output / 1M`）
- Playground 会话详情显示本次会话累计费用
- 管理员仪表板增加「模型费用统计」卡片：按用户/模型/时间维度汇总

---

#### ⚠️ 建议 8：LLMAdapter 补全协议（部分实现）

**背景**：当前 `LLMAdapter` 未实现 `bedrock-converse-stream`（AWS Bedrock）和 `openai-responses`（OpenAI Responses API）两种协议。

**已完成**：`openai-responses` 协议（端点 `POST {base_url}/responses`，SSE 流式解析）已在 `llm_adapter.py` 中实现。

**待实现**：`bedrock-converse-stream`（AWS Bedrock）协议：
- 使用 `aioboto3` 调用 `bedrock-runtime.converse_stream()`
- AWS Signature V4 认证（access_key + secret_key + region）
- `api_key_encrypted` 字段改存 JSON：`{"access_key": "...", "secret_key": "...", "region": "us-east-1"}`

---

#### ✅ 建议 9：Playground 对比模式（已实现）

**背景**：想直观对比不同模型在相同 prompt 下的输出质量、速度、token 消耗。

**建议实现**：
- 在 Playground 顶部增加「对比模式」Toggle
- 开启后界面分左右两栏，各自选一个模型和会话
- 发送消息时同时向两个模型发请求，并排展示输出
- 底部显示两个模型的性能指标对比（耗时、tokens、费用）

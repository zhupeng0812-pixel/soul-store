# OpenClaw 模型协议说明

> 对应 Phase 9 模型管理中的 `api_type` 枚举，用于 `openclaw.json` 的 `models.providers[].api` 字段，指定该供应商使用哪种 API 与模型通信。

---

## 协议一览

| 值 | 说明 |
| --- | --- |
| `anthropic-messages` | Anthropic Messages API |
| `openai-completions` | OpenAI Chat Completions（兼容协议，大多数供应商适用） |
| `openai-responses` | OpenAI Responses API |
| `google-generative-ai` | Google Generative AI |
| `ollama` | Ollama 本地部署 |
| `bedrock-converse-stream` | AWS Bedrock |

---

## 各协议简介

### 1. `anthropic-messages` — Anthropic Messages API

- **来源**：Anthropic 官方的对话 API（Messages API）。
- **特点**：消息格式为 `messages` 数组，支持 system / user / assistant；流式用 SSE；有 max_tokens、temperature 等参数；部分模型支持 extended thinking。
- **典型用途**：Claude 系列；国内如 Kimi、Minimax 等若兼容该格式也可用此协议。
- **与其它协议**：请求/响应结构与 OpenAI Chat Completions 不同，不能混用；流式与状态管理方式也自成一套。

---

### 2. `openai-completions` — OpenAI Chat Completions（兼容协议）

- **来源**：OpenAI 的 Chat Completions API（`/v1/chat/completions`），业界事实标准。
- **特点**：`messages` 数组、role（system/user/assistant）、流式用 SSE；每次请求需自己维护并传入完整对话历史；单次请求返回一条 assistant 消息。
- **典型用途**：OpenAI、DeepSeek、阶跃（StepFun）、Moonshot、通义等大量兼容该协议的厂商；自定义供应商在 `deploy_service` 里默认也是 `openai-completions`。
- **与其它协议**：和 `openai-responses` 是两代 API，见下。

---

### 3. `openai-responses` — OpenAI Responses API

- **来源**：OpenAI 在 2025 年推出的新一代 API，面向 agent/多轮推理与工具调用。
- **特点**：服务端可维护会话状态（如 `store: true`、`previous_response_id`），不必每次传全量历史；保留推理过程，利于缓存与连续推理；一次响应可包含多种类型（文本、tool calls、结构化输出等），更适合 agent 工作流。
- **典型用途**：新项目、强依赖工具调用与多轮推理时推荐；OpenClaw 用它可以更好利用服务端状态与推理链。
- **与 `openai-completions` 的差异**：
  - **Completions**：无状态、每次带全量 messages、单条消息输出、推理不跨轮保留。
  - **Responses**：有状态、可引用前一轮 response、多态输出、推理可延续，更适合 agent。

---

### 4. `google-generative-ai` — Google Generative AI

- **来源**：Google Gemini 的 Generative AI API（如 `generativelanguage.googleapis.com/v1beta`）。
- **特点**：自己的模型名与资源路径（如 `models/gemini-1.5-pro`）、content 结构（parts、role）、流式与安全/用量配置方式与 OpenAI/Anthropic 不同。
- **典型用途**：仅用于 Google/Gemini 官方或完全兼容该 API 的端点。
- **与其它协议**：URL 路径、请求体、角色与 part 结构都不同，不能与 OpenAI/Anthropic 混用。

---

### 5. `ollama` — Ollama 本地部署

- **来源**：Ollama 本地推理（通常 `http://localhost:11434` 或自建）。
- **特点**：本地/内网、无需 API Key 或自配；模型名即本地 pull 的 name（如 `llama3`）；流式与简单 chat 接口。
- **典型用途**：开发、内网、离线或成本敏感场景。
- **与其它协议**：无云端鉴权、baseUrl 多为本机或内网，协议格式也与其他云厂商不同。

---

### 6. `bedrock-converse-stream` — AWS Bedrock

- **来源**：AWS Bedrock 的 Converse API（流式）。
- **特点**：与 AWS 账号、Region、IAM 集成；Converse 是 Bedrock 的统一对话/流式接口，支持多模型（Claude、Llama、Titan 等）。
- **典型用途**：已在 AWS 上的企业、需要 VPC/私有化或合规的场景。
- **与其它协议**：鉴权用 IAM/STS，请求路径与 body 结构都是 Bedrock 自有格式。

---

## 差异对比表

| 维度 | anthropic-messages | openai-completions | openai-responses | google-generative-ai | ollama | bedrock-converse-stream |
| --- | --- | --- | --- | --- | --- | --- |
| **主要厂商** | Anthropic、Kimi 等 | OpenAI、DeepSeek、阶跃等 | OpenAI 新接口 | Google Gemini | 本地 | AWS Bedrock |
| **会话状态** | 客户端 | 客户端（每次全量） | 可服务端 | 客户端 | 客户端 | 客户端 |
| **适用场景** | Claude 系 / 兼容厂 | 通用兼容协议 | Agent/工具/推理 | Gemini 专用 | 本地/内网 | 企业 AWS 环境 |
| **鉴权** | API Key | API Key | API Key | API Key | 多无 | IAM / 角色 |
| **在 Soul-Store 中的角色** | 内置 anthropic + 兼容厂商 | 默认自定义供应商协议、内置 openai/deepseek | 新 agent 能力 | 内置 google | 自建/本地 | 企业部署选项 |

---

## 选型建议

- **大多数第三方/国产模型**：用 `openai-completions`（兼容 Chat Completions 的厂商最多）。
- **Claude 或 Kimi 等 Messages 兼容**：用 `anthropic-messages`。
- **需要更强 agent/推理链**：优先考虑 `openai-responses`（若供应商已支持）。
- **仅 Google Gemini**：用 `google-generative-ai`。
- **本地/内网**：用 `ollama`。
- **企业上云在 AWS**：用 `bedrock-converse-stream`。

---

## 参考

- 数据模型与枚举定义：`docs/archives/requirements/legacy-phase-9-model-management-requirement.md`（M1. model_providers 表，api_type 枚举）
- 默认协议与内置供应商：`soulstore-core/app/services/deploy_service.py`（`DEFAULT_CUSTOM_API`、`BUILTIN_PROVIDERS`）

---
id: sec-014-s2
title: 平台网关多模态能力评估（文字 / 图片 / 语音）
type: technical-note
status: active
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
parent: sec-014
related_docs:
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
---

# 平台网关多模态能力评估（文字 / 图片 / 语音）

## 1. 评估范围

本评估面向已经决策的 `Core + LiteLLM Python SDK / Router` 方案，重点回答三个问题：

1. `LiteLLM + 上游 provider` 在文字、图片、语音上的官方能力边界是什么。
2. SoulStore 的 `Core Gateway` 作为统一平台网关，哪些能力适合纳入 `sec-014` 主线。
3. 当前仓库代码实际已经支持到什么程度，哪些仍只是模型目录元数据，而非真实产品能力。

本评估明确区分三层口径：

1. `上游能力`：LiteLLM 与 provider 官方已经支持。
2. `平台可落地能力`：按 `Core + LiteLLM SDK` 重构后可在 SoulStore Gateway 内承接。
3. `当前仓库现状`：当前主干代码真实可用能力。

## 2. 执行摘要

结论先收敛如下：

1. `文字模型` 已经是最成熟、最适合率先收敛到平台网关的能力，技术风险最低。
2. `图片理解` 适合作为第一批多模态扩展能力，但前提是平台网关本身支持 OpenAI-compatible 的结构化图片输入，而不是只支持纯文本请求体。
3. `图片生成` 可以纳入平台网关，但需要新增专门的图片端点、文件存储与返回格式治理，不能只沿用当前 text chat 口径。
4. `语音转写 / 语音理解 / TTS` 官方生态已具备可行性，但会立刻触发文件上传、音频流传输、非 token 计费与更复杂的审计模型，不建议和纯文本网关一期混做。
5. `实时语音 / 语音对话 / 语音视频 Live API` 不适合并入当前 `HTTP + SSE` 型网关 MVP，建议单列后续主题。
6. 当前仓库需要分两条链路看：`OpenClaw` 聊天链路已经可以携带附件元数据交给实例自行处理；但 `Core` 侧统一平台网关与 `llm_adapter` 主线仍是文字型调用，尚未实现 OpenAI-compatible 的多模态网关闭环。

## 3. 当前仓库现实边界

当前仓库对“多模态”的支持，需要区分 `OpenClaw 实例运行时` 与 `Core 平台网关`：

1. `soulstore-core/app/api/chat.py` 会把附件元数据一并发给 `OpenClaw` 实例；这说明现有 SoulStore 聊天产品链路并不是“只有文本，没有附件”，OpenClaw 仍可基于上传文件做自身的多模态调用。
2. 但 `soulstore-core/app/services/llm_adapter.py` 当前只实现了文字型调用与文字流式输出，主路径仍围绕 `chat/completions`、`responses`、`messages`、`generateContent` 的文本输入输出展开；这才是 `Core` 侧统一平台网关尚未支持图片理解的直接证据。
3. `soulstore-core/app/api/playground.py` 的 `PlaygroundSendRequest` 只有 `message: str`，没有图片、音频或多段 content 结构，因此 playground 当前也是纯文本。
4. `soulstore-core/app/models/token_usage.py` 的正式账本字段围绕 `prompt_tokens / completion_tokens / total_tokens / charged_tokens`，还没有 `audio_seconds`、`image_count`、`character_count`、`billed_unit_type` 这类多模态计费字段。
5. `soulstore-core/app/schemas/model.py` 和相关模型目录接口，已经有 `input_modalities / output_modalities`，说明元数据层为多模态留了口，但平台网关运行时和结算层尚未跟上。

因此，当前主干代码更准确的表述应为：“`OpenClaw 运行时可基于附件实现多模态能力，但 Core 统一平台网关本身仍是文本优先，尚未实现 OpenAI-compatible 的图片/语音请求闭环`”。

## 4. 能力矩阵

| 能力 | LiteLLM / 上游官方能力 | `Core + LiteLLM SDK` 平台落地可行性 | 当前仓库现状 | 结论 |
| --- | --- | --- | --- | --- |
| 文字聊天 / 推理 | 高 | 高 | 已支持 | `sec-014` 第一优先级，直接纳入主路径 |
| 文字 embeddings | 高 | 高 | 当前仓库未形成平台网关统一入口 | 适合与文字网关一期一起收敛 |
| 图片理解（text + image -> text） | 高 | 中高 | OpenClaw 运行时可行，但 Core 平台网关未实现 | 推荐作为第一批多模态扩展 |
| 图片生成（text -> image） | 中高 | 中 | 未支持 | 可做，但需要独立端点与文件治理 |
| 语音转写（audio -> text） | 高 | 中 | 未支持 | 可做，但建议晚于图片理解 |
| TTS（text -> audio） | 中高 | 中 | 未支持 | 可做，但需音频二进制返回与非 token 计费 |
| 实时语音 / 双向语音会话 | 中高 | 低 | 未支持 | 不建议纳入 `sec-014` 第一批 |

## 5. 分能力详细评估

### 5.1 文字模型

这是当前最适合平台网关先统一的部分。

理由：

1. LiteLLM 官方主路径已经围绕 OpenAI-compatible 形式统一多 provider 的文本调用。
2. 当前 SoulStore 已有模型目录、provider 配置、token 治理和聊天/playground 等文本产品面。
3. 文字模型的 usage 口径天然适合沿用 token-based settlement。

对平台网关的建议：

1. 一期固定支持 `models / chat / responses / embeddings`。
2. `Core` 负责 `client key`、发布模型名、权限、配额和正式账本。
3. LiteLLM 只负责 provider 协议适配与上游转发。

### 5.2 图片理解

这是第一批最值得做的多模态扩展，但要把“OpenClaw 已能处理附件”与“Core 平台网关已支持 OpenAI-compatible 图片输入”明确区分开。

上游与方案层面可行的原因：

1. OpenAI、Anthropic、Vertex Gemini 都已公开支持图片输入理解。
2. LiteLLM 官方文档已经把 `responses`、`chat/completions` 之外的图像能力纳入统一适配范围。

平台网关要补的关键点：

1. `Core Gateway` 需要支持 OpenAI-compatible 的结构化 content 数组，而不是只接受纯字符串。
2. `OpenClaw`、playground、外部 SDK 接入时，图片要以 `image_url / input_image / file reference / base64` 这类形式真实透传给平台网关。
3. 权限模型要明确哪些 `published model` 支持 image input。
4. 审计与账本要保留附件元数据和上游原始 usage payload。

当前主要缺口：

1. 当前可确认的 `Core` 统一调用主线仍是 `llm_adapter` 的文本型接口，没有实现 OpenAI-compatible 的图片输入 payload 透传。
2. 当前 playground 和统一账本仍围绕文本/Token 口径设计，没有形成平台级图片理解闭环。

结论：

1. `图片理解` 应纳入 `sec-014` 的第一批多模态路线。
2. 对托管 `OpenClaw` 而言，核心不是再证明实例能不能看图，而是让平台网关 API 本身与 OpenAI 一致，能接收图片并完成上游调用。

专项设计见 [docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md](docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md)。

### 5.3 图片生成

图片生成在平台治理上有价值，但它不是纯文字 chat 的附属能力，需要独立设计。

平台需要新增的能力：

1. 图片生成端点或统一 responses 包装策略。
2. 图片返回格式治理：`url / b64_json / 平台对象存储引用` 三种模式至少择一。
3. 图片生成结果的审计、缓存、TTL、访问控制。
4. 计费与限额不能只按 token，需要考虑 `图片张数 / 尺寸 / 质量档位 / 上游实际 usage`。

结论：

1. 图片生成可由 LiteLLM 与部分 provider 承接。
2. 但它适合放在 `文本 + 图片理解` 之后，作为第二阶段扩展。

### 5.4 语音转写与语音理解

语音部分要拆开看：

1. `audio -> text` 的转写
2. `audio + text -> text` 的多模态理解
3. `text -> audio` 的语音合成

其中最值得先做的是 `audio -> text`。

平台要补的关键点：

1. 网关要支持文件上传、multipart 或平台文件引用，而不仅是 JSON 文本体。
2. 账本不能再只记录 token，需要记录音频时长、字节数、采样格式或上游原始计费载荷。
3. 限额模型要支持按 `seconds / minutes / requests / mixed usage` 计费。
4. 前端与实例侧要明确“先上传文件，再引用文件发起转写”，还是“直接流式上传音频”。

结论：

1. `语音转写` 有明确业务价值，可以纳入平台网关，但应晚于图片理解。
2. 不建议把语音能力直接塞进当前 token-only 账本中，而不扩展 settlement 结构。

### 5.5 TTS 与实时语音

`text -> audio` 与 `speech-to-speech / realtime` 是技术复杂度最高的部分。

原因：

1. 返回值从文本变成音频二进制流或音频文件引用。
2. 很多实时语音能力依赖 WebSocket / WebRTC / Live Session，而不是简单的 HTTP request-response。
3. 它们更依赖 session 状态、低延迟、长连接与中途事件。

结论：

1. `TTS` 可以作为后续批次能力，但要单独设计端点、对象存储和计费模型。
2. `实时语音` 不应纳入 `sec-014` 第一批或通用 HTTP 网关 MVP，应作为独立主题评估。

## 6. 账本与计费模型影响

如果平台网关要真正支持多模态，正式账本不能继续只等价于 token 账本。

建议把正式 usage 模型扩成“`vendor usage payload + 平台归一化结算字段`”双层结构，至少预留：

1. `usage_unit_type`：`tokens / images / audio_seconds / characters / mixed`
2. `input_units`
3. `output_units`
4. `image_count`
5. `audio_seconds`
6. `character_count`
7. `vendor_usage_payload`
8. `media_metadata`

建议口径：

1. `文字聊天 / 图片理解` 可以继续以 token 为主。
2. `图片生成` 不能只看 token，应至少支持按图片张数与规格维度结算。
3. `语音转写 / TTS` 应支持时长、字符数或 provider 原生 usage 结构。

## 7. 推荐落地顺序

建议按以下顺序推进，而不是一开始把所有多模态全并入一期：

1. `Phase A`：文字模型统一网关化，固定 `models / chat / responses / embeddings`
2. `Phase B`：图片理解，贯通附件传输、结构化 content、权限、账本
3. `Phase C`：图片生成，补图片端点、存储和返回格式治理
4. `Phase D`：语音转写与语音理解
5. `Phase E`：TTS
6. `Phase F`：实时语音 / Live API / 双向音视频

这个顺序的核心原因是：

1. 每往后一步，返回体类型、会话复杂度与计费复杂度都会明显上升。
2. 如果一开始把语音、图片生成、实时会话全塞到一期，`sec-014` 很容易从“统一网关治理”偏离成“全模态媒体平台”。

## 8. 对 `sec-014` 的直接结论

对当前主题，建议明确以下决策：

1. `sec-014` 第一批正式范围固定为：`文字 + embeddings + 图片理解预留`
2. `图片理解` 作为第一批多模态扩展，要求平台网关 API 本身支持 OpenAI-compatible 图片输入，并能被 `OpenClaw`、playground、外部应用统一复用
3. `图片生成` 与 `语音` 不阻塞平台网关一期上线，但必须在数据模型与账本层提前留口
4. `实时语音` 不纳入当前主题承诺范围

## 9. 官方资料

本次评估主要依据以下官方资料：

1. LiteLLM 文档总览：<https://docs.litellm.ai/docs/>
2. LiteLLM Image Generation：<https://docs.litellm.ai/docs/completion/image_generation>
3. LiteLLM Audio Transcription：<https://docs.litellm.ai/docs/completion/audio_transcription>
4. OpenAI Models：<https://platform.openai.com/docs/models>
5. OpenAI Image Generation：<https://platform.openai.com/docs/guides/image-generation?image-generation-model=gpt-image-1>
6. OpenAI Audio And Speech Quickstart：<https://platform.openai.com/docs/quickstart?audio-and-speech=audio>
7. Anthropic Vision：<https://docs.anthropic.com/en/docs/build-with-claude/vision>
8. Vertex AI Multimodal Prompt Design：<https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/design-multimodal-prompts>
9. Vertex AI Live API：<https://cloud.google.com/vertex-ai/generative-ai/docs/live-api>
10. DeepSeek Quick Start：<https://api-docs.deepseek.com/>

说明：

1. 本次已验证 OpenAI / Anthropic / Vertex / LiteLLM 的公开多模态资料较完整。
2. 对 DeepSeek，本次在官方公开文档中主要验证到文本型 API；未把它纳入本轮图片/语音能力主支撑。

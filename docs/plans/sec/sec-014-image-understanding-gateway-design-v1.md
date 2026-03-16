---
id: sec-014-s3
title: 平台网关图片理解支持专项设计
type: technical-note
status: active
track: sec
owner: damon
created: 2026-03-15
updated: 2026-03-15
parent: sec-014
related_docs:
  - docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md
  - docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md
  - docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md
---

# 平台网关图片理解支持专项设计

## 1. 目标

本专项只解决一件事：

1. 让 `Core` 提供的统一 LLM Gateway API，在图片理解场景下也保持 OpenAI-compatible。
2. 让托管 `OpenClaw`、平台内部 playground、以及用户自建应用，都能通过同一套平台网关契约发送图片并调用支持 image input 的模型。

本专项不解决：

1. 图片生成
2. 语音转写 / TTS
3. 实时语音 / Live API
4. 视频理解

## 2. 设计原则

先固定以下原则：

1. 平台网关对外契约优先遵循 OpenAI 兼容格式，不新增只给平台自己用的自定义图片字段。
2. `OpenClaw` 的图片能力与平台网关能力要分层：实例侧可以继续按自身方式处理附件，但只要走平台网关模式，最终发给 `Core` 的请求必须收敛到统一 OpenAI-compatible 结构。
3. 平台网关对“是否允许看图”的治理仍由 `Core` 决定，不能只因为上游模型支持 vision 就默认放开。
4. 图片理解的一期返回值仍以文本为主，不把图片输出、媒体文件下发和对象存储治理混入本阶段。

## 3. 一期范围

一期明确纳入以下能力：

1. `POST /v1/chat/completions` 支持图片输入理解
2. `POST /v1/responses` 支持图片输入理解
3. 模型发布配置支持标记和筛选 `input_modalities` 包含 `image` 的模型
4. 正式 usage 账本保留图片相关元数据与上游原始 usage
5. `OpenClaw` 平台网关模式可通过已发布的 vision 模型完成图片理解

一期明确不纳入：

1. `POST /v1/images/*`
2. `POST /v1/audio/*`
3. `POST /v1/files` 的完整 OpenAI 文件生态兼容
4. 视频、PDF、多页文档、多图批处理优化

## 4. 对外 API 契约

### 4.1 Chat Completions

平台网关应支持 OpenAI-compatible 的多段 `content` 结构，例如：

```json
{
  "model": "dashscope/qwen3.5-plus",
  "messages": [
    {
      "role": "user",
      "content": [
        { "type": "text", "text": "这张图里有什么？" },
        {
          "type": "image_url",
          "image_url": {
            "url": "https://example.com/cat.png"
          }
        }
      ]
    }
  ]
}
```

一期支持的图片输入来源：

1. `https://...` 外部可访问 URL
2. `data:image/...;base64,...` 内联 data URL
3. 平台内部可解析的受控 URL，例如后续对象存储签名地址

### 4.2 Responses

平台网关应支持 OpenAI-compatible 的 `input[].content[]` 结构，例如：

```json
{
  "model": "dashscope/qwen3.5-plus",
  "input": [
    {
      "role": "user",
      "content": [
        { "type": "input_text", "text": "请描述这张图" },
        {
          "type": "input_image",
          "image_url": "data:image/png;base64,....."
        }
      ]
    }
  ]
}
```

### 4.3 一期不支持的图片输入形式

以下形式一期直接拒绝或延后：

1. 自定义字段如 `attachments: [...]` 直接作为平台网关公开契约
2. 本地文件路径，例如 `/tmp/a.png`、`uploads/x.png`
3. 未经 Core 可访问性验证的实例内私有路径
4. 视频帧、PDF 页图等衍生媒体

## 5. Core 内部归一化模型

虽然对外要保持 OpenAI 兼容，但 `Core` 内部仍应做归一化，以避免 provider 分支散落在 API 层。

建议引入内部结构：

```text
GatewayContentPart
- kind: text | image
- text: str | null
- source_type: url | data_url
- url: str | null
- mime_type: str | null
- size_bytes: int | null
- sha256: str | null
```

处理流程：

1. API 层解析 `chat/completions` 或 `responses` 请求
2. 将 OpenAI-compatible content parts 归一化为 `GatewayContentPart`
3. 根据目标模型能力与 provider 类型做校验
4. 将归一化结果交给 LiteLLM runtime 组装最终 provider 请求

## 6. OpenClaw 平台网关模式接入

这里要明确一个核心边界：

1. `SoulStore chat -> OpenClaw bridge` 可以继续保留现有附件元数据传递方式
2. 但 `OpenClaw -> Core Gateway` 这一跳，必须发 OpenAI-compatible 的图片输入结构

### 6.1 推荐方案

一期推荐 `OpenClaw` 在平台网关模式下采用以下策略：

1. 对本地图片附件读取文件内容
2. 按图片 MIME 编码成 `data:image/...;base64,...`
3. 通过 `chat/completions` 或 `responses` 的标准图片字段发送给 `Core Gateway`

优点：

1. 不需要先建设平台专用文件引用协议
2. 网关公开契约保持纯 OpenAI 兼容
3. 托管 `OpenClaw`、外部应用、playground 最终走的是同一套图片输入格式

限制：

1. base64 会放大请求体积
2. 需要设置单张图片大小限制
3. 不适合后续大文件、多图、长时会话复用

### 6.2 后续增强方案

当图片量或文件体积增大后，再考虑：

1. 平台内部上传接口
2. Core 下发短期签名 URL
3. `OpenClaw` 先上传，再用 URL 形式调用平台网关

这个增强属于二期优化，不阻塞一期 vision 支持。

## 7. Playground 与平台内产品链路

为避免出现“网关支持 vision，但内部产品还是纯文本”的割裂，平台内也要同步调整：

1. playground 请求结构不能继续只保留 `message: str`
2. 需要支持图片上传或图片 URL 输入
3. 平台内上传结果最终也要转换成 OpenAI-compatible 的图片输入结构后再调用网关

建议：

1. playground 一期支持 `图片 URL` 和 `本地上传后转 data URL`
2. Soul UI 聊天页在直连 `OpenClaw` 的链路上可继续保留当前附件体验
3. 当聊天页未来切到“直接经 Core Gateway 调用模型”时，也必须复用同一套图片输入结构

## 8. 模型治理与权限

平台网关支持图片理解后，治理逻辑要补这些约束：

1. 只有 `input_modalities` 包含 `image` 的模型才能接受图片输入
2. `published model` 是否开放图片能力由平台路由发布决定
3. 同一个上游模型即使支持 image，也可在平台侧只开放 text 能力
4. 用户 / key / source_type 的权限校验不能跳过图片能力校验

建议在发布模型配置中新增或显式展示：

1. `supports_text_input`
2. `supports_image_input`
3. `supports_audio_input`

如果不新增专门字段，也至少要以 `input_modalities` 作为正式校验依据，而不只是展示字段。

## 9. 账本与审计

图片理解的一期返回值仍然可能主要是 token usage，但账本中需要补图片侧元数据。

建议新增或预留：

1. `media_metadata`
2. `content_modalities`
3. `image_count`
4. `image_sources`
5. `vendor_usage_payload`

建议记录的图片审计字段：

1. 图片数量
2. MIME 类型
3. 大小区间
4. 来源类型：`remote_url / data_url / internal_signed_url`
5. 是否命中过滤或大小限制

一期不建议把图片原文或完整 base64 直接落正式账本，只记录必要元数据和摘要。

## 10. 校验与限制

平台网关需要增加最基本的安全与成本控制：

1. MIME 白名单：首期建议只开 `image/png`、`image/jpeg`、`image/webp`
2. 单图大小限制：建议配置化，例如 `5MB`
3. 单请求图片数量限制：建议先从 `1~4` 张起步
4. 仅允许 `https://` 或 data URL，不接受任意本地路径
5. 对远程 URL 可增加 HEAD/Content-Type 校验或下载大小限制

## 11. 开发拆分

建议按以下顺序落地：

### A. Gateway API

1. `chat/completions` 解析 `content[]`
2. `responses` 解析 `input[].content[]`
3. 增加图片 part 校验与模型能力校验
4. LiteLLM runtime 支持 vision payload 透传

### B. 模型治理

1. 发布配置展示模型输入模态
2. vision 请求时校验模型是否允许 image input
3. 监控页可筛选图片请求

### C. OpenClaw 接入

1. 平台网关模式下，将本地图片转为 data URL 后调用 Core Gateway
2. 仅对 vision 模型启用图片输入
3. 对超限图片给出实例侧明确错误

### D. Playground

1. 支持 URL 输入图片
2. 支持上传图片并转 data URL
3. 展示 vision 模型可用状态

### E. Usage / 审计

1. 账本记录图片元数据
2. 监控台增加图片请求维度
3. 失败日志区分 `payload_invalid / model_not_vision / image_too_large / upstream_rejected`

## 12. 验收标准

至少通过以下验收：

1. 使用平台 `LLM client key` 调 `POST /v1/chat/completions`，传入 `text + image_url(https)`，vision 模型返回有效文本结果
2. 使用平台 `LLM client key` 调 `POST /v1/chat/completions`，传入 `text + image_url(data URL)`，vision 模型返回有效文本结果
3. 使用平台 `LLM client key` 调 `POST /v1/responses`，传入 `input_text + input_image`，vision 模型返回有效文本结果
4. 对不支持图片输入的已发布模型发图片请求，平台返回明确的 `4xx`，而不是让上游报错后再透传
5. `OpenClaw` 平台网关模式下，给 vision 模型发送带图片的消息，实例能正常得到图片理解结果
6. 监控与账本中可以看到该请求包含图片输入

## 13. 当前建议决策

建议先固定以下实现决策：

1. 平台网关公开契约只接受 OpenAI-compatible 图片输入结构
2. `OpenClaw` 平台网关模式一期使用 `data URL` 方案发送本地图片
3. 平台不在一期公开自定义 `attachments` 网关字段
4. 平台文件上传 / 短链签名 URL 作为后续优化项，不阻塞图片理解首批落地

## 14. 官方资料

1. OpenAI Vision 输入格式与 Models 总览：<https://platform.openai.com/docs/models>
2. OpenAI Images And Vision Guide：<https://platform.openai.com/docs/guides/images>
3. LiteLLM 文档总览：<https://docs.litellm.ai/docs/>
4. LiteLLM Image Generation：<https://docs.litellm.ai/docs/completion/image_generation>
5. Anthropic Vision：<https://docs.anthropic.com/en/docs/build-with-claude/vision>
6. Vertex AI Multimodal Prompt Design：<https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/design-multimodal-prompts>

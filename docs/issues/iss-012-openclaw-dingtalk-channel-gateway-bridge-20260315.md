# ISS-012：OpenClaw 钉钉渠道插件安装链路与本地 Gateway `chatCompletions` 依赖问题

> 状态：**已修复（本地已验证，待发布）**
> 发现日期：2026-03-15
> 修复日期：2026-03-15
> 影响范围：启用钉钉渠道的 OpenClaw 实例、渠道配置面板、OpenClaw 本地 Gateway HTTP 端点
> 关联模块：`deploy_service.py`、`openclaw_config_service.py`、`shell.py`、`OpenClawChannelConfigPanel.vue`

---

## 一、问题描述

在实例 `5780a0f2-d9cf-46f2-a5ea-022620a5383b` 上启用钉钉渠道后，问题分三段暴露：

1. 首次部署时，`ensure-channel-plugins` 阶段报错，无法安装 `dingtalk-connector`
2. 插件安装修复后，实例能启动，但钉钉消息进入后调用 Gateway 返回 `404 Not Found`
3. 渠道配置页只暴露 `client_id / client_secret / session_timeout_ms`，缺少私聊、群聊、异步模式等关键参数

现场关键日志：

```text
install plugin dingtalk-connector failed
```

以及：

```text
[DingTalk][Gateway] 响应 status=404, ok=false, hasBody=true
[DingTalk][Gateway] 错误响应: Not Found
```

---

## 二、根因分析

### 2.1 插件安装时直接加载正式 `openclaw.json`，导致未安装插件先被配置校验卡住

钉钉插件是外部安装型插件，而不是飞书那种 bundled plugin。

旧逻辑在执行：

```text
openclaw plugins install --pin ...
```

之前，会直接让 CLI 读取实例正式 `openclaw.json`。但正式配置里已经包含：

1. `channels.dingtalk-connector`
2. `plugins.allow = ["dingtalk-connector"]`
3. `plugins.entries.dingtalk-connector`

此时插件尚未安装，OpenClaw 会先把配置判成 invalid，从而让安装命令本身都无法正常完成。

### 2.2 旧 npm spec 使用 Git URL，不符合 OpenClaw 插件安装约束

平台旧配置给钉钉插件使用的是 Git URL：

```text
https://github.com/DingTalk-Real-AI/dingtalk-moltbot-connector
```

但当前 OpenClaw 插件安装链路不接受 URL 型 npm spec，更稳定的方式是直接使用 npm 包：

```text
@dingtalk-real-ai/dingtalk-connector
```

### 2.3 钉钉插件的模型调用是“本地 OpenClaw Gateway HTTP bridge”，不是内部 reply pipeline

钉钉插件收到消息后，不像飞书那样直接走 OpenClaw 内部 `dispatchReplyFromConfig()`。

当前 `dingtalk-connector` 的设计是：

1. 钉钉侧通过 Stream WebSocket 把消息送入插件
2. 插件将消息整理成 OpenAI Chat Completions 请求
3. 插件以流式 HTTP 请求本地 OpenClaw Gateway：

```text
POST http://127.0.0.1:18789/v1/chat/completions
```

也就是说，钉钉插件依赖本地 Gateway 的 `chatCompletions` 端点被显式打开。

而 OpenClaw 的该端点默认是关闭的，因此之前会直接返回 `404`。

### 2.4 平台自身 schema / UI 没暴露钉钉插件支持的关键参数

插件本身支持：

1. `dmPolicy`
2. `allowFrom`
3. `groupPolicy`
4. `separateSessionByConversation`
5. `sharedMemoryAcrossConversations`
6. `enableMediaUpload`
7. `systemPrompt`
8. `asyncMode`
9. `ackText`

但平台保存结构与前端表单只支持：

1. `client_id`
2. `client_secret`
3. `session_timeout_ms`

导致大量配置只能手改 `openclaw.json`，无法在平台界面持久化。

---

## 三、飞书与钉钉的实现差异

### 3.1 飞书

飞书渠道是 OpenClaw 官方 bundled plugin，收到消息后走内部 reply pipeline：

1. 组装 `ctxPayload`
2. 调 `createFeishuReplyDispatcher()`
3. 调 `core.channel.reply.dispatchReplyFromConfig()`

因此飞书不依赖 `gateway.http.endpoints.chatCompletions.enabled`。

### 3.2 钉钉

钉钉插件是外部插件，并且作者实现选择了：

1. 入站：DingTalk Stream WebSocket
2. 出站模型调用：本地 OpenClaw Gateway `POST /v1/chat/completions`
3. 回包：读取流式 chunk，并持续更新 AI Card

因此钉钉必须满足两个条件：

1. `dingtalk-connector` 已安装可加载
2. 本地 OpenClaw Gateway 开启 `chatCompletions` 端点

---

## 四、修复方案

### 4.1 为外部渠道插件安装引入 bootstrap config

平台在安装钉钉等外部插件时，先生成一个临时 bootstrap config：

1. 去掉 `channels`
2. 去掉 `plugins`

然后用这个最小配置执行 `plugins install`，避免“配置里引用了未安装插件”导致的死锁。

安装完成后再恢复正式 `openclaw.json`。

### 4.2 钉钉插件改用 npm 包 spec

平台统一改为：

```text
@dingtalk-real-ai/dingtalk-connector
```

不再使用 Git URL。

### 4.3 启用钉钉渠道时自动打开本地 Gateway Chat Completions 端点

在生成 `openclaw.json` 时，只要检测到启用了 `channels.dingtalk-connector`，平台就自动补：

```json
{
  "gateway": {
    "http": {
      "endpoints": {
        "chatCompletions": {
          "enabled": true
        }
      }
    }
  }
}
```

这样钉钉插件请求本地 Gateway 时不再返回 `404`。

### 4.4 补齐平台层钉钉渠道 schema 与 UI

平台现已支持在渠道配置页持久化以下钉钉参数：

1. `dm_policy`
2. `allow_from`
3. `group_policy`
4. `separate_session_by_conversation`
5. `shared_memory_across_conversations`
6. `enable_media_upload`
7. `system_prompt`
8. `async_mode`
9. `ack_text`
10. `session_timeout_ms`

并映射到运行时 `channels.dingtalk-connector.*`。

### 4.5 自动回填 `allowFrom=["*"]`

当前钉钉插件在 `dmPolicy="open"` 下会要求 `allowFrom` 包含 `"*"`。

平台现在会在该模式下自动补齐该值，避免每次启动都出现 `doctor` warning。

---

## 五、这次没有暴露的平台字段

`groupSessionScope` 暂未进入平台配置页。

原因不是平台忽略，而是当前钉钉插件源码虽然会读取该字段，但它的 `configSchema` 尚未正式声明该配置项。平台如果直接写入，存在把 `openclaw.json` 判成 invalid 的风险。

因此当前策略是：

1. 先不在平台 UI 暴露
2. 等插件上游 schema 正式支持后再接入

---

## 六、修改文件

本次修复涉及：

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/services/openclaw_config_service.py`
3. `soulstore-core/app/schemas/shell.py`
4. `soul-ui/src/components/OpenClawChannelConfigPanel.vue`
5. `soul-ui/src/types/index.ts`
6. `soulstore-core/tests/test_openclaw_config_service.py`
7. `soulstore-core/tests/test_openclaw_deploy_baseline.py`

---

## 七、验证结果

### 7.1 自动化验证

已执行：

```bash
cd soulstore-core
.venv/bin/pytest -q tests/test_openclaw_config_service.py tests/test_openclaw_deploy_baseline.py
```

结果：

```text
22 passed
```

并执行：

```bash
cd soul-ui
npm run build
```

前端构建通过。

### 7.2 真实实例验证

针对实例 `5780a0f2-d9cf-46f2-a5ea-022620a5383b`，已完成真实回归：

1. 重部署成功
2. `ensure-channel-plugins` 日志显示：
   - `feishu: bundled`
   - `dingtalk-connector: available`
3. 生成的 `openclaw.json` 已包含：
   - `gateway.http.endpoints.chatCompletions.enabled = true`
4. 实例容器最终进入 `healthy`
5. 日志出现：
   - `钉钉 Stream 客户端已连接`
6. 容器内直打本地 Gateway：

```text
POST http://127.0.0.1:18789/v1/chat/completions
```

返回 `200 OK`

---

## 八、结论

这次钉钉问题不是单点故障，而是三层问题叠加：

1. 外部插件安装链路缺 bootstrap config，导致安装前就被配置校验卡住
2. 插件安装 spec 选型不对，Git URL 不稳定
3. 钉钉插件本身依赖本地 Gateway `chatCompletions` 端点，而平台生成配置没有自动开启

同时，平台之前对钉钉的配置抽象过窄，导致大量插件原生能力无法在 UI 中使用。

修复后，平台对钉钉的支持口径已经清晰：

1. 钉钉是外部安装型插件
2. 消息收取走 DingTalk Stream
3. 模型调用走本地 OpenClaw Gateway `chatCompletions`
4. OpenClaw 的平台网关模式仍然通过实例模型配置继续转到 Core LLM Gateway

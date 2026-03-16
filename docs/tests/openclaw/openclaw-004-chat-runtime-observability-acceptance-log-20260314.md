---
id: openclaw-004-test
title: OpenClaw 004 Chat Runtime Observability Acceptance Log
type: test
status: completed
track: openclaw
owner: damon
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/openclaw/openclaw-004-chat-runtime-observability-requirement.md
  - docs/plans/openclaw/openclaw-004-chat-runtime-observability-plan-v1.md
---

# openclaw-004 总体验收记录

## 文档定位

- 文档类型：`test`
- 适用范围：`openclaw-004`
- 目标：记录本次“聊天运行过程可观测性”开发、自动化验证、真实联调和手动验收补强结果

## 验收范围

- `ChatSendRequest` 补齐 `thinking / reasoning_level / verbose_level`
- Core 通过 bridge 向 OpenClaw 透传运行时控制项
- Core 将 OpenClaw 运行态事件映射为前端可消费的 `chat.status / chat.tool / chat.reasoning`
- 聊天页面展示运行过程、工具调用和显式 reasoning
- 基于真实本地 OpenClaw 实例完成端到端联调

## 验收环境

- Core 数据库：`postgresql+asyncpg://soulstore:soulstore_dev@localhost:5432/soulstore`
- 本地联调实例：`5780a0f2-d9cf-46f2-a5ea-022620a5383b`
- 说明：用户最初提供的实例 `ab7b3b0c-5f1c-4c37-ba22-7d7ee8cc55bc` 不存在于当前本地基线，实际联调使用 seed 后实例

## 核心验收项

1. 请求侧支持设置 `thinking / reasoning_level / verbose_level`
2. 运行态过程可实时展示，不再只能等待最终回答
3. 工具调用开始、更新、结果和失败可流式展示
4. 聊天页面运行过程 UI 不挤压消息区，不遮挡标题栏和输入区
5. 长工具参数和结果不会把运行过程面板撑坏
6. 自动化测试和前端构建通过

## 自动化验证

1. `pytest soulstore-core/tests/test_bridge_event_handler.py soulstore-core/tests/test_chat_runtime_observability.py -q`：`9 passed`
2. `pytest soulstore-core/tests/test_phase7.py -q -k 'test_send_message_passes_runtime_observability_controls or test_runtime_observability_fields_are_optional'`：`2 passed, 78 deselected`
3. `cd soul-ui && npm test -- --run src/views/chat/__tests__/ChatView.spec.ts`：`4 passed`
4. `cd soul-ui && npm run build`：通过
5. `bash -n openclaw-local/setup.sh`：通过

## 真实联调验证

1. 修复 [openclaw-local/setup.sh](/Users/damon/works2/soul-store/openclaw-local/setup.sh) 对 `/api/v1/shells/openclaw/list` 分页响应的兼容后，本地真实 OpenClaw 容器可正常启动
2. Core `/health` 实测返回 `bridge_connections: 1`
3. 实例详情接口实测返回 `bridge_connected: true`
4. 发送“检查 `IDENTITY.md` 并读取第一行”的消息后，SSE 实际收到：
   - `chat.status(start)`
   - `chat.tool(start/update/update/result)`
   - `chat.status(tool)`
   - `chat.status(answering/end)`
   - `chat.message`
5. 工具调用为真实 `exec`，参数为 `ls IDENTITY.md && head -n 1 IDENTITY.md`
6. 发送带 `thinking=high`、`reasoning_level=stream`、`verbose_level=full` 的纯推理消息后，运行链路可正常处理，但当前本地 OpenClaw + Gemini 运行时未稳定产出 `chat.reasoning`

## 验收过程中确认的问题与处理

1. 运行过程面板最初被直接插入消息流，不能作为右侧浮窗使用。
   - 处理：在 [ChatView.vue](/Users/damon/works2/soul-store/soul-ui/src/views/chat/ChatView.vue) 将运行过程改为聊天气泡区内的右侧悬浮浮窗，并在顶部增加“运行过程”按钮做 toggle。
2. 第一版浮窗仍给消息区预留右侧宽度，导致新消息到来时聊天窗口被撑宽，消息气泡前后重新排版。
   - 处理：移除消息区右侧预留宽度，改为纯绝对定位覆盖式浮窗，不再参与消息区宽度计算。
3. 工具调用卡片参数或结果过长时，高度过大，影响运行过程信息浏览。
   - 处理：将工具卡片长内容改为默认折叠，支持展开/收起；展开后内容区内部滚动，避免单卡片无限增高。

## 当前结论

1. 本次 `openclaw-004` 的仓库内开发范围已完成
2. 在当前真实本地 OpenClaw 环境下，`chat.status` 和 `chat.tool` 已被真实验证为可用能力
3. `thinking / reasoning_level / verbose_level` 已接入请求链路，但它们是否产生肉眼可见差异仍取决于上游 OpenClaw Gateway 与目标模型的实际输出能力
4. 当前本地运行时下，不应把“稳定输出 reasoning 文本流”当作已验收能力；应把“实时看到运行状态和工具调用过程”视为本次 P0 已完成能力

---
id: soul-ui-003
title: Soul UI Chat and File Experience Enhancement Plan
type: plan
status: draft
track: soul-ui
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/soul-ui/soul-ui-003-chat-and-file-experience-enhancement-requirement.md
  - docs/drafts/soul-ui/soul-ui-003-chat-enhance-20260312.md
  - soul-ui/src/views/chat/ChatView.vue
  - soul-ui/src/components/OpenClawFileManager.vue
  - soul-ui/src/utils/chatExport.ts
  - soul-ui/src/api/chat.ts
  - soulstore-core/app/api/chat.py
  - soulstore-core/app/services/bridge_event_handler.py
  - soulstore-core/tests/test_bridge_event_handler.py
  - soul-bridge-plugin/src/bridge-service.ts
---

# Soul UI 聊天与文件管理体验增强实施计划

> 目标：在不打断现有聊天主链路的前提下，交付一轮可直接上线的聊天体验增强，并把“依赖协议扩展的思考流”拆成独立可推进子阶段。

## 1. 需求结论

本次实施不应把所有增强项混成一个大重构，而应分成两层：

1. 纯前端可直接落地的体验增强：
   - 消息气泡防溢出
   - 输入法 `Enter` 修正
   - 顶部“新建会话”按钮
   - 会话日期分割线
   - 单条消息复制 / 引用
   - 多选分享与 Markdown 下载
   - 文件管理状态样式一致性
2. 依赖事件链路扩展的增强：
   - 更细粒度的聊天状态反馈
   - 可展示思考流

这样可以保证第一阶段不受运行时协议限制，先把用户最直接感知的问题关闭。

## 2. 当前现状与目标差异

### 2.1 聊天前端现状

1. `ChatView.vue` 已经承担会话列表、消息渲染、流式输出、附件上传、导出、文件管理抽屉等多种职责，文件较重
2. 当前 token 每次到达都会直接改写 `streamingBubble` 并重新 Markdown 渲染，输出感知可用但不够平滑
3. 当前没有 IME composition 保护、没有消息快捷动作、没有分享模式、没有会话日期分组

### 2.2 文件管理现状

1. `OpenClawFileManager.vue` 已经实现了文本 / 图片 / PDF / 二进制分支预览
2. 大文本文件确认加载逻辑也已存在，因此这里不需要推翻重做
3. 主要差异集中在：
   - 头部状态样式不一致
   - 规则没有被正式固化
   - 聊天页中的抽屉与分栏头部需要统一

### 2.3 协议现状

1. 现有聊天事件链路只覆盖 `chat.token / chat.message / chat.error`
2. `soul-bridge-plugin` 是透传层，理论上不拦截新的业务事件
3. 真正的缺口在 `soulstore-core` 对新增事件的消费与 SSE 转发，以及上游运行时是否能提供相关事件

## 3. 实施范围

### 3.1 本轮包含

1. `soul-ui-003` requirement 与 `plan-v1` 文档
2. `soul-ui` 聊天页交互增强
3. `soul-ui` 文件管理头部状态与规则一致性修正
4. 分享 / 引用 / 复制等消息复用能力
5. 现有流式输出的感知优化
6. 可选的 Core SSE 状态事件扩展

### 3.2 本轮不包含

1. 服务端公开分享链接
2. OpenClaw Gateway 外部代码仓库中的模型能力改造
3. 任意二进制文件的在线预览服务
4. 聊天权限、会话归属和历史存储模型重构

## 4. 实现方案

### 4.1 ChatView 结构收敛

为避免继续把逻辑叠在一个视图文件里，本轮建议把新增复杂度拆为几个清晰层次：

1. 主视图仍保留在 `soul-ui/src/views/chat/ChatView.vue`
2. 新增或抽取子能力：
   - 消息动作区组件
   - 分享模式状态与选择逻辑
   - 会话分组的派生数据
   - 流式状态管理与打字机缓冲
3. 现有 `ChatFileCard.vue` 与 `chatExport.ts` 继续复用，不推翻已有导出基线

推荐涉及文件：

1. `soul-ui/src/views/chat/ChatView.vue`
2. `soul-ui/src/components/chat/`
3. `soul-ui/src/utils/chatExport.ts`

### 4.2 消息渲染与输入行为

#### 4.2.1 气泡布局

实施点：

1. 收紧消息气泡的最大宽度和内部换行策略
2. 区分普通文本换行与代码块横向滚动
3. 避免附件区和动作区把消息卡片拉宽

#### 4.2.2 输入法修正

实施点：

1. 在输入框增加 composition 状态跟踪
2. `keydown` 只在非 composition 条件下处理发送
3. 保持 `Shift + Enter` 换行和当前附件 / 粘贴能力不变

这一部分只涉及前端，不依赖后端。

### 4.3 会话分组、复制、引用、分享

#### 4.3.1 会话日期分组

实施方式：

1. 基于 `sessions` 当前排序结果，在前端派生带日期分割线的视图模型
2. 以 `last_message_at` 为分组依据
3. 桌面侧边栏与移动抽屉共用同一套派生逻辑

#### 4.3.2 消息快捷动作

实施方式：

1. 在消息气泡右下或 hover / 点击菜单中增加“复制”“引用”
2. 复制走浏览器剪贴板，失败时提示
3. 引用采用统一格式写回输入框，并保留用户继续编辑的能力

#### 4.3.3 分享模式

实施方式：

1. 顶部新增“分享”按钮，进入多选模式
2. 选中消息后可：
   - 复制为 Markdown 风格文本
   - 下载 Markdown 文件
3. 扩展 `chatExport.ts`，支持“传入消息子集导出”

推荐涉及文件：

1. `soul-ui/src/views/chat/ChatView.vue`
2. `soul-ui/src/utils/chatExport.ts`
3. `soul-ui/src/utils/__tests__/chatExport.spec.ts`

### 4.4 流式输出观感优化

当前问题不是“没有流式”，而是“流式体验不够稳定”。本轮建议在不改协议的前提下先做一层前端缓冲：

1. 收到 `chat.token` 时先进入缓冲队列
2. 通过短周期 flush 或 `requestAnimationFrame` 驱动 `streamingBubble` 更新
3. 控制 Markdown 重渲染频率，避免每个 token 都触发完整解析
4. 保留最终 `chat.message` 为权威完成态，避免打字机效果影响最终内容

这一阶段可单独落地，不需要等待思考流协议。

### 4.5 可选的状态流 / 思考流扩展

这是本计划中唯一跨仓库边界的部分，需要拆成可选子阶段。

#### 4.5.1 Core 层

1. 扩展 `soul-ui/src/api/chat.ts` 的 SSE 事件解析能力
2. 扩展 `soulstore-core/app/services/bridge_event_handler.py`，识别新增状态事件并转发到 SSE
3. 更新 `soulstore-core/app/api/chat.py` 注释与约定，明确新增事件仍向后兼容

#### 4.5.2 运行时依赖

1. 若上游运行时能发出结构化状态事件，Core 直接透传即可
2. 若上游运行时还能发出“可展示思考流 delta”，前端可独立渲染思考区域
3. 若运行时没有该能力，本子阶段可以不阻塞前端主增强包上线

#### 4.5.3 `soul-bridge-plugin` 结论

按当前 [soul-bridge-plugin/src/bridge-service.ts](../../../soul-bridge-plugin/src/bridge-service.ts) 的实现，它会透传绝大多数非系统事件，因此默认不需要为本需求主动改插件。只有当真实运行时事件命名或载荷格式需要归一化时，才考虑补插件适配。

### 4.6 文件管理一致性修正

本轮不重写文件管理，而是在现有能力上做收口：

1. 统一文件管理头部在线 / 离线标签风格，去掉额外绿色点
2. 固化“小文件预览 / 大文件确认 / 二进制下载”的规则口径
3. 保证聊天抽屉模式和分栏模式的文件管理头部文案、按钮、状态一致

推荐涉及文件：

1. `soul-ui/src/components/OpenClawFileManager.vue`
2. `soul-ui/src/views/chat/ChatView.vue`

## 5. 分阶段交付

### Phase A：前端即时收益项

1. 修正消息气泡溢出
2. 修正 IME `Enter` 误发送
3. 增加顶部“新建会话”
4. 增加会话日期分割线
5. 增加单条消息复制 / 引用

目标：不改协议，先解决最直接的可用性问题。

### Phase B：分享与文件管理一致性

1. 增加多选分享模式
2. 扩展 Markdown 子集导出
3. 统一文件管理头部状态样式
4. 校准抽屉和分栏头部一致性

目标：把消息复用链路和文件协同链路补齐。

### Phase C：流式状态增强

1. 前端打字机缓冲
2. 回复生命周期状态收敛
3. 如运行时条件满足，再接入状态流 / 思考流事件

目标：分开交付“观感优化”和“协议扩展”，不互相阻塞。

### Phase D：验证与回归

1. 前端单元测试与构建验证
2. Core 事件链路测试
3. 聊天主链路回归
4. 文件管理预览与下载回归

## 6. 测试与验收建议

至少覆盖以下场景：

1. 中文输入法候选阶段按 `Enter` 不发送
2. 长链接、长代码块、超长日志文本消息不破版
3. 顶部“新建会话”可立即开始新会话
4. 会话列表按日期正确插入分割线
5. 复制和引用动作在桌面端与移动端都可触达
6. 多选分享可复制到剪贴板，也可下载 Markdown
7. 文件树选择图片 / PDF / 文本 / 二进制文件时，右侧行为符合预期
8. 文件管理在线状态在抽屉与分栏模式下风格一致
9. 现有 `chat.token / chat.message / chat.error` 链路不回归
10. 若接入状态流事件，旧客户端或未命中事件的会话仍可正常聊天

## 7. 风险与回滚

### 7.1 主要风险

1. `ChatView.vue` 当前职责过重，如果只加逻辑不做收敛，后续维护成本会更高
2. 打字机效果若实现不当，可能导致 Markdown 闪烁或最终消息重复
3. 分享模式如果和普通阅读模式切换不清晰，容易引入误操作
4. 思考流高度依赖运行时事件，不应把它写成首阶段硬阻塞项

### 7.2 回滚策略

1. 纯前端增强项可按功能开关或局部提交回退
2. 分享模式与状态流能力应尽量做成独立提交，便于单独回滚
3. 若状态流接入出现兼容问题，可仅保留现有 `chat.token / chat.message / chat.error` 逻辑，不影响基础聊天

# ISS-018：Chat/Playground 消息渲染采用未消毒的 marked.parse + v-html

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soul-ui/src/views/chat/ChatView.vue`、`soul-ui/src/views/playground/PlaygroundView.vue`

---

## 发现路径

- `soul-ui/src/views/chat/ChatView.vue:224-231`（`renderMarkdown`）
- `soul-ui/src/views/chat/ChatView.vue:1474-1480`（用户/助手消息 `v-html`）
- `soul-ui/src/views/chat/ChatView.vue:1536-1538`（Streaming `v-html`）
- `soul-ui/src/views/playground/PlaygroundView.vue:514-516`（`renderMarkdown`）
- `soul-ui/src/views/playground/PlaygroundView.vue:716-719`（assistant 消息 `v-html`）
- `soul-ui/src/views/playground/PlaygroundView.vue:740-863`（流式与对比消息 `v-html`）

## 原因分析

`marked.parse` 当前在前端直接输出原始 HTML，未经过 DOMPurify 或同等消毒层，然后直接绑定到 `v-html`。  
当后端返回的消息内容可被用户控的文本（或可控工具输出）污染时，`<script>`、`onerror/onload` 等可执行载荷有机会进入 DOM，形成反射/存储式 XSS 风险。

## 解决方案

- 在 `renderMarkdown` 上引入 `DOMPurify.sanitize`，仅允许必要的 markdown/html 标签/属性。
- 限制 `marked` 的高级选项（如 HTML、JS 危险 URI）并开启 `sanitizer` 或自定义 `renderer`，禁止危险事件属性。
- 对聊天内容建立统一的安全渲染组件/工具函数，统一复用，避免新增页面复用同样 unsafe 模式。
- 在消息接收与展示链路增加回归用例，覆盖 `<img src="javascript:...">`、事件属性、data URI 注入等场景。


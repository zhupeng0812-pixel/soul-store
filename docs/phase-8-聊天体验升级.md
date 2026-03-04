# Phase 8 — 聊天体验升级

> 状态：已完成（含 8.1）
> 日期：2026-03-04

## 背景

ChatView 聊天页面已具备基本的发送、SSE 流式接收、附件上传等功能，但在实际使用中存在多项体验短板。本阶段集中优化聊天交互体验。

---

## Phase 8.0 — 核心优化

### P0 — 功能性问题

| ID | 需求 | 状态 | 说明 |
|----|------|------|------|
| C1 | SSE 断线自动重连 | ✅ | 指数退避重连（最多 5 次，延迟 1s→16s），UI 显示"重连中…"Tag |
| C2 | 消息历史分页加载 | ✅ | 滚动到顶部触发加载更早消息，PAGE_SIZE=50，支持"加载更早消息"按钮 |
| C3 | 会话标题显示 | ✅ | 后端 sessions 接口返回 `first_message`（首条 user 消息前 60 字），前端显示为标题 |

### P1 — 体验优化

| ID | 需求 | 状态 | 说明 |
|----|------|------|------|
| C4 | 发送后输入框自动聚焦 | ✅ | 发送成功后、新建会话后自动 focus 输入框 |
| C5 | 代码块复制按钮 | ✅ | `<pre>` 块右上角 hover 显示"复制"按钮，点击后提示"已复制" |
| C6 | 图片 Lightbox 放大查看 | ✅ | 新建 `ImageLightbox.vue` 组件；缩略图点击放大，遮罩 + 居中大图 + 独立下载按钮 |
| C7 | SSE 消息后更新 session 列表 | ✅ | `onMessage` 和 `handleSend` 同步更新 session 的 count/time |
| C8 | scrollToBottom 性能优化 | ✅ | 80ms 节流；streaming token 不再每次强制滚动 |

### P2 — 健壮性

| ID | 需求 | 状态 | 说明 |
|----|------|------|------|
| C9 | SSE 消息去重 & watch 双重触发修复 | ✅ | `onMessage` 检查末条消息去重；`initialLoaded` 标志防止 mount+watch 双触发 |
| C10 | 附件并行上传 | ✅ | 文件选择、拖拽、粘贴均改为 `Promise.all` 并行上传 |

---

## Phase 8.1 — 进一步优化

| ID | 需求 | 状态 | 说明 |
|----|------|------|------|
| C11 | 消息发送失败重试 | ✅ | 失败消息气泡标红 + "重试"按钮，点击重新发送；成功后替换为正常气泡 |
| C12 | 用户消息 Markdown 渲染 | ✅ | 检测用户消息是否含 Markdown 语法（代码块、链接等），有则渲染；代码块在用户气泡中白色主题 |
| C13 | 会话删除功能 | ✅ | 侧边栏 hover 显示删除按钮 + 确认弹窗；后端 `DELETE /chat/sessions/{session_key}` 软删除 |
| C14 | 会话标题编辑 | ✅ | 侧边栏 hover 显示编辑按钮，点击后行内编辑标题；后端 `PATCH /chat/sessions/{session_key}` 更新 |

### 附加优化

| 项目 | 说明 |
|------|------|
| 等待回复动画 | 三点跳动动画替代单一 pulse dot |
| 标题优先级 | 自定义标题 > 首条消息摘要 > session_key |

---

## 涉及文件变更

### 前端 (soul-ui)

| 文件 | 变更 |
|------|------|
| `src/api/chat.ts` | SSE 重连逻辑 + `deleteChatSession` / `updateChatSessionTitle` API |
| `src/views/chat/ChatView.vue` | C1-C14 全部优化整合（重试、Markdown、删除、编辑标题） |
| `src/components/chat/ChatFileCard.vue` | 图片点击改为 lightbox 放大，增加独立下载按钮 |
| `src/components/chat/ImageLightbox.vue` | **新建** — 全屏遮罩 lightbox 组件 |
| `src/types/index.ts` | `ChatSessionResponse` 增加 `first_message` / `title` 字段 |

### 后端 (soulstore-core)

| 文件 | 变更 |
|------|------|
| `app/models/chat.py` | **新增** `ChatSession` 模型（title, deleted_at） |
| `app/schemas/chat.py` | `ChatSessionResponse` + `ChatSessionUpdateRequest` |
| `app/services/chat_service.py` | `list_sessions` 过滤已删除 + 自定义标题；新增 `delete_session` / `update_session_title` |
| `app/api/chat.py` | 新增 `DELETE /sessions/{session_key}` + `PATCH /sessions/{session_key}` |
| `alembic/versions/012_chat_sessions.py` | **新建** — `chat_sessions` 表迁移 |

---

## 测试结果

- [x] **前端 TypeScript 类型检查**：通过（`vue-tsc --noEmit`）
- [x] **前端单元测试**：53 passed / 8 files（含 ChatFileCard 12 个用例）
- [x] **后端测试**：289 passed（7 个预存失败与 chat 无关：3 个 test_api.py、4 个 skills 相关）
- [x] **数据库迁移**：`alembic upgrade head` → 012 成功

---

## 下一步建议

### Phase 8.2 — 高级功能（中期）

1. **消息搜索** — 支持在历史消息中全文搜索，高亮匹配结果
2. **消息引用/回复** — 长按消息可引用回复，形成上下文关联
3. **Token 用量统计** — 每条 assistant 消息显示 token 消耗（从 AgentRun 读取）
4. **多模态消息渲染** — assistant 回复中的图片直接渲染，而非纯文本路径
5. **打字机效果优化** — streaming 时使用 `requestAnimationFrame` 替代 throttle，更流畅

### Phase 8.3 — 架构升级（长期）

6. **WebSocket 替代 SSE** — 双向通信，支持取消生成、实时状态同步
7. **消息持久化保障** — 确保 bridge 侧 assistant 回复写入 DB（当前依赖 bridge 端实现）
8. **离线消息队列** — 离线时消息进队列，上线后自动发送
9. **会话迁移/合并** — 支持跨实例会话迁移
10. **会话分组/标签** — 按标签或时间范围分组管理会话

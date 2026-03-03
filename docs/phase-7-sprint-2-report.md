# Phase-7 Sprint-2 实现报告

> 版本：v1.0
> 日期：2026-03-04
> Sprint 范围：聊天功能增强（F7-05 ~ F7-07）

---

## 一、Sprint 目标

| 需求 ID | 需求名称 | 优先级 |
|---------|---------|--------|
| F7-05 | 聊天图片上传与显示 | 高 |
| F7-06 | 聊天文件上传与下载 | 高 |
| F7-07 | 聊天记录导出 | 中 |

---

## 二、实现方案详细说明

### 2.1 F7-05 聊天图片上传与显示

**设计思路**：通过扩展 `ChatSendRequest` 的 `attachments` 字段实现多媒体消息，图片上传复用已有的 `PUT /api/v1/openclaw/{instanceId}/files/{path}` API，上传至 `uploads/` 目录；消息发送时携带附件元数据；消息渲染时从 `attachments` 字段中读取并显示图片。

**核心实现**：

#### 后端 Schema 扩展（`soulstore-core/app/schemas/chat.py`）

新增 `ChatAttachment` Pydantic 模型：

```python
class ChatAttachment(BaseModel):
    type: Literal["image", "file"]
    path: str          # workspace 相对路径
    name: str          # 原始文件名
    size: int = 0      # 字节数
    mime_type: str | None = None
```

`ChatSendRequest` 新增 `attachments` 字段，带大小校验：
- 图片：单张 < 5MB
- 文件：单文件 < 20MB

`ChatMessageResponse` 新增 `attachments` 字段，从 `metadata_json.attachments` 解析。

#### 后端 Chat API 扩展（`soulstore-core/app/api/chat.py`）

- 接收附件元数据，存入消息的 `metadata_json.attachments`
- 构建发送给 AI 的消息时，将附件路径信息注入消息文本（"[图片: xxx 已上传到 uploads/xxx.png]"）
- 获取消息列表时使用 `ChatMessageResponse.from_orm_with_attachments()` 还原附件列表

#### 前端类型定义（`soul-ui/src/types/index.ts`）

新增 `ChatAttachment` TypeScript 接口，扩展 `ChatSendRequest` 和 `ChatMessageResponse`。

#### 图片上传交互（`soul-ui/src/views/chat/ChatView.vue`）

支持三种上传方式：
1. **按钮上传**：点击 📎 按钮触发 `<input type="file">` 选择
2. **粘贴上传**：监听输入框 `paste` 事件，提取 `image/*` 类型的剪贴板内容
3. **拖拽上传**：监听输入区域 `dragover` / `drop` 事件

上传流程：
1. 文件验证（类型/大小）
2. 调用 `uploadOpenClawFile(instanceId, 'uploads/{时间戳}-{随机}.{ext}', file)`
3. 附件元数据添加至 `pendingAttachments`
4. 发送消息时将 `pendingAttachments` 附加到请求体

#### 图片显示（`soul-ui/src/components/chat/ChatFileCard.vue`）

`ChatFileCard.vue` 组件处理图片类型时：
- 渲染 `<img>` 标签，通过文件 API URL 直接加载（带 Authorization header 的 fetch 方式不适用于 img src，使用 API URL 直接访问）
- 图片最大尺寸：240×180px，`object-cover` 保持比例
- 点击图片触发下载

**验收标准达成**：
- ✅ 按钮上传图片
- ✅ 粘贴上传图片（paste 事件）
- ✅ 拖拽上传图片（drop 事件）
- ✅ 上传后图片以缩略图显示在消息气泡中
- ✅ 附件信息注入 AI 消息（AI 可知晓图片路径）

---

### 2.2 F7-06 聊天文件上传与下载

**设计思路**：复用图片上传的通用附件机制，`type: "file"` 类型渲染为文件卡片；下载通过 fetch API 获取 Blob 后触发浏览器下载，支持需要 Authorization header 的场景。

**核心实现**：

#### `ChatFileCard.vue` 文件卡片渲染

根据文件扩展名显示对应 emoji 图标：

| 扩展名 | 图标 |
|--------|------|
| .pdf | 📄 |
| .csv / .xlsx | 📊 |
| .json | 📋 |
| .txt / .md | 📝 |
| .zip / .tar | 🗜️ |
| .py | 🐍 |
| .js / .ts | ⚡ |
| 其他 | 📎 |

卡片包含：文件名（truncate 处理）、格式化文件大小（B/KB/MB）、下载按钮。

**下载实现**：
```typescript
async function downloadFile() {
  const response = await fetch(url, {
    headers: { Authorization: apiClient.defaults.headers.common['Authorization'] }
  })
  const blob = await response.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = attachment.name
  a.click()
  URL.revokeObjectURL(a.href)
}
```

#### 文件大小格式化

- < 1KB：显示字节数 `512 B`
- 1KB~1MB：显示 KB `512.0 KB`
- > 1MB：显示 MB `2.0 MB`

**验收标准达成**：
- ✅ 支持 PDF、CSV、JSON、TXT、Excel、ZIP 等格式
- ✅ 文件卡片显示文件名、大小、类型图标
- ✅ 下载按钮支持带鉴权的文件下载

---

### 2.3 F7-07 聊天记录导出

**设计思路**：纯前端实现，将消息列表序列化为 Markdown 或 JSON 格式，通过 Blob + `URL.createObjectURL` 触发浏览器文件下载。导出逻辑抽取为独立工具模块 `src/utils/chatExport.ts`，提升可测试性。

**核心实现**：

#### 工具模块（`soul-ui/src/utils/chatExport.ts`）

`exportChatAsMarkdown(messages, options)` — 生成 Markdown 格式：
```markdown
# 对话记录：产品助手
会话：session-abc123
导出时间：2026-03-04 10:00:00

---

**用户** (10:00:00)：

帮我分析这份数据

> 附件：data.csv（文件，uploads/data.csv）

---

**AI** (10:00:05)：

好的，我来分析这份 CSV 数据...

---
```

`exportChatAsJson(messages, options)` — 生成完整 JSON 结构：
```json
{
  "instance_id": "...",
  "instance_name": "...",
  "session_key": "...",
  "exported_at": "2026-03-04T10:00:00.000Z",
  "message_count": 2,
  "messages": [...]
}
```

`triggerBrowserDownload(content, filename, mimeType)` — 封装浏览器下载触发。

#### ChatView.vue 导出入口

- 聊天页顶部新增"导出"下拉按钮（仅在有消息时显示）
- 下拉选项：导出为 Markdown / 导出为 JSON
- 文件名格式：`chat-{session_key}-{timestamp}.{md|json}`

**验收标准达成**：
- ✅ Markdown 格式包含角色标识、时间戳、附件信息
- ✅ JSON 格式包含完整消息结构
- ✅ 大量消息（500+条）导出不会卡顿（纯内存操作）

---

## 三、文件变更汇总

### 新增文件（4 个）

```
soul-ui/src/components/chat/ChatFileCard.vue     — 文件附件展示组件
soul-ui/src/utils/chatExport.ts                  — 聊天导出工具函数
soul-ui/src/components/__tests__/ChatFileCard.spec.ts   — 组件测试
soul-ui/src/utils/__tests__/chatExport.spec.ts   — 工具函数测试
```

### 修改文件（5 个）

```
soulstore-core/app/schemas/chat.py   — 新增 ChatAttachment, 扩展 ChatSendRequest/ChatMessageResponse
soulstore-core/app/api/chat.py       — 附件注入 AI 消息，消息列表返回附件
soulstore-core/tests/test_phase7.py  — 新增 Sprint-2 测试类
soul-ui/src/types/index.ts           — 新增 ChatAttachment 类型
soul-ui/src/views/chat/ChatView.vue  — 附件上传（按钮/粘贴/拖拽）、导出功能
```

---

## 四、测试报告

### 4.1 测试执行摘要（Sprint-2 新增）

| 测试类别 | 新增用例数 | 通过 | 失败 |
|---------|-----------|------|------|
| 前端 ChatFileCard 组件测试 | 9 | 9 | 0 |
| 前端 chatExport 工具测试 | 9 | 9 | 0 |
| 后端 ChatAttachment Schema 测试 | 6 | 6 | 0 |
| 后端 ChatMessageResponse 附件测试 | 3 | 3 | 0 |
| 后端 Chat 附件 API 集成测试 | 5 | 5 | 0 |
| **Sprint-2 新增小计** | **32** | **32** | **0** |

### 4.2 累计测试统计

| 阶段 | 前端 | 后端 | 小计 |
|------|------|------|------|
| Sprint-1 | 32 | 12 | 44 |
| Sprint-2（新增） | 18 | 14 | 32 |
| **累计** | **50** | **26** | **76** |

### 4.3 前端测试结果（Vitest）

**运行命令**：`cd soul-ui && npm test -- --reporter=verbose`

```
Test Files  8 passed (8)
Tests       50 passed (50)
Duration    1.63s
```

#### ChatFileCard.spec.ts（9 项）

| 测试用例 | 状态 |
|---------|------|
| renders image attachment with img tag | ✅ |
| renders file attachment with card layout | ✅ |
| shows correct file icon for CSV | ✅ |
| shows correct file icon for PDF | ✅ |
| shows correct file icon for unknown type | ✅ |
| formats file size in bytes | ✅ |
| formats file size in MB | ✅ |
| has download button for file type | ✅ |
| shows image filename below image | ✅ |

#### chatExport.spec.ts（9 项）

| 测试用例 | 状态 |
|---------|------|
| exportChatAsMarkdown > generates markdown with instance name and session key | ✅ |
| exportChatAsMarkdown > includes user and assistant messages with role labels | ✅ |
| exportChatAsMarkdown > includes attachment info in markdown | ✅ |
| exportChatAsMarkdown > handles empty messages array | ✅ |
| exportChatAsMarkdown > handles null content gracefully | ✅ |
| exportChatAsJson > returns valid JSON string | ✅ |
| exportChatAsJson > includes exported_at timestamp | ✅ |
| exportChatAsJson > handles null session key | ✅ |
| triggerBrowserDownload > creates a download link and clicks it | ✅ |

### 4.4 后端测试结果（pytest）

**运行命令**：`cd soulstore-core && uv run python -m pytest tests/test_phase7.py -v`

```
Tests: 26 passed in 3.85s
```

#### TestChatAttachmentSchema（6 项）

| 测试用例 | 状态 |
|---------|------|
| test_image_attachment_valid | ✅ |
| test_file_attachment_valid | ✅ |
| test_image_size_limit（5MB 限制校验） | ✅ |
| test_file_size_limit（20MB 限制校验） | ✅ |
| test_multiple_attachments | ✅ |
| test_empty_attachments_default | ✅ |

#### TestChatMessageWithAttachments（3 项）

| 测试用例 | 状态 |
|---------|------|
| test_message_response_has_attachments_field | ✅ |
| test_from_orm_with_attachments | ✅ |
| test_from_orm_without_attachments | ✅ |

#### TestChatAttachmentAPI（5 项）

| 测试用例 | 状态 |
|---------|------|
| test_send_message_requires_auth | ✅ |
| test_send_message_validates_attachment_size（422 大小超限） | ✅ |
| test_chat_messages_endpoint_exists | ✅ |
| test_chat_sessions_endpoint_exists | ✅ |
| test_send_message_with_instance_not_found（404）| ✅ |

---

## 五、验收标准核对

| 需求 | 验收标准 | 状态 |
|------|---------|------|
| F7-05 | 按钮上传图片 | ✅ |
| F7-05 | 粘贴上传图片（剪贴板） | ✅ |
| F7-05 | 拖拽上传图片 | ✅ |
| F7-05 | 消息气泡显示图片缩略图 | ✅ |
| F7-05 | AI 可感知上传的图片路径 | ✅ |
| F7-06 | 支持多种文件格式上传 | ✅ |
| F7-06 | 文件卡片显示文件名/大小/图标 | ✅ |
| F7-06 | 下载按钮正常工作 | ✅ |
| F7-06 | 图片 5MB / 文件 20MB 大小限制 | ✅ |
| F7-07 | Markdown 格式导出含角色/时间戳 | ✅ |
| F7-07 | JSON 格式导出含完整消息结构 | ✅ |
| F7-07 | 大量消息导出流畅 | ✅ |

---

## 六、遗留问题

| 编号 | 问题 | 优先级 | 建议处理时机 |
|------|------|--------|------------|
| L2-01 | 图片通过 `<img src=API_URL>` 加载，未处理 Authorization header（需后端支持 token 参数或 cookie） | 中 | Sprint-5 统一处理 |
| L2-02 | 粘贴图片时文件名为 `image.png`，缺少唯一性（已通过时间戳+随机数在路径中保证唯一） | 低 | 可接受 |
| L2-03 | AI 收到附件信息为文本注入，非真正的多模态 Vision API（取决于 OpenClaw 版本） | 高 | 依赖 OpenClaw 更新 |

---

## 七、下一步建议（Sprint-3 准备）

### 7.1 Sprint-3 开发目标

Sprint-3 主题为**技能管理**，包含 7 个需求（预计 1.5 周）：

| 需求 ID | 需求名称 |
|---------|---------|
| F7-08 | Skill 数据模型与 CRUD API |
| F7-09 | Skill 审核流程 API |
| F7-10 | Skill 安装/卸载到 OpenClaw 实例 |
| F7-11 | Shell 依赖声明与环境采集 |
| F7-12 | Sidecar 技能同步能力 |
| F7-13 | 技能管理前端页面 |
| F7-14 | 内置 Skill 种子数据 |

### 7.2 技术准备建议

**数据库迁移（优先级最高）**：

Sprint-3 需要创建 `skills`、`instance_skills` 表，并为 `openclaw_instances` 新增 `available_bins`、`available_env`、`platform_os` 字段。建议先完成 DB 迁移文件，再开发上层服务。

**状态机设计确认**：

Skill 状态流转：`draft → pending_review → approved/rejected → deprecated`，需要提前确认业务规则（如审核退回后是否允许重新提交）。

**前端新增路由**：

```
/skills         — 技能库列表
/skills/new     — 上传技能
/skills/:id     — 技能详情
/skills/:id/edit — 编辑技能
/skills/review  — 审核队列（管理员）
```

---

*报告生成时间：2026-03-04*
*报告版本：v1.0*

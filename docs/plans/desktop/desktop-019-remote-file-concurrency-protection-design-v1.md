---
id: desktop-019
title: Soul Desktop Remote File Concurrency Protection Design V1
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-22
updated: 2026-03-22
related_docs:
  - docs/requirements/desktop/desktop-019-remote-file-concurrency-protection-requirement.md
  - docs/summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md
  - docs/pmm/onlyoffice-agent-collaboration-evaluation-20260322.md
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue
  - soul-desktop/electron/cloud-manager.mjs
  - soulstore-core/app/api/openclaw_files.py
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop 远程文本文件并发写保护设计 V1

## 1. 背景

当前 `Soul Desktop` 的远程文本文件链路，已经不再是单用户、单入口的简单编辑场景。现实里同一文件可能被以下主体同时修改：

1. 用户在 Desktop 文件页或协作页中编辑
2. OpenClaw / agent 生成或改写文件
3. 后续多人协作成员
4. 后续其他 AI 或自动化任务

但当前普通远程文本文件的实现仍然是：

1. 读取文件内容
2. 本地形成草稿
3. 保存时直接 `PUT` 覆盖远端

这会导致典型的 **last write wins**，与平台正在走向的“AI + 人类协作工作台”方向冲突。

结合已有结论：

1. [desktop-018](../../summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md) 明确建议优先补“并发写保护”，再讨论真正协同编辑
2. [ONLYOFFICE agent 协作评估](../../pmm/onlyoffice-agent-collaboration-evaluation-20260322.md) 认为 Office 协同可以继续依赖 ONLYOFFICE，但文本文件必须由平台自己建设并发控制

因此本设计的目标不是一步到位实现实时协同，而是先建立一个可靠的 **远程文本文件乐观并发控制底座**。

## 2. 设计目标

### 2.1 本次目标

1. 远程文本文件读取时返回版本令牌
2. 保存时携带基线版本令牌
3. Core 检测远端版本变化并在冲突时返回 `409 conflict`
4. Desktop 对冲突给出结构化 UI 和明确动作
5. 静默保存路径与显式保存路径统一走并发保护

### 2.2 非目标

1. 不在本轮引入 `Yjs / CRDT`
2. 不做实时多人协同
3. 不改造 ONLYOFFICE 内部文档协作模型
4. 不实现完整三方 merge 引擎
5. 不新增远程文件锁

## 3. 设计原则

1. **先防止静默覆盖，再做高级协同**
2. **对用户可见**
   - 冲突必须产品化，不允许只报技术错误
3. **显式覆盖**
   - 冲突后只能用户手动覆盖，不能自动覆盖
4. **静默保存同样受保护**
   - 不能因为是切文件前自动保存，就绕过版本校验
5. **与未来协同兼容**
   - 本轮设计出来的版本令牌、冲突状态和 UI 不应阻断后续 `Yjs + CodeMirror`

## 4. 总体方案

采用 **乐观并发控制（Optimistic Concurrency Control）**。

### 4.1 核心思路

1. 打开文件时，服务端返回：
   - `content`
   - `versionToken`
   - `updatedAt`
2. Desktop 将其记为当前文件的 `baseVersionToken`
3. 用户编辑过程中只改本地草稿
4. 保存时提交：
   - `content`
   - `baseVersionToken`
5. Core 保存前重新计算当前远端文件版本：
   - 一致：保存成功并返回新版本
   - 不一致：拒绝保存并返回 `409 conflict`

### 4.2 为什么选这个方案

相比直接做锁或实时协同：

1. 改动最小
2. 可先覆盖所有文本文件路径
3. 能直接解决静默覆盖问题
4. 与未来 CRDT 并不冲突

## 5. 版本令牌设计

### 5.1 版本令牌目标

`versionToken` 的职责是代表“本次读取时远端文件的状态快照”。

它必须满足：

1. 文件内容变化时大概率变化
2. 可稳定用于保存前置校验
3. 不需要对用户可读

### 5.2 推荐组成

第一版推荐：

```text
mtime=<float>;size=<int>;sha256=<hex>
```

其中：

1. `mtime`
   - 成本低
   - 对多数文件系统可用
2. `size`
   - 低成本补强
3. `sha256`
   - 保证准确性

### 5.3 为什么不能只用 `mtime`

只用 `mtime` 风险较大：

1. 部分远端环境时间精度不稳定
2. 某些场景 `mtime` 可能被保留
3. 高频连续写入时精度不足

因此第一版推荐以 `mtime + size + hash` 作为标准令牌；如性能压力过大，再评估退化策略。

## 6. Core API 设计

## 6.1 读取接口

复用现有远程文件读取接口，但扩展响应结构。

当前：

- `GET /api/v1/openclaw/{instance_id}/files/{path}`

建议返回：

```json
{
  "kind": "text",
  "content": "...",
  "size": 1234,
  "updated_at": "2026-03-22T10:30:00Z",
  "version_token": "mtime=...;size=...;sha256=..."
}
```

注意：

1. 对文本文件返回 JSON 结构
2. 对二进制文件沿用现有下载/流式模式，不在本轮扩展

### 6.2 写入接口

建议扩展现有写入请求体：

当前：

```json
{
  "content": "..."
}
```

改为：

```json
{
  "content": "...",
  "base_version_token": "mtime=...;size=...;sha256=...",
  "force": false
}
```

说明：

1. `base_version_token`
   - 普通保存与静默保存都必须传
2. `force`
   - 只在用户明确选择“覆盖保存”后才允许为 `true`

### 6.3 冲突响应

当版本不一致时返回：

- HTTP `409 Conflict`

响应体建议：

```json
{
  "detail": "remote file has changed",
  "error_code": "remote_file_conflict",
  "current_version_token": "mtime=...;size=...;sha256=...",
  "remote_updated_at": "2026-03-22T10:35:20Z",
  "remote_size": 1268,
  "can_force": true
}
```

### 6.4 覆盖保存

若用户点击“覆盖保存”，Desktop 再次调用写入接口：

```json
{
  "content": "...",
  "base_version_token": "当前远端版本令牌或原令牌",
  "force": true
}
```

Core 要求：

1. 只有 `force=true` 时允许跳过版本不一致拦截
2. 覆盖保存也必须产生新版本令牌

## 7. Desktop 数据模型设计

### 7.1 文件内容对象扩展

建议扩展 [DesktopFileContent](/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts)：

```ts
type DesktopFileContent = {
  kind: string
  content?: string
  size?: number
  versionToken?: string | null
  updatedAt?: string | null
}
```

### 7.2 编辑态状态模型

为当前文件编辑态引入显式状态：

```ts
type RemoteTextSaveState =
  | 'idle'
  | 'saving'
  | 'conflict'
  | 'save-error'
```

并记录：

```ts
type RemoteTextConflictState = {
  baseVersionToken: string | null
  currentVersionToken: string | null
  remoteUpdatedAt: string | null
  localDraft: string
}
```

### 7.3 状态归属

建议将冲突状态暂时收敛在 [DesktopRemotePreviewPane.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue)。

原因：

1. 文件编辑草稿本就在这里管理
2. 文件页与协作页都通过它承载远程文本编辑
3. 不需要先上全局 store

## 8. Renderer 交互设计

### 8.1 正常保存

流程：

1. 用户点击保存
2. Renderer 发送 `content + baseVersionToken`
3. 成功后：
   - 清掉冲突状态
   - 更新 `current.content`
   - 刷新 `versionToken`
   - 触发文件树刷新

### 8.2 冲突保存

流程：

1. 用户点击保存
2. Core 返回 `409`
3. Renderer 进入 `conflict` 状态
4. 在编辑面板顶部展示冲突条

冲突条至少展示：

1. 提示文案
2. 远端最近更新时间
3. `重新加载`
4. `覆盖保存`
5. `另存副本`

### 8.3 重新加载远端版本

点击后：

1. 再次读取远端文件最新内容
2. 默认不直接丢弃本地草稿
3. 如本地草稿与当前远端不同，先要求用户确认

第一版建议：

1. 明确提示“重新加载将替换当前编辑区内容”
2. 同时保留“另存副本”入口

### 8.4 另存为副本

第一版不强依赖新的系统保存对话框。

最短方案：

1. 弹出一个文件名输入框
2. 默认值为：
   - `name.conflict-YYYYMMDD-HHmm.ext`
3. 使用现有远程文件写入接口创建新文件

### 8.5 静默保存中断

当切文件、切工作区、切会话、重命名文件前触发静默保存时：

1. 如果保存成功，继续流程
2. 如果保存返回 `409`
   - 中断当前跳转/切换
   - 停留在当前文件
   - 显示冲突 UI

这条是本轮最关键的体验点之一。

## 9. 组件职责分配

### 9.1 `DesktopRemotePreviewPane.vue`

新增职责：

1. 维护 `baseVersionToken`
2. 保存时提交 `baseVersionToken`
3. 识别 `409 conflict`
4. 展示冲突条与处理动作
5. 在冲突解决前阻止继续静默保存通过

### 9.2 `DesktopWorkspaceFilesView.vue`

职责变化：

1. 切文件前的 `save({ silent: true })` 继续保留
2. 如果返回 `false`（包括冲突），不允许切走

### 9.3 `DesktopWorkspaceWorkbenchView.vue`

职责变化：

1. 协作页文件面板同样依赖 `save({ silent: true })`
2. 如果发生冲突，不允许切走当前文件或继续推进文件切换链路

### 9.4 `cloud-manager.mjs`

职责变化：

1. 远程读文件结构化返回 `versionToken`
2. 写文件支持提交 `baseVersionToken` 和 `force`
3. 结构化透传冲突响应，不能把它吞成普通错误字符串

## 10. API 与类型演进策略

### 10.1 向后兼容

如果服务端尚未升级：

1. Renderer 仍可兼容旧响应
2. 但必须在 UI 上退化为“无并发保护模式”或保持旧行为

不建议永久保留该降级模式，但可以作为开发阶段兼容。

### 10.2 错误类型

建议新增统一错误码：

- `remote_file_conflict`

而不是只靠模糊的 `detail` 文本匹配。

## 11. ONLYOFFICE 与后续协同的关系

### 11.1 ONLYOFFICE

Office 文件当前已有自己的版本提示与 callback 保存链路。

本设计不直接修改它，但要保持概念一致：

1. 文本文件：`versionToken + 409`
2. Office 文件：保留 ONLYOFFICE 自身保存协同逻辑

### 11.2 与 Yjs 的衔接

本设计完成后，后续引入 `Yjs + CodeMirror` 时：

1. `versionToken` 可继续作为落盘前最终一致性兜底
2. 冲突 UI 可退化为“协同异常 fallback”
3. 不会浪费本轮工作

## 12. 风险与取舍

### 12.1 风险

1. 若 `sha256` 在大文件上计算成本高，读取性能可能受影响
2. 若静默保存入口接入不全，仍可能存在绕过路径
3. 若冲突太频繁，第一版只有“重新加载/覆盖/另存副本”可能仍显笨重

### 12.2 取舍

第一版不强求：

1. 自动 merge
2. diff 视图
3. 谁修改了文件的来源追踪

先把“可检测、可处理、不再静默覆盖”做扎实。

## 13. 分步实施建议

### Step 1

Core：

1. 结构化文本文件读取响应
2. 写入接口支持 `baseVersionToken`
3. 冲突检测与 `409`

### Step 2

Desktop data layer：

1. 类型扩展
2. `cloud-manager` 透传版本信息与冲突

### Step 3

Renderer：

1. `DesktopRemotePreviewPane` 冲突状态
2. 冲突条 UI
3. 静默保存中断

### Step 4

补齐：

1. 另存副本
2. 冲突回归测试
3. Office / HTML / 重命名等相邻链路回归

## 14. 验收口径

1. 远程文本文件读取可得到版本令牌
2. 远程文本文件保存时会做版本校验
3. 并发修改时返回 `409`，而不是静默覆盖
4. Desktop 对冲突有明确 UI 和动作
5. 静默保存冲突会阻断文件切换
6. 当前草稿在冲突后不会丢失

## 15. 下一步

在本设计基础上，下一步应继续补：

1. `desktop-019` 实施计划
2. SpecFlow 任务
3. Core / Electron / Renderer 分步实现

但在正式实现前，不建议继续扩展协同范围或直接引入 `Yjs`。

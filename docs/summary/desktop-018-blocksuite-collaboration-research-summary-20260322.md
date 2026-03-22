---
id: desktop-018
title: Soul Desktop BlockSuite Collaboration Research Summary
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-22
updated: 2026-03-22
related_docs:
  - docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md
  - soul-desktop/src/desktop/components/DesktopCodeEditor.vue
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/electron/cloud-manager.mjs
  - soulstore-core/app/api/openclaw_files.py
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# desktop-018 BlockSuite 协同编辑调研总结

## 1. 调研背景

当前 `Soul Desktop` 工作区文件模块已经具备：

1. 远程文本文件编辑与保存。
2. 远程 HTML 预览。
3. ONLYOFFICE 在线文档链路。
4. OpenClaw / 用户 / 未来多人或多 AI 共同修改同一文件的潜在场景。

本次调研目标不是直接引入 `BlockSuite`，而是判断其协同方案是否适合作为 `Soul Desktop` 文件协同能力的参考基线。

## 2. 当前项目现状

### 2.1 普通文本文件

当前远程文本文件链路是“读取内容 -> 本地草稿编辑 -> 直接覆盖保存”：

1. Desktop 读取远程文件时，仅获取 `content` 和 `kind`，不返回版本令牌或并发校验信息。
2. Desktop 保存远程文件时，直接调用 `PUT /files/{path}` 覆盖远端文件。
3. Core 当前对普通文本文件写入也没有 `etag / if-match / revision` 这类前置条件校验。

因此，普通文本文件当前属于典型的“last write wins”。

结论：

1. 用户与 OpenClaw 同时编辑时，后保存的一方会覆盖先保存的一方。
2. 多用户或多 AI 并发编辑时，目前没有可见的冲突检测和冲突解决。

### 2.2 ONLYOFFICE 文档链路

ONLYOFFICE 在线文档这条链路已经有一个轻量版本提示机制：

1. Core 会基于远程文件 `size + mtime` 生成 `document_version_hint`。
2. 强制保存等待阶段会轮询当前远端文档状态，判断版本提示是否变化。

这说明项目里已经存在“文档保存需要感知版本变化”的先例，但这套机制还没有推广到普通文本文件。

## 3. BlockSuite 方案的核心结论

### 3.1 可以借鉴的不是编辑器外观，而是协同架构

根据 BlockSuite 官方 README，其核心数据层 `@blocksuite/store` 建立在 [Yjs](https://docs.yjs.dev/) 之上，强调：

1. 协同是底层能力，不是后挂插件。
2. 文档状态由 CRDT 表达，而不是由文件写覆盖表达。
3. 多端修改通过同步共享状态自动合并，而不是靠“最后一次写入”。

BlockSuite 官方仓库说明：

- BlockSuite 基于 Yjs 构建协同文档状态。
- 支持 real-time collaboration。
- 支持 document streaming。

参考：

- [BlockSuite GitHub README](https://github.com/toeverything/blocksuite)
- [Yjs Docs](https://docs.yjs.dev/)

### 3.2 BlockSuite / Yjs 值得借鉴的 5 个点

1. **共享文档状态优先**
   - 真相源不是“文件系统上的最终文本”，而是内存中的共享文档状态。

2. **CRDT 自动合并**
   - 多人并发编辑时，不优先走悲观锁或手工冲突弹窗，而是先自动合并可合并的修改。

3. **Awareness / Presence 分层**
   - 谁在线、谁在编辑、光标在哪、AI 正在修改哪里，这些状态不直接写入文档内容。

4. **Subdocuments / 分文件协同**
   - 一个工作区不必是一个超大协同对象，可以每个文件一个独立协同文档，按需加载。

5. **Editor binding**
   - Yjs 不只适合块编辑器，也适合代码编辑器，可接 `CodeMirror` 或 `Monaco`。

## 4. 哪些部分不适合直接照搬

### 4.1 不适合把代码文件直接“BlockSuite 化”

`BlockSuite` 更偏块编辑文档与知识型编辑器，不适合直接替代当前的代码文件编辑体验。

对于 `js / py / html / json / yaml / md` 这类文件，未来更合理的路线是：

1. 保持现有代码编辑器或升级到更强的代码编辑器绑定。
2. 在数据层接入 `Yjs`。
3. 不把代码文件本体改造成 BlockSuite 页面模型。

### 4.2 Office 文件不适合统一进 BlockSuite

`docx / xlsx / pptx` 的在线编辑能力更适合继续交给 ONLYOFFICE。

原因：

1. ONLYOFFICE 已经是项目当前在线 Office 文档能力的既有方向。
2. Office 文件格式、协同和保存回写链路与代码/纯文本文件不同。
3. 强行把 Office 协同抽象成与文本文件完全同构，会显著增加复杂度。

## 5. 对 Soul Desktop 的推荐路线

### 5.1 第一阶段：先补“并发写保护”

这一步比直接做实时协同更重要。

建议：

1. 远程文件读取返回：
   - `content`
   - `versionToken`
2. `versionToken` 至少包含：
   - `mtime`
   - `size`
   - 最好再加 `hash`
3. 保存时提交：
   - `content`
   - `baseVersionToken`
4. Core 保存前校验当前版本：
   - 一致则保存
   - 不一致则返回 `409 conflict`

目标：

1. 先杜绝静默覆盖。
2. 让用户、OpenClaw、其他人对同一文件的并发修改至少是“可检测”的。

### 5.2 第二阶段：文本文件进入冲突处理

收到 `409` 后，不应该只报错，而应该提供：

1. 重新加载远端版本。
2. 查看差异。
3. 覆盖保存。
4. 另存为副本。

对文本文件建议使用三方信息：

1. `base`
2. `local draft`
3. `remote latest`

优先尝试自动 merge，无法安全 merge 时再进入冲突视图。

### 5.3 第三阶段：引入真正协同编辑

对 `md / js / py / html / json / yaml` 这类文本文件，推荐路线是：

1. 每文件一个 `Y.Doc`
2. WebSocket provider
3. Presence / Awareness
4. `CodeMirror + Yjs` 绑定
5. OpenClaw 改成协同参与者，而不是继续直接写文件系统

这时文件系统不再是编辑过程的唯一真相源，而是持久化结果。

## 6. 推荐的文件类型策略

### 6.1 文本类

适用：

- `md`
- `js / ts / jsx / tsx`
- `py`
- `html / css`
- `json / yaml / toml / ini`

策略：

1. 短期：版本保护 + diff/merge
2. 中期：`Yjs + CodeMirror`

### 6.2 Office 类

适用：

- `docx`
- `xlsx`
- `pptx`

策略：

1. 继续走 ONLYOFFICE
2. 把协同留在 ONLYOFFICE 文档链路内部解决

### 6.3 二进制类

适用：

- 图片
- 音视频
- 其他不可 merge 文件

策略：

1. 不做自动 merge
2. 只做版本检测、覆盖确认和另存为副本

## 7. 最终结论

### 7.1 明确结论

1. **可以参考 BlockSuite**
2. **但应参考的是其基于 Yjs 的协同数据模型，而不是直接把文件模块改造成 BlockSuite 编辑器**
3. **当前项目最紧急的问题不是缺少协同算法，而是缺少并发写保护**

### 7.2 推荐决策

推荐按以下顺序推进：

1. 普通远程文本文件先补 `versionToken + 409 conflict`
2. Desktop 增加冲突检测与 merge 入口
3. 文本文件逐步升级到 `Yjs + CodeMirror`
4. Office 文件继续走 ONLYOFFICE
5. 未来多 AI / 多人协作时，统一接入 presence 与协同会话层

### 7.3 不推荐决策

1. 不建议在当前阶段直接把整个文件模块重写成 BlockSuite
2. 不建议在没有版本保护的前提下直接做多人 / 多 AI 并发写入
3. 不建议用同一套协同方案强行统一文本文件与 Office 文件

## 8. 后续建议

下一步如果进入正式研发，应单独 formalize 一个新的 Desktop 主题：

1. `远程文本文件并发写保护`
2. `冲突检测与 merge 交互`
3. `Yjs 协同编辑底座`

建议先把第一项作为 MVP 立项。

# ISS-021：soul-desktop Markdown 编辑时发生跨文件串写保存

> 状态：待修复  
> 发现日期：2026-03-23  
> 模块：`soul-desktop/src/desktop/components/DesktopPreviewPane.vue`、`soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`、`soul-desktop/src/desktop/components/DesktopBlockSuiteMarkdownEditor.vue`、`soul-desktop/src/desktop/utils/editor-tabs.mjs`

---

## 一、问题描述

在 `soul-desktop` 中编辑 Markdown 文件时，存在“当前保存的是 `user.md`，但实际被写进去的是另一个文件（如 `soul.md`）内容”的风险。

当前用户反馈现象为：

1. 打开 `user.md`
2. 进行编辑
3. 点击保存
4. 最终 `user.md` 中出现了 `soul.md` 的内容

从静态代码分析看，这不是底层文件写入 API 把路径写错了，而更像是“编辑器内部文档状态、父层 draft、当前 active tab”三者在异步切换过程中发生了错位。

---

## 二、疑似复现链路

以下链路与现象高度吻合：

1. 先打开 `soul.md` 并产生编辑
2. 在 BlockSuite 编辑器尚未把变更同步回父组件前，切换到 `user.md`
3. `user.md` 成为当前 active tab
4. 旧文件 `soul.md` 的延迟回写仍然到达父层
5. 父层没有校验“这次更新来自哪个文件”，而是直接把内容写入当前 active tab 的 draft
6. 用户此时点击保存
7. `user.md` 路径被正常保存，但保存的正文已经被旧文件内容污染

该问题不仅可能出现在本地文件预览路径，也可能出现在远程文件预览路径，因为两者共用了同一个 Markdown 编辑器组件。

---

## 三、根因分析

### 3.1 BlockSuite 的延迟回写可能把旧文件内容写入当前 tab

`DesktopBlockSuiteMarkdownEditor.vue` 中，文档变更不会立即同步到父层，而是经过 300ms 延迟：

- `DesktopBlockSuiteMarkdownEditor.vue:323-333`

关键逻辑：

1. `scheduleModelEmit()` 为变更设置 `setTimeout(..., 300)`
2. 定时器触发时调用 `getContent()`
3. 然后执行 `emit('update:modelValue', content)`

与此同时，文件切换使用的是异步 `replaceDoc()`：

- `DesktopBlockSuiteMarkdownEditor.vue:579-600`

这意味着：

1. 旧文件的延迟回写可能晚于切文件动作发生
2. 当回写真正触发时，父层当前 active tab 已经变成另一个文件
3. 旧内容就有机会写入当前文件对应的 draft

更关键的是，这个组件只监听 `props.modelValue`，不监听 `props.filePath`：

- `DesktopBlockSuiteMarkdownEditor.vue:816-822`

因此文件切换并不会基于“文件身份”强制重建或重置内部文档状态，而是依赖 `modelValue` 的变化来驱动文档替换。这使得跨文件状态残留的风险进一步增大。

### 3.2 父层接收编辑器更新时没有携带来源文件身份

本地预览路径中，父层在收到编辑器回调后，直接把更新写入当前 active tab：

- `DesktopPreviewPane.vue:217-220`

远程预览路径中也是同样模式：

- `DesktopRemotePreviewPane.vue:145-147`

这两处逻辑的问题是：

1. 子组件只回传了新的文本内容
2. 父层没有校验这次更新属于哪个 `filePath`
3. 只要 active tab 已经切到别的文件，旧回调就会污染当前文件 draft

而真正写盘时使用的是“当前文件路径 + 当前 draft”：

- 本地：`DesktopPreviewPane.vue:144-165`
- 远程：`DesktopRemotePreviewPane.vue:293-334`

因此底层写盘目标本身未必错，但写入内容来源已经错位。

### 3.3 `ensureEditorTab()` 带有隐式切换 activePath 的副作用

`editor-tabs.mjs` 中的 `ensureEditorTab()` 在“确保 tab 存在”的同时，会直接修改 `state.activePath`：

- `editor-tabs.mjs:27-37`

这会放大整个问题，因为它被多个路径复用：

1. `loadEditorTabContent()` 内部会调用 `ensureEditorTab()`
2. `updateEditorTabDraft()` 内部也会调用 `ensureEditorTab()`
3. `markEditorTabSaved()` 内部同样调用 `ensureEditorTab()`

结果是：

1. 某些本来只是“更新 tab 内容”的动作，会顺手把 active tab 切换过去
2. 如果异步读文件请求乱序返回，慢返回的旧请求可能重新抢占 activePath
3. 后续保存、引用、打开外部程序等行为都会建立在错误的 active file 上

### 3.4 `loadFile()` 没有防乱序保护，旧请求可能抢回当前文件

`DesktopPreviewPane.vue:118-141` 中的 `loadFile(relativePath)` 会先 `await props.adapter.read(relativePath)`，然后调用 `loadEditorTabContent()`。

由于没有请求序号、取消机制或“当前仍然是这个文件吗”的校验：

1. 用户连续切换多个文件时
2. 旧文件读取请求若慢于新文件返回
3. 旧请求回包后仍会更新 `current` 和 tab 状态
4. 并可能借由 `ensureEditorTab()` 抢回 `activePath`

这会让“当前看到的文件”“当前保存的目标文件”“当前 draft 来源”进一步失去一致性。

### 3.5 Markdown 内链打开流程也存在先切 tab 再保存的时序问题

`DesktopPreviewPane.vue:223-228` 中，`handleEditorOpenLink()` 先执行：

1. `ensureEditorTab(editorState, filePath)`
2. 再调用 `activateTab(filePath)`

而 `activateTab()` 的自动保存逻辑依赖当前 `activeTab`：

- `DesktopPreviewPane.vue:199-215`

这意味着链接打开过程中，`activePath` 可能已经提前切走，导致原文件未保存修改无法被正确识别或处理。

---

## 四、影响范围

当前静态分析判断，风险范围包括：

1. 本地工作区 Markdown 文件编辑
2. 远程工作区 Markdown 文件编辑
3. Markdown 文件之间快速切换
4. 切换后立即保存
5. 点击 Markdown 内链打开另一个工作区文件
6. 输入后立即 `Cmd+S` 或点击保存

其中第 6 点还有一个额外风险：由于 BlockSuite 采用延迟回写，用户刚输入内容就立即保存时，父层 `dirty` 状态可能尚未更新，导致保存动作无效或保存旧内容。

---

## 五、现有测试缺口

当前仓库中与该区域最接近的测试主要是检查“Markdown 使用 BlockSuite 编辑器”，例如：

- `soul-desktop/tests/code-editor-cm6.test.mjs:77-110`

但缺少以下行为级回归测试：

1. 两个 Markdown 文件快速切换后保存
2. 旧文件延迟回调不会污染新文件 draft
3. 切换 tab 时未保存修改的自动保存/拦截行为
4. Markdown 内链跳转时的保存一致性

因此这类串写问题目前很容易逃过现有测试。

---

## 六、建议修复方向

建议按优先级处理：

1. 为 `DesktopBlockSuiteMarkdownEditor` 的变更回调携带 `filePath`，父层按来源文件更新对应 draft，而不是默认更新当前 active tab。
2. 在文件切换或组件卸载前，清理或强制 flush `dirtyEmitTimer`，避免旧文件延迟回写在切换后继续生效。
3. 在本地和远程预览中，为 Markdown 编辑器按 `filePath` 增加显式 `key`，确保切文件时编辑器实例重建，避免内部文档状态跨文件复用。
4. 去掉 `ensureEditorTab()` 的“隐式切换 activePath”副作用，把“确保 tab 存在”和“切换 active tab”拆成两个明确动作。
5. 为 `loadFile()` 增加防乱序保护，例如请求序号、最后一次请求校验或取消机制。
6. 补充回归测试，至少覆盖：
   - `soul.md` 编辑后立即切到 `user.md`
   - 延迟回写不能污染 `user.md`
   - 保存只能写当前文件自己的 draft

---

## 七、结论

当前最可疑的主因不是“保存时路径写错”，而是：

1. BlockSuite Markdown 编辑器存在延迟同步
2. 父层 draft 更新没有绑定来源文件
3. tab 管理工具存在隐式切换 activePath 的副作用
4. 异步读文件和 tab 切换之间缺少时序保护

这几条叠加后，就足以造成“用户正在保存 `user.md`，但实际被写进去的是 `soul.md` 内容”的结果。

本 issue 基于静态代码分析整理，尚未在桌面端做交互级复现录屏或自动化复现。

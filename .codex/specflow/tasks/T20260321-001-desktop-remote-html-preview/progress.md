# 进度记录（progress）

## 1. 看板
- TODO：无
- DOING：Step 4 缓存、安全与实机联调收口
- DONE：Step 1 远程 HTML 预览方案冻结与任务初始化
- DONE：Step 2 Electron 主进程 Preview Server 最小链路
- DONE：Step 3 远程文件预览区 HTML 模式
- BLOCKED：无

## 2. 执行日志

### Step 1
- 开始时间：2026-03-21 21:20
- 改动前说明：
  - 本步目标：冻结远程工作区 HTML 页面预览服务方案，并建立独立 SpecFlow 任务。
  - 预计修改文件：`docs/plans/desktop/desktop-017-remote-html-preview-server-design-v1.md`、`.codex/specflow/tasks/T20260321-001-desktop-remote-html-preview/*`、`.codex/specflow/ACTIVE_TASK`、`.codex/specflow/index.md`、`docs/desktop/work-items.md`、`docs/desktop/mainline.md`、`docs/desktop/modules/workbench-and-workspace.md`、`docs/desktop/README.md`。
  - 明确不修改边界：不改 `soul-desktop` 主进程或 renderer 代码；不实现 preview server；不顺手处理本地工作区 HTML。
  - 风险与回滚点：若索引和 ACTIVE_TASK 同步不全，会导致任务视图不一致；必要时可整体回滚本次文档变更与任务目录。
- 中间结果（2026-03-21 21:28）：
  - 已冻结 remote-first 方案：Electron 主进程 Preview Server + Renderer iframe 预览。
  - 已新增正式设计文档：`docs/plans/desktop/desktop-017-remote-html-preview-server-design-v1.md`。
  - 已新增 SpecFlow 任务：`T20260321-001-desktop-remote-html-preview`。
  - 已将 `desktop-017` 挂到 Desktop 文档索引，并准备切换 `ACTIVE_TASK` 到 `T20260321-001`。
- 验证结果（2026-03-21 21:31）：
  - `git diff --check -- docs/plans/desktop/desktop-017-remote-html-preview-server-design-v1.md .codex/specflow/tasks/T20260321-001-desktop-remote-html-preview/* .codex/specflow/ACTIVE_TASK .codex/specflow/index.md docs/desktop/work-items.md docs/desktop/mainline.md docs/desktop/modules/workbench-and-workspace.md docs/desktop/README.md` 通过。
- 当前状态：
  - Step 1 已完成，当前进入 Step 2，开始实现 Electron 主进程 Preview Server 最小链路。

### Step 2
- 开始时间：2026-03-21 21:32
- 改动前说明：
  - 本步目标：在 Electron 主进程实现远程 HTML Preview Server，保证 `html/js/css/img/json/font` 等静态资源按工作区根目录回源。
  - 预计修改文件：`soul-desktop/electron/preview-server.mjs`、`soul-desktop/electron/main.mjs`、`soul-desktop/electron/preload.mjs`、`soul-desktop/electron/cloud-manager.mjs`、`soul-desktop/src/desktop/api/desktop.ts`、`soul-desktop/src/desktop/types.ts`。
  - 明确不修改边界：不支持本地工作区 HTML；不支持 SSR/dev server；不引入 webview 或 BrowserView。
  - 风险与回滚点：若 root-relative 资源无法命中，会导致只显示 HTML 壳不显示样式/脚本；必要时可先回退到源码模式，不影响现有文本编辑。
- 中间结果（2026-03-21 22:05）：
  - 已新增 `preview-server.mjs`，采用独立本地端口的 per-session preview server 方案，解决 root-relative 资源路径丢失问题。
  - 已在 `main/preload/api/types` 打通 `createRemoteHtmlPreview / disposeRemoteHtmlPreview` bridge。
  - 已新增 `fetchRemoteFileAsset()`，供 Preview Server 按请求回源远程文件。
- 验证结果（2026-03-21 22:11）：
  - `node --check soul-desktop/electron/preview-server.mjs soul-desktop/electron/main.mjs soul-desktop/electron/preload.mjs soul-desktop/electron/cloud-manager.mjs` 通过。
  - `cd soul-desktop && node --test tests/preview-server.test.mjs tests/remote-html-preview.test.mjs` 通过。
  - `cd soul-desktop && npx vite build` 通过。
- 当前状态：
  - Step 2 已完成，当前进入 Step 3，将 HTML 页面预览接到远程文件预览区。

### Step 3
- 开始时间：2026-03-21 22:12
- 改动前说明：
  - 本步目标：在远程文件预览区增加 HTML 页面模式，默认显示页面渲染，同时保留源码查看与保存能力。
  - 预计修改文件：`soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`、测试文件。
  - 明确不修改边界：不改本地文件预览面板；不做双栏源码+页面同屏；不做运行时 console。
  - 风险与回滚点：若 iframe 模式影响现有文本编辑，可退回源码默认模式，保留预览按钮入口。
- 中间结果（2026-03-21 22:18）：
  - 已在 `DesktopRemotePreviewPane.vue` 新增 HTML `页面/源码` 切换、刷新页面、浏览器打开与错误态。
  - HTML 预览默认走 iframe，本地保存后可刷新回看远程文件最新内容。
- 验证结果（2026-03-21 22:20）：
  - `cd soul-desktop && node --test tests/preview-server.test.mjs tests/remote-html-preview.test.mjs` 通过。
  - `cd soul-desktop && npx vite build` 通过。
  - `cd soul-desktop && git diff --check -- electron/preview-server.mjs electron/main.mjs electron/preload.mjs electron/cloud-manager.mjs src/desktop/components/DesktopRemotePreviewPane.vue src/desktop/api/desktop.ts src/desktop/types.ts tests/preview-server.test.mjs tests/remote-html-preview.test.mjs` 通过。
- 当前状态：
  - Step 3 已完成，当前进入 Step 4，准备做 Windows desktop 实机联调与收口。

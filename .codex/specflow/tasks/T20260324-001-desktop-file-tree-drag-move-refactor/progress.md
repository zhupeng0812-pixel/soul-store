# 进度记录（progress）

## 1. 看板
- DOING：无
- DONE：Step 1 设计冻结与任务初始化
- DONE：Step 2 统一 move pipeline
- DONE：Step 3 重写远程文件树拖拽链路
- DONE：Step 4 增强交互与冲突处理
- BLOCKED：无

## 2. 执行日志

### Step 1
- 开始时间：2026-03-24
- 改动前说明：
  - 本步目标：把文件树拖拽移动重构方案沉淀成正式设计文档，并建立独立 SpecFlow 任务。
  - 预计修改文件：`docs/plans/desktop/desktop-020-file-tree-drag-move-refactor-design-v1.md`、`.codex/specflow/tasks/T20260324-001-desktop-file-tree-drag-move-refactor/*`、索引文件。
  - 明确不修改边界：不改 `soul-desktop` 和 `soulstore-core` 业务代码；不直接修拖拽；不影响 `desktop-019` 已有实现。
  - 风险与回滚点：若 active task 和索引同步不完整，会造成任务视图混乱；回滚时只需撤回新增任务和文档索引。
- 中间结果（2026-03-24）：
  - 已新增 `desktop-020` 设计文档，明确旧方案失败原因和新架构。
  - 已建立任务 `T20260324-001-desktop-file-tree-drag-move-refactor`。
  - 已更新 ACTIVE_TASK 和任务索引。
- 验证结果（2026-03-24）：
  - 新增设计文档与任务文件 diff 正常。
  - `.codex/specflow/*` 新文件通过文档级检查。
  - `docs/desktop/*.md` 索引文件沿用仓库原有 `CRLF` 风格，对它们执行 `git diff --check` 会误报整文件 trailing whitespace，本步未重刷换行符，避免扩大无关 diff。
- 当前状态：
  - Step 1 已完成，下一步进入 Step 2，开始抽离统一 move pipeline。

### Step 2
- 开始时间：2026-03-24
- 改动前说明：
  - 本步目标：把远程文件树中的拖拽移动和右键“移动”统一改成父层接管的 move pipeline，先解决保存守卫、选中项、tabs、preview 状态脱节的问题。
  - 预计修改文件：`soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`、新增共享 helper。
  - 明确不修改边界：不重写拖拽视觉交互；不处理本地文件树；不改后端移动接口；不实现目标存在覆盖策略。
  - 风险与回滚点：若父层路径重写不完整，会影响 `selectedFile/openTabs/activeTab`；回滚点是恢复为树组件内部直接调用 `renameFile` 的旧逻辑。
- 中间结果（2026-03-24）：
  - 远程文件树新增 `request-move` 事件，树组件不再直接执行 move。
  - 文件页与协作工作台页新增统一的远程 move 处理函数，移动前会先走 `previewPane.save({ silent: true })`。
  - 新增 `remote-file-move.mjs`，统一处理移动后的路径、选中项和 tabs 重写。
- 验证结果（2026-03-24）：
  - `cd soul-desktop && node --test tests/remote-file-move-pipeline.test.mjs` 通过。
  - 相关文件 `git diff --check` 通过。
  - `cd soul-desktop && npx vite build` 未通过，原因仍是环境缺少 `@rollup/rollup-linux-x64-gnu` 可选依赖，不是本步引入的新编译错误。
  - `cd soul-desktop && npx vue-tsc --noEmit -p tsconfig.app.json --pretty false` 在当前环境里长时间无返回，本步不将其记为完成验证。
- 当前状态：
  - Step 2 已完成，下一步进入 Step 3，开始替换旧的远程文件树拖拽链路。

### Step 3
- 开始时间：2026-03-24
- 改动前说明：
  - 本步目标：把远程文件树拖拽入口从“整行可拖”改成“显式拖拽手柄”，并补根区 drop target 的基础视觉反馈。
  - 预计修改文件：`DesktopRemoteFileTree.vue`、`DesktopIcon.vue`、`desktop-icon-names.ts`、远程文件树相关测试。
  - 明确不修改边界：不做自动展开；不做自动滚动；不处理目标存在冲突；不动本地文件树。
  - 风险与回滚点：若手柄触发条件过严，可能出现首次拖不起来；回滚点是恢复为整行 `draggable` 的旧入口。
- 中间结果（2026-03-24）：
  - 远程文件树新增显式拖拽手柄，只有从手柄开始拖才会进入拖拽链路。
  - 根区新增 drop target 视觉态，目录目标态和源节点 dragging 态继续保留。
  - 修正了组件测试，使其不再依赖旧的 tree-local move 实现。
- 验证结果（2026-03-24）：
  - `cd soul-desktop && node --test tests/remote-file-tree-drag.test.mjs tests/remote-file-tree-context-menu.test.mjs tests/remote-file-move-pipeline.test.mjs` 通过。
  - 相关文件 `git diff --check` 通过。
- 当前状态：
  - Step 3 已完成，下一步进入 Step 4，开始补自动展开、自动滚动和目标存在处理。

### Step 4
- 开始时间：2026-03-24
- 改动前说明：
  - 本步目标：在新的拖拽手柄和父层 move pipeline 基础上，补齐目录 hover 自动展开、树容器自动滚动，以及目标已存在时的前端预检查。
  - 预计修改文件：`DesktopRemoteFileTree.vue`、`remote-file-move.mjs`、两个父层 view、相关测试。
  - 明确不修改边界：不改本地文件树；不新增后端冲突接口；不引入覆盖移动。
  - 风险与回滚点：自动滚动和自动展开如果触发过敏，可能影响拖拽稳定性；回滚点是保留 Step 3 的拖拽手柄和根区反馈，但移除自动展开/滚动逻辑。
- 中间结果（2026-03-24）：
  - 远程文件树已支持目录 hover `600ms` 自动展开与加载。
  - 远程文件树已支持靠近滚动容器上下边缘时自动滚动。
  - 父层 move pipeline 在执行 `renameFile` 前会先检查目标目录是否已有同名项，并返回明确错误。
- 验证结果（2026-03-24）：
  - `cd soul-desktop && node --test tests/remote-file-tree-drag.test.mjs tests/remote-file-tree-context-menu.test.mjs tests/remote-file-move-pipeline.test.mjs` 通过。
  - 相关文件 `git diff --check` 通过。
- 补充修复（2026-03-24）：
  - 通过检查 `naive-ui` 的 `TreeNode` / `TreeNodeContent` 实现，确认 `block-line` 模式下节点级 `draggable/onDragstart` 会被框架覆盖，导致上一版“先 arm 节点再拖”的方案在真实界面里根本起不来拖拽。
  - 已把拖拽起点改成“拖拽手柄元素自身可拖拽”，不再依赖被 `NTree` 覆盖的节点级拖拽属性。
  - 补充后再次执行 `cd soul-desktop && node --test tests/remote-file-tree-drag.test.mjs tests/remote-file-tree-context-menu.test.mjs tests/remote-file-move-pipeline.test.mjs`，通过。
- 方案收敛（2026-03-25）：
  - 已按产品决策放弃“文件前后排序”方向，拖拽目标继续收紧为“移入目录”或“移到工作区根目录”。
  - 远程文件树拖拽已彻底切回 `NTree` 原生 `draggable + allowDrop + onDrop` 体系，不再混用拖拽手柄和节点级原生 DOM 拖拽。
  - `allowDrop` 只接受 `inside`，父层 `move pipeline` 继续负责保存守卫、路径重写、tabs/preview 同步和冲突提示。
  - `cd soul-desktop && node --test tests/remote-file-tree-drag.test.mjs tests/remote-file-tree-context-menu.test.mjs tests/remote-file-move-pipeline.test.mjs` 再次通过。
- 体验修复（2026-03-25）：
  - 已在 `dragstart` 时显式设置透明 drag image，避免 Electron/Chromium 默认抓取整块文件树和左侧面板作为拖拽虚影。
  - 不改变拖拽语义，只修正视觉反馈。
- 命中区修正（2026-03-25）：
  - 目录拖拽目标已从“只能命中文件夹节点行”放宽为“命中该目录内部任意可见区域”。
  - 当鼠标落在已展开目录内的文件节点上时，会自动映射到其父目录，等同于“拖入该目录”。
  - 这同时消除了文件节点上的禁止图标，只要其父目录是有效目标，就显示为可拖入状态。
  - `cd soul-desktop && node --test tests/remote-file-tree-drag.test.mjs tests/remote-file-tree-context-menu.test.mjs tests/remote-file-move-pipeline.test.mjs` 通过。
- 当前状态：
  - Step 4 已完成，当前实现已收敛到“仅目录/根目录拖动”的稳定方案，下一步建议进入真实 Desktop 联调，验证目录内部拖拽、根目录拖拽和目标冲突提示的实际体验。

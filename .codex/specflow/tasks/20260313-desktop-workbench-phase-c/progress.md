# 进度记录（Progress）

## 1. 看板
- TODO：Step 4, Step 5
- DOING：Step 3
- DONE：Step 1
- BLOCKED：Step 2 仍有残留阻塞，工作区级快捷键与输入焦点冲突验证未完成；按用户指令已先并行推进 `C1`

## 2. 执行日志

### Step 1
- 开始时间：2026-03-13
- 改动前说明：
  - 本步目标：初始化 `desktop-003` 的 `Phase C` 任务，输出公开工作清单并冻结执行顺序。
  - 预计修改文件：`.codex/specflow/ACTIVE_TASK`、`.codex/specflow/tasks/20260313-desktop-workbench-phase-c/**`、`docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md`
  - 明确不修改的边界：不开始写 `Phase C` 业务代码，不改现有 `B2/B3` 实现。
  - 风险点与回滚点：如果边界定义过宽，会把 `Phase C` 重新扩成新功能迭代；可删除任务目录和工作清单回滚。
- 改动后结果：
  - 已创建 `20260313-desktop-workbench-phase-c` specflow 任务目录。
  - 已写入 `spec.md / plan.md / progress.md / acceptance.md`。
  - 已新增公开工作清单 `docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md`。
  - 当前活动任务已切换到 `20260313-desktop-workbench-phase-c`。

### Step 2
- 开始时间：2026-03-13
- 改动前说明：
  - 本步目标：完成 `C0` 人工冒烟清单与结果记录模板，随后按清单执行关键路径检查。
  - 预计修改文件：`docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md`、`progress.md`
  - 明确不修改的边界：不改业务代码，不提前进入 `C1` 文案统一。
  - 风险点与回滚点：如果清单缺项，后续回归会漏测；可回滚新增清单并重写。
- 当前进展：
  - 已新增 `docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md`，覆盖启动、命令面板、Quick Open、全局快捷键、工作区快捷键、技能页入口和输入焦点冲突。
  - 已确认 Windows 启动脚本 `scripts/start-windows-electron.ps1` 可正常拉起 Vite 与 Electron，`http://127.0.0.1:7175/@vite/client` 返回 `200`。
  - 已完成第一轮桌面端人工冒烟并产出结果文档 `docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md`。
  - 已验证通过的项：
    - 应用可启动并进入桌面端主界面。
    - `Ctrl+Shift+P` 打开命令面板。
    - `Ctrl+K` 打开命令面板。
    - `Ctrl+P` 打开 `Quick Open`。
    - `Ctrl+Shift+F` 打开搜索入口。
    - `Ctrl+,` 打开设置工作台。
    - `Ctrl+P -> 设置` 可执行并跳转到设置页。
    - `Ctrl+Shift+F -> 打开技能中心搜索` 可执行并跳转到技能页。
    - `Ctrl+Shift+N` 可打开“申请远程 Claw 实例”弹窗。
  - 已发现失败项：
    - `Ctrl+Shift+A` 在工作区列表页会进入异常遮罩态，`Esc` 无法恢复，影响后续继续验证。
  - 当前阻塞：
    - 工作区级 `Ctrl+1 / Ctrl+2 / Ctrl+3` 和文件页快捷键验证仍未完成。
    - 屏幕抓取依赖窗口置顶，桌面上其他应用抢焦点会污染截图；该问题已通过 `SetWindowPos(TopMost)` 缓解，但键盘序列在工作区级场景仍不稳定。
- 与原计划差异：
  - 原计划希望在本步直接完成整套 `C0` 人工冒烟；实际完成的是“全局命令层 + 关键导航路径”的第一轮验证，工作区级快捷键仍需补测。
- 遗留风险与下一步：
  - 下一步优先处理 `Ctrl+Shift+A` 失效/异常遮罩问题，随后回到工作区级 `Ctrl+1 / Ctrl+2 / Ctrl+3`、文件页快捷键和输入焦点冲突补测。

### Step 3
- 开始时间：2026-03-13
- 改动前说明：
  - 本步目标：进入 `C1`，统一首页、工作区、工作区详情、技能页和设置页的高频反馈语气与空态文案。
  - 预计修改文件：`soul-desktop/src/desktop/copy/feedback.ts`、`soul-desktop/src/desktop/views/DesktopHomeView.vue`、`soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`、`soul-desktop/src/desktop/views/DesktopSkillsView.vue`、`soul-desktop/src/desktop/views/DesktopSettingsView.vue`
  - 明确不修改的边界：不改业务逻辑，不新增后端契约，不在本步处理 `C2/C3` 帮助入口或 README。
  - 风险点与回滚点：桌面端部分 Vue 文件存在中文编码噪声，直接批量替换文案有命中风险；可回滚到本步涉及的反馈文案文件。
- 当前进展：
  - 已新增共享反馈文案模块 `soul-desktop/src/desktop/copy/feedback.ts`，收口空态、成功提示、失败兜底和危险操作确认文案。
  - 已接入 [DesktopHomeView.vue](/D:/code/soul-store/soul-desktop/src/desktop/views/DesktopHomeView.vue)：
    - 最近工作区空态
    - 桌面引导完成提示
    - 远程实例重启/删除成功与失败提示
    - 删除确认文案
  - 已接入 [DesktopWorkspacesView.vue](/D:/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspacesView.vue)：
    - 登录前空态
    - 无远程实例/申请记录空态
    - 远程列表与申请记录加载失败兜底
    - 申请创建/重试/删除、实例重启/删除提示
    - 删除确认文案
  - 已接入 [DesktopWorkspaceView.vue](/D:/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceView.vue)：
    - 工作区加载提示
    - 远程校验与刷新失败兜底
    - 工作区不可访问标题与按钮文案
    - 工作区缺失空态
  - 已接入 [DesktopSkillsView.vue](/D:/code/soul-store/soul-desktop/src/desktop/views/DesktopSkillsView.vue)：
    - 当前视图空态描述切换到共享口径
    - 技能页已引入统一反馈文案模块，后续会继续收消息提示
  - `DesktopSettingsView.vue` 由于文件编码噪声，当前还未完成切换，留到本步下一轮继续处理。
  - 已执行验证：`npm run build` 通过。
- 与原计划差异：
  - 原计划希望一次性完成 5 个页面的反馈统一；本轮先稳住 4 个页面和共享文案层，设置页留到下一轮继续。
- 遗留风险与下一步：
  - 先继续完成 `DesktopSettingsView.vue` 的反馈统一，再决定是否把 `Skills` 页的操作提示全部切到共享口径。

### Step 3 Update
- 日期：2026-03-13
- 完成：收口 `DesktopSettingsView.vue` 与 `DesktopSkillsView.vue` 的剩余反馈提示；重写共享文案模块 `soul-desktop/src/desktop/copy/feedback.ts`，统一 `Settings / Skills` 的成功、失败、空态和登录态文案。
- 关键处理：为了绕过既有中文编码噪声，采用函数块与模板块级替换接线共享文案；`DesktopSettingsView.vue` 另外把模板条件提成脚本侧布尔计算，规避 `vue-tsc` 的模板分支收窄报错。
- 验证：`D:\code\soul-store\soul-desktop` 下 `npm run build` 通过；剩余只有既有的大 chunk warning。
- 下一步：进入 `C2`，收帮助入口和快捷键说明。
### Step 4 Update
- 日期：2026-03-13
- 完成：在 `DesktopCommandPalette.vue` 增加帮助概览条，直接展示命令面板、快速打开、搜索入口、设置的全局快捷键；在 `DesktopSettingsView.vue` 的 About 区块新增固定帮助入口，统一收口快捷键帮助、命令面板、快速打开和搜索入口。
- 关键处理：`DesktopSettingsView.vue` 中途出现过编码污染，已基于 `HEAD` 干净版本重建后重新增量补丁，避免把损坏文本继续扩散。
- 验证：`D:\code\soul-store\soul-desktop` 下 `npm run build` 通过；剩余只有既有的大 chunk warning。
- 下一步：进入 `C3/C4`，补 README、使用说明和桌面端体验回归清单。

### Step 2 Follow-up
- Date: 2026-03-13
- Completed: Added a `Playwright + Electron` real-window rerun for the shortcut paths that were previously blocked after the first manual smoke pass.
- Verified:
  - `Ctrl+B` now toggles the sidebar on `#/desktop/workspaces` without producing a modal mask or stuck overlay.
  - Local workspace `Ctrl+1 / Ctrl+2 / Ctrl+3` now switches between collaborate, files, and runtime as expected.
  - Remote workspace `Ctrl+3` remains on the base workspace route and does not jump to an unsupported runtime page.
- Evidence:
  - `docs/tests/desktop/desktop-003-phase-c-shortcuts-rerun-20260313.md`
  - `output/playwright/desktop-shortcuts-smoke-20260313/`
- Impact: the old `Ctrl+Shift+A` blocker is retired from the active blocker list after the shortcut remap to `Ctrl/Cmd+B`; remaining `C0` gaps are now file-page shortcuts, collaborate-page shortcuts, and input-focus conflict verification.

### Step 2 Page Shortcut Follow-up
- Date: 2026-03-13
- Completed: Added a second `Playwright + Electron` real-window rerun for Files and Collaborate page shortcuts on a temporary local workspace fixture.
- Verified:
  - `Ctrl+Shift+E` focuses the Files tree shell on `#/desktop/workspaces/{id}/files`.
  - `F5` on the Files page keeps the route stable, preserves the in-window marker, and does not produce a modal mask.
  - `Ctrl+Shift+L` focuses the Collaborate composer on `#/desktop/workspaces/{id}`.
  - `F5` on the Collaborate page keeps the route stable, preserves the in-window marker, and does not produce a modal mask.
- Blocked:
  - `Ctrl+Enter` could not be fully verified in the current environment because Desktop settings currently expose `0` enabled models, so the local collaborate view cannot form a valid send state.
  - Files-page `F2` and `Delete` remain uncovered in this pass because both commands are intentionally gated to `remote_shell` workspaces with a selectable remote entry.
- Evidence:
  - `docs/tests/desktop/desktop-003-phase-c-page-shortcuts-rerun-20260313.md`
  - `output/playwright/desktop-remaining-shortcuts-smoke-20260313/`
- Impact: page-level focus and refresh shortcuts now have current real-window evidence; active `C0` gaps are narrowed to input-focus conflict verification, remote-only file mutations, and a collaborate send rerun in a model-enabled environment.

### Step 2 Input Focus Follow-up
- Date: 2026-03-13
- Completed: Ran a dedicated `Playwright + Electron` input-focus smoke, found a real shortcut-priority regression, fixed it in code, then reran the same scenarios to green.
- Regression found:
  - While a collaborate `TEXTAREA` or the Skills search `INPUT` was focused, `Ctrl+P`, `Ctrl+Shift+P`, `Ctrl+K`, `Ctrl+Shift+F`, and `Ctrl+,` still opened palettes or routed to Settings.
  - Root cause was `default-commands.ts` using `when: () => true` for several global default-shortcut commands, which bypassed the `isTextInput` guard.
- Fix shipped:
  - Added `whenNotTextInput` in `soul-desktop/src/desktop/commands/default-commands.ts` and applied it to the affected global shortcut commands.
  - Extended `soul-desktop/tests/desktop-commands.test.mjs` with a regression assertion that those command blocks are guarded by `whenNotTextInput`.
- Verified after fix:
  - Plain typing in the collaborate composer no longer triggers global commands.
  - `Ctrl+P`, `Ctrl+Shift+P`, `Ctrl+K`, `Ctrl+Shift+F`, and `Ctrl+,` are now suppressed in both the collaborate `TEXTAREA` and the Skills search `INPUT`.
  - `node --test tests/desktop-commands.test.mjs` passed.
  - `npm run build` passed.
- Remaining blockers:
  - Collaborate `Enter` / `Ctrl+Enter` send semantics still require at least one enabled local model.
  - Files rename-input conflict (`F2` / `Delete`) still requires a real `remote_shell` workspace with a selectable remote entry.
- Evidence:
  - `docs/tests/desktop/desktop-003-phase-c-input-focus-rerun-20260313.md`
  - `output/playwright/desktop-input-focus-smoke-20260313/`

### Step 5 Update
- 日期：2026-03-13
- 完成：重写 `soul-desktop/README.md`，补齐开发启动、登录前提、工作区、技能中心、设置、稳定全局快捷键、Windows 打包与已知限制；新增 `docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md`，作为后续固定回归清单。
- 关键处理：README 明确区分“当前稳定可用能力”和“仍在冒烟或存在已知问题的能力”，没有把 `Ctrl/Cmd+Shift+A` 和未收口的工作区级快捷键写成稳定承诺。
- 验证：本轮是文档更新；沿用上一轮 `npm run build` 通过结果，当前没有新增业务代码改动。
- 下一步：进入 `C5`，结合 checklist 做最终一轮回归收口，并把未完成的 `C0` 残项与已知 blocker 一并归档。

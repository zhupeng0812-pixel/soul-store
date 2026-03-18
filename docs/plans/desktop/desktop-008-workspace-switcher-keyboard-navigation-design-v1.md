---
id: desktop-008
title: Soul Desktop Workspace Switcher Keyboard Navigation Design V1
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-18
updated: 2026-03-18
related_docs:
  - docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md
  - docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md
  - soul-desktop/src/desktop/commands/default-commands.ts
  - soul-desktop/src/desktop/views/DesktopWorkspaceView.vue
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/T20260318-001-desktop-workspace-switcher
---
# Soul Desktop Workspace Switcher Keyboard Navigation Design V1

## 1. 背景

- Desktop 现在已经支持同时保留多个工作区状态，但标题栏和工作台顶部没有稳定展示全部工作区标签。
- 用户需要先用快捷键解决“多个工作区之间快速切换”的问题，不等待完整标签栏重构。
- 现有命令系统和 `Quick Open` 已经具备扩展基础，适合先落一个 `Workspace Switcher MVP`。

## 2. 目标

1. 允许用户通过快捷键在当前窗口会话里快速切换已打开工作区。
2. 切换时尽量保留当前视图语义，而不是每次都退回默认首页。
3. 不改 Electron 持久化 schema，不引入新的标题栏标签 UI。

## 3. 非目标

1. 不实现可见工作区标签栏。
2. 不实现工作区标签关闭、拖拽排序、多窗口同步。
3. 不重写 `Quick Open` 的整体信息架构。
4. 不引入用户自定义快捷键编辑器。

## 4. MVP 范围

### 4.1 工作区定义

- `已打开工作区` 指当前 Desktop 窗口会话中至少进入过一次的工作区。
- 该集合仅存在于 renderer 会话态，可使用 `sessionStorage` 保持窗口级连续性。
- 工作区删除或找不到时，从切换集合中自动移除。

### 4.2 快捷键

- `Ctrl+Tab`：切换到下一个已打开工作区
- `Ctrl+Shift+Tab`：切换到上一个已打开工作区
- `Ctrl+\``：切回上一个激活过的工作区
- `Mod+Alt+1..9`：按顺序跳转到第 1 到第 9 个已打开工作区

说明：

- 不使用 `Mod+1..4`，因为它们已被工作区面板模式切换占用。
- `Ctrl+Tab` 和 `Ctrl+Shift+Tab` 默认允许在文本输入焦点下触发，因为它们不承担文本输入语义。

## 5. 状态模型

新增一个 renderer 级 `workspace switcher` 会话状态，包含：

- `entries`：已打开工作区顺序数组
- `activeWorkspaceId`：当前激活工作区
- `previousWorkspaceId`：上一次激活工作区

`entries` 的规则：

1. 首次进入工作区时追加到数组末尾。
2. 再次激活已有工作区时只更新 `activeWorkspaceId`，不改变顺序。
3. 删除或找不到的工作区自动从数组移除。

这样得到的是“稳定标签顺序”，不是 `lastOpenedAt` 的最近访问排序。

## 6. 路由保留规则

切换到目标工作区时，优先保留当前子视图语义：

1. 当前在 `Collaborate` 根视图，目标也进入根视图。
2. 当前在 `split` 模式，目标也进入 `split` 模式。
3. 当前在 `Files`，目标进入 `Files`。
4. 当前在 `Runtime`：
   - 若目标工作区支持 `Runtime`，继续进入 `Runtime`
   - 若目标是 `remote_shell`，自动回退到默认工作区协作页

不保留当前文件路径、当前会话 ID 作为切换参数；这些仍由目标工作区已有的 `workspaceViewState` 自己恢复。

## 7. 命令层接入

新增全局命令：

- `workspace.switch-next`
- `workspace.switch-prev`
- `workspace.switch-last`
- `workspace.switch-to-index-1..9`

这些命令进入现有命令注册表和快捷键帮助，因此无需额外帮助 UI。

## 8. UI 影响

MVP 不新增新按钮，只做三类轻量接入：

1. 快捷键帮助中自动展示新命令。
2. 命令面板可执行这些命令。
3. `Quick Open` 后续可再单独增强为“已打开工作区优先”，但不作为本轮阻塞项。

## 9. 验证口径

1. 至少打开 3 个工作区后，`Ctrl+Tab` 与 `Ctrl+Shift+Tab` 可以稳定循环切换。
2. `Ctrl+\`` 可在最近两个工作区之间来回切换。
3. `Mod+Alt+1..3` 能跳到对应顺序工作区。
4. 在 `Files / split / Runtime` 中切换时，目标路由符合保留规则。
5. 删除已在切换集合中的工作区后，后续切换不会命中失效项。

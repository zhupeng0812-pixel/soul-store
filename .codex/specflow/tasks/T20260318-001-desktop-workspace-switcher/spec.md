# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260318-001
- 任务标题：Soul Desktop 多工作区快捷切换 MVP
- 负责人：Codex
- 创建日期：2026-03-18

## 2. 背景与目标
### 2.1 背景
- Desktop 当前已支持同时保留多个工作区状态，但标题栏没有稳定展示全部工作区标签。
- 用户希望先用快捷键实现多个工作区之间的快速切换，再决定是否做可见标签栏。

### 2.2 目标
- 目标1：建立当前窗口会话内的“已打开工作区切换环”。
- 目标2：接入全局快捷键，实现下一个、上一个、最近切换和按序号切换。
- 目标3：切换时保留当前工作区子视图语义，并补最小测试与文档。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `soul-desktop` renderer 侧工作区切换状态管理
- 命令层与快捷键接入
- `DesktopWorkspaceView` 的切换环注册
- 相关测试与 README / 设计文档更新

### 3.2 非目标（Out of Scope）
- 不实现可见标签栏
- 不新增 Electron 持久化 schema
- 不实现工作区标签关闭、拖拽排序、多窗口联动
- 不重构 Quick Open UI 结构

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 不改 `Mod+1..4` 现有面板切换语义
  - 切换逻辑优先复用现有路由和 `workspaceViewState`
  - 快捷键帮助应自动反映新增命令，不单独再做新帮助面板

## 5. 影响面分析
- `docs/plans/desktop/desktop-008-workspace-switcher-keyboard-navigation-design-v1.md`
- `.codex/specflow/tasks/T20260318-001-desktop-workspace-switcher/*`
- `soul-desktop/src/desktop/commands/default-commands.ts`
- `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
- 新增 `soul-desktop/src/desktop/workspace/use-workspace-switcher.ts`
- `soul-desktop/tests/desktop-commands.test.mjs`
- 新增 `soul-desktop/tests/workspace-switcher.test.mjs`
- 必要时更新 `soul-desktop/README.md`

## 6. 验收标准（Definition of Done）
- [ ] 已打开多个工作区后可用快捷键循环切换
- [ ] 支持切回上一个工作区
- [ ] 支持按顺序跳到前 9 个已打开工作区
- [ ] `Files / split / Runtime` 视图切换保留规则正确
- [ ] 删除失效工作区后不会卡住切换链路
- [ ] 相关测试与 `vue-tsc` 校验通过

## 7. 风险与缓解
- 风险：当前没有显式标签栏，用户难以理解切换顺序。
- 缓解：顺序固定为“首次打开顺序”，并通过快捷键帮助暴露命令。
- 风险：`Ctrl+Tab` 在输入焦点下可能与局部组件行为冲突。
- 缓解：保持命令层优先，仅使用不承担文本输入语义的组合键。
- 风险：目标工作区可能已被删除或不可访问。
- 缓解：切换前做存在性校验，失败时自动移出切换集合。

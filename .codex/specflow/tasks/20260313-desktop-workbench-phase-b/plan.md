# 执行计划（Plan）

## 1. 总体执行顺序
1. 先完成 `Phase B` 的任务初始化、边界冻结和公开工作清单。
2. 再实现 `B1` 命令与键位基础层。
3. 然后实现 `B2` 命令面板、快速打开和第一批全局快捷键。
4. 最后实现 `B3` 工作区高频动作快捷键与效率入口，并做回归验证。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 初始化 `Phase B` 任务并冻结工作清单 | `.codex/specflow/**` `docs/plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md` `todo.md` | spec/plan/progress/acceptance 建立完成，工作清单公开可读 | `git diff --stat` | 删除新增任务目录与工作清单，恢复 `ACTIVE_TASK` |
| 2 | 建立 `B1` 命令与键位基础层 | `soul-desktop/src/desktop/commands/**` `soul-desktop/src/App.vue` `soul-desktop/src/router/index.ts` `soul-desktop/src/desktop/components/DesktopLayout.vue` | 命令模型、注册表、keymap 和分发入口可用 | `npm run build` | 回滚新增命令层文件与接线 |
| 3 | 落地 `B2` 第一批全局命令与入口 | `soul-desktop/src/desktop/commands/**` `soul-desktop/src/desktop/views/DesktopHomeView.vue` `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue` `soul-desktop/src/desktop/views/DesktopSettingsView.vue` `soul-desktop/electron/*.mjs` | 命令面板、快速打开、帮助入口和首批全局快捷键可用 | `npm run build` | 回滚全局命令接线与新增 UI |
| 4 | 落地 `B3` 工作区效率增强 | `soul-desktop/src/desktop/views/DesktopWorkspace*.vue` `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue` `soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue` `soul-desktop/src/desktop/views/DesktopSkillsView.vue` | 工作区高频动作快捷键和效率入口可用 | `npm run build` | 回滚工作区命令接线 |
| 5 | 做构建回归与文档同步 | `docs/plans/desktop/**` `todo.md` `soul-desktop/**` | 构建通过，文档和实现状态一致 | `npm run build` | 按 Step 4 -> 3 -> 2 顺序回退 |

## 3. 质量门禁
- [ ] 不跨 Step 做无关重构
- [ ] 不新增后端 API 依赖
- [ ] 命令层只有一个注册入口
- [ ] 文本输入控件优先级不被全局快捷键破坏
- [ ] `soul-desktop` 构建通过

## 4. 阶段性检查点
- 检查点 A：命令对象模型和目录结构冻结，不再在实现中频繁改型。
- 检查点 B：命令面板和快速打开共享命令层，而不是两套独立逻辑。
- 检查点 C：工作区快捷键直接映射到明确动作，而不是临时 DOM 事件拼接。

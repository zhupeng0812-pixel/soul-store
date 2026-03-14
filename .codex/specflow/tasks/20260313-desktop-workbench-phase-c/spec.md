# 任务规格（Spec）
## 1. 任务信息
- 任务 ID：`20260313-desktop-workbench-phase-c`
- 任务标题：推进 `desktop-003` 的 `Phase C` 精修与文档收口
- 负责人：Codex
- 创建日期：2026-03-13

## 2. 背景与目标
### 2.1 背景
- `desktop-003` 的 `Phase A` 与 `Phase B` 已完成代码实现，桌面工作台骨架、命令层、全局快捷键和工作区高频动作已落地。
- 当前剩余问题不再是功能缺失，而是人工冒烟未完成、反馈语言未统一、帮助入口和 README 未收口。
- 如果此时直接结束阶段，代码能力、应用内说明和对外文档会继续脱节。

### 2.2 目标
- 目标 1：完成 `Phase B` 关键路径人工冒烟，并把问题明确归档。
- 目标 2：统一主要页面的空态、错误态、成功反馈和加载提示语言。
- 目标 3：为快捷键说明、设置说明和工作区使用说明建立稳定入口。
- 目标 4：更新 `soul-desktop/README.md` 并形成桌面端体验验收 checklist。
- 目标 5：完成一轮 `Phase C` 验收回归，并记录结论。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `Phase B` 关键路径人工冒烟与记录
- 桌面端主要页面反馈语言统一
- 应用内帮助入口与快捷键说明收口
- `soul-desktop/README.md` 更新
- 桌面端体验验收 checklist 形成与一次回归

### 3.2 非目标（Out of Scope）
- 不新增后端 API
- 不扩新功能
- 不做自定义快捷键系统
- 不重做页面结构与信息架构
- 不处理和 `Phase C` 无关的深层技术债

## 4. 冻结决策
- `Phase C` 必须先做 `C0` 人工冒烟，再进入 UI 精修和文档收口。
- 应用内帮助入口优先落在 `DesktopSettingsView.vue` 和 `DesktopCommandPalette.vue`。
- README 只描述已实现能力，不写未来规划。
- 验收 checklist 必须区分人工验证与自动化验证。

## 5. 影响面分析
- 主要页面：
  - `soul-desktop/src/desktop/views/DesktopHomeView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
  - `soul-desktop/src/desktop/views/DesktopSkillsView.vue`
  - `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
- 主要组件：
  - `soul-desktop/src/desktop/components/DesktopCommandPalette.vue`
- 文档：
  - `soul-desktop/README.md`
  - `docs/tests/desktop/**` 或新增体验 checklist 文档

## 6. 验收标准（Definition of Done）
- [ ] `Phase B` 关键路径人工冒烟已执行并有记录
- [ ] 主要页面反馈语言统一
- [ ] 应用内帮助入口可达且与真实能力一致
- [ ] `soul-desktop/README.md` 已更新
- [ ] 桌面端体验验收 checklist 已形成
- [ ] `soul-desktop` 构建通过

## 7. 风险与缓解
- 风险：若跳过 `C0`，后续帮助文档和 README 可能基于错误行为编写。
  - 缓解：把 `C0` 作为必须先完成的 step。
- 风险：反馈语言统一如果没有先冻结规则，只会做成零散补丁。
  - 缓解：在 `C1` 先形成一版统一规则，再逐页调整。
- 风险：README 若写入未实现能力，会再次与代码脱节。
  - 缓解：只以当前代码和人工回归结果为依据。

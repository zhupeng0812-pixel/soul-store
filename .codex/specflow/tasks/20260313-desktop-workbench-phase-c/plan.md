# 执行计划（Plan）
## 1. 总体执行顺序
1. 先初始化 `Phase C` 任务和工作清单。
2. 再执行 `C0` 人工冒烟与问题归档。
3. 然后完成 `C1` 反馈语言统一。
4. 再完成 `C2` 帮助入口收口和 `C3` README 更新。
5. 最后形成 `C4` 验收 checklist，并做 `C5` 回归收口。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 初始化 `Phase C` 任务与公开工作清单 | `.codex/specflow/**` `docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md` | spec / plan / progress / acceptance 建立完成，工作清单公开可读 | `git diff --stat` | 删除新任务目录和工作清单，恢复 `ACTIVE_TASK` |
| 2 | 完成 `C0` 人工冒烟与问题归档 | `docs/tests/desktop/**` `.codex/specflow/tasks/20260313-desktop-workbench-phase-c/progress.md` | 命令面板、快捷键、跨页面跳转有手工验证记录 | 无固定命令，以人工回归为主 | 回滚文档记录，不影响代码 |
| 3 | 完成 `C1` 反馈语言统一 | `soul-desktop/src/desktop/views/*.vue` | 主要页面反馈语言一致 | `npm run build` | 回滚页面文案与提示改动 |
| 4 | 完成 `C2` 帮助入口收口与 `C3` README 更新 | `soul-desktop/src/desktop/views/DesktopSettingsView.vue` `soul-desktop/src/desktop/components/DesktopCommandPalette.vue` `soul-desktop/README.md` | 帮助入口可达，README 与真实状态一致 | `npm run build` | 回滚帮助入口与文档变更 |
| 5 | 完成 `C4` checklist 和 `C5` 最终回归 | `docs/tests/desktop/**` `.codex/specflow/tasks/20260313-desktop-workbench-phase-c/acceptance.md` | checklist 形成且完成一轮回归记录 | `npm run build` | 回滚验收文档 |

## 3. 质量门禁
- [ ] 不跨 Step 做无关改造
- [ ] 不新增后端 API 依赖
- [ ] README 和应用内帮助入口只描述真实能力
- [ ] `soul-desktop` 构建通过
- [ ] 人工冒烟结果有记录

## 4. 阶段性检查点
- 检查点 A：`C0` 完成后，阻断问题是否已明确归档
- 检查点 B：`C1` 完成后，主要页面反馈语言是否已统一规则
- 检查点 C：`C2/C3` 完成后，应用内说明和 README 是否与代码一致
- 检查点 D：`C4/C5` 完成后，是否已有统一回归口径和一次完整记录

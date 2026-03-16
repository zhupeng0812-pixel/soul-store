# 执行计划（plan）

## 1. 总体执行顺序
1. 先建立任务文档、主题预设抽象和状态默认值，确保设置模型可扩展。
2. 再完成全局 token、CIQTEK 资产接入、设置页切换和登录页品牌化。
3. 最后做状态模型测试、桌面端全量测试/构建验证，并回填计划文档与验收记录。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 建立文档和主题预设模型 | `.codex/specflow/tasks/T20260314-002-ciqtek-theme/*` `docs/plans/desktop/desktop-004-ciqtek-theme-plan-v1.md` `soul-desktop/electron/state-model.mjs` `soul-desktop/src/desktop/theme-presets.ts` | 文档存在、状态默认值支持 `themePreset`、主题预设模块可被前端消费 | `node --test tests/state-model.test.mjs` | 删除新增文档和主题模块，恢复状态默认值 |
| 2 | 落地 CIQTEK 主题 UI 与资产 | `soul-desktop/src/App.vue` `soul-desktop/src/assets/main.css` `soul-desktop/src/desktop/views/DesktopSettingsView.vue` `soul-desktop/src/desktop/views/DesktopLoginView.vue` `soul-desktop/src/assets/themes/ciqtek/*` | 设置页可切换主题预设，登录页和全局框架出现 CIQTEK 视觉 | `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npm run build"` | 恢复 App/CSS/页面改动并移除源码资产 |
| 3 | 完成验证与验收文档 | `docs/tests/desktop/desktop-004-ciqtek-theme-acceptance-log-20260314.md` `.codex/specflow/tasks/T20260314-002-ciqtek-theme/progress.md` `.codex/specflow/tasks/T20260314-002-ciqtek-theme/acceptance.md` | 验证结果、风险和遗留项记录完整 | `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npm test"` | 不影响业务代码，仅回退文档 |

## 3. 质量门禁
- [ ] 状态模型测试通过
- [ ] 桌面端构建通过
- [ ] 桌面端全量测试通过或明确既有失败
- [ ] 文档输出完整

## 4. 阶段性检查点
- 检查点A：设置模型已支持 `themePreset`，旧数据兼容默认值。
- 检查点B：CIQTEK 主题在设置页和登录页具备明显、统一的品牌感。
- 检查点C：文档、测试和构建结论全部收口。

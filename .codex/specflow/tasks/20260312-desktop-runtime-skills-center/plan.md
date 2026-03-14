# 执行计划（Plan）
## 1. 总体执行顺序
1. 先补 `soulstore-core` 运行时技能聚合接口，建立统一数据契约。
2. 再补 `soul-desktop` cloud bridge / types。
3. 最后重构 `DesktopSkillsView.vue`，替换旧的目录发现+自动补录逻辑并联调验证。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 初始化 specflow 任务并冻结状态定义 | `.codex/specflow/**` | spec/plan/progress/acceptance 建立完成 | 无 | 删除新增任务目录并恢复 `ACTIVE_TASK` |
| 2 | 实现 Core 运行时技能聚合接口 | `soulstore-core/app/api/openclaw_files.py` `soulstore-core/app/schemas/openclaw_runtime.py` `soulstore-core/tests/test_openclaw_runtime_skills.py` | 能返回 `/app/skills + skills.entries + platform installs + mismatches` | `pytest tests/test_openclaw_runtime_skills.py -q` | 回滚新增 schema/route/test |
| 3 | 实现 Desktop bridge 接口与类型 | `soul-desktop/electron/*.mjs` `soul-desktop/src/desktop/api/desktop.ts` `soul-desktop/src/desktop/types.ts` | renderer 可调用新运行时技能接口 | `npm run build` | 回滚新增 IPC/bridge/type |
| 4 | 重构 DesktopSkillsView | `soul-desktop/src/desktop/views/DesktopSkillsView.vue` | Installed / Uninstalled / Mismatch 口径符合定义，移除自动补录 | `npm run build` | 回滚视图文件 |
| 5 | 联调与回归验证 | `soulstore-core` `soul-desktop` | 核心测试与构建通过 | `pytest ...`、`npm run build`、必要测试 | 逐步回退 Step 4 → 3 → 2 |

## 3. 质量门禁
- [ ] 不跨 Step 做无关重构
- [ ] 不升级依赖
- [ ] 后端接口有测试覆盖
- [ ] Desktop 构建通过
- [ ] 旧自动补录逻辑已删除

## 4. 阶段性检查点
- 检查点A：后端返回的 `installed/uninstalled/mismatch` 语义完整且可序列化
- 检查点B：Desktop bridge 契约与后端响应字段一致
- 检查点C：UI 不再把平台 `enabled` 当成最终 `installed` 判定

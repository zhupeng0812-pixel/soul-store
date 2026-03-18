# 执行计划（plan）

## 1. 总体策略
以单 step 完成 `Workspace Switcher MVP`：先冻结设计文档，再在现有命令系统上接入 renderer 级工作区切换环、快捷键和验证。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 实现多工作区快捷切换 MVP | `docs/plans/desktop/desktop-008-*`、`.codex/specflow/tasks/T20260318-001-*`、`soul-desktop/src/desktop/commands/default-commands.ts`、`soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`、新增 `soul-desktop/src/desktop/workspace/use-workspace-switcher.ts`、测试与 README | 文档、切换状态、快捷键、测试全部落地 | `node --test`、`npx vue-tsc -b` |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 先写设计文档和 SpecFlow 文档，再动代码。
3. 以最小实现接入，不顺手扩展成可见标签栏或 Quick Open 重构。

## 4. 当前优先级
1. 文档冻结
2. 切换环与命令接线
3. 测试与 README 收口

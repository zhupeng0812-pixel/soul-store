# 执行计划（plan）

## 1. 总体策略
先冻结全局设计基线，再按 `shell -> workbench -> list pages -> settings -> polish` 顺序推进。每次只执行一个 step，不跨步混做，不允许从具体页面局部美化倒推全局规范。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 冻结高密度 token、扁平化 surface 和桌面壳层规则 | `soul-desktop/src/assets/main.css` `soul-desktop/src/desktop/components/DesktopLayout.vue` `soul-desktop/src/desktop/components/DesktopSidebar.vue` | 新的设计 token 与 App Shell 基线 | `npx vue-tsc -b`、主要路由首屏人工核对 |
| 2 | 重构 Workspace Workbench，优先释放主内容面积并统一三栏结构 | `DesktopWorkspaceWorkbenchView.vue` `DesktopAssistantPanel.vue` `DesktopRemoteAssistantPanel.vue` `DesktopFileTree.vue` `DesktopRemoteFileTree.vue` `DesktopPreviewPane.vue` `DesktopRemotePreviewPane.vue` | 新的主工作区骨架 | `npx vue-tsc -b`、相关测试、工作区主链路人工验证 |
| 3 | 重构列表型页面，统一工具条、筛选条、行内状态和行尾动作 | `DesktopHomeView.vue` `DesktopWorkspacesView.vue` `DesktopCronView.vue` `DesktopSkillsView.vue` 及相关列表组件 | 高密度列表型页面基线 | `npx vue-tsc -b`、页面手工验收 |
| 4 | 重构设置与表单型页面，建立稳定的 `master-detail` 工作台 | `DesktopSettingsView.vue` `DesktopEnvironmentConfigPanel.vue` 及相关详情组件/弹窗 | 新的设置页与表单布局基线 | `npx vue-tsc -b`、设置与环境相关测试、人工验收 |
| 5 | 统一精修和验收，完成主题、弹层、交互反馈和体验回归 | 以上所有受影响页面及组件 | 全局收口版本与验收记录 | `npx vue-tsc -b`、相关测试、体验清单回归 |

## 3. 每步固定要求
1. 每步开始前，先在 `progress.md` 写明改动前说明。
2. 每步必须明确“预计修改文件”和“不修改边界”。
3. 每步必须包含 light / dark / preset 主题一致性检查。
4. 页面实现时默认先改结构和 token，再改局部视觉。

## 4. 实施顺序约束
1. 不跨 step 执行。
2. `Step 1` 未冻结前，不进入 `Step 2-5`。
3. `Step 2` 是最高优先级，因为 `Workbench` 决定 Desktop 主体验。
4. `Step 5` 集中处理统一精修，不把精修散落在每个阶段重复返工。

## 5. 当前优先级
1. `Step 1` 壳层与 token
2. `Step 2` Workspace Workbench
3. `Step 3` 列表型页面
4. `Step 4` 设置与表单
5. `Step 5` 精修与验收

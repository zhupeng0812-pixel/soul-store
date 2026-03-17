# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260316-002
- 任务标题：Soul Desktop 全局高密度扁平化重构
- 负责人：Codex
- 创建日期：2026-03-16

## 2. 背景与目标
### 2.1 背景
- 用户要求对 `soul-desktop` 做一轮完整重构，不接受继续做局部样式修补。
- 当前 Desktop 已具备较完整功能，但整体仍存在页面壳层偏厚、间距偏松、卡片层级过多、列表卡片化和设置页长表单化等问题。
- 用户明确要求本轮设计以“高信息密度”为基础，以“易用性”为准则，并采用扁平化方案减少空区域和间隙。

### 2.2 目标
- 目标1：冻结一套覆盖全局页面的高密度、扁平化桌面工作台设计基线。
- 目标2：将重构范围拆成可执行阶段，避免实现时再次退化成零碎改动。
- 目标3：为后续 `shell -> workbench -> list pages -> settings -> polish` 的实施顺序建立明确边界和验收口径。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 形成正式设计文档 `desktop-007-soul-desktop-global-redesign-design-v1.md`。
- 在 SpecFlow 中登记并拆分 Soul Desktop 全局重构任务。
- 明确页面骨架、密度 token、组件规则、分阶段实施顺序和验收标准。

### 3.2 非目标（Out of Scope）
- 本轮不直接实现全局 UI 重构代码。
- 不扩展新的一级产品模块或后端能力。
- 不变更现有其它 SpecFlow 任务的执行状态。

## 4. 核心要求
1. 以高信息密度为基础准则，但不能通过盲目缩小字号或点击区来换取密度。
2. 以易用性为第一约束，优先减少滚动距离、视线跳转和状态分散。
3. 采用扁平化设计，不允许继续增加多层卡片、厚阴影和独立大提示块。
4. 优先重构工作台骨架和主工作区，不从边角页面开始。

## 5. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：默认禁止
- 其他约束：
  - 重构应保持 `desktop-001` 已有功能闭环可用，不能把任务扩成“桌面端 2.0”。
  - 新设计必须兼容现有 light / dark / preset 主题体系。
  - 页面级实现需要优先复用统一 token 和通用容器规则，不接受各页各写一套视觉。

## 6. 影响面分析
- `docs/plans/desktop/desktop-007-soul-desktop-global-redesign-design-v1.md`
- `soul-desktop/src/assets/main.css`
- `soul-desktop/src/desktop/components/DesktopLayout.vue`
- `soul-desktop/src/desktop/components/DesktopSidebar.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`
- `soul-desktop/src/desktop/components/DesktopAssistantPanel.vue`
- `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
- `soul-desktop/src/desktop/views/DesktopHomeView.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
- `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
- `soul-desktop/src/desktop/views/DesktopCronView.vue`
- 必要时涉及相关预览、文件树、弹层和列表组件

## 7. 验收标准（Definition of Done）
- [ ] 全局重构设计文档、SpecFlow spec 和 plan 已建档并可直接执行。
- [ ] `shell / workbench / list pages / settings / polish` 五阶段边界清晰。
- [ ] 实施后主工作区首屏可视面积和有效信息量显著高于当前基线。
- [ ] 列表型页面不再默认使用松散卡片网格。
- [ ] 设置页重构为稳定的 `master-detail` 工作台。
- [ ] 弹层、下拉、上下文菜单与主题 token 保持一致，不再泄漏默认库样式。

## 8. 风险与缓解
- 风险：范围过大，容易在实现阶段退化成“每页顺手改一点”。
- 缓解：严格按 phase 执行，先做壳层和 workbench，再进入页面收口。
- 风险：高信息密度可能被误实现为“小字号 + 小点击区”。
- 缓解：在 plan 中明确保留可点击面积、行高、对比度和键盘可达性要求。
- 风险：主题预设和 dark 模式容易在重构后出现局部硬编码颜色。
- 缓解：先冻结 token，再做页面实现，最后统一跑主题回归。

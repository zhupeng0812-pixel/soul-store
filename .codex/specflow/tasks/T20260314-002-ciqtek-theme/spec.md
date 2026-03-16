# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260314-002
- 任务标题：Soul Desktop CIQTEK 主题预设实现
- 负责人：Codex
- 创建日期：2026-03-14

## 2. 背景与目标
### 2.1 背景
- 用户已提供国仪量子（CIQTEK）品牌 Logo 资产，希望把该公司品牌主题接入 Soul Desktop 的主题切换能力。
- 当前桌面端只有 `system / light / dark` 三种模式，本质上是显示模式切换，并没有品牌主题预设。
- 现有主题 token 偏 Soul 默认绿色玻璃风；如果直接追加一个字符串值，会把“显示模式”和“品牌预设”继续混在一起，后续难以扩展更多企业主题。

### 2.2 目标
- 目标1：在 Soul Desktop 中引入 `default / ciqtek` 两个品牌主题预设，并保留 `system / light / dark` 显示模式。
- 目标2：让 CIQTEK 主题覆盖全局 token、主框架背景、设置页和登录页，并接入用户提供的 Logo 资产。
- 目标3：补齐研发文档、specflow 文档和最小自动化验证，确保主题方案可维护、可继续扩展。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- Electron 状态默认值和设置归一化，支持持久化 `themePreset`。
- 桌面端全局主题 token、Naive UI 主题覆盖、根节点 dataset 扩展。
- 设置页增加品牌主题预设切换和视觉预览。
- 登录页增加 CIQTEK 品牌化展示。
- 新增 CIQTEK 主题方案文档和验收记录。

### 3.2 非目标（Out of Scope）
- 不修改服务端或云端 API。
- 不替换产品名称，不把 Soul Desktop 整体重命名为 CIQTEK 客户端。
- 不清理用户当前工作区里与主题无关的脏文件。
- 不对用户当前正在修改的工作台文件做侵入式改动。

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 不能覆盖用户已有改动的 `DesktopHomeView.vue`、`DesktopWorkspaceView.vue`、`DesktopRemoteAssistantPanel.vue` 等文件。
  - 需要优先通过全局 token 和全局样式覆盖完成品牌落地，避免与用户当前工作区冲突。
  - 输出文档不能遗漏，至少要补计划文档和验收记录。

## 5. 影响面分析
- 主题与设置链路：
  - `soul-desktop/electron/state-model.mjs`
  - `soul-desktop/electron/state.mjs`
  - `soul-desktop/src/App.vue`
  - `soul-desktop/src/assets/main.css`
  - `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
  - `soul-desktop/src/desktop/views/DesktopLoginView.vue`
- 主题资源与工具：
  - `soul-desktop/src/assets/themes/ciqtek/*`
  - 新增 `soul-desktop/src/desktop/theme-presets.ts`
- 验证与文档：
  - `soul-desktop/tests/state-model.test.mjs`
  - `docs/plans/desktop/desktop-004-ciqtek-theme-plan-v1.md`
  - `docs/tests/desktop/desktop-004-ciqtek-theme-acceptance-log-20260314.md`
  - `.codex/specflow/tasks/T20260314-002-ciqtek-theme/*`

## 6. 验收标准（Definition of Done）
- [ ] 主题设置分离为“品牌预设 + 显示模式”两层语义。
- [ ] CIQTEK 主题在设置页可切换、可持久化，并即时生效。
- [ ] CIQTEK 主题至少覆盖全局背景、主品牌色、设置页和登录页。
- [ ] CIQTEK 资产从 `dist/` 回收至源码目录并被正式引用。
- [ ] 文档、测试和构建验证结果完整记录。

## 7. 风险与缓解
- 风险：部分工作台样式存在硬编码绿色，且对应文件正处于用户脏工作区中。
  - 缓解：不直接改这些文件，改用全局样式覆盖和根级变量兜底。
- 风险：旧状态文件里没有 `themePreset` 字段。
  - 缓解：在 Electron 状态模型中做默认值和归一化迁移。
- 风险：仅修改设置页会导致登录页和主框架视觉割裂。
  - 缓解：同步覆盖 `App.vue` 全局 token 和登录页品牌展示。

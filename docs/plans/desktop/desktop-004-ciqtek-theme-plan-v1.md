---
id: desktop-004
title: Soul Desktop CIQTEK Theme Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-16
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/tests/desktop/desktop-004-ciqtek-theme-acceptance-log-20260314.md
  - soul-desktop/src/desktop/theme-presets.ts
  - soul-desktop/src/assets/themes/ciqtek/
module: theme-and-shell
mainline_stage: ui-redesign
source_tasks:
  - .codex/specflow/tasks/T20260314-002-ciqtek-theme
---
# desktop-004 CIQTEK 主题方案 v1

## 1. 背景
- Soul Desktop 当前只有显示模式切换，没有企业品牌主题预设。
- 国仪量子（CIQTEK）希望以品牌主题形式接入桌面端主题切换。
- 本方案以“品牌预设 + 显示模式”双层模型为基础，避免后续新增企业主题时继续堆叠字符串分支。

## 2. 设计目标
- 保留 `system / light / dark` 作为显示模式。
- 新增 `default / ciqtek` 作为品牌主题预设。
- CIQTEK 主题应体现精密仪器、实验室洁净感、工业可信度，而不是消费电子或霓虹量子风。
- 主品牌色以用户提供 Logo 主色 `#0068B7` 为基准。

## 3. 视觉策略
### 3.1 关键词
- 精密
- 洁净
- 量测感
- 工业可信

### 3.2 色彩
- 品牌主色：`#0068B7`
- 深品牌色：`#004E8A`
- 浅品牌光晕：`rgba(0, 104, 183, 0.12)`
- 浅色底：`#F4F8FC`
- 深色底：`#07131F`
- 深色面板：`#0C1A2B`

### 3.3 组件气质
- 圆角比默认主题略克制，避免过软。
- 主背景使用冷白到雾蓝过渡，强调实验室和精密设备环境。
- 强调玻璃面板的清洁感，但不做夸张半透明。
- 登录页和设置页使用正式 CIQTEK 字标，作为品牌识别锚点。

## 4. 交互模型
- `themePreset`
  - `default`
  - `ciqtek`
- `theme`
  - `system`
  - `light`
  - `dark`

显示模式决定明暗；品牌主题决定 token 和视觉语言。

## 5. 落地范围
### 5.1 首批覆盖
- 全局页面背景与主品牌色
- Naive UI 主题覆盖
- 设置页主题入口与预览
- 登录页品牌化展示
- 主框架高频 chrome：标题栏徽标、侧边栏、命令面板、通用 chip/selection

### 5.2 暂不直接改动
- 用户当前工作区已在修改中的工作台文件
- 非主题核心业务逻辑

## 6. 实施结果
- Electron 设置状态已支持 `themePreset` 默认值、归一化和 diagnostics 导出。
- 新增 `soul-desktop/src/desktop/theme-presets.ts` 统一维护预设元数据、Naive UI token 和 CIQTEK 资产引用。
- `App.vue` 已同时下发 `data-desktop-theme` 与 `data-desktop-theme-preset`，供全局样式和局部页面联动。
- `main.css` 已新增 CIQTEK light/dark 变量集，并对高频硬编码绿色区域做了全局覆盖。
- 设置页新增品牌主题卡片，支持即时预览和持久化；登录页在 CIQTEK 预设下展示品牌条和字标。

## 7. 验证结果
- `node --test tests/state-model.test.mjs`：`8 passed`
- `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npx vue-tsc -b --pretty false"`：通过
- `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npm run build"`：通过
- `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npm test"`：`75 passed, 2 failed`

## 8. 风险
- 工作台里仍存在硬编码绿色，但相关文件部分处于用户脏工作区。
  - 处理方式：以全局 CSS override 兜底，不直接改这些文件本体。
- 旧状态文件没有 `themePreset`。
  - 处理方式：默认回落 `default`，无需数据迁移脚本。
- 当前仓库仍有两条 `remote-chat-export` 既有失败测试，与本次主题改造无关。

## 9. 交付物
- 代码实现
- CIQTEK 主题源码资产
- specflow 任务文档
- 方案文档与验收记录

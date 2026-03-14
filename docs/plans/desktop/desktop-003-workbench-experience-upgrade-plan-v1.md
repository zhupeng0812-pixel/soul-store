---
id: desktop-003
title: Soul Desktop Workbench Experience Upgrade Plan
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/desktop/desktop-001-soul-desktop-interaction-design.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md
  - docs/tests/desktop/desktop-001-sprint-b-acceptance-log-20260308.md
  - docs/tests/desktop/desktop-001-sprint-c-acceptance-log-20260308.md
  - soul-desktop/src/assets/main.css
  - soul-desktop/src/desktop/views/DesktopHomeView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspacesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceView.vue
  - soul-desktop/src/desktop/views/DesktopSkillsView.vue
  - soul-desktop/src/desktop/views/DesktopSettingsView.vue
  - soul-desktop/src/desktop/components/DesktopLayout.vue
  - soul-desktop/src/desktop/components/DesktopSidebar.vue
---

# Soul Desktop 工作台体验升级计划

> 文档角色：把桌面端下一阶段的“体验升级”收口成一份可执行开发计划。
> 适用范围：`soul-desktop` 的视觉基线、信息密度、设置工作台、效率增强、快捷键、帮助与文档收口。
> 说明：本计划不是新产品线规划，而是在现有 `desktop-001` 主需求边界内，继续把桌面端做成稳定可复用的工作台。

## 1. 输入文档

本计划以上游需求和近期验收结论为依据，重点参考以下文档：

1. `desktop-001-soul-desktop-1-0-requirement.md`
2. `desktop-001-soul-desktop-interaction-design.md`
3. `desktop-001-soul-desktop-1-0-plan-v1.md`
4. `desktop-001-sprint-b-acceptance-log-20260308.md`
5. `desktop-001-sprint-c-acceptance-log-20260308.md`

其中两条已知问题直接作为本计划的启动背景：

1. 工作区三栏整体间距偏松，信息密度不够。
2. 设置页仍接近“表单堆叠”，没有形成稳定的桌面工作台结构。

同时，交互设计文档已经预留了桌面快捷键与命令面板方向，包括：

1. `Cmd/Ctrl+,` 打开设置
2. `Cmd/Ctrl+Shift+P` 命令面板
3. `Cmd/Ctrl+P` 快速打开
4. `Cmd/Ctrl+Shift+N` 新建工作区

因此，本次升级不是重新发明方向，而是把历史设计债与体验债真正落地。

## 2. 本计划解决的问题

本计划聚焦解决以下六类问题：

1. 页面视觉语言不够统一，首页、工作区、技能页、设置页的产品气质仍有割裂感。
2. 工作台信息密度偏低，首屏可见信息不足，卡片和间距消耗了过多空间。
3. 桌面端高频操作仍以鼠标点击为主，缺少成体系的效率入口。
4. 快捷键能力仍散落在局部组件中，没有统一命令注册和键位管理。
5. 设置页虽然可用，但缺少清晰的分区和稳定的桌面设置工作台结构。
6. README、帮助入口、快捷键说明和体验验收口径尚未同步收口。

## 3. 实现边界

### 3.1 本阶段明确要做

1. 统一 `Home / Workspaces / Workspace / Skills / Settings` 的视觉和布局基线。
2. 提升主页面的信息密度，优化首屏结构和滚动行为。
3. 将设置页重构为“左侧分类 + 右侧详情”的桌面设置工作台。
4. 建立一层可扩展的命令与快捷键基础设施。
5. 落第一批高频操作入口、全局快捷键和工作区快捷键。
6. 补桌面端 README、帮助入口、快捷键说明和体验验收清单。

### 3.2 本阶段明确不做

1. 不重写 `Renderer / Main / Runtime / Cloud Adapter` 的分层架构。
2. 不新开大块后端契约，不把本阶段变成 API 扩张项目。
3. 不做完整的用户自定义快捷键系统，首版先以平台预设快捷键为主。
4. 不引入新的一级产品模块，不把范围扩成“桌面端 2.0”。
5. 不在本阶段处理深层运行时编排、长任务恢复、多人实时协作等独立主题。

## 4. 总体执行策略

本计划按三个连续阶段推进：

1. `Phase A：工作台骨架`
2. `Phase B：效率增强`
3. `Phase C：精修与文档收口`

执行顺序固定为 `A -> B -> C`，不建议跳阶段实施。原因如下：

1. 若视觉基线与设置骨架不先稳定，后续快捷键与功能增强会持续返工 UI。
2. 若命令体系不先抽象，快捷键会继续散落在各个组件里，后续维护成本会失控。
3. 若帮助与 README 不在最后统一收口，代码能力与对外说明会继续脱节。

## 5. Phase A：工作台骨架

### 5.1 目标

`Phase A` 的唯一目标是让桌面端先具备“稳定工作台”的骨架，不追求新功能变多。

完成后应达到以下状态：

1. 主页面视觉语言统一。
2. 首屏信息更集中，但不显拥挤。
3. 设置页不再像长表单，而是有清晰信息架构的桌面设置工作台。
4. 公共布局和基础组件已经抽出，可供 `Phase B` 直接复用。

### 5.2 任务拆解

#### A1. 视觉与布局基线

目标：

1. 建立统一的设计 token 和页面骨架。
2. 统一卡片、页头、标题层级、状态反馈和滚动行为。

主要改动范围：

1. `soul-desktop/src/assets/main.css`
2. `soul-desktop/src/desktop/components/DesktopLayout.vue`
3. `soul-desktop/src/desktop/components/DesktopSidebar.vue`

重点动作：

1. 收口颜色、边框、阴影、圆角、间距、标题字号和状态色。
2. 统一页头结构、内容区外边距和分区标题样式。
3. 统一空态、错误态、加载态和卡片容器样式。

#### A2. 设置页信息架构重构

目标：

1. 把设置页从“内容堆叠”改成“分类导航 + 详情面板”。
2. 为后续快捷键说明、帮助入口和更多设置项预留稳定落点。

主要改动范围：

1. `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
2. 可能新增少量设置页内部基础组件

一级分区冻结为：

1. 账号与云端
2. 本地工作区
3. Runtime / 模型
4. 诊断与更新
5. 关于

首版要求：

1. 分区结构固定。
2. 内容可滚动，但不能再退化为整页长表单。
3. 常见操作应在首屏或一层分类内可达。

#### A3. 主页面信息密度统一

目标：

1. 收紧首页、工作区列表、三栏工作区和技能页的信息密度。
2. 明确“标题 / 状态 / 主操作 / 次级元信息”的优先级。

主要改动范围：

1. `soul-desktop/src/desktop/views/DesktopHomeView.vue`
2. `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
3. `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
4. `soul-desktop/src/desktop/views/DesktopSkillsView.vue`

重点动作：

1. 收紧卡片高度、列表行高和无效留白。
2. 优化三栏间距、内部滚动和首屏信息排布。
3. 统一操作区位置，减少“先找按钮再操作”的成本。

### 5.2.1 Phase A 工作清单

以下清单按实际执行顺序编排，默认一个子项完成后再进入下一项：

#### 清单 A1：视觉与布局基线

1. 梳理现有页面与组件的公共视觉问题，形成一份“视觉基线差异清单”。
2. 在 `main.css` 中冻结桌面端基础 token：
   - 颜色
   - 边框
   - 阴影
   - 圆角
   - 间距
   - 标题层级
   - 状态色
3. 统一主框架布局：
   - `DesktopLayout.vue`
   - `DesktopSidebar.vue`
4. 统一页头与内容区规则：
   - 页面标题
   - 副标题或状态说明
   - 主操作区
   - 二级操作区
5. 统一卡片容器规则：
   - 默认卡片
   - 列表卡片
   - 设置卡片
   - 状态卡片
6. 统一通用反馈样式：
   - 空态
   - 加载态
   - 错误态
   - 成功反馈
7. 完成第一轮视觉基线回归，确保主要页面不再出现明显风格割裂。

#### 清单 A2：设置页信息架构重构

1. 先冻结设置页一级信息架构，不在开发中反复改栏目。
2. 将设置页重构为“两栏工作台”结构：
   - 左侧分类导航
   - 右侧详情面板
3. 一级分区按固定顺序落位：
   - 账号与云端
   - 本地工作区
   - Runtime / 模型
   - 诊断与更新
   - 关于
4. 整理每个分区的首屏信息优先级：
   - 当前状态
   - 核心操作
   - 次级说明
   - 低频配置
5. 收口设置页滚动策略：
   - 页面级滚动只保留一层
   - 长内容在详情区内部解决
6. 补齐设置页分区标题、说明文案和危险操作提示样式。
7. 完成设置页结构验收，确认不再退化为长表单堆叠。

#### 清单 A3：主页面信息密度统一

1. 首页重排：
   - 最近工作区
   - 最近动作
   - 快速入口
   - 空态提示
2. 工作区列表页重排：
   - 卡片尺寸
   - 元信息密度
   - 主操作露出
   - 筛选或搜索区预留位
3. 工作区三栏页收紧：
   - 左栏文件树信息密度
   - 中栏内容区标题与操作区
   - 右栏智能体区消息与输入区布局
4. 技能页收紧：
   - 列表信息层级
   - 状态标签
   - 操作区摆放
5. 统一主要页面的滚动模型：
   - 页面不整体无边界下滚
   - 三栏内部滚动职责明确
6. 统一主要页面的按钮层级：
   - 主按钮
   - 次按钮
   - 危险按钮
   - 文本型操作
7. 完成主页面密度回归，确认首屏可见信息显著提升。

### 5.2.2 产出物

`Phase A` 完成后至少应有以下可见产出：

1. 一套稳定的 desktop 视觉基线。
2. 一版结构性重构后的设置页。
3. 一版信息密度统一后的主页面。
4. 一份 Phase A 验收记录或实现说明。

### 5.2.3 文件边界

`Phase A` 默认优先修改以下文件：

1. `soul-desktop/src/assets/main.css`
2. `soul-desktop/src/desktop/components/DesktopLayout.vue`
3. `soul-desktop/src/desktop/components/DesktopSidebar.vue`
4. `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
5. `soul-desktop/src/desktop/views/DesktopHomeView.vue`
6. `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
7. `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
8. `soul-desktop/src/desktop/views/DesktopSkillsView.vue`

默认不在 `Phase A` 处理以下内容：

1. Electron 主进程窗口行为变更
2. 本地 runtime 协议调整
3. 云端 API 契约扩展
4. 完整快捷键系统
5. 命令面板实现

### 5.2.4 建议拆步

建议把 `Phase A` 再拆成三个连续执行的小步：

1. `Step A1`：先完成视觉 token、页框和公共卡片样式。
2. `Step A2`：再完成设置页结构性重构。
3. `Step A3`：最后统一首页、工作区列表、三栏工作区和技能页的信息密度。

### 5.3 Phase A 验收口径

1. `Home / Workspaces / Workspace / Skills / Settings` 看起来属于同一套桌面产品，而不是多种风格拼接。
2. 设置页首屏能看懂结构，不再依赖长滚动寻找设置项。
3. 工作区三栏和列表页信息更集中，首屏可见信息明显增加。
4. 公共布局和基础样式已抽出，`Phase B` 不需要再大面积返工页面骨架。

## 6. Phase B：效率增强

`Phase B` 的详细工作清单、冻结决策和文件边界见 `docs/plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md`。

### 6.1 目标

`Phase B` 的目标是把高频使用路径从“纯点击驱动”升级为“命令 + 快捷键 + 快速入口驱动”。

完成后应达到以下状态：

1. 桌面端具备统一命令体系。
2. 用户可通过快捷键完成核心操作，而不必层层点菜单。
3. 工作区、技能页和全局导航的高频动作具备快速入口。

### 6.2 任务拆解

#### B1. 命令与键位基础层

目标：

1. 建立 `command registry`、动作描述对象和平台键位映射。
2. 让快捷键不再散落在单个 Vue 组件中。

建议落点：

1. `src/desktop` 下新增 command / keymap 相关模块
2. 必要时补充 `electron/main.mjs`、`electron/preload.mjs` 的桥接能力

首版约束：

1. 先支持预设命令和预设键位。
2. 不在本阶段实现完整的自定义快捷键编辑器。

#### B2. 第一批全局快捷键

目标：

1. 打通页面跳转、设置、帮助、命令搜索和快速打开。
2. 让桌面端具备真正的全局效率入口。

建议首批动作：

1. `Cmd/Ctrl+,` 打开设置
2. `Cmd/Ctrl+Shift+P` 打开命令面板
3. `Cmd/Ctrl+P` 快速打开
4. `Cmd/Ctrl+Shift+N` 新建工作区
5. `Cmd/Ctrl+B` 侧边栏显隐
6. `Cmd/Ctrl+Shift+F` 全局搜索或全局查找入口

实现建议：

1. 先做只读版快捷键帮助与命令列表。
2. 命令面板首版只覆盖核心动作，不追求一次性接全量命令。

#### B3. 工作区效率增强

目标：

1. 降低文件树、会话输入区、工作区切换和技能操作的路径成本。
2. 让工作区从“能完成操作”升级为“适合高频操作”。

建议首批动作：

1. 聚焦文件树
2. 聚焦消息输入区
3. 发送消息
4. 新建文件 / 新建目录
5. 重命名 / 删除 / 刷新
6. 切换工作区主要面板

扩展项：

1. 最近工作区
2. 最近会话
3. 快速创建入口
4. 技能页搜索、筛选和批量操作入口

### 6.3 Phase B 开放问题

以下问题建议在 `Phase B` 开始前做一次小范围确认：

1. 命令面板主快捷键是只保留 `Cmd/Ctrl+Shift+P`，还是同时支持 `Cmd/Ctrl+K` 别名。
2. `快速打开` 首版是只开工作区与页面跳转，还是直接覆盖文件级快速打开。
3. `全局搜索` 首版只做入口与文件名搜索，还是一步做到文件内容搜索。
4. `快捷键设置` 首版只读展示即可，还是必须允许用户编辑。

建议结论：

1. 命令面板支持双入口：`Cmd/Ctrl+Shift+P` 为主，`Cmd/Ctrl+K` 为兼容别名。
2. `Cmd/Ctrl+P` 首版先做工作区与页面级快速打开。
3. `Cmd/Ctrl+Shift+F` 首版先做全局搜索入口，不强求一步到全文搜索。
4. 快捷键设置首版只做只读说明，不做可编辑。

### 6.4 Phase B 验收口径

1. 存在统一命令层，而不是零散的页面快捷键。
2. 用户可通过快捷键触达设置、命令面板、快速打开、新建工作区等核心动作。
3. 工作区至少 5 个高频操作支持快捷键或快速入口。
4. 技能页和工作区列表具备明显的搜索或筛选效率提升。

## 7. Phase C：精修与文档收口

### 7.1 目标

`Phase C` 负责把界面反馈、帮助入口、README 和验收口径统一收口。

### 7.2 主要内容

1. 统一首页、工作区、技能页、设置页的空态、错误态和成功反馈语言。
2. 补帮助与文档入口，包括快捷键说明、设置说明、工作区使用说明。
3. 更新 `soul-desktop/README.md`，确保安装、登录、工作区、设置、打包路径清晰。
4. 形成桌面端体验验收 checklist，后续迭代沿用统一口径。
5. 做一次桌面端端到端体验回归，确认视觉、交互和文档一致。

### 7.3 Phase C 验收口径

1. 帮助入口、README 和代码真实状态一致。
2. 快捷键、设置、工作区、打包说明均有稳定文档落点。
3. 主路径体验已按统一 checklist 回归一次。

## 8. 里程碑

### M1：Phase A 完成

1. 工作台视觉基线稳定。
2. 设置页完成结构性重构。
3. 主页面信息密度达到第一轮目标。

### M2：Phase B 完成

1. 命令与键位基础层上线。
2. 全局与工作区首批快捷键上线。
3. 高频操作具备快速入口。

### M3：Phase C 完成

1. 文档、帮助入口和 README 收口。
2. 桌面端体验验收 checklist 形成并完成一次回归。

## 9. 风险与回滚点

### 9.1 主要风险

1. 如果 `Phase A` 只改样式不改结构，设置页和信息密度问题会被延后。
2. 如果 `Phase B` 不先抽命令层，快捷键会继续散落，后续难以维护。
3. 如果命令面板首版覆盖范围过大，容易把阶段节奏拖慢。
4. 如果 README 和帮助入口不在 `Phase C` 收口，外部说明会继续落后于代码真实状态。

### 9.2 回滚点

1. `Phase A` 回滚点：设置页结构重构与页面密度调整分离回滚。
2. `Phase B` 回滚点：命令层、命令面板、全局快捷键、工作区快捷键分开回滚。
3. `Phase C` 回滚点：帮助入口与 README 独立回滚，不影响功能主体。

## 10. 建议的执行顺序

1. 先完成 `Phase A`
2. 再开始 `Phase B`
3. 最后收口 `Phase C`

如果资源有限，优先级继续细化为：

1. `A2 设置页重构`
2. `A1 视觉基线`
3. `A3 信息密度统一`
4. `B1 命令与键位基础层`
5. `B2 第一批全局快捷键`
6. `B3 工作区效率增强`
7. `Phase C` 全量收口

理由：

1. 设置页是当前最明确的结构性短板。
2. 视觉和密度统一是后续所有效率增强的前提。
3. 命令层必须先于快捷键落地。
4. 文档收口应放在功能和交互稳定之后执行。

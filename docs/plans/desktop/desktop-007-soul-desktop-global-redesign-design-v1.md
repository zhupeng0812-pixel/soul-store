---
id: desktop-007
title: Soul Desktop Global Redesign Design
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-16
updated: 2026-03-16
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/desktop/desktop-001-soul-desktop-interaction-design.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md
  - docs/tests/desktop/desktop-001-sprint-b-acceptance-log-20260308.md
  - docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md
  - soul-desktop/src/assets/main.css
  - soul-desktop/src/desktop/components/DesktopLayout.vue
  - soul-desktop/src/desktop/components/DesktopSidebar.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue
  - soul-desktop/src/desktop/views/DesktopHomeView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspacesView.vue
  - soul-desktop/src/desktop/views/DesktopSettingsView.vue
  - soul-desktop/src/desktop/views/DesktopCronView.vue
---

# Soul Desktop 全局重构设计 V1

> 文档角色：作为 `soul-desktop` 下一轮系统级 UI 重构的统一设计基线。
> 核心目标：以高信息密度为基础，以易用性为准则，采用扁平化设计方案，系统性减少空区域、间隙和重复层级。
> 范围说明：本设计是全局工作台重构，不是单页面视觉微调，也不是新功能扩张计划。

## 1. 为什么要做全局重构

当前 `soul-desktop` 已经具备较完整的页面和链路，但整体观感仍更接近“松散的 Web 管理台”，而不是“高频使用的桌面工作台”。问题集中在以下五类：

1. 页面壳层偏厚。
   `DesktopLayout`、`DesktopSidebar`、各页面 `desktop-panel-strong` 与内部二级卡片形成多层包裹，内容区有效面积被持续吞掉。
2. 信息密度不稳定。
   工作区、设置、Cron、首页等页面普遍存在 `p-4 / p-5 / gap-4` 的默认节奏，导致首屏可见信息不足。
3. 视觉层级过多。
   大圆角、渐变、blur、卡片套卡片和独立提示块同时出现，主次关系被拉平。
4. 页面模式割裂。
   首页、工作区列表、设置页、协作页分别形成不同的布局语言，用户需要重新学习每个页面。
5. 状态与操作分离。
   许多状态被放在单独提示区，许多操作被放在次级区域，造成视线跳转和滚动成本。

因此，本次重构不是“继续压缩一点 padding”，而是重新定义桌面端工作台骨架、密度规则和页面范式。

## 2. 设计目标

本次重构只追求四个结果：

1. 首屏有效信息显著增加。
2. 常用操作更靠近当前上下文，不需要先滚动或找按钮。
3. 全局页面气质统一，形成稳定的桌面工作台语言。
4. Light / Dark / 主题预设全部能复用同一套结构和 token，不靠页面级特殊修补。

## 3. 设计原则

### 3.1 信息密度优先

桌面端 UI 以“单位面积内提供尽可能多的有效信息与操作”为基础准则。

落地要求：

1. 新状态、新切换器、新快捷操作优先写入原有工具条、标题行、列表项尾部和行内状态区。
2. 除非信息量足够大，否则不新增整块纵向提示区。
3. 通过结构重排提高密度，不通过盲目缩小字号来提高密度。

### 3.2 易用性优先于展示性

`soul-desktop` 是高频工作台，不是展示型官网，也不是卡片浏览器。

落地要求：

1. 主链路优先保证可扫读、可点达、可恢复。
2. 高密度不允许以牺牲可点击面积、对比度和键盘可达性为代价。
3. 一屏内的主要操作必须具有稳定落点。

### 3.3 扁平化优先

用分隔、填充色、边框和少量高亮表达层级，不依赖厚阴影、强渐变或多层玻璃拟态。

落地要求：

1. 普通容器默认不使用大阴影。
2. 只保留两级 surface：`shell surface` 和 `content surface`。
3. 浮层、拖拽预览、模态框以外，不使用高强度悬浮感。

### 3.4 单屏单主任务

每个页面首屏只服务一个主任务。

落地要求：

1. 页面头部只承载标题、关键状态和主操作。
2. 低频说明、帮助和次级配置通过折叠、详情面板或弹层渐进披露。

## 4. 明确否定项

以下做法在本版设计中明确禁止：

1. 卡片套卡片套卡片的三层结构。
2. 用大 Hero、长介绍区或空态插画占用首屏高度。
3. 用大量 `rounded-2xl / rounded-[24px]` 和松散 `gap-4 / gap-5` 当默认基线。
4. 把状态、切换器、筛选器和主操作拆成上下两三行。
5. 将列表型数据继续用瀑布卡片网格表达。

## 5. 全局框架重定义

### 5.1 App Shell

全局壳层统一为三段：

1. `Titlebar`
2. `Navigation Rail`
3. `Workbench Stage`

结构示意：

```text
+------------------------------------------------------------------+
| Titlebar: 品牌 / 命令入口 / 全局动作 / 窗口控制                    |
+------+-----------------------------------------------------------+
| Nav  | Page Toolbar                                               |
| Rail |-----------------------------------------------------------|
|      | Main Work Surface                         | Context Surface |
|      |                                           |                |
|      |                                           |                |
+------+-----------------------------------------------------------+
```

### 5.2 Titlebar

重构后标题栏只承担四类内容：

1. 品牌与当前产品域
2. 命令面板、快速打开、全局搜索
3. 当前页面主动作
4. 系统窗口控制

设计要求：

1. 高度压到 `44px`。
2. 不再让标题栏承担大面积“视觉展示”职责。
3. 页面特定动作控制在一行内，超出部分收进下拉。

### 5.3 Navigation Rail

侧边栏从“厚面板”改成“紧凑导航轨”。

设计要求：

1. 收起宽度 `56px`，展开宽度 `188px`。
2. 一级导航图标、名称、当前状态在一条稳定的密度规则上。
3. 去掉重复收起入口和过大的头部盒子。
4. 底部仅保留版本、连接态或全局小状态，不再保留大面积留白。

### 5.4 Page Toolbar

所有页面统一使用一层紧凑工具条，而不是一个大页头卡片。

工具条规则：

1. 第一行：标题、核心状态、主操作。
2. 第二行仅在必要时出现，承载筛选、路径、统计或模式切换。
3. 默认高度控制在 `40px` 到 `72px` 范围内。

## 6. 密度与扁平化规范

### 6.1 间距规范

统一使用以下 spacing：

1. `4`：图标和微标签
2. `8`：同组元素
3. `12`：小区块
4. `16`：页面主区块

禁止默认使用：

1. `20+` 作为常规内部 padding
2. `24+` 作为页面常规 gap

### 6.2 圆角规范

统一圆角等级：

1. `8px`：按钮、输入框、小标签
2. `10px`：列表项、小面板
3. `12px`：页面主容器和浮层

不再把 `20px+` 大圆角作为全局默认。

### 6.3 高度规范

1. 工具条按钮高度：`32px`
2. 输入框常规高度：`32px` 或 `36px`
3. 列表行高度：`32px` 到 `36px`
4. 表格行高度：`34px` 到 `38px`
5. 标题栏高度：`44px`

### 6.4 字体规范

统一四档：

1. `11px`：辅助说明、标签
2. `12px`：次级文案、元信息
3. `13px`：正文、列表、表单默认
4. `14px`：小标题、关键交互标签

正文默认不再高于 `13px`，说明默认不再大于 `12px`。

### 6.5 Surface 规范

1. 页面主容器使用一个 `content surface` 即可，不再出现大卡片内套二级背景板。
2. 区块分隔优先使用 `1px border` 和 `section divider`。
3. `box-shadow` 只保留给浮层、菜单、模态和拖拽浮层。

## 7. 页面范式重构

### 7.1 Home

从“欢迎页”改成“工作台总览页”。

保留的内容：

1. 最近工作区
2. 最近远程实例
3. 最近任务 / 恢复入口
4. 快捷动作

设计要求：

1. 首屏不出现高 onboarding 区块。
2. 摘要信息优先以列表或紧凑 summary block 展示。
3. 恢复入口、主工作区入口必须首屏可见。

### 7.2 Workspaces

从卡片网格改成高密度列表页。

单行应直接看到：

1. 名称
2. 类型
3. bridge / deploy / model 状态
4. 更新时间
5. 主操作

设计要求：

1. 远程申请和远程实例统一进入同一数据视图。
2. 列表优先于卡片，排序、筛选、搜索进同一工具条。
3. 行尾直接放操作，不再要求先进入卡片内部再操作。

### 7.3 Workspace Workbench

这是本次重构的核心区域。

新的工作区结构：

1. 左侧资源 rail
2. 中间主工作区
3. 右侧上下文面板

三种模式不再是三个风格割裂的页面，而是统一壳层下的不同主内容：

1. `Collaborate`
2. `Files`
3. `Runtime`

#### 7.3.1 Collaborate

重点变化：

1. 会话区改为更窄的 `session rail`。
2. 工具条压缩，只保留名称、连接态、导出和当前上下文动作。
3. 模型、附件、分享、模式切换全部进入输入工具条和消息区局部操作。
4. 输入区高度压缩，消息区最大化。

#### 7.3.2 Files

重点变化：

1. 文件树、标签、预览 / 编辑改成 IDE 式结构。
2. 文件信息和操作写进标题条与右侧 inspector，不再拆出大面积说明区。
3. 空态只占内容区，不占整个页面骨架。

#### 7.3.3 Runtime

重点变化：

1. Runtime 操作采用 inspector 式布局。
2. 低频危险操作集中到底部危险区。
3. 运行信息、状态、入口按“当前状态 -> 可执行动作 -> 历史信息”排序。

### 7.4 Settings

设置页必须从“长表单堆叠”重构为 `master-detail` 工作台。

左侧：

1. 一级 section 导航
2. 当前 section 摘要

右侧：

1. 当前 section 主状态
2. 主操作区
3. 分组内容区
4. sticky 底部动作条

补充要求：

1. Provider / Model 不再整页垂直展开，应改成“列表 + 当前项详情编辑”。
2. 关于、诊断、更新统一并入详情工作区，不再散落成多个孤立卡片。

### 7.5 Cron

Cron 页改成“筛选条 + 主表格 + 右侧 inspector”。

设计要求：

1. 实例切换、搜索、筛选进同一工具条。
2. 主任务列表使用表格，右侧展示当前任务详情与最近运行。
3. 页面不再依赖多块上下卡片来组织内容。

### 7.6 Skills

技能页改成“搜索 + 筛选 + 列表 + 详情”四段式。

设计要求：

1. 首屏先展示可操作技能，而不是说明型信息块。
2. 安装要求、诊断、推荐动作走详情区或 inline callout。
3. 结果列表优先信息对齐和可扫描，不强调展示型卡片。

## 8. 组件级通用规则

### 8.1 列表优先

以下场景默认用列表，不用卡片：

1. 工作区列表
2. 会话列表
3. Cron 任务
4. Provider / Model 列表
5. 技能结果列表

### 8.2 行内状态优先

以下信息优先放行内：

1. 当前模型
2. 当前连接状态
3. 当前筛选条件
4. 当前路径
5. 当前脏状态

### 8.3 单滚动容器

一个 pane 只保留一个主滚动区。

禁止：

1. 页面滚动和内部主区滚动并存
2. 外层 panel 滚动加内层列表再滚动

### 8.4 浮层收敛

所有 popover / dropdown / context menu 统一采用扁平主题：

1. 单层容器
2. 统一 border / radius / shadow
3. 不允许 Naive 默认白壳和自定义内壳双层叠加

## 9. 实施分期

本次重构按五个阶段推进：

### Phase 1：壳层与 token

范围：

1. `main.css`
2. `DesktopLayout.vue`
3. `DesktopSidebar.vue`
4. Naive UI theme overrides

目标：

1. 建立新的密度 token
2. 建立扁平化 surface 规则
3. 压缩标题栏和导航轨

### Phase 2：Workspace Workbench

范围：

1. `DesktopWorkspaceWorkbenchView.vue`
2. `DesktopAssistantPanel.vue`
3. `DesktopRemoteAssistantPanel.vue`
4. `DesktopFileTree.vue`
5. `DesktopRemoteFileTree.vue`
6. `DesktopPreviewPane.vue`
7. `DesktopRemotePreviewPane.vue`

目标：

1. 优先提升主工作区有效面积
2. 统一协作、文件、运行时的结构语言

### Phase 3：列表型页面

范围：

1. `DesktopHomeView.vue`
2. `DesktopWorkspacesView.vue`
3. `DesktopCronView.vue`
4. `DesktopSkillsView.vue`

目标：

1. 把卡片浏览改成高密度工作台列表
2. 统一工具条、筛选和行尾操作

### Phase 4：设置与表单型页面

范围：

1. `DesktopSettingsView.vue`
2. `DesktopEnvironmentConfigPanel.vue`
3. 相关弹窗和详情编辑组件

目标：

1. 改成稳定的 `master-detail`
2. 压缩表单节奏并收口动作条

### Phase 5：精修与验收

目标：

1. 统一 light / dark / preset
2. 统一快捷键、hover、focus、empty、error 的交互反馈
3. 走完整体验验收清单

## 10. 验收基线

重构完成后，至少满足以下验收标准：

1. 主工作区首屏有效内容面积相对当前实现提升明显，消息区和文件区可视面积成为主焦点。
2. 页面不再普遍出现 `panel -> panel -> muted panel` 三层嵌套。
3. 列表型页面首屏可同时看到标题、状态、筛选和主体数据。
4. 设置页从长表单改为稳定的左导航 + 右详情结构。
5. 所有弹层、下拉、上下文菜单与主题 token 保持一致，不出现默认库样式泄漏。
6. 主题切换后不出现局部硬编码浅色块、硬编码文字色或双层容器视觉冲突。

## 11. 下一步建议

如果进入实施，建议固定执行顺序如下：

1. 先完成 `Phase 1`，冻结密度 token、surface 和壳层。
2. 再进入 `Phase 2`，优先重构 `Workspace Workbench`。
3. `Phase 3` 和 `Phase 4` 并行度有限，建议先列表页后设置页。
4. 最后统一做 `Phase 5` 精修和体验验收，不要把精修散落到每个阶段里重复返工。

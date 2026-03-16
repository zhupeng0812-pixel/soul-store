---
id: desktop-003-phase-c
title: Soul Desktop Phase C Polish and Doc Closure Worklist
type: worklist
status: draft
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md
  - docs/plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-b/acceptance.md
  - soul-desktop/README.md
  - soul-desktop/src/desktop/views/DesktopHomeView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspacesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceView.vue
  - soul-desktop/src/desktop/views/DesktopSkillsView.vue
  - soul-desktop/src/desktop/views/DesktopSettingsView.vue
  - soul-desktop/src/desktop/components/DesktopCommandPalette.vue
---

# Soul Desktop Phase C：精修与文档收口工作清单
> 文档角色：把 `desktop-003` 的 `Phase C` 从“收尾”明确成一套可执行的工作清单。  
> 当前前提：`Phase A` 和 `Phase B` 已完成代码实现，`npm run build` 于 2026-03-13 通过；剩余缺口集中在人工冒烟、反馈语言统一、帮助入口、README 与验收口径收口。

## 1. 本阶段目标
`Phase C` 不再新增功能，而是完成 4 件事：

1. 把 `Phase B` 已交付的能力做一次人工冒烟，确认命令面板、快捷键和跨页面跳转没有明显回归。
2. 统一首页、工作区、技能页、设置页的空态、错误态、成功反馈和加载提示语言。
3. 为快捷键说明、设置说明和工作区使用说明建立稳定入口，并同步到 README。
4. 形成一份可复用的桌面端体验验收 checklist，作为后续迭代回归口径。

## 2. 已冻结的阶段边界
为避免把 `Phase C` 重新扩成功能迭代，先冻结以下边界：

1. 不新增后端 API。
2. 不新增产品级功能入口。
3. 不做自定义快捷键系统。
4. 不重做页面结构和信息架构，只做反馈、入口、文档和回归收口。
5. `Phase B` 的人工冒烟属于 `Phase C` 的 `C0`，必须先做，不能跳过。

## 3. 执行顺序
`Phase C` 按 `C0 -> C1 -> C2 -> C3 -> C4 -> C5` 顺序推进：

1. `C0` 人工冒烟与问题归档
2. `C1` 反馈语言统一
3. `C2` 帮助入口收口
4. `C3` README 与用户文档收口
5. `C4` 验收 checklist 形成
6. `C5` 最终回归与收口

## 4. C0：人工冒烟与问题归档
### 4.1 目标
确认 `Phase B` 交付的命令层、命令面板、快速打开和工作区快捷键在真实交互下可用。

### 4.2 工作清单
1. 手工验证命令面板打开、关闭、方向键选择、回车执行。
2. 手工验证 `Quick Open`：
   - 页面跳转
   - 最近工作区打开
   - 最近会话打开
3. 手工验证全局快捷键：
   - `Cmd/Ctrl+,`
   - `Cmd/Ctrl+Shift+P`
   - `Cmd/Ctrl+P`
   - `Cmd/Ctrl+Shift+F`
   - `Cmd/Ctrl+B`
   - `Cmd/Ctrl+Shift+N`
4. 手工验证工作区快捷键：
   - `Cmd/Ctrl+1 / 2 / 3 / 4`
   - `Cmd/Ctrl+Shift+E`
   - `Cmd/Ctrl+Shift+L`
   - `Cmd/Ctrl+Enter`
   - `F2 / Delete / F5`
5. 验证输入焦点冲突：
   - 输入框中不应误抢全局快捷键
   - 协作区发送和普通换行行为不应互相破坏
6. 把发现的问题写入 `progress.md`，明确是阻断项还是可延后项。

### 4.3 交付标准
1. 关键路径冒烟有记录。
2. 所有阻断问题在进入 `C1` 前被明确列出。

## 5. C1：反馈语言统一
### 5.1 目标
统一主要页面的空态、错误态、成功反馈和加载提示，避免页面间风格和语气断裂。

### 5.2 重点页面
1. `DesktopHomeView.vue`
2. `DesktopWorkspacesView.vue`
3. `DesktopWorkspaceView.vue`
4. `DesktopSkillsView.vue`
5. `DesktopSettingsView.vue`

### 5.3 工作清单
1. 盘点主要页面现有反馈文案和组件用法。
2. 冻结一版反馈语言规则：
   - 空态怎么写
   - 错误态怎么写
   - 成功反馈怎么写
   - 加载提示怎么写
3. 统一高频反馈中的术语：
   - 工作区
   - 远程实例
   - 会话
   - 技能
   - 设置
4. 统一按钮文案风格和危险操作提示文案。
5. 清理明显的占位式提示或与实际行为不一致的文案。

### 5.4 交付标准
1. 主要页面反馈语言一致。
2. 用户能从提示中直接理解当前状态和下一步操作。

## 6. C2：帮助入口收口
### 6.1 目标
让快捷键说明、设置说明和工作区使用说明有稳定落点，而不是散在代码里。

### 6.2 建议落点
1. `DesktopSettingsView.vue`
2. `DesktopCommandPalette.vue`

### 6.3 工作清单
1. 在设置页增加帮助 / 使用说明区域。
2. 在命令面板或快捷键帮助视图中增加简要使用说明。
3. 明确 3 类说明的最小内容：
   - 快捷键说明
   - 工作区核心操作说明
   - 设置页分区说明
4. 确保帮助入口和现有真实能力一致，不写未来功能。

### 6.4 交付标准
1. 用户能在应用内找到快捷键说明。
2. 设置页和工作区使用说明有明确入口。

## 7. C3：README 与用户文档收口
### 7.1 目标
让 `soul-desktop/README.md` 反映当前真实状态，而不是落后于代码。

### 7.2 工作清单
1. 更新 `soul-desktop/README.md`，至少覆盖：
   - 安装与启动
   - 登录
   - 工作区
   - 技能中心
   - 设置
   - 快捷键
   - Windows 打包与产物位置
2. 若 README 过长，则补充一份桌面端使用文档并在 README 中链接。
3. 明确哪些内容是已实现，哪些内容尚未支持。

### 7.3 交付标准
1. README 与代码真实状态一致。
2. 新用户可以仅凭 README 完成基础使用。

## 8. C4：验收 checklist 形成
### 8.1 目标
形成一份后续可以复用的桌面端体验验收清单。

### 8.2 工作清单
1. 输出一份桌面端体验 checklist 文档。
2. checklist 至少覆盖：
   - 启动与登录
   - 工作区创建 / 打开
   - 文件树与预览
   - 协作区与会话
   - 技能中心
   - 设置页
   - 命令面板与快捷键
   - 打包产物检查
3. 区分自动化验证项与人工验证项。

### 8.3 交付标准
1. 后续迭代可直接沿用 checklist 回归。

## 9. C5：最终回归与收口
### 9.1 目标
按 checklist 做一轮完整回归，收掉 `Phase C` 内发现的问题。

### 9.2 工作清单
1. 跑构建验证：`npm run build`
2. 按 checklist 做一轮人工回归。
3. 把回归结果写入验收文档。
4. 对非阻断问题做分流：
   - 当前收掉
   - 延后到后续阶段

### 9.3 交付标准
1. `Phase C` 有完整的验收记录。
2. 主要路径体验已经按统一口径回归一次。

## 10. 主要文件边界
优先修改：
1. `soul-desktop/src/desktop/views/DesktopHomeView.vue`
2. `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
3. `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
4. `soul-desktop/src/desktop/views/DesktopSkillsView.vue`
5. `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
6. `soul-desktop/src/desktop/components/DesktopCommandPalette.vue`
7. `soul-desktop/README.md`
8. `docs/tests/desktop/**` 或新增 desktop checklist 文档

默认不改：
1. 后端 API
2. Electron main / preload
3. 大规模页面结构

## 11. 验证与风险
### 11.1 必做验证
1. `npm run build`
2. 关键快捷键人工冒烟
3. 关键页面反馈文案人工检查
4. README 与真实能力比对

### 11.2 主要风险
1. 如果不先补 `C0`，后续文档可能建立在错误行为之上。
2. 如果帮助入口写得超过已实现能力，应用内说明会再次失真。
3. 如果 feedback 文案只做局部修补，不先统一规则，会继续出现页面间断裂。

## 12. 下一步建议
下一步直接进入 `C0`：

1. 建立人工冒烟清单
2. 逐项记录结果
3. 先收掉阻断问题，再进入 `C1`

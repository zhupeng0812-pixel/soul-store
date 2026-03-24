# Desktop File Tree Drag Move Refactor Design V1

## 1. 背景

当前 `Soul Desktop` 的本地文件树与远程文件树都已经包含“拖拽移动”代码，但实际体验不稳定，且在复杂工作区状态下容易出现“看似拖动成功、实际页面状态未同步”或“拖动目标难以命中”的问题。

现状并不是缺少移动接口：

- 本地文件移动通过 `DesktopFileTree.vue -> adapter.rename(...)` 完成。
- 远程文件移动通过 `DesktopRemoteFileTree.vue -> desktopApi.cloud.renameFile(...)` 完成。
- 远程底层 fileserver 也已经支持 `PATCH /files/{path}` 语义化 rename/move。

因此本次问题的重点不在底层 API，而在前端交互设计与状态架构。

## 2. 当前实现与失败原因

### 2.1 当前实现

当前文件树拖拽方案具备以下特征：

1. 在树节点上直接挂原生 HTML5 `dragstart / dragover / drop`。
2. 由文件树组件内部直接执行移动。
3. 移动完成后仅刷新树自身，并发出简单的 `changed` 事件。
4. 父层文件页和协作页并未把“拖拽移动”视为统一文件 mutation。

### 2.2 根因分析

#### 原因 A：交互层与状态层割裂

当前拖拽逻辑在树组件内部直接调用移动接口，而真正的工作区文件状态真相在父层页面与预览区：

- 当前选中文件
- 打开的 tabs
- active tab
- 预览区草稿
- Office / HTML preview 等路径相关状态

树组件内部直接 move，意味着：

- 树知道文件路径变了
- 但父层不一定知道当前打开文件已经被移动
- 预览区和 tabs 也不一定同步

这会导致用户感知为“拖拽没成功”或“文件状态错乱”。

#### 原因 B：拖拽落点模型过脆弱

当前只支持：

- 拖到目录节点
- 拖到空白区域代表根目录

不支持：

- hover 自动展开目录
- 靠近边缘自动滚动
- 拖拽手柄与点击行为分离
- 目录深层拖入时的稳定命中

Electron + Naive UI `NTree` 下继续依赖原生 HTML5 DnD，事件命中与 `dragleave` 表现都不稳定。

#### 原因 C：搜索态、编辑态、上传态都直接禁用拖拽，但没有清晰反馈

当前实现里：

- 搜索中禁用
- rename modal 打开时禁用
- move modal 打开时禁用
- uploading 时禁用

这本身没问题，但 UI 没有给出明确反馈，容易让用户误判为拖拽功能失效。

#### 原因 D：重名冲突和目标存在策略不清晰

前端仅做了基础路径合法性校验：

- 禁止 `.` / `..`
- 禁止把目录移动到自身或子目录

但没有统一处理：

- 目标路径已存在
- 目标目录内已有同名文件
- 当前正在编辑/预览的文件被移动

因此即使拖拽事件触发成功，最终体验仍不可靠。

#### 原因 E：测试覆盖错位

现有测试更偏向：

- move 弹窗存在
- context menu 入口存在

没有真正覆盖：

- drag start / drag over / drop
- 拖拽后父层状态同步
- 当前文件被移动时的 tabs / selectedPath / preview 刷新

这导致旧方案即使不稳，也无法被测试锁住。

## 3. 设计目标

本次重构目标不是“修补旧拖拽”，而是建立一条可靠的统一文件移动链路。

### 3.1 功能目标

1. 文件和目录都支持拖拽移动。
2. 支持拖到目录中，或拖到根目录。
3. 移动后树、预览区、tabs、当前选中项保持一致。
4. 当前打开文件被移动时，页面状态同步到新路径。
5. 当前文件存在未保存改动时，移动前必须纳入统一保存守卫。

### 3.2 体验目标

1. 拖拽命中目标稳定。
2. 目录支持 hover 自动展开。
3. 目录深层拖动时支持自动滚动。
4. 拖拽视觉反馈明确，不与普通点击冲突。

### 3.3 架构目标

1. 树组件不再自己执行最终 move。
2. move 由父层统一编排。
3. 右键“移动”与拖拽“移动”共用同一 mutation pipeline。
4. 后续本地树与远程树尽量共用设计，而不是复制两套状态机。

## 4. 方案结论

### 4.1 不再沿用“树内直接 move”的方案

旧方案应被视为过渡实现，不再继续增强。

### 4.2 新方案采用“三层分离”

#### 层 1：Tree 组件

职责：

- 发起拖拽
- 计算 hover / drop target 视觉状态
- 上报用户意图

不负责：

- 直接调用 rename/move API
- 维护最终文件路径状态
- 修改 tabs / preview / selectedPath

Tree 只发出统一事件：

- `request-move`
  - `sourcePath`
  - `sourceIsDir`
  - `targetDirectory`
  - `trigger`：`drag` 或 `menu`

#### 层 2：Workspace 文件页父层

父层统一处理文件 mutation：

- 保存守卫
- 路径合法性检查
- 目标冲突处理
- 调用 move API
- 更新 selected entry
- 更新 tabs / activeTab
- 刷新树
- 刷新预览区

适用位置：

- `DesktopWorkspaceFilesView.vue`
- `DesktopWorkspaceWorkbenchView.vue`

#### 层 3：底层 API

底层仍可复用 rename 语义，但上层统一视为 move pipeline：

- 本地：adapter.rename
- 远程：desktopApi.cloud.renameFile

后续如需扩展 `overwrite=false`、冲突码、结构化错误，也只改这一层。

## 5. 新拖拽交互设计

### 5.1 启动拖拽方式

不建议继续“整行都可直接拖”。

推荐方案：

- hover 节点时显示拖拽手柄图标
- 只有从拖拽手柄开始 pointer drag 才进入拖拽模式

这样可以避免：

- 点击选中文件和拖动误触
- 双击打开/重命名等操作被拖拽劫持

### 5.2 Drop 语义

V1 只支持两种落点：

1. 拖到目录节点：移动到该目录
2. 拖到树根空白区：移动到工作区根目录

不支持：

- 拖到文件节点自动解释为其父目录
- 拖到节点上半区/下半区表示前后排序

原因是文件树当前没有“排序”概念，先保持语义单一。

### 5.3 Hover 展开

当拖拽元素停留在目录节点上超过 `600ms`：

- 自动展开目录
- 自动加载子节点

如果目录已展开，不重复触发。

### 5.4 自动滚动

当拖拽元素靠近文件树滚动容器顶部/底部时：

- 启动自动滚动
- 滚动过程中持续重算命中节点

这是支持深层目录拖放的必要能力。

### 5.5 可视反馈

拖拽期间需要有 3 类反馈：

1. 源节点：半透明 / dragging 态
2. 目标目录：高亮边框或背景
3. 悬浮拖拽 chip：显示文件名或“移动 1 个目录”

## 6. 统一 Move Pipeline 设计

### 6.1 输入

```ts
type WorkspaceMoveRequest = {
  sourcePath: string
  sourceIsDir: boolean
  targetDirectory: string
  trigger: 'drag' | 'menu'
}
```

### 6.2 流程

1. 根据 `sourcePath + targetDirectory` 计算 `nextPath`
2. 执行前端路径合法性校验
3. 先跑 preview save guard
4. 调用 move API
5. move 成功后统一更新：
   - selected file
   - openTabs
   - activeTab
   - preview state
   - tree selection
6. 刷新树和预览区

### 6.3 当前文件被移动的处理

如果被移动的是当前打开文件：

- 预览区 entry 切到新路径
- `selectedPath` 更新为新路径
- `openTabs` 中旧路径替换为新路径
- `activeTab` 同步替换

如果被移动的是当前目录的祖先目录：

- 当前选中文件路径也要整体重写

### 6.4 非当前文件被移动的处理

只刷新：

- 树
- 如果该文件在 tabs 中，更新 tabs 路径

预览区不主动跳转。

## 7. 本地与远程的复用策略

本次优先做远程文件树。

原因：

- 远程工作区是产品主价值
- 本地工作区后续可能被弱化甚至移除
- 远程链路更复杂，更值得先标准化

复用原则：

- move pipeline 的接口和状态机统一
- 本地文件树后续只复用 pipeline 和拖拽交互，不强求同时改

## 8. 目标冲突策略

V1 建议补齐以下最小语义：

1. 目标已存在时，后端返回明确错误
2. 前端提示：
   - 已存在同名文件/目录
   - 本次移动未执行

V1 不做：

- 覆盖移动
- 自动重命名 `copy`
- 批量冲突解决

## 9. 测试策略

### 9.1 组件级测试

至少覆盖：

- 目录节点可成为 drop target
- 文件节点不可成为 drop target
- 根区可成为 drop target
- 目录不能拖进自身或子目录
- 拖拽事件最终发出 `request-move`

### 9.2 父层状态测试

至少覆盖：

- move 成功后 current selected entry 更新
- openTabs / activeTab 路径替换
- save guard 阻止移动时，树状态回滚

### 9.3 API 语义测试

远程 rename/move 冲突语义需补：

- 正常 move
- 目标存在
- 非法目标

## 10. 分步实施建议

### Step 1

先抽 `request-move` 事件，右键“移动”与拖拽统一走父层 pipeline。

### Step 2

替换旧 HTML5 DnD 直连 move 逻辑，保留基本拖拽视觉反馈。

### Step 3

补 hover 自动展开、自动滚动和 drop indicator。

### Step 4

补目标存在冲突处理与更完整测试。

## 11. 决策结论

本次不建议继续修补当前“树组件内部直接 move”的拖拽实现。

正确方向是：

1. `Tree 负责发起拖拽，不负责执行 move`
2. `Workspace 父层负责统一 mutation pipeline`
3. `拖拽和右键移动共用同一条状态链路`

这能同时解决：

- 拖拽不稳定
- 当前文件状态错位
- tabs 不同步
- 预览区路径漂移
- 后续本地/远程双实现重复维护


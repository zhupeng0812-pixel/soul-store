# Desktop File Breadcrumb Navigation Design

## 背景

当前文件模块顶部只显示单个文件名：

- 本地预览：[DesktopPreviewPane.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopPreviewPane.vue)
- 远端预览：[DesktopRemotePreviewPane.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue)

远端预览额外提供了一个仅在侧栏折叠时可见的快速切换 `NCascader`，但它有三个限制：

- 它不是面包屑，不承载当前路径的层级导航信息。
- 它总是从工作区根开始选择，不支持“点击当前路径里的某一级目录，从该目录继续浏览”。
- 它的状态和当前文件树、预览头部、工作区级选中状态不是统一建模的。

本次需求希望把“当前文件名”升级为统一的面包屑导航，并让本地与远端预览都共享相同的交互语义。

## 目标

- 在本地预览和远端预览顶部统一提供面包屑导航。
- 不显示 workspace 根路径，只显示工作区内部真实路径段。
- 当前路径中的目录段可点击，点击后弹出以该目录为根的级联文件树。
- 远端级联树先显示本地缓存内容，再静默获取远端目录内容，有变化再替换。
- 通过面包屑切换文件时，UI 立即切换到目标文件。
- 切换后，原文件在后台保存；若保存失败，不回滚当前视图，只提示失败并保留待处理状态。

## 非目标

- 不重做左侧文件树组件整体实现。
- 不改变本地或远端文件读写 API 协议。
- 不在本轮引入完整的“待处理任务中心”或冲突面板。
- 不显示 workspace 名称或 workspace 根目录段作为 breadcrumb 第一项。
- 不改变现有浏览器模式、PDF 预览、媒体预览等功能语义。

## 用户体验

### 面包屑展示

- 顶部文件名区域改为面包屑导航。
- 路径只展示工作区内部路径，例如 `src / desktop / components / DesktopPreviewPane.vue`。
- 若当前文件直接位于工作区根下，则只显示文件名，不显示虚拟根。
- 文件段用于标识当前位置，不弹目录树。
- 目录段可点击，点击后打开下拉级联文件树。

### 下拉级联树

- 目录段点击后，弹层以该目录为根显示 children。
- 不重新展示工作区根之前的层级，避免用户在当前层级中“退回到虚拟根”。
- 用户可在弹层中继续展开子目录并选择目标文件。
- 远端弹层首屏优先展示缓存，保证秒开；后台静默刷新当前目录分支，有差异时替换。

### 切换文件

- 用户点选目标文件后，预览区立即切到新文件。
- 原文件如果有未保存修改，则后台保存。
- 若后台保存失败：
  - 保持当前已经切换后的新文件视图；
  - 给出明确 toast；
  - 把原文件记录为待处理状态，后续可用于 warning 标识或重试。

## 方案选择

本次明确采用“统一导航 store”方案，而不是单独在预览头部加一个组件。

原因：

- 当前工作区已经有统一的 `selectedPath` / `selectedEntry` / `workspaceState` 概念：
  [DesktopWorkspaceView.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceView.vue)
  [context.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/context.ts)
- 继续把 breadcrumb、级联弹层、乐观切换拆散到本地/远端预览内部，后续很容易出现三套状态不一致：
  - 左侧树选中了 A
  - 顶部 breadcrumb 显示 B
  - 预览区正在保存旧文件 C
- 统一导航状态后，本地预览、远端预览、左侧树、工作区状态都围绕同一个“当前文件导航事实来源”工作，后续也更容易继续接入待处理状态。

## 架构设计

### 1. 新增工作区级文件导航控制器

在现有 [DesktopWorkspaceContext](/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/context.ts) 基础上，新增一层工作区级文件导航控制器，统一管理：

- 当前文件路径
- 当前 entry
- breadcrumb 路径段
- 正在打开的 breadcrumb 目录弹层
- 该弹层对应的目录根路径
- 本地目录节点数据
- 远端目录缓存快照与静默刷新状态
- 后台保存中的旧文件
- 保存失败的待处理文件状态

这个控制器属于工作区级临时 UI 状态，不建议把“弹层是否打开”这类瞬时状态落入 `DesktopWorkspaceViewState`；持久化仍以现有 `selectedFile`、`openTabs`、`activeTab` 为主。

### 2. 新增共享 breadcrumb 导航组件

新增共享组件，例如 `DesktopFileBreadcrumbNavigator.vue`，只负责：

- 渲染 breadcrumb
- 区分目录段与文件段
- 目录段点击后打开目录级联弹层
- 将“用户选择了目标文件”事件上抛给工作区级控制器

它不直接访问本地/远端 API，不直接决定保存行为，也不自己维护一套当前路径状态。

### 3. 本地与远端改为“同组件，不同数据适配”

本地预览和远端预览都接入共享 breadcrumb 组件，但数据适配不同：

- 本地：
  - 目录数据来自当前本地文件树状态与已知文件列表；
  - 无需静默远端替换。
- 远端：
  - 目录数据优先取本地目录 catalog 缓存；
  - 同时触发静默远端刷新；
  - 仅替换当前目录分支，避免整个弹层抖动。

### 4. 预览模块必须向导航层暴露“可后台保存的快照”

“UI 立即切换，旧文件后台保存”有一个关键前提：一旦切换发生，旧预览组件可能立即重渲染或失去当前草稿上下文。

因此导航层不能只知道“旧文件路径”，还必须在切换前拿到一个可后台保存的快照。建议为本地/远端预览统一抽象一个轻量注册接口，允许当前预览向导航层暴露：

- 当前文件路径
- 当前 draft 文本
- 是否 dirty
- 当前文件种类
- 远端时需要的版本信息或冲突信息
- 一个稳定的后台保存入口

这个快照应在导航动作开始前先被捕获，然后导航层再执行“立即切换 + 异步保存旧文件”。

### 5. 远端目录缓存沿用现有 catalog，不重做目录缓存体系

远端这次不新造缓存体系，直接复用现有 `DesktopRemoteDirectoryCatalog` 方向：
[types.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts)

建议在导航控制器里为目录加载定义统一策略：

- `cached`: 当前目录使用本地 catalog 直接渲染
- `refreshing`: 后台拉远端数据
- `fresh`: 远端数据已对齐
- `error`: 静默刷新失败，但保留缓存结果继续显示

这样用户先看到的是稳定内容，刷新只影响当前目录分支。

## 数据流

### 1. 渲染当前 breadcrumb

1. 工作区级控制器从当前 `selectedPath` 推导 breadcrumb 路径段。
2. 根目录隐藏规则沿用现有隐藏 workspace 根逻辑。
3. breadcrumb 组件按段渲染目录和最终文件。

### 2. 打开目录弹层

1. 用户点击 breadcrumb 某一级目录。
2. 控制器记录该目录为当前弹层根。
3. 本地模式：
   - 立即从本地树状态构造级联 options。
4. 远端模式：
   - 先从目录缓存构造 options；
   - 同时静默请求该目录分支；
   - 若返回结果与缓存不同，仅更新当前分支。

### 3. 切换到目标文件

1. 用户在级联弹层中选择目标文件。
2. 控制器先从当前预览注册器中抓取 outgoing snapshot。
3. 控制器立刻更新：
   - `selectedPath`
   - `selectedEntry`
   - 相关 `workspaceState.selectedFile`
4. 新文件开始加载与渲染。
5. 若 outgoing snapshot 标记为 dirty，则后台执行保存。

### 4. 后台保存旧文件

1. 控制器持有切换前快照。
2. 调用快照附带的后台保存入口。
3. 成功则清除该文件的待处理状态。
4. 失败则：
   - 记录到 `pendingSaveFailures[path]`
   - 发出 toast
   - 不回滚当前已切换到的新文件

## 失败态与错误处理

### 远端目录刷新失败

- 弹层继续显示缓存内容。
- 不关闭弹层，不清空当前目录。
- 可选显示轻量 warning，但不阻断继续选文件。

### 后台保存失败

- 当前视图保持在新文件。
- 弹出 toast，明确是“上一个文件保存失败”。
- 失败文件记录在工作区级待处理映射里。
- 远端冲突信息需要保留最小必要上下文，便于后续重试或冲突提示。

### 切换目标文件读取失败

- 这是当前文件切换本身失败，应沿用现有读取失败提示。
- 此时不应假装切换成功。
- 旧文件的后台保存逻辑已经单独开始时，保存结果仍独立处理。

## 状态设计

建议新增的工作区级临时状态包括：

- `breadcrumbPopover`
  - `visible`
  - `rootPath`
  - `mode: local | remote`
  - `loading`
- `navigationPendingSave`
  - `outgoingPath`
  - `startedAt`
- `pendingSaveFailures`
  - `path -> { message, conflict, draftSnapshot, updatedAt }`

建议复用或继续持久化的状态包括：

- `workspaceState.selectedFile`
- `workspaceState.openTabs`
- `workspaceState.activeTab`

不建议持久化的状态包括：

- 弹层开关
- 当前弹层根目录
- 静默刷新中的临时标记
- 本轮后台保存任务状态

## 组件边界

### 工作区级控制器

- 统一管理导航动作
- 对接 `selectedPath` / `selectedEntry`
- 承担“切换前抓快照，切换后后台保存”的协调责任

### Breadcrumb 组件

- 只负责展示与交互发射
- 不直接读写文件
- 不直接访问 `desktopApi`

### 本地预览 / 远端预览

- 负责注册当前预览快照与后台保存入口
- 不再自己维护一套独立 breadcrumb 切换逻辑
- 继续负责具体文件读取、保存、冲突提示细节

### 左侧文件树

- 本轮不重写
- 仍然通过工作区级状态同步选中路径
- 后续若需要，可逐步复用同一导航控制器动作

## 测试策略

### 单元测试

- breadcrumb 路径生成时不包含 workspace 根
- 点击某一级目录时，弹层根路径正确定位到该目录
- 远端目录数据先读缓存，再在静默刷新后只替换对应分支
- 切换文件时，控制器先缓存 outgoing snapshot 再立即切换
- 后台保存失败不会触发视图回滚

### 组件测试

- 本地预览顶部显示 breadcrumb
- 远端预览顶部显示 breadcrumb
- 目录段点击后弹出对应目录根的级联树
- 远端弹层在有缓存时可立即显示内容
- 新文件被选中后，顶部与预览同步切换

### 回归测试

- 现有本地 tabs 恢复逻辑仍可用
- 远端预览的浏览器模式、PDF 模式、媒体模式不回归
- 左侧文件树选中与顶部 breadcrumb 保持一致
- 后台保存失败时仍然保留原文件待处理状态

## 实现边界建议

本轮建议只做以下范围：

- 增加工作区级文件导航控制器
- 新增共享 breadcrumb 导航组件
- 让本地与远端预览接入共享导航
- 远端目录弹层接入“缓存优先 + 静默刷新”
- 增加后台保存失败的最小状态记录

不建议本轮顺手做：

- 全量重写左侧文件树
- 新增复杂待处理任务面板
- 重做文件读取或目录缓存持久化协议
- 改造所有文件打开入口到完全统一的抽象层

## 验收标准

- 本地与远端预览顶部都显示面包屑导航。
- breadcrumb 不显示 workspace 根路径。
- 点击目录段后，弹出的级联树以该目录为根显示内容。
- 远端级联树先展示缓存，再静默拉远端，有变化再替换。
- 选择目标文件后，UI 立即切换到新文件。
- 旧文件如有改动，则在后台保存。
- 后台保存失败时不回滚当前视图，只提示失败并保留待处理状态。

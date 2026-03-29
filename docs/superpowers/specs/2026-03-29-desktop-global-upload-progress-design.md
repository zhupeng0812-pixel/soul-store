# Desktop Global Upload Progress Design

## 背景

当前 `desktop` 上传进度条分别挂在聊天输入区和远程文件树内部：

- [DesktopRemoteAssistantPanel.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue)
- [DesktopRemoteFileTree.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue)

两处都各自实例化了 [useDesktopInlineUploadBar.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts)，因此上传反馈是“局部的、组件级的”。这和当前交互目标不一致：用户希望所有页面的上传反馈统一收口到标题栏下方的页面顶部区域，并且全局只显示最新一条上传任务。

## 目标

- 把上传反馈统一放到 [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 标题栏下方、主内容区顶部。
- 全页面只显示最新启动的一条上传任务。
- 进度带只显示视觉进度，不显示文件名、百分比或状态文案。
- 进度带保留取消上传能力，但取消按钮仅在 hover 时以低存在感方式出现。
- 现有聊天框上方、文件树内部的局部上传进度条移除。

## 核心约束

- 这次改动只调整 UI 中的上传进度显示效果。
- 不改变上传行为、上传时机、取消语义、上传结果处理或错误处理链路。
- 不把上传 ownership 从现有组件迁移到 layout；聊天面板和文件树仍然各自负责发起自己的上传。

## 非目标

- 不改动上传接口、上传协议或 `desktopApi.cloud.waitForUpload` 的行为。
- 不改动现有 `runUpload()` / `cancel()` 的业务语义。
- 不引入上传队列面板、历史记录或多任务展开视图。
- 不改变附件标签、拖拽上传入口、文件选择器入口的交互语义。
- 不尝试同时展示多条上传任务；旧任务只负责被取消或自然完成，不再占据 UI。

## 用户体验

### 位置与外观

- 进度带位于标题栏正下方，并与主内容区等宽。
- 样式采用“带状型”方案：高度约 `8-12px`，圆角，包含轨道、实际进度填充和轻微流动高光。
- 无文案、无百分比、无文件名。
- 取消按钮位于右侧，默认隐藏，仅在鼠标 hover 到整条进度带时淡入。
- 取消按钮视觉弱化，不使用高饱和或高对比危险样式；hover 后可辨认，但不抢主视觉。

### 显示规则

- 任意页面开始上传时，顶部进度带出现。
- 如果同时触发多个上传，只显示“最新启动”的那一条任务。
- 任务完成后沿用现有短暂停留再消失的节奏，避免闪烁。
- 任务取消或失败后立即隐藏，不额外显示错误文案；错误仍由原有调用方 toast/message 负责。

## 架构设计

### 1. 全局展示宿主放到 layout 层，上传状态 ownership 仍留在原组件

当前 [useDesktopInlineUploadBar.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts) 是一个“每次调用都创建本地状态”的 composable。为满足全局唯一进度带，需要把上传条状态提升到 layout 级共享单例。

这里不直接把上传控制逻辑迁到 layout，而是只新增一个“展示层协调器”：

- [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 负责渲染唯一的顶部上传进度带宿主
- 聊天面板和文件树继续持有各自现有的 `useDesktopInlineUploadBar()` 实例，继续自己调用 `runUpload()` / `cancel()`
- 新增一个轻量的上传展示上下文，例如 `DesktopUploadDisplayContext`
- 组件级上传条状态只把“当前应如何展示”同步给展示上下文，不接管上传流程本身

这样可以把改动严格限制在 UI 呈现层，同时把“显示在哪里”和“谁负责上传”分开。

### 2. 顶部进度带组件继续独立

[DesktopInlineUploadBar.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue) 继续作为独立渲染单元保留，但职责收窄为“纯展示组件”：

- 接收 `visible`、`progress`、`finalizing`、`disabled`
- 暴露 `cancel`
- 样式调整为顶部全宽带状布局，而不是当前较短的胶囊浮条

这样可以最大化复用现有进度动画与取消交互，同时避免把布局、状态控制和样式耦在一起。

### 3. 最新任务优先只发生在展示层

展示协调器只负责决定“顶部当前显示哪一条”，不改变底层上传实际执行方式：

- 每个上传来源在开始上传时，向展示协调器报告当前展示快照和时间戳
- 展示协调器只选取最后启动、且仍处于 `visible` 状态的那一条作为顶部进度带来源
- 如果旧任务继续运行但不是最新任务，它仍按原逻辑执行，只是不再显示在顶部

这保证了“只显示最新一条”的产品要求，同时不引入“新上传自动取消旧上传”的行为变化。

## 数据流

1. 聊天面板或文件树继续调用各自现有的 `runUpload()`
2. 本地 `useDesktopInlineUploadBar()` 继续按现有方式维护 `visible`、`progress`、`finalizing`、`uploadId`
3. 组件把本地上传条状态同步给展示协调器
4. 展示协调器从多个来源里挑出最新一条可见任务
5. [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 中的顶部进度带只渲染这个选中的展示状态
6. 用户 hover 顶部进度带后触发取消
7. 顶部进度带把取消动作回调给对应来源组件的现有 `cancel()` 实现
8. 来源组件完成、失败、取消或卸载后，展示协调器移除对应展示项

## 组件边界

### Layout

- 持有全局展示协调器
- 负责在标题栏下方渲染全局进度带
- 不负责具体上传业务

### Remote Assistant Panel / Remote File Tree

- 继续负责各自的上传入口、附件处理和错误提示
- 不再渲染局部上传进度条
- 保留各自现有上传控制逻辑
- 仅把本地上传状态注册到展示协调器

### Upload Bar Component

- 只负责顶部视觉呈现
- 不关心上传来源是聊天还是文件树

## 错误处理

- 上传失败：顶部进度带立即消失；保留调用方原本的错误提示机制
- 上传取消：顶部进度带立即消失；不额外增加全局提示
- 事件乱序：继续由各自本地上传状态按现有 `uploadId` 过滤；展示协调器只消费已经整理好的显示快照
- 组件卸载：保持现有行为不变；如果组件卸载会触发本地上传取消，顶部展示也随之消失

这里明确保持现有生命周期语义，不为了“全局显示”去改变上传本身的行为。

## 测试策略

### 单元测试

- 展示协调器能从多个来源里挑出最新可见任务
- 某个来源隐藏后，展示协调器会切回仍可见的次新任务或清空显示
- 顶部取消会路由到当前展示来源的现有 `cancel()` 回调
- 来源卸载后会从展示协调器注销

### 组件测试

- [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 在上传中渲染顶部进度带
- hover 前取消按钮不可见，hover 后可见
- [DesktopRemoteAssistantPanel.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue) 与 [DesktopRemoteFileTree.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue) 不再渲染本地进度条

### 回归测试

- 聊天与文件树同时存在时，只显示最新一条上传的顶部进度
- 当前展示来源结束后，如果另一条旧上传仍可见，顶部回退显示那一条
- 不改动上传失败和取消时原有错误提示链路

## 实现边界建议

为控制改动范围，本次实现建议只做以下结构调整：

- 新建一个 layout 级上传展示协调器
- 调整 [DesktopInlineUploadBar.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue) 的布局样式和 hover cancel 交互
- 在 [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 接入顶部进度带
- 从 [DesktopRemoteAssistantPanel.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue) 和 [DesktopRemoteFileTree.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue) 移除局部渲染
- 在现有上传条 composable 或附近新增“把本地状态同步到展示协调器”的轻量桥接层

不建议在这一轮顺手重做上传系统、抽象多任务队列、改造 cloud event 协议，或修改组件卸载时的上传生命周期。

## 验收标准

- 页面顶部只出现一条全局上传进度带
- 上传时不再在聊天输入区或文件树区域出现局部上传条
- 顶部进度带只展示最新上传任务
- 顶部进度带仅显示视觉进度，取消按钮只在 hover 时显示
- 上传底层行为与当前版本保持一致，只变化面显示位置和样式

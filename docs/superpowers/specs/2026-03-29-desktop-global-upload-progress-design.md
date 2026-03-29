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

## 非目标

- 不改动上传接口、上传协议或 `desktopApi.cloud.waitForUpload` 的行为。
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

### 1. 全局上传状态提升到 layout 层

当前 [useDesktopInlineUploadBar.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts) 是一个“每次调用都创建本地状态”的 composable。为满足全局唯一进度带，需要把上传条状态提升到 layout 级共享单例。

推荐做法：

- 保留现有上传状态模型：`visible`、`active`、`finalizing`、`progress`、`uploadId`
- 新增一个由 layout 提供的全局上传控制上下文，例如 `DesktopUploadProgressContext`
- [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 持有唯一实例，并通过 `provide/inject` 暴露给聊天面板、文件树等上传发起方
- 上传发起方不再自己渲染进度条，只调用共享的 `runUpload()` / `cancel()`

这样可以保持上传行为和事件监听逻辑集中，同时避免路由切换时局部进度条重复出现或消失不一致。

### 2. 顶部进度带组件继续独立

[DesktopInlineUploadBar.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue) 继续作为独立渲染单元保留，但职责收窄为“纯展示组件”：

- 接收 `visible`、`progress`、`finalizing`、`disabled`
- 暴露 `cancel`
- 样式调整为顶部全宽带状布局，而不是当前较短的胶囊浮条

这样可以最大化复用现有进度动画与取消交互，同时避免把布局、状态控制和样式耦在一起。

### 3. 最新任务优先策略

全局状态只接受最后一次 `runUpload()` 启动的任务作为当前展示任务：

- 如果已有活动上传，再开始新上传时，先尝试取消前一个 `uploadId`
- 状态立即切换到新任务
- 旧任务后续迟到的 cloud event 必须被忽略

这和现有 `uploadId` 精确匹配的事件过滤方向一致，只需要在共享状态层严格保证“当前 uploadId 才能更新 UI”。

## 数据流

1. 聊天面板或文件树调用共享 `runUpload()`
2. layout 级上传状态重置并标记为当前任务
3. 调用方执行现有上传启动逻辑，拿到 `uploadId`
4. cloud event 继续通过 `desktopApi.cloud.onEvent(...)` 更新共享进度状态
5. [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 中的顶部进度带实时响应状态变化
6. 用户 hover 顶部进度带后可触发取消
7. 取消调用仍通过 `desktopApi.cloud.cancelUpload(uploadId)`
8. 完成后进度带短暂停留再隐藏

## 组件边界

### Layout

- 持有全局上传状态唯一实例
- 负责在标题栏下方渲染全局进度带
- 不负责具体上传业务

### Remote Assistant Panel / Remote File Tree

- 继续负责各自的上传入口、附件处理和错误提示
- 不再渲染局部上传进度条
- 改为依赖注入的共享上传控制器

### Upload Bar Component

- 只负责顶部视觉呈现
- 不关心上传来源是聊天还是文件树

## 错误处理

- 上传失败：顶部进度带立即消失；保留调用方原本的错误提示机制
- 上传取消：顶部进度带立即消失；不额外增加全局提示
- 事件乱序：只有当前 `uploadId` 对应事件能更新状态，旧任务事件全部忽略
- 路由切换：进度带仍保留，因为状态挂在 layout 层；只有任务结束或取消后才消失
- 组件卸载：不再由聊天面板或文件树的 `onBeforeUnmount` 主动取消上传，否则切路由会误伤进行中的任务

最后一条很重要。状态提升到 layout 后，原本组件级 `onBeforeUnmount` 中的“自动 cancel 当前 upload”语义需要同步调整，否则从聊天页跳到文件页时可能把仍在进行的上传直接取消掉。

## 测试策略

### 单元测试

- 共享上传状态只响应当前任务的事件
- 新任务启动后，旧任务事件不会回写 UI
- 完成后会按延迟隐藏
- 取消后立即隐藏并调用 `cancelUpload`

### 组件测试

- [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 在上传中渲染顶部进度带
- hover 前取消按钮不可见，hover 后可见
- [DesktopRemoteAssistantPanel.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue) 与 [DesktopRemoteFileTree.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue) 不再渲染本地进度条

### 回归测试

- 从聊天上传开始后切到文件页，顶部进度带仍存在
- 从文件树上传开始后切到聊天页，顶部进度带仍存在
- 连续发起两次上传时，只显示第二次任务的进度

## 实现边界建议

为控制改动范围，本次实现建议只做以下结构调整：

- 新建一个 layout 级上传状态提供器或共享 composable
- 调整 [DesktopInlineUploadBar.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue) 的布局样式和 hover cancel 交互
- 在 [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 接入顶部进度带
- 从 [DesktopRemoteAssistantPanel.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue) 和 [DesktopRemoteFileTree.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue) 移除局部渲染

不建议在这一轮顺手重做上传系统、抽象多任务队列或改造 cloud event 协议。

## 验收标准

- 页面顶部只出现一条全局上传进度带
- 上传时不再在聊天输入区或文件树区域出现局部上传条
- 顶部进度带只展示最新上传任务
- 顶部进度带仅显示视觉进度，取消按钮只在 hover 时显示
- 路由切换不会中断或隐藏进行中的上传反馈

# Desktop OpenClaw Browser Control MVP Design V1

## 1. 背景

当前 `Soul Desktop` 已经内置浏览器能力，但这套能力仍然停留在“用户手动打开”的层级：

- 远程文件预览区已经可以切到内嵌浏览器模式。
- 浏览器状态已经能随工作区持久化，包括：
  - `filePreviewMode`
  - `lastBrowserUrl`
  - `lastBrowserTitle`
- 浏览器已经支持基础操作：
  - 地址栏输入
  - 前进 / 后退
  - 刷新 / 停止
  - 外部浏览器打开
  - 页面引用 / 页面结构引用 / 带入对话继续分析

但当前 OpenClaw 还无法反向驱动这块能力。  
也就是说，Agent 只能“理解浏览器上下文”，不能“要求 Desktop 打开某个页面”。

这会直接卡住几个高频场景：

1. OpenClaw 想让用户快速跳到某个页面继续分析。
2. OpenClaw 想引导用户打开一个登录页、文档页、管理后台或问题链接。
3. 后续如果要做浏览器自动化，连第一步“打开页面”都没有统一协议。

因此这次需要先补一条最短链路：

**让 OpenClaw 可以请求 Desktop 打开指定 URL。**

## 2. 当前状态确认

### 2.1 现有浏览器能力

当前 Desktop 已有浏览器承载面，核心在：

- `DesktopEmbeddedBrowserPane.vue`
- `DesktopRemotePreviewPane.vue`
- `DesktopPreviewPane.vue`
- `DesktopWorkspaceWorkbenchView.vue`

这意味着：

- 不需要新造浏览器窗口或新造 WebView 容器。
- 不需要重新发明地址栏、导航、状态同步和工作区持久化。
- 后续浏览器控制应优先复用现有 Browser Pane。

### 2.2 现有对话与浏览器的连接点

当前对话侧已经存在“浏览器到对话”的链路：

- 页面引用到对话
- 以当前页面继续分析

但还不存在“对话到浏览器”的链路。  
也就是说，事件流现在是单向的：

- Browser -> Chat：已具备
- Chat -> Browser：缺失

### 2.3 当前不适合的方案

以下方案虽然表面上可做，但不适合作为第一步：

#### A. 直接让 OpenClaw 输出普通文本 URL，由用户自己点

- 最短，但不算“浏览器控制”
- 无法沉淀成后续动作协议

#### B. 直接让 OpenClaw 完全自动执行浏览器打开

- 交互最顺，但安全和可控性不足
- 当前 remote chat 没有成熟的本地敏感动作审批链

#### C. 重新做一套独立浏览器窗口

- 破坏现有工作区 Browser Pane 语义
- 状态和工作区持久化会分叉

## 3. 目标

### 3.1 本次目标

1. 建立一条 **Chat -> Browser** 的正式动作链路。
2. 让 OpenClaw 能请求 Desktop 打开指定 `http/https` 页面。
3. 复用现有嵌入浏览器面板，不新建第二套浏览器。
4. 保持工作区状态可持久化，页面刷新后仍能恢复最后打开 URL。
5. 为后续“点击 / 输入 / 截图 / DOM 提取”等浏览器动作建立统一协议外壳。

### 3.2 非目标

本阶段不做：

- 浏览器点击
- 表单输入
- 元素选择
- 自动滚动
- 截图
- 读取 DOM
- 自动登录
- 远程浏览器运行结果回流
- 通用网页自动化 runtime

## 4. 设计结论

本次采用：

**“Assistant 动作提议卡 + Workspace Browser Open Request + 现有 Browser Pane 执行”**

也就是：

1. OpenClaw 输出一个结构化“打开页面”动作。
2. Desktop 在对话区把它渲染成一个浏览器动作卡。
3. 用户点击卡片上的“打开页面”按钮。
4. 当前工作区切到可见浏览器的模式，并在内置浏览器里打开目标 URL。

这是本阶段的主方案。  
不直接自动执行，而是先走“提议 -> 一键执行”的最短安全链路。

## 5. 为什么先做“提议打开”，不直接自动执行

### 5.1 安全边界更清楚

打开浏览器虽然比写文件更轻，但本质上仍然是：

- 从 Agent 输出驱动本地 UI 导航
- 打开一个未知外部站点

在没有成熟审批框架前，直接自动执行风险偏大。

### 5.2 实现更短

如果先做提议卡：

- 不需要引入新的审批系统
- 不需要处理“Agent 连续打开多个页面”
- 不需要设计全局自动执行策略和撤销机制

### 5.3 后续可平滑升级

后面如果用户体验确认没问题，可以继续升级成：

- workspace 级可信域自动打开
- 单工作区“允许 Agent 自动打开页面”
- 带审批的自动执行

也就是说，提议卡不是死路，而是更稳的 Phase 1。

## 6. 用户体验设计

### 6.1 触发来源

当 OpenClaw 想打开页面时，Desktop 对话区收到一个结构化动作：

- `type = browser.open`
- `url`
- `title` 可选
- `reason` 可选

### 6.2 对话区呈现

在 assistant 消息下方展示一个轻量动作卡：

- 标题：`打开页面`
- 主文案：页面标题或 URL
- 辅助文案：可选 reason
- 主按钮：`在内置浏览器打开`
- 次按钮：`复制链接`
- 可选次级入口：`系统浏览器打开`

### 6.3 执行动作后的模式切换

执行 `browser.open` 后：

- 若当前是 `chat` 模式：
  - 切到 `split`
  - 保留对话区可见
  - 在右侧文件/预览区域切到 `browser`
- 若当前是 `split` 模式：
  - 保持 `split`
  - 直接在右侧浏览器打开
- 若当前是 `file` 模式：
  - 保持 `file`
  - 当前预览区切到 `browser`

结论：

- `chat -> split + browser`
- `split -> split + browser`
- `file -> file + browser`

### 6.4 浏览器状态持久化

执行后写入工作区视图状态：

- `filePreviewMode = 'browser'`
- `lastBrowserUrl = url`
- `lastBrowserTitle = title || null`

这样工作区切走再回来时，浏览器仍可恢复。

## 7. 协议设计

### 7.1 动作模型

新增一类工作区浏览器动作请求：

```ts
interface DesktopWorkspaceBrowserOpenRequest {
  workspaceId: string
  url: string
  title?: string | null
  reason?: string | null
  source?: 'assistant' | 'user'
}
```

### 7.2 事件流

新增一个浏览器打开事件：

- `DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST`

由工作区层统一监听并执行。

### 7.3 为什么不用“直接改 Browser Pane props”

因为打开页面不是某个组件的局部状态，而是工作区级动作：

- 可能需要切模式
- 需要写入工作区状态
- 需要决定浏览器显示位置
- 需要和当前工作区绑定

所以正确抽象是：

- `action request`
- 由 workbench 统一消费

## 8. OpenClaw 到 Desktop 的动作表达

### 8.1 第一阶段表达方式

第一阶段不要求 OpenClaw 真正理解 Desktop 本地 API。  
建议采用 **结构化 assistant action block**：

```json
{
  "type": "browser.open",
  "url": "https://example.com",
  "title": "Example",
  "reason": "请先打开这个页面确认数据来源。"
}
```

Desktop 对 assistant 消息做受限解析，只识别白名单动作。

### 8.2 为什么不直接解析任意文本

不能靠“看起来像网址”的普通文本去自动产生动作。  
必须要求显式结构化，是因为：

- 避免误触发
- 便于后续扩展更多 browser action
- 便于安全白名单控制

### 8.3 白名单动作

MVP 只允许一种：

- `browser.open`

后续动作如：

- `browser.click`
- `browser.type`
- `browser.capture`

都不在本阶段开放。

## 9. URL 与安全策略

### 9.1 URL 约束

只允许：

- `http://`
- `https://`

不允许：

- `file://`
- `javascript:`
- `data:`
- 自定义 scheme

这部分直接复用现有：

- `normalizeSafeEmbeddedBrowserUrl(...)`

### 9.2 执行方式

MVP 默认：

- 不自动打开
- 必须用户点击动作卡按钮

### 9.3 执行范围

动作只作用于：

- 当前 active workspace
- 当前 desktop 窗口

不跨工作区、不跨窗口。

## 10. 实现架构

### 10.1 Renderer 层

#### DesktopRemoteAssistantPanel

新增：

- assistant 动作块解析
- 浏览器打开动作卡渲染
- 点击后派发工作区浏览器打开事件

#### command-events.ts

新增：

- `DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST`
- `DesktopWorkspaceBrowserOpenRequest`

#### DesktopWorkspaceWorkbenchView

新增：

- 监听 `DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST`
- 根据当前模式执行：
  - `chat -> split`
  - `split -> split`
  - `file -> file`
- 将目标 URL 写入 Browser Pane 状态

#### DesktopRemotePreviewPane / DesktopPreviewPane

无需新造浏览器，只需继续复用现有：

- `previewMode = 'browser'`
- `browserUrl`
- `browserTitle`

### 10.2 Main / preload / core

MVP 不需要新增 Electron 主进程接口。  
因为浏览器本体已经存在，页面打开只发生在 renderer 与现有 webview 之间。

Core 也不需要第一步就增加新 API。  
动作块可以先由 assistant 消息承载。

## 11. 与现有功能的关系

### 11.1 与“页面引用到对话”的关系

当前已有：

- Browser -> Chat

本次补的是：

- Chat -> Browser

两者合起来形成最小闭环：

1. Agent 请求打开页面
2. 用户在内置浏览器查看页面
3. 用户或 Agent 把页面引用继续带回对话

### 11.2 与 HTML Preview 的关系

HTML Preview 是“工作区文件页面渲染”，不是“外部网站浏览器”。  
这次新能力走的是现有 Browser Pane，不和 HTML Preview 混用。

### 11.3 与工作区状态的关系

本次打开页面动作应纳入现有工作区状态持久化，而不是做临时全局状态。

## 12. 分阶段计划

### Phase 1：Browser Open MVP

交付：

- assistant 浏览器打开动作卡
- 用户点击后在当前工作区打开页面
- 模式切换与浏览器状态持久化

### Phase 2：Trusted Auto Open

候选能力：

- 用户允许当前工作区自动打开页面
- 域名白名单
- 风险提示与撤销

### Phase 3：更多浏览器动作

可能扩展：

- `browser.click`
- `browser.type`
- `browser.capture`
- `browser.extract`

但前提是 Phase 1 的事件模型成立。

## 13. OpenClaw 如何知道自己可以打开内置浏览器

### 13.1 问题本质

如果只在会话启动时注入一句“你可以打开内置浏览器”，这项能力会有明显不稳定性：

- 长对话后上下文压缩可能把早期提示挤掉
- 不同客户端共用同一远端 session 时会发生能力漂移
- 新会话 / 重试 / 切模型后也容易丢失这项能力语义

因此这项能力不能依赖“模型记忆”，而要依赖：

- **每轮请求的客户端能力注入**
- **受控的结构化动作协议**

### 13.2 设计结论

采用：

**desktop-only virtual skill + per-turn capability injection**

也就是：

1. 定义一个 Desktop 专用的虚拟 skill，例如：
   - `desktop_browser_open`
2. 这个 skill 不写入远端工作区文件系统，不作为普通 workspace skill 暴露。
3. 仅在 Soul Desktop 发起对话请求时，将它作为“当前客户端可用能力说明”注入。
4. 每次 `chat.send` 都重新注入，而不是只在首轮声明一次。

### 13.3 为什么不直接做普通 skill

如果把它做成普通 workspace skill，会有两个问题：

1. **语义错误**
   - skill 看起来像“远端实例内部可执行能力”
   - 但浏览器打开动作实际发生在本地 Desktop UI

2. **多客户端污染**
   - Web / CLI / 其他客户端也可能看到这个 skill
   - 但它们并不一定有内置浏览器可执行同样动作

所以第一阶段不建议把这项能力注册成普通 runtime skill。

### 13.4 正确的实现位置

这项能力应被视为：

- `client capability`
- `desktop-only virtual skill`

而不是：

- `workspace runtime skill`

### 13.5 每轮注入的能力说明

建议在每次发送消息时，附带一段隐藏的 capability contract，语义类似：

- 当前客户端：`Soul Desktop`
- 当前可用虚拟 skill：`desktop_browser_open`
- 该 skill 仅在 Desktop 中可用
- 若需要打开页面，请输出 `browser.open` 结构化 action block
- 执行模式：`confirm`

### 13.6 为什么 skill 仍然有价值

虽然不建议做成普通 runtime skill，但 skill 作为“说明载体”仍然有价值，因为它可以稳定沉淀：

- 何时该请求打开页面
- 何时不该请求
- action block 的字段格式
- URL 限制
- reason 的撰写方式

也就是说：

- **skill 提供长期可维护的说明**
- **capability injection 决定这轮是否真的可用**

### 13.7 建议的 skill 文案职责

`desktop_browser_open` 只负责告诉模型：

1. 你在 Desktop 客户端中，允许请求用户打开页面。
2. 你只能输出白名单结构化动作。
3. 不要把普通 URL 当成动作。
4. 不要请求非 `http/https` 页面。
5. 若只是建议阅读链接，不一定要触发动作卡。

### 13.8 建议的协议补充

为了不把这层能力混进普通对话文本，建议给 chat 发送链路补一个独立字段，例如：

```json
{
  "client_capabilities": {
    "client": "soul-desktop",
    "virtual_skills": ["desktop_browser_open"],
    "browser": {
      "open": {
        "enabled": true,
        "mode": "confirm"
      }
    }
  }
}
```

服务端或 desktop 本地都可以基于它构造每轮注入 prompt。
重点是：**能力声明每轮都带，不依赖会话记忆。**

### 13.9 第一阶段推荐策略

MVP 推荐这样落地：

1. Desktop 本地维护 `desktop_browser_open` 虚拟 skill 文案
2. 每轮 `chat.send` 时附带能力声明
3. Assistant 只产出 `browser.open` action block
4. Desktop 渲染动作卡并等待用户点击执行

这样可以同时满足：

- 模型知道能力存在
- 不依赖一次性注入
- 不污染其他客户端
- 后续方便扩展更多浏览器动作

## 13. 验收标准

### 13.1 功能验收

1. Assistant 能产出一个 `browser.open` 动作卡。
2. 点击动作卡后，当前工作区可在内置浏览器打开目标 URL。
3. `chat` 模式下会自动切到 `split`，且保留对话区。
4. `split / file` 模式下不会打乱当前整体结构。
5. 切出工作区再回来，浏览器 URL 可恢复。

### 13.2 边界验收

1. 非 `http/https` URL 不执行。
2. 普通文本里的 URL 不会被误识别成动作。
3. 一个 assistant 消息里多个动作块时，只取白名单内可识别项。
4. 当前工作区不匹配时，不跨工作区执行。

## 14. 风险与缓解

### 风险 1：Assistant 文本和动作块混杂

缓解：

- 只识别明确结构化 action block
- 不对自然语言做启发式解析

### 风险 2：打开页面导致用户上下文突变

缓解：

- MVP 先走点击确认
- `chat` 模式只切到 `split`，不直接挤掉对话区

### 风险 3：后续扩动作时协议失控

缓解：

- Phase 1 就把动作模型限制成白名单
- 明确只开放 `browser.open`

## 15. 结论

下一步最短、最稳的路线不是立刻做浏览器自动化，而是：

**先补 `browser.open` 的工作区级动作协议，并用 `desktop-only virtual skill + per-turn capability injection` 让 OpenClaw 稳定知道这项能力存在；再复用现有 Browser Pane，用“Assistant 动作提议卡 + 一键执行”建立 Chat -> Browser 闭环。**

这条线一旦打通，后面扩到更完整的浏览器控制，才有稳定基础。

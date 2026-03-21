# Desktop Remote HTML Preview Server Design V1

## 1. 背景

当前 Desktop 文件模块对远程工作区内的 `html` 文件仍按文本文件处理，只能查看源码，不能在应用内正确渲染页面。  
这会直接导致以下问题：

- `html` 无法作为页面预览，只能作为代码阅读。
- 相对依赖的 `js / css / img / json / font` 资源不会跟随加载。
- 使用 `srcdoc` 或 `data:` URL 虽然能显示单文件 HTML，但依赖链天然断裂，不适合真实页面预览。

结合产品方向，远程工作区是 Desktop 的主路径，本地工作区后续可能被弱化或废弃，因此本次方案明确采用 **remote-first**。

## 2. 目标

### 2.1 本次目标

1. 让远程工作区内的静态 `html` 页面可在文件模块中直接预览。
2. 支持页面相对依赖的 `js / css / image / json / source map / font` 继续加载。
3. 保持当前源码编辑能力不受影响，预览作为新增模式而不是替代文本编辑。
4. 不依赖远端实例自带 dev server，不要求用户提前启动站点。

### 2.2 非目标

- 不支持 Node SSR、后端模板渲染或需要服务端运行时的页面。
- 不支持需要 websocket / hot reload 的前端开发服务器体验。
- 不在本阶段处理本地工作区 HTML 预览。
- 不在本阶段把整个文件模块重构成浏览器开发工具。

## 3. 设计原则

1. **远程优先**：只为远程工作区设计第一版主链路。
2. **最短链路**：复用 Electron 主进程已有的远程文件读取能力，不引入独立 Node 子进程。
3. **真实浏览器行为优先**：不要继续走 `srcdoc` 或 `data:` 的单文件方案。
4. **安全边界清晰**：预览内容和 Desktop 主界面隔离，避免任意页面直接拿到应用上下文。

## 4. 方案结论

采用 **Electron 主进程本地 Preview Server + Renderer iframe 预览**。

### 4.1 总体链路

1. 用户在远程工作区文件模块中选中 `.html` 文件。
2. Renderer 调用新的 Desktop API 请求一个预览 URL。
3. Electron 主进程上的 Preview Server 返回：
   - 页面入口 URL
   - 当前会话的 token / scope
   - 预览模式元信息
4. Renderer 使用 `iframe` 加载该 URL。
5. 预览 URL 下的所有静态资源请求都由 Preview Server 接住。
6. Preview Server 将路径映射回远程工作区文件，并复用现有云端读取能力回源。

### 4.2 为什么不用其他方案

#### A. `iframe srcdoc` / `data:text/html`

- 优点：实现极短。
- 问题：相对依赖链天然不可靠，`./app.js`、`./style.css`、`fetch('./data.json')` 都容易失效。
- 结论：不满足真实页面预览要求。

#### B. 直接 `file://` 打开

- 只对本地文件天然友好。
- 远程工作区必须先整目录下载，状态管理复杂。
- 对绝对路径、fetch、模块脚本和缓存行为并不稳定。
- 结论：不适合 remote-first。

#### C. 自定义协议 `soul-preview://`

- 可行，但协议注册、MIME、跨源与调试体验都更重。
- 相比 `http://127.0.0.1`，浏览器兼容性和开发直觉更差。
- 结论：作为备选，不作为第一版主方案。

## 5. 架构设计

### 5.1 Electron 主进程 Preview Server

新增一个 Preview Server Manager，职责：

- 管理单例本地 HTTP server
- 为每个远程工作区 HTML 入口生成受限预览 URL
- 将浏览器请求路径映射回远程工作区文件
- 统一设置响应头、MIME、缓存和错误页

建议 URL 形态：

`http://127.0.0.1:<port>/preview/<workspaceId>/<instanceId>/<token>/<entryPath>`

说明：

- `workspaceId / instanceId` 用于定位远程工作区和实例。
- `token` 用于缩小滥用范围，避免任意页面枚举其他工作区文件。
- `entryPath` 是当前入口 HTML 文件路径。

### 5.2 资源解析

请求到达 Preview Server 后：

1. 校验 token 与 scope。
2. 解析 URL 对应的工作区、实例、入口路径。
3. 根据浏览器请求的相对路径或绝对路径，计算远程工作区真实路径。
4. 调用现有远程文件读取能力获取内容。
5. 按扩展名返回正确 MIME。

支持的第一阶段资源：

- `html`
- `js / mjs / cjs`
- `css`
- `json`
- `map`
- `png / jpg / jpeg / webp / gif / svg / ico`
- `woff / woff2 / ttf / otf`

### 5.3 Renderer 文件预览区

在远程文件预览面板中，对 `.html` 文件新增 `HTML Preview` 模式：

- 保留当前源码编辑能力
- 新增预览页签或预览切换按钮
- 页面区域通过 `iframe` 加载 Preview Server URL

第一版建议：

- 默认打开源码编辑
- 点击“页面预览”后切到 iframe
- 提供“刷新页面”按钮
- 提供“在系统浏览器打开预览链接”按钮

### 5.4 安全策略

`iframe` 建议加 sandbox，第一版最小集合：

- `allow-scripts`
- `allow-same-origin`
- 不放开 Electron/Node 能力

同时：

- 预览页不能访问 Desktop preload API
- Preview Server token 必须是短期有效、与工作区绑定
- 预览根路径只允许访问当前工作区 scope 内资源

## 6. 实现边界

### 6.1 第一版支持

- 静态 HTML 页面
- 相对依赖的 JS/CSS/图片/字体/JSON
- 单页面刷新
- 基础错误态：404、资源读取失败、token 无效

### 6.2 第一版不支持

- Service Worker
- WebSocket dev server
- 需要后端接口才能完整运行的站点
- 调试控制台、元素检查器、网络面板
- 自动热更新

## 7. 影响面

预计涉及：

- `soul-desktop/electron/main.mjs`
- 新增 `soul-desktop/electron/preview-server.mjs`
- `soul-desktop/electron/cloud-manager.mjs`
- `soul-desktop/electron/preload.mjs`
- `soul-desktop/src/desktop/api/desktop.ts`
- `soul-desktop/src/desktop/types.ts`
- `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
- 可能新增 `DesktopRemoteHtmlPreview.vue`
- 相关测试文件

## 8. 分步计划

### Step 1

冻结设计与任务骨架。

### Step 2

实现主进程 Preview Server 最小链路：

- server manager
- 预览 URL 生成
- MIME 返回
- 基于远程文件读取的资源回源

### Step 3

实现远程文件预览区 HTML 模式：

- iframe 页面预览
- 刷新
- 外部打开
- 错误态

### Step 4

补缓存、token 失效和基础回归测试。

## 9. 风险与缓解

### 风险 1：页面引用根路径资源

例如 `/assets/app.js`，默认语义是站点根目录，不一定等于当前 HTML 所在目录。

缓解：

- 第一版统一把预览 scope 根映射到远程工作区根目录。
- 文档中明确这是“工作区站点根”，不是部署后的真实站点根。

### 风险 2：远程资源加载频繁，性能抖动

缓解：

- Preview Server 内存缓存静态资源
- 以文件路径 + 大小/更新时间作为缓存键

### 风险 3：预览页滥用本地 server

缓解：

- 使用 scope token
- 限制只读
- 仅允许访问当前工作区文件范围

## 10. 验收标准

- 远程工作区内选中 `.html` 文件后可进入页面预览模式
- 相对依赖的 `js/css/img/json` 可正常加载
- 入口页面支持刷新
- 预览失败时有明确错误提示
- 源码编辑能力保留，不被预览模式替代
- 不需要远程实例自行启动 web server

# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260321-001
- 任务标题：Soul Desktop 远程工作区 HTML 页面预览服务设计与实现
- 负责人：Codex
- 创建日期：2026-03-21

## 2. 背景与目标
### 2.1 背景
- 远程工作区内的 `html` 文件当前只能按源码查看，不能渲染页面。
- `html` 关联的 `js/css/img/json/font` 相对依赖无法在文件模块中继续加载。
- Desktop 当前没有预览站点级静态资源的主进程服务层。

### 2.2 目标
- 目标1：远程工作区中的静态 HTML 页面可在文件模块内正确预览。
- 目标2：相对依赖的静态资源可通过同一条链路加载。
- 目标3：保留现有源码编辑能力，预览只作为新增模式。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 远程工作区 HTML 页面预览设计冻结
- Electron 主进程 Preview Server
- Remote Preview 面板中的 HTML 页面预览模式
- 资源类型 `html/js/css/json/image/font/map`

### 3.2 非目标（Out of Scope）
- 本地工作区 HTML 预览
- Node SSR / 后端模板 / dev server
- 调试器、网络面板、开发者工具增强
- Service Worker 与 WebSocket 热更新

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 远程页面预览必须复用现有远程文件读取能力，不新增独立远程服务
  - 不改变现有文本源码编辑主链路
  - 不先做本地工作区 HTML 方案

## 5. 影响面分析
- `docs/plans/desktop/desktop-017-remote-html-preview-server-design-v1.md`
- `.codex/specflow/tasks/T20260321-001-desktop-remote-html-preview/*`
- `.codex/specflow/index.md`
- `docs/desktop/work-items.md`
- `docs/desktop/mainline.md`
- `docs/desktop/modules/workbench-and-workspace.md`
- `docs/desktop/README.md`
- 后续 Step 2/3 预计影响 `soul-desktop/electron/*` 与 `DesktopRemotePreviewPane.vue`

## 6. 验收标准（Definition of Done）
- [ ] 已冻结 remote-first HTML 页面预览设计
- [ ] 主进程 Preview Server 能生成远程工作区 HTML 预览 URL
- [ ] 远程 `html` 页面可在文件模块内渲染
- [ ] 相对依赖的 `js/css/img/json` 可加载
- [ ] 源码编辑模式仍保留
- [ ] 有基础错误态与回归验证

## 7. 风险与缓解
- 风险：远程页面资源请求频繁，导致预览性能波动。
- 缓解：第一版引入主进程内缓存与受限 scope token。
- 风险：页面可访问不应暴露的工作区路径。
- 缓解：Preview URL 与 token 绑定当前工作区 scope，并只读访问。

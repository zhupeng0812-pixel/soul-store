# 执行计划（plan）

## 1. 总体策略
先冻结 remote-first 设计，再按“主进程 preview server -> renderer iframe 模式 -> 缓存与错误态”的顺序实现，避免一开始就把本地工作区和复杂站点场景带进来。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 冻结远程 HTML 预览方案并初始化任务 | `docs/plans/desktop/desktop-017-*`、`.codex/specflow/tasks/T20260321-001-*`、Desktop 文档索引 | 设计文档、SpecFlow 任务、索引更新 | `git diff --check` |
| 2 | 实现主进程 Preview Server 最小链路 | `soul-desktop/electron/main.mjs`、新增 `soul-desktop/electron/preview-server.mjs`、必要的 bridge/api/type 文件 | 远程预览 URL 生成与资源回源 | `node --test`、`node --check`、`npx vite build` |
| 3 | 实现远程文件预览区 HTML 模式 | `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`、必要的新组件与测试 | iframe 预览、刷新、外部打开、错误态 | `node --test`、`npx vite build` |
| 4 | 收口缓存、安全与联调结果 | `preview-server` 相关文件、测试与文档 | token/scope、缓存、测试与联调记录 | `node --test`、`npx vite build` |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 不先做本地工作区 HTML。
3. 不把 dev server / SSR 场景混入第一版。
4. 先打通静态页面和资源链路，再补体验细节。

## 4. 当前优先级
1. 设计冻结
2. 主进程 Preview Server
3. Renderer 页面预览模式
4. 缓存与联调

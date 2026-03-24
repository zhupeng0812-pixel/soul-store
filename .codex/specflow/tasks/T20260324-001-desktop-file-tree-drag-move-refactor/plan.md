# 执行计划（plan）

## 1. 总体策略
先冻结远程文件树拖拽移动的失败原因与新架构设计，再按“统一 move pipeline -> 远程树重构 -> 父层状态同步 -> 交互增强”顺序推进，避免继续在旧 HTML5 DnD 直连 move 的方案上做局部补丁。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 冻结设计并初始化任务 | `docs/plans/desktop/desktop-020-*`、`.codex/specflow/tasks/T20260324-001-*`、索引文件 | Design、SpecFlow 任务 | `git diff --check` |
| 2 | 抽离统一 move pipeline | `DesktopWorkspaceFilesView.vue`、`DesktopWorkspaceWorkbenchView.vue`、可能新增 shared helper | 父层统一处理 move，请求入口和状态同步骨架 | `node --check`、`node --test` |
| 3 | 重写远程文件树拖拽链路 | `DesktopRemoteFileTree.vue`、相关测试 | `request-move` 事件、基础拖拽反馈 | `node --test` |
| 4 | 增强交互与冲突处理 | 自动展开、自动滚动、目标存在处理、更多测试 | 完整远程拖拽体验 | `node --test` |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 先改远程文件树，不提前动本地文件树。
3. 不再让树组件内部直接执行最终 move。
4. 右键移动和拖拽移动必须共用同一 pipeline。

## 4. 当前优先级
1. 设计文档和任务初始化
2. 父层统一 move pipeline
3. 远程文件树拖拽重写
4. 自动展开 / 自动滚动 / 冲突处理


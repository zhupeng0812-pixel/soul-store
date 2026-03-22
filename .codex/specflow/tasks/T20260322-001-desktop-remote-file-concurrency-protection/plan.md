# 执行计划（plan）

## 1. 总体策略
先冻结 requirement/design 与任务边界，再按“Core 版本令牌 -> Desktop 状态链路 -> 冲突 UI -> 回归验证”的顺序推进，避免一开始就把 merge、Yjs 或多人实时协同混入本轮实现。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 冻结需求与设计并初始化任务 | `docs/requirements/desktop/desktop-019-*`、`docs/plans/desktop/desktop-019-*`、`.codex/specflow/tasks/T20260322-001-*`、索引文件 | Requirement、Design、SpecFlow 任务 | `git diff --check` |
| 2 | 实现 Core 版本令牌与冲突保存接口 | `soulstore-core/app/api/openclaw_files.py`、相关 schema/测试 | 读取返回 `versionToken`、写入支持 `baseVersionToken/force`、`409 conflict` | `pytest` 或 `py_compile` |
| 3 | 打通 Desktop Electron 与状态链路 | `soul-desktop/electron/cloud-manager.mjs`、`src/desktop/types.ts`、相关视图文件 | 读取/保存都携带版本令牌，静默保存纳入并发保护 | `node --check`、`node --test` |
| 4 | 实现冲突 UI 与动作处理 | `DesktopRemotePreviewPane.vue`、`DesktopWorkspaceFilesView.vue`、`DesktopWorkspaceWorkbenchView.vue`、测试 | 冲突提示、重新加载远端、覆盖保存、另存副本 | `node --test`、必要的 `vite build` |
| 5 | 收口文档、验收与联调记录 | `progress.md`、`acceptance.md`、必要文档 | 验收结论、风险记录、下一步建议 | `git diff --check` |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 先补并发写保护，不顺手引入实时协同或 merge 引擎。
3. 先覆盖远程文本文件，不扩展到 Office 与二进制文件。
4. 先确保静默保存不会静默覆盖，再优化交互细节。

## 4. 当前优先级
1. Core `versionToken + 409 conflict`
2. Desktop 版本链路贯通
3. 冲突 UI 与动作
4. 测试与验收

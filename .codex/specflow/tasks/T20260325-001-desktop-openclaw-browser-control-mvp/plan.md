# 执行计划（plan）

## 1. 总体策略
先建立 `desktop-022` 的 formalized 任务与协议基础，再按“每轮能力注入 -> assistant 动作卡 -> 工作区浏览器执行”顺序推进，避免先做 UI 再补协议。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 初始化任务与索引 | `.codex/specflow/tasks/T20260325-001-*`、索引文档 | Spec / Plan / Progress / Acceptance / Meta | `git diff --check` |
| 2 | 注入 desktop-only browser capability | `soulstore-core/app/schemas/chat.py`、`soulstore-core/app/api/chat.py`、`soul-desktop/electron/cloud-manager.mjs`、`soul-desktop/src/desktop/api/desktop.ts`、`soul-desktop/src/desktop/types.ts` | `client_capabilities`、`desktop_browser_open` 每轮注入 | `py_compile`、`node --check`、`node --test` |
| 3 | 补最小回归与文档进度 | 测试文件、`progress.md`、`meta.yaml` | 可回归的协议底座 | `node --test`、`git diff --check` |
| 4 | 后续预留：assistant 动作卡与浏览器打开执行 | `DesktopRemoteAssistantPanel.vue`、`command-events.ts`、`DesktopWorkspaceWorkbenchView.vue` | `browser.open` 动作 UI + 执行 | 后续阶段 |

## 3. 执行顺序约束
1. 先协议，后 UI。
2. 不把 `desktop_browser_open` 写成普通 workspace skill。
3. 每轮发送都带能力声明，不依赖会话记忆。
4. MVP 只允许 `browser.open`。

## 4. 当前优先级
1. Step 1：任务初始化
2. Step 2：每轮能力注入
3. Step 3：最小测试与文档同步
4. Step 4：动作卡与执行事件（后续）

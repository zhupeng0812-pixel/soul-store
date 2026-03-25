# 进度记录（progress）

## 1. 看板
- DONE：Step 1 任务初始化
- DONE：Step 2 state 元数据与 freshness 结构
- DONE：Step 3 `cloud-manager` 写入远程会话缓存元数据
- DONE：Step 4 对话区 local-first + silent revalidate
- DONE：Step 5 文件树目录缓存 local-first + silent revalidate
- DOING：Step 6 验收与阶段总结
- BLOCKED：无

## 2. 执行日志

### Step 1
- 开始时间：2026-03-25
- 改动前说明：
  - 本步目标：建立 `desktop-021` 的独立 SpecFlow 任务，并切换 ACTIVE_TASK。
  - 预计修改文件：`.codex/specflow/tasks/T20260325-001-*`、`.codex/specflow/ACTIVE_TASK`、`.codex/specflow/index.md`
  - 明确不修改边界：不改业务代码；不抢占 `desktop-020` 文档内容。
  - 风险与回滚点：若 ACTIVE_TASK 和 index 不同步，会造成任务视图混乱；回滚点是删除新任务并恢复索引。
- 当前状态：
  - 已完成

### Step 2
- 开始时间：2026-03-25
- 当前结果：
  - `DesktopSession` 已补齐 `remoteWorkspaceScopeKey / remoteSummaryFingerprint / lastRemoteSummarySyncedAt / lastRemoteMessagesSyncedAt / remoteCacheStatus`
  - `state-model.mjs` 已对 session 持久化数据做归一化，旧状态文件会安全补默认值
  - `state.mjs` 的 session 默认值已补远程缓存元数据

### Step 3
- 开始时间：2026-03-25
- 当前结果：
  - `cloud-manager.mjs` 已在远程会话 summary 同步时写入 `lastRemoteSummarySyncedAt`
  - summary fingerprint 与本地已同步 fingerprint 不一致时，会将 session 标记为 `dirty`
  - 远程消息同步成功后，会把 session 标记为 `fresh` 并写入 `lastRemoteMessagesSyncedAt`

### Step 4
- 开始时间：2026-03-25
- 当前结果：
  - `DesktopRemoteAssistantPanel.vue` 切会话时不再先清空消息区
  - 优先恢复 workspace 热缓存或本地持久化消息
  - 恢复后根据 summary fingerprint 决定是否静默重拉远端消息
  - 工作区初始化时会在本地恢复后继续后台 `refresh()`，避免缓存永久停留在旧状态
  - `DesktopRemoteWorkspaceTree.vue` 已接入基于本地 `workspaces + sessions` 的 local-first 恢复，工作区列表与当前/折叠工作区会话树都会先显示本地缓存，再静默补远端详情

### Step 5
- 开始时间：2026-03-25
- 当前结果：
  - `main.mjs / preload.mjs / desktop.ts` 已暴露 `desktopApi.cache.getRemoteDirectoryCatalog(...)`
  - `cloud-manager.mjs` 在远程目录拉取成功后，会把目录条目写入 `remoteCache.directoryCatalogs`
  - `DesktopRemoteFileTree.vue` 已接入基于 `workspaceId + remoteInstanceId + relativePath` 的 local-first 恢复
  - 根目录和子目录都会先显示本地目录缓存，再静默校验远端
  - 若远端目录 fingerprint 未变化，不会重刷文件树 UI
  - `DesktopWorkspaceFilesView.vue` 与 `DesktopWorkspaceWorkbenchView.vue` 已向远程文件树传入 `workspaceId`

### Step 6
- 开始时间：2026-03-25
- 当前结果：
  - 代码级验证已通过：
    - `node --check`：`state-model.mjs`、`state.mjs`、`cloud-manager.mjs`、`main.mjs`、`preload.mjs`、`remote-chat-cache.mjs`、`remote-directory-cache.mjs`
    - `node --test`：`remote-chat-cache.test.mjs`、`remote-chat-local-first.test.mjs`、`remote-workspace-tree-local-cache.test.mjs`、`remote-file-tree-local-cache.test.mjs`、`state-model.test.mjs`、`remote-chat-session-model-persistence.test.mjs`
  - 工作区切换 UI 已补乐观选中：
    - `DesktopRemoteWorkspaceTree.vue` 点击工作区/会话时先更新当前选中态，再异步导航
    - 不再阻塞在 `workspaceView.updateState` 或 `router.push` 上
  - `DesktopRemoteAssistantPanel.vue` 的工作区 watcher 已调整为：
    - 先尝试 workspace cache
    - 再尝试 local session cache
    - 两者都没有时才清空列表和消息
  - 下一步需要做真实 Desktop 手工联调，重点验证：
    - 会话切换首屏使用本地缓存
    - 工作区-会话树首屏使用本地缓存
    - 文件树根目录与子目录首屏使用本地缓存，并在远端无变化时不闪动
    - 工作区与会话点击在视觉上先切换，再异步补数据

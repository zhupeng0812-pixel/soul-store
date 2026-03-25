# Desktop 远程工作区统一缓存设计 V1

## 1. 背景

当前 `Soul Desktop` 的远程工作区体验，已经分别在几个区域引入了“局部缓存”：

- 对话区会话与消息：
  - renderer 内存缓存：`remoteAssistantWorkspaceCache`
  - Electron 本地持久化：`state.sessions` / `state.messages`
- 工作区-会话树：
  - 组件级内存缓存：`cachedRemoteWorkspaces` / `cachedRemoteWorkspaceSessions`
- 文件树：
  - 组件运行期状态：`treeData / loadedKeys / expandedKeys`
  - 但没有持久化目录缓存

这些缓存彼此割裂，导致三个典型问题：

1. 切换会话时，UI 仍然经常先清空，再等远端返回，出现“会话未载入”。
2. 工作区-会话树和文件树刷新策略不一致，有的本地优先，有的远端优先，有的直接全量重拉。
3. “远端静默校验”没有统一的 freshness 标记，无法做到“有变化才更新、没变化不重刷”。

本设计目标是把以下 4 类数据统一到一套缓存语义中：

- 远程工作区列表
- 工作区下的会话树
- 会话消息
- 文件树目录结构

## 2. 目标

### 2.1 体验目标

- 进入远程工作区时，先显示本地缓存，不等待首个远端请求。
- 切换会话时，先显示本地消息，再静默校验远端。
- 打开工作区-会话树和文件树时，先显示缓存结构，再静默刷新。
- 若远端数据无变化，不重新刷 UI，不打断当前操作。
- 若远端数据有变化，仅更新受影响节点或会话，不做整块闪断式重刷。

### 2.2 技术目标

- 统一缓存作用域与 key 设计，避免不同云端账号/服务地址混用。
- 统一 freshness/dirty 判定。
- 统一“本地优先 + 远端静默 revalidate + 有变化再 merge”的加载顺序。
- 尽量复用现有 Electron `state`，不重复造第三套缓存。

## 3. 非目标

- 不做完整离线模式。
- 不做多端实时协同协议。
- 不要求工作区树、会话树、文件树全部支持实时 push 更新。
- 不在本阶段引入复杂的缓存淘汰策略或数据库存储；继续沿用 Electron `desktop-state.json`。

## 4. 当前实现梳理

## 4.1 对话区会话与消息

当前已经有两层缓存：

- renderer 热缓存：`DesktopRemoteAssistantPanel.vue`
- Electron 持久化：
  - 远程会话 summary 写入 `state.sessions`
  - 远程消息写入 `state.messages`

问题不在于“没有缓存”，而在于：

- 切会话时仍会先清空 UI，再按“内存缓存 -> 本地 session/messages -> 远端”逐层尝试。
- 本地消息虽然有持久化，但没有明确 freshness 标记。
- 远端 summary 与本地消息之间没有统一的“是否需要重拉消息”判断。

## 4.2 工作区-会话树

当前 `DesktopRemoteWorkspaceTree.vue` 使用：

- `cachedRemoteWorkspaces`
- `cachedRemoteWorkspaceSessions`

问题是：

- 仅组件级内存缓存，重开窗口即丢失。
- 远程工作区列表和工作区下 session 列表没有持久化 freshness 信息。
- 不同页面/不同工作区切换时无法共享一致缓存策略。

## 4.3 文件树

当前 `DesktopRemoteFileTree.vue` 会：

- 读取根目录列表
- 按需加载子目录
- 在组件内维护 `treeData / loadedKeys / expandedKeys`

问题是：

- 目录结构没有持久化缓存。
- 工作区切换或窗口重开后，文件树仍然完全依赖远端重新拉取。
- 目录是否变化没有显式标记，只能直接重拉。

## 5. 统一设计原则

统一设计采用以下原则：

1. 本地优先显示
2. 远端静默校验
3. 有变化再 merge
4. 作用域隔离
5. mutation 后局部失效，而不是全量清空

### 5.1 本地优先显示

进入页面或切换对象时，先使用 Electron 本地缓存渲染。

### 5.2 远端静默校验

本地内容显示后，后台发起一次远端校验。

### 5.3 有变化再 merge

若远端 fingerprint 未变化，不刷新 UI。
若 fingerprint 变化，仅更新受影响的数据块。

### 5.4 作用域隔离

缓存必须绑定到云端会话范围，至少包括：

- `serverOrigin`
- `accountId`

在远程工作区粒度上进一步绑定：

- `workspaceId`
- `remoteInstanceId`

### 5.5 mutation 后局部失效

任何本地 mutation 都不应导致整块缓存失效，只应标记受影响 scope 为 `dirty`。

## 6. 统一缓存模型

## 6.1 统一作用域 key

### 6.1.1 云端作用域

`cloudScopeKey = normalize(serverOrigin) + "::" + accountId`

### 6.1.2 远程工作区作用域

`remoteWorkspaceScopeKey = cloudScopeKey + "::" + workspaceId + "::" + remoteInstanceId`

### 6.1.3 目录作用域

`directoryScopeKey = remoteWorkspaceScopeKey + "::" + relativePath`

### 6.1.4 会话作用域

`sessionScopeKey = remoteWorkspaceScopeKey + "::" + sessionKey`

## 6.2 存储分层

### 6.2.1 热缓存层

保留 renderer 内存级缓存，用于当前页面内极速切换。

用途：

- 减少同页频繁切换时的对象 clone 和 IPC 往返
- 保存临时 UI 派生状态

限制：

- 不是长期真相
- 重开窗口即失效

### 6.2.2 持久化缓存层

Electron `state` 作为长期缓存真相。

设计上：

- 会话/消息继续复用 `state.sessions` / `state.messages`
- 新增统一 `remoteCache` 顶层，承载：
  - 远程工作区列表缓存
  - 工作区下 session tree 缓存
  - 文件树目录缓存

建议结构：

```json
{
  "remoteCache": {
    "workspaceCatalogs": [],
    "sessionCatalogs": [],
    "directoryCatalogs": []
  }
}
```

## 6.3 数据模型

### 6.3.1 远程工作区列表缓存

```ts
interface RemoteWorkspaceCatalogCache {
  cloudScopeKey: string
  total: number
  loadedCount: number
  items: Array<{
    workspaceId: string
    remoteInstanceId: string
    name: string
    favorite: boolean
    primary: boolean
    updatedAt: string
  }>
  fingerprint: string
  dirty: boolean
  lastRemoteSyncedAt: string | null
  lastAccessedAt: string | null
}
```

用途：

- 首页最近远程工作区
- 工作区-会话树左栏的工作区列表
- 需要显示远程工作区分页时的本地首屏

### 6.3.2 工作区会话树缓存

```ts
interface RemoteSessionCatalogCache {
  remoteWorkspaceScopeKey: string
  workspaceId: string
  remoteInstanceId: string
  items: Array<{
    sessionKey: string
    title: string | null
    model: string | null
    messageCount: number
    lastMessageAt: string | null
    firstMessage: string | null
    totalTokens: number
    localSessionId: string | null
  }>
  fingerprint: string
  dirty: boolean
  lastRemoteSyncedAt: string | null
  lastAccessedAt: string | null
}
```

用途：

- 对话页左栏当前工作区的会话树
- 折叠工作区展开时的次级会话列表
- 当前会话切换前的本地恢复

### 6.3.3 会话消息缓存

继续以 `state.sessions` / `state.messages` 为主，不单独再建第四层。

但要给 `state.sessions` 补充远程同步元信息：

```ts
interface SessionRemoteCacheMeta {
  remoteWorkspaceScopeKey: string | null
  remoteSummaryFingerprint: string | null
  lastRemoteSummarySyncedAt: string | null
  lastRemoteMessagesSyncedAt: string | null
  remoteCacheStatus: 'fresh' | 'warm' | 'dirty' | 'error'
}
```

其中：

- `remoteSummaryFingerprint` 用于判断消息是否需要重拉
- `remoteCacheStatus` 用于调试与 UI 诊断，不要求直接暴露给用户

### 6.3.4 目录缓存

```ts
interface RemoteDirectoryCatalogCache {
  directoryScopeKey: string
  remoteWorkspaceScopeKey: string
  workspaceId: string
  remoteInstanceId: string
  relativePath: string
  items: Array<{
    key: string
    name: string
    relativePath: string
    isDir: boolean
    size: number
    updatedAt: string
    previewKind: string
  }>
  fingerprint: string
  dirty: boolean
  lastRemoteSyncedAt: string | null
  lastAccessedAt: string | null
}
```

说明：

- 当前后端没有目录级 `versionToken`
- 本阶段目录变化判定只能基于目录列表 fingerprint
- fingerprint 由 `relativePath/isDir/size/updatedAt/previewKind` 组合生成

## 7. 统一加载策略

## 7.1 工作区-会话树

### 进入页面时

1. 先读取 `workspaceCatalogCache`
2. 立即显示已缓存的前 N 个远程工作区
3. 若当前工作区对应的 `sessionCatalogCache` 存在，立即显示
4. 后台静默拉取：
   - 远程工作区列表
   - 当前工作区会话列表
5. 对比 fingerprint
6. 仅在变化时刷新对应列表

### 点击“显示更多”

- 先尝试从本地已缓存的 `loadedCount` 中扩展
- 本地不足时，再拉远端下一页
- 新页成功后写回 `workspaceCatalogCache`

## 7.2 切换会话

### 进入会话时

1. 先读取本地 `state.messages`
2. 若该 session 有本地消息，立即显示
3. 后台静默读取对应 session summary fingerprint
4. 若 summary fingerprint 未变化，则不拉消息
5. 若 summary fingerprint 变化，则拉远端消息并按 `messageId` merge

### 特殊情况

- 若该会话标记 `dirty`
- 或该会话正在流式中
- 或用户刚做过模型切换/重命名/删除恢复

则直接进入后台静默消息校验

## 7.3 文件树

### 进入工作区文件页时

1. 先恢复 `workspaceStates.expandedKeys/selectedFile`
2. 对所有当前可见且已展开的目录，优先读取 `directoryCatalogCache`
3. 本地可命中的目录立即渲染
4. 后台静默拉取这些目录的远端列表
5. 仅对 fingerprint 变化的目录做局部替换

### 展开目录时

1. 若目录缓存存在，立即显示
2. 同时后台静默校验
3. 若无缓存，再走远端加载

### 目录 mutation 后

以下操作都只标记受影响目录为 `dirty`：

- 新建文件/目录
- 上传文件
- 重命名
- 删除
- 移动

并立即对以下目录做局部更新：

- 源父目录
- 目标父目录
- 若当前选中文件被影响，则同步更新 preview/tabs/selection

## 8. 变化判定与 merge

## 8.1 远程工作区列表 fingerprint

由以下字段组合生成：

- `workspaceId`
- `name`
- `favorite`
- `primary`
- `updatedAt`

## 8.2 会话列表 fingerprint

由以下字段组合生成：

- `sessionKey`
- `title`
- `model`
- `messageCount`
- `lastMessageAt`
- `firstMessage`
- `totalTokens`

## 8.3 消息是否需要重拉

当前阶段不对单条消息列表先做头部 probe，而是使用 session summary 判断：

- `messageCount`
- `lastMessageAt`
- `totalTokens`
- `model`

只要这些关键字段不变，就认为消息列表大概率无变化，跳过重拉。

这是当前阶段最短、最稳的方案。

## 8.4 目录 fingerprint

目录列表 fingerprint 基于目录项数组生成。

只要以下任一变化，就视为目录变化：

- 新增/删除项
- 同名项类型变化
- `size` 变化
- `updatedAt` 变化
- `previewKind` 变化

## 8.5 merge 规则

### 工作区列表

- 按 `workspaceId` merge
- 保留本地 favorite/primary 已同步值

### 会话列表

- 按 `sessionKey` merge
- 本地乐观模型切换可通过现有 pending override 机制临时覆盖，直到远端确认

### 消息

- 按 `messageId` upsert
- 不覆盖本地草稿
- 不主动清空当前已显示消息

### 文件树

- 按目录为单位替换
- 不直接重建整棵树
- 保留 `expandedKeys/selectedPath/openTabs`

## 9. 失效与脏标记

## 9.1 云端切换

当：

- `serverUrl` 变化
- `accountId` 变化

缓存不直接删除，而是按 `cloudScopeKey` 自然隔离。

注意：

- 当前已有“切换服务地址清空远程工作区”的逻辑
- 该逻辑与本设计不冲突
- 本设计要求缓存不可跨 scope 复用

## 9.2 会话 mutation

以下动作会标记当前 session 或 sessionCatalog 为 `dirty`：

- 发送消息
- 新建会话
- 删除会话
- 重命名会话
- 模型切换
- 流式完成

## 9.3 文件 mutation

以下动作会标记目录缓存为 `dirty`：

- create
- upload
- rename
- delete
- move
- force overwrite save

## 10. UI 规则

## 10.1 首屏规则

- 有缓存就先显示缓存
- 不以“先 loading 再远端返回”为默认策略

## 10.2 静默刷新规则

- 远端校验期间，不清空当前内容
- 不显示大面积 loading skeleton
- 最多只显示轻量同步状态或完全静默

## 10.3 更新规则

- 无变化：不重刷
- 有变化：局部更新
- 当前用户正在编辑或正在收流时：不做破坏式替换

## 11. 推荐实施顺序

### Phase 1：统一元数据层

- 扩展 Electron `state` 模型
- 增加 `remoteCache.workspaceCatalogs/sessionCatalogs/directoryCatalogs`
- 给 `state.sessions` 补远程同步元信息

### Phase 2：会话消息 local-first

- 先重构 `DesktopRemoteAssistantPanel`
- 切会话改成：
  - 本地消息优先
  - summary fingerprint 静默校验
  - 有变化再拉远端消息

### Phase 3：工作区-会话树 local-first

- 把 `cachedRemoteWorkspaces/cachedRemoteWorkspaceSessions` 下沉到 Electron state
- 左栏树切换成持久化缓存优先

### Phase 4：文件树 local-first

- 目录缓存持久化
- 展开目录与恢复工作区时优先读本地目录列表
- mutation 后按目录局部失效与刷新

## 12. 风险与边界

### 12.1 消息 summary 误判

如果服务端未来出现“消息内容变了，但 summary 没变”，则会漏掉静默刷新。

当前接受这个风险，因为：

- 现有服务端 summary 已足够覆盖大部分会话变化
- 这是当前阶段比“每次都重拉 messages”更优的折中

### 12.2 文件树没有目录级 version token

当前目录树只能做列表 fingerprint 对比，不能像文本文件正文那样做强一致版本校验。

### 12.3 缓存膨胀

若目录缓存长期不淘汰，`desktop-state.json` 会膨胀。

V1 可接受，后续再补：

- LRU
- 最近访问目录上限
- 按工作区清理旧目录缓存

## 13. 结论

下一步不应该分别给：

- 会话消息
- 工作区-会话树
- 文件树

各自再补一套临时 cache。

正确方向是：

1. 统一作用域 key
2. 统一 freshness/dirty 语义
3. 统一 local-first + silent revalidate
4. 统一 merge/invalidation 策略

其中实现优先级应为：

1. 会话消息
2. 工作区-会话树
3. 文件树

因为会话切换体验是当前最直接的痛点，而消息链路也已经拥有最接近成型的本地持久化基础。

# 代码评审报告（2026-03-29，Desktop 上传竞态与 heartbeat 过滤）

## 结论

本次评审范围为 `main(d988509)..origin/main(759b2c7)` 的 21 个新增提交。

共发现 **2 条 High 风险** 和 **1 条 Medium 风险**。其中 2 条 High 都会直接影响 Desktop 新增的远程上传体验，建议在合并远端 `main` 前先修复并补回归用例。

---

## 关键问题

### 1) High｜两段式上传 API 存在完成态竞态，快上传会被错误报成“任务不存在”

- `soul-desktop/electron/cloud-manager.mjs:2834-2886`
- `soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts:126-128`

当前上传链路拆成两步：

1. `startUploadFiles()` 先返回 `uploadId`
2. `waitForUpload(uploadId)` 再等待结果

但 `startRemoteFileUpload()` 在内部 promise 的 `finally` 中会立刻把任务从 `remoteUploadEntries` 删除；而 `waitForRemoteFileUpload()` 只能从这个 map 中查找活跃任务。

这意味着只要上传完成得足够快，renderer 在第二次 IPC 调用 `waitForUpload()` 时就可能已经查不到任务，最终把一次成功上传误报成：

- `上传任务不存在或已结束`

**影响**:

- 小文件、本地网络快、远端实例近时更容易触发
- 用户体验上会表现为“文件其实已经传上去了，但前端报失败”
- 这是本批次新引入的 Desktop 上传主链路问题

**建议修复**:

1. `waitForRemoteFileUpload()` 不应只依赖“活跃任务 map”，应允许读取最近完成结果，或把 `promise` 保留到 `wait` 消费后再清理
2. 增加回归测试覆盖“上传在 `waitForUpload()` 调用前已经完成”的场景

---

### 2) High｜连续两次上传时，前一次上传完成会误把后一次上传条收掉

- `soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts:118-135`

`runUpload()` 在等待某次上传完成后，使用下面的条件决定是否 `finish()`：

- `uploadId.value === started.uploadId || active.value`

这里的 `active.value` 是共享状态，不是当前这次上传的私有代次标识。

所以当用户在第一条上传尚未完全结算时立刻发起第二条上传：

1. 第二条上传会把 `active.value` 重新置为 `true`
2. 第一条上传稍后返回时，会因为 `active.value === true` 误执行 `finish()`
3. `finish()` 会把当前的 `uploadId` 清空并隐藏上传条
4. 第二条上传后续的进度事件因 `payload.uploadId !== uploadId.value` 被忽略

**影响**:

- 全局顶部上传进度带会突然消失
- 第二条上传仍在后台执行，但 UI 不再展示进度
- 取消上传也会失效，因为当前 `uploadId` 已被旧任务收尾逻辑清空

**建议修复**:

1. 用“代次 token”或局部闭包状态绑定每次 `runUpload()`，只允许当前上传实例自己收尾
2. 删除 `|| active.value` 这类共享布尔兜底条件
3. 增加回归测试覆盖“上传 A 未完成时启动上传 B，A 完成后不影响 B 展示”的场景

---

### 3) Medium｜heartbeat 消息过滤只覆盖默认列表，不覆盖分页读取

- `soulstore-core/app/services/chat_service.py:222-262`
- `soul-desktop/electron/cloud-manager.mjs:3879-3889`

这批提交新增了 heartbeat chatter 过滤，目标是让远程会话列表不再出现内部 heartbeat 消息。

但当前过滤只发生在 `list_messages()` 的默认分支：

- 默认读取：会过滤 `assistant + internal heartbeat chatter`
- `after_id` / `before_id` 分页读取：直接返回原始消息，不做过滤

而远端 Desktop 新同步逻辑已经会在请求里传：

- `before_id`
- `after_id`

因此用户在“加载更多消息”或“增量补拉消息”时，仍可能重新看到本次提交本来想隐藏的 heartbeat 内容。

**影响**:

- 同一会话初始加载和分页加载展示结果不一致
- heartbeat 消息会在翻页后重新露出，形成明显的内容回退

**建议修复**:

1. 把 heartbeat 过滤统一下沉到 `list_messages()` 返回前，而不是只放在默认分支
2. 增加分页路径测试，覆盖 `before_id` / `after_id` 的过滤一致性

---

## 测试缺口

- 未见测试覆盖 `startUploadFiles()` 和 `waitForUpload()` 之间的快完成竞态
- 未见测试覆盖“上传 A 与上传 B 连续触发”的收尾隔离
- `chat_service` 当前只测试了默认列表过滤，未覆盖 `before_id` / `after_id` 分页路径

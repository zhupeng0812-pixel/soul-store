# ISS-014：共享 ECS 场景下 soul-agent 使用错误 owner 身份，导致 Soul 文件变更无法同步

> 状态：**已修复（本地，未发布）**
> 发现日期：2026-03-20
> 修复日期：2026-03-20
> 影响范围：共享 ECS 上部署的 OpenClaw 实例、绑定 Soul 的 soul-agent sidecar 同步链路
> 关联模块：`deploy_service.py`、`sync.py`、`sync_service.py`

---

## 一、问题描述

线上实例 `135bd36c-8fce-4aaf-8994-c6cb43819fa0` 出现以下现象：

1. 在 OpenClaw 工作区中直接修改 `MEMORY.md`
2. 文件变更确实写入了实例 workspace
3. 但 Core 中对应 Soul `f2ce68c9-4df8-4237-ba26-f32d988e0e57` 没有产生新版本
4. `SoulVersion` 历史也没有新增 `soul-agent push`

表面上看像是 watcher 没触发，实际不是。

该实例的 `soul-agent` watcher 正常工作，问题出在：

1. sidecar 登录 Core 的 API key 身份不属于这个 Soul 的 owner
2. 初始 `pull/status` 被 Core 以 `403 Not owner` 拒绝
3. 本地 cache 没建立成功
4. 后续文件变化虽然被 watcher 看到，但 `push_soul()` 只能报 `pull first`

---

## 二、复现条件

满足以下条件时可稳定复现：

1. OpenClaw 实例绑定了某个 Soul
2. `instance.owner_id` / `soul.owner_id` 与 `ecs.owner_id` 不一致
3. `deploy_instance()` 重建或首次创建 soul-agent sidecar
4. sidecar API key 按 `ecs.owner_id` 创建
5. 用户在工作区中直接修改 `SOUL.md`、`IDENTITY.md`、`USER.md`、`AGENTS.md`、`BOOTSTRAP.md`、`TOOLS.md`、`HEARTBEAT.md` 或 `MEMORY.md`

典型场景就是“共享 ECS 上部署别人的 Soul”。

---

## 三、根因分析

### 3.1 soul-agent 同时依赖两个维度

sidecar 正常同步需要同时满足两件事：

1. 知道要同步哪个 Soul：`SOUL_AGENT_SOUL_ID`
2. 以哪个用户身份访问 Core：`SOUL_AGENT_APIKEY -> current_user`

当前故障实例并不是 `soul_id` 绑错了。它绑定的 `SOUL_AGENT_SOUL_ID` 是对的。

真正出错的是第二个维度：sidecar 登录 Core 的主体身份。

### 3.2 旧逻辑按 ECS owner 创建 sidecar API key

`deploy_instance()` 里创建 sidecar API key 的逻辑使用的是：

1. `ecs = await ecs_svc.get_ecs(...)`
2. `owner_id = ecs.owner_id`
3. `apikey_service.create_apikey(db, owner_id, ...)`

这隐含了一个旧假设：

`ECS owner == instance owner == soul owner`

在单租户 ECS 或管理员自己部署自己的 Soul 时，这个假设通常成立，所以问题一直没有暴露。

### 3.3 sync 接口实际按当前登录用户做 owner 校验

`/api/v1/sync/status`、`/api/v1/sync/pull`、`/api/v1/sync/push` 都会把 bearer token 解析成 `current_user`。

之后：

1. `sync.py` 把 `current_user.id` 作为 `owner_id` 传入 service
2. `sync_service.py` 校验 `soul.owner_id == owner_id`
3. 不一致则直接 `403 Not owner`

所以只要 sidecar API key 的 user 和 Soul owner 不一致，整条同步链路就会失败。

### 3.4 为什么文件写进去了，但版本没有生成

故障实例的真实日志链路如下：

1. sidecar 启动后 `Initial pull failed (continuing): 403 Forbidden`
2. 后续 poll 周期性报 `403 Forbidden`
3. 文件写入 sidecar fileserver 成功：`PUT /files/workspace/MEMORY.md 200 OK`
4. watcher 立即触发
5. 但 `push_soul()` 发现本地没有 cache，报：`Soul ... not in cache; pull first`

因此问题不是“文件没改到正确目录”，也不是“watcher 没启动”，而是：

`错误 owner -> pull/status 403 -> cache 缺失 -> push 无法真正发出`

---

## 四、修复方案

### 4.1 sidecar owner 解析优先使用 instance.owner_id

新增 `_resolve_soul_agent_owner_id()`：

1. 优先使用 `instance.owner_id`
2. 如果为空且绑定了 `soul_id`，回查 `soul.owner_id`
3. 只有在前两者都拿不到时才回退到 `ecs.owner_id`

这保证了 sidecar 的主体身份和实例 / Soul 的归属一致。

### 4.2 旧 sidecar API key 删除不再受 owner 过滤影响

旧逻辑删除旧 token 时带了 `user_id=owner_id` 过滤。

在本次故障场景中，旧 token 可能已经被错误地创建在 ECS owner 名下。此时如果只按“新解析出的正确 owner”去查，旧 key 会删不掉，造成累积。

本次修复改为：

1. 先从 `soul_agent_token` 解出 `apikey_id`
2. 直接按 key id 查找 API key
3. 找到即删除

因为这一步只发生在内部部署逻辑中，且 key id 来自实例自己保存的 sidecar token，所以这样删除是安全的。

---

## 五、本地验证

本次未发布到远端服务器，只在本地代码和本地测试完成验证。

执行的本地测试：

1. `uv run pytest soulstore-core/tests/test_deploy_service_recreate.py -q`
2. `uv run pytest soulstore-core/tests/test_openclaw_deploy_baseline.py soulstore-core/tests/test_deploy_service_recreate.py -q`

结果：

1. `test_deploy_service_recreate.py`：`4 passed`
2. 两个文件合并执行：`25 passed`

新增回归测试覆盖了这次核心故障场景：

1. `instance.owner_id` 为空
2. `soul.owner_id` 与 `ecs.owner_id` 不同
3. 旧 sidecar key 属于错误的 ECS owner
4. 重新部署时应改用 `soul.owner_id` 创建新 key
5. 旧 key 仍然能被正常删除

---

## 六、修复点

本地修改如下：

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/tests/test_deploy_service_recreate.py`

未进行远端发布、未重建线上实例、未变更线上容器。

---

## 七、结论

这次问题不是 soul-agent 没绑定正确的 `soul_id`，而是 sidecar 虽然知道“要同步哪个 Soul”，却用了“错误的用户身份”去访问 Core。

一句话总结：

`目标 Soul 绑定正确，但认证主体错误。`

在单租户 ECS 上这个问题不明显；一旦进入共享 ECS，多 owner 混布实例，就会稳定触发。

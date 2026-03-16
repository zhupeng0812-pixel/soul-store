# ISS-010 远端 ECS redeploy 未刷新 bridge-plugin 目录

## 背景

2026-03-13 排查线上 OpenClaw 实例 `135bd36c-8fce-4aaf-8994-c6cb43819fa0` 时，发现该实例虽然 `deploy_status=online`、`bridge_connected=true`，但实际聊天仍报：

- `missing scope: operator.write`

实例位于远端 ECS `openclaw-pod-1`，SSH 主机为 `172.16.0.65`。

## 现象

- 远端容器 `openclaw-135bd36c` 挂载：
  - `/app/plugins/soul-bridge <= /opt/soulstore/plugins/soul-bridge/dist`
- 该目录中只有中间版修复痕迹：
  - 有 `operator.write`
  - 有 `connect.challenge`
  - 但缺少完整的 `gateway-client / challenge auth` 修复
- 因此容器仍会在 `chat.send` 上返回 `missing scope: operator.write`

## 根因

`deploy_service._resolve_plugin_dir()` 的旧逻辑对远端 ECS 是：

1. 先探测远端已有插件目录
2. 只要目录存在，就直接复用
3. 只有“远端目录不存在”时，才上传当前 release 的 `soul-bridge-plugin/dist`

这导致一个直接问题：

- `core` 和 release 已经升级
- 但远端 ECS 上 `/opt/soulstore/plugins/soul-bridge/dist` 可能长期停留在旧版本
- 对同一实例做 redeploy，也不会刷新该目录

因此远端 ECS 会出现“OpenClaw runtime 已重建，但 bridge-plugin 还是旧版”的漂移。

## 影响

- 远端 ECS 上的 OpenClaw 实例可能持续使用旧版 bridge-plugin
- `soul-bridge` 协议升级后，redeploy 不能保证插件跟随升级
- 会表现为：
  - `missing scope: operator.write`
  - challenge auth 行为不完整
  - 线上状态表面 `online`，但聊天能力异常

## 本次修复

代码口径调整为：

1. 本地 ECS：继续直接挂当前 release 的 `settings.plugin_dir`
2. 远端 ECS：只要当前 release 存在本地插件 build，就在 redeploy 时强制刷新
   `/opt/soulstore/plugins/soul-bridge/dist`
3. 只有在当前 release 没有可用插件 build 时，才回退复用远端已有目录

也就是说：

- 远端 ECS redeploy 现在默认会同步最新 bridge-plugin
- 不再依赖“目录不存在才上传”

## 现场处置

针对实例 `135bd36c-8fce-4aaf-8994-c6cb43819fa0`，已做两步现场修复：

1. 手动把当前 release 的 `soul-bridge-plugin/dist` 同步到远端 ECS
2. 对实例执行 redeploy

修复后容器日志已变为：

- `waiting for connect.challenge`
- `bridge connected: user_id=135bd36c-...`
- `gateway connect authenticated`

且不再出现新的 `missing scope: operator.write`。

## 回归覆盖

补充了插件目录相关测试，覆盖：

- 本地 ECS 仍直接使用当前 build 目录
- 远端 ECS 在有本地 build 时强制刷新远端目录
- 无本地 build 时回退到远端已有目录

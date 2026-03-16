# ISS-011：OpenClaw 启用飞书渠道后网关启动期 OOM，实例长期停留 `starting`

> 状态：**已修复（本地已验证，待发布）**
> 发现日期：2026-03-15
> 修复日期：2026-03-15
> 影响范围：启用飞书渠道的 OpenClaw 实例、本地 Docker Desktop 部署链路、渠道配置保存后重部署链路
> 关联模块：`deploy_service.py`、`openclaw_config_service.py`、`shells.py`、`OpenClawChannelConfigPanel.vue`

---

## 一、问题描述

实例 `5780a0f2-d9cf-46f2-a5ea-022620a5383b` 在启用飞书渠道后，部署表面成功，但实例始终无法进入稳定可用状态：

1. 管理台部署日志显示容器已 `Started`
2. 实例接口长期停留 `health.status=starting`
3. 容器内 `127.0.0.1:18789` 一直没有监听
4. OpenClaw 日志反复出现 `JavaScript heap out of memory`

现场日志特征：

```text
FATAL ERROR: Ineffective mark-compacts near heap limit Allocation failed - JavaScript heap out of memory
```

同时，飞书问题前一阶段还叠加过一个部署误判：

```text
Channel plugin prepare failed: install plugin feishu failed
```

这个报错后来证明不是飞书插件真的需要安装，而是平台部署逻辑对 bundled plugin 的处理方式不对。

---

## 二、复现条件

较稳定的复现路径：

1. 创建或打开一个 OpenClaw 实例
2. 在“渠道配置”中启用飞书，并填写 `app_id/app_secret`
3. 使用平台网关模式部署实例
4. 观察部署日志与实例状态

复现后常见现象：

1. 部署任务显示成功或已重建容器
2. 实例 `deploy_status=deployed/online`，但 `bridge_connected=false` 或长时间不稳定
3. 容器日志只出现 `soul-bridge registered`，随后进入 OOM 循环

---

## 三、根因分析

本次问题实际由两段串联故障组成。

### 3.1 平台把飞书误当成“外部安装型插件”

当前 `openclaw` 官方仓库里，飞书插件本身就是 bundled extension：

- `openclaw/extensions/feishu`
- 插件发现逻辑会扫描 bundled `extensions/`

平台旧逻辑却把飞书也放进了“渠道插件预处理”的统一安装链路，导致：

1. 生成配置时一度出现过 `plugins.installs.feishu`
2. 部署前执行 `plugins info/install feishu`
3. 旧实例目录中的 `config/extensions/feishu` 残留会和 bundled 插件冲突

这解释了最早那批：

```text
install plugin feishu failed
```

的报错来源。

### 3.2 真正阻塞启动的是飞书 WebSocket 模式启动期内存不足

在把飞书修正为 bundled plugin 后，部署链路仍然不稳定。继续排查发现：

1. 不启用飞书时，同一实例配置可以正常监听 `18789`
2. 启用飞书后，网关进程在端口监听前就进入高内存占用
3. 默认容器资源是 `mem_limit=2G`
4. 默认 Node heap 上限不足，V8 在启动期直接 OOM

关键对照实验结论：

1. 同一份 `openclaw.json`，移除 `channels.feishu` 后，端口可以正常监听
2. 保留飞书配置但增加 `NODE_OPTIONS=--max-old-space-size=3072` 后，网关可以正常启动
3. `2048MB` heap 仍不足以稳定启动

也就是说，问题不是“飞书配置字段非法”，而是：

- 飞书插件在 gateway 启动期会拉高内存需求
- 我们当前给 OpenClaw runtime 的默认内存预算不够

---

## 四、定位过程

本次定位按下面顺序收敛：

1. 先确认飞书是否应该安装  
   结论：不应该。飞书是官方 bundled plugin。

2. 修正部署逻辑后再次部署  
   结论：`install plugin feishu failed` 消失，但实例仍无法稳定启动。

3. 对比有无飞书配置的运行结果  
   结论：去掉 `channels.feishu` 后，同一实例可正常监听端口。

4. 对比不同 Node heap 配置  
   结论：`3072MB` heap 可启动，`2048MB` 不够。

5. 核对正式容器参数  
   结论：正式 compose 原先没有 `NODE_OPTIONS`，且内存限制只有 `2G`。

---

## 五、修复方案

### 5.1 飞书改回 bundled plugin 语义

修复后平台口径改为：

1. 飞书只生成 `plugins.allow + plugins.entries`
2. 不再生成 `plugins.installs.feishu`
3. 部署前只做旧残留目录清理：`config/extensions/feishu`
4. 不再对飞书执行 `plugins install`

这样平台行为重新和 OpenClaw 官方仓库一致。

### 5.2 针对飞书实例提高 OpenClaw runtime 资源预算

平台在生成 compose 时，新增了“启用飞书渠道”的实例级运行时调优：

1. 注入：

```text
NODE_OPTIONS=--max-old-space-size=3072
```

2. 容器内存限制由 `2G` 提升到 `4G`
3. `deploy.resources.limits.memory` 同步提升到 `4G`

这样只对启用飞书的实例生效，不会把全部 OpenClaw 实例统一抬高资源占用。

### 5.3 渠道配置交互一并调整

同时补了两项渠道配置相关修复：

1. 飞书配置持久化生成正确的运行时字段，如 `dmPolicy / allowFrom / groupPolicy`
2. 渠道配置面板改成可展开/收起，启用开关放到标题第一行，提高信息密度

---

## 六、修改文件

本次修复涉及：

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/services/openclaw_config_service.py`
3. `soulstore-core/app/api/shells.py`
4. `soul-ui/src/components/OpenClawChannelConfigPanel.vue`
5. `soulstore-core/tests/test_openclaw_config_service.py`
6. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
7. `soulstore-core/tests/test_phase5.py`

---

## 七、验证结果

### 7.1 自动化验证

已执行：

```bash
cd soulstore-core
.venv/bin/pytest -q tests/test_openclaw_deploy_baseline.py tests/test_model_names.py tests/test_phase5.py -k 'GenerateCompose or runtime_platform or compose'
```

结果：

```text
14 passed
```

另执行：

```bash
cd soulstore-core
.venv/bin/pytest -q tests/test_openclaw_config_service.py tests/test_openclaw_deploy_baseline.py
```

结果：

```text
20 passed
```

说明渠道配置保存、bundled plugin 处理、compose 资源生成都已覆盖。

### 7.2 真实实例验证

针对实例 `5780a0f2-d9cf-46f2-a5ea-022620a5383b`，已完成真实回归：

1. 重新部署成功
2. 新容器环境已确认包含：

```text
NODE_OPTIONS=--max-old-space-size=3072
```

3. 新容器内存上限已确认是 `4G`
4. 日志已出现完整飞书启动链路：
   - `feishu_doc: Registered ...`
   - `feishu_chat: Registered ...`
   - `feishu_wiki: Registered ...`
   - `feishu_drive: Registered ...`
   - `feishu_bitable: Registered ...`
   - `feishu[default]: WebSocket client started`
5. 网关最终成功监听：

```text
listening on ws://127.0.0.1:18789
```

6. 实例状态已回到：
   - `deploy_status=online`
   - `bridge_connected=true`

---

## 八、结论

这次问题不能简单归类为“飞书插件安装失败”。

准确结论是：

1. 平台最初误把飞书当成外部插件安装，放大了部署噪音
2. 真正阻塞实例稳定启动的是飞书 WebSocket 模式带来的启动期内存压力
3. 对 bundled plugin 语义收口后，再配合实例级 Node heap / 内存上限调整，问题闭环解决

后续若继续扩展更多高负载渠道，OpenClaw runtime 的资源模型需要按“渠道能力”做差异化配置，而不是继续沿用统一的 `2G` 默认值。

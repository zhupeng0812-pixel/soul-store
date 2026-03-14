# ISS-003：OpenClaw 部署过程中 SSH 连接池竞态导致 `docker load` 被中断

> 状态：**已修复**
> 发现日期：2026-03-10
> 修复日期：2026-03-10
> 影响范围：OpenClaw 远端 ECS 部署链路
> 关联模块：`deploy_service`、`ssh_service`、OpenClaw 实例详情页文件管理

---

## 一、问题描述

新建 OpenClaw 实例部署到新的远端 ECS 时，前端会收到部署失败。实例停留在 `pending`，远端机器上看不到容器成功启动。

这次问题发生在新 worker 接入后的第一次实例部署，表现为：

1. Core 已成功生成 `openclaw.json`、workspace 和 compose 文件
2. Core 已开始上传 `soul-agent` 镜像归档
3. 部署接口最终返回 `500`
4. 实例详情页同时不断出现 `/openclaw/{id}/files` 的 `503`

---

## 二、复现条件

满足以下条件时容易稳定复现：

1. 部署目标是远端 ECS
2. `soul-agent` 需要由 Core 侧打包后上传，再在远端执行 `docker load`
3. 用户在实例详情页停留，页面自动发起文件管理相关请求
4. `soul-agent` 端口 `127.0.0.1:<host_port>` 尚未启动完成

这时，详情页的文件请求和部署流程会复用同一个 SSH 连接池条目。

---

## 三、直接现象

Core 日志中的关键片段如下：

```text
[soul-agent] uploading image archive (77 MB) to ECS ...
[ssh_proxy] direct-tcpip to 127.0.0.1:22737 failed: Connection refused
[deploy] soul-agent image prepare failed: docker load failed:
POST /api/v1/shells/openclaw/{id}/deploy HTTP/1.1" 500 Internal Server Error
```

同时，实例详情页会持续打到：

```text
GET /api/v1/openclaw/{id}/files HTTP/1.1" 503 Service Unavailable
```

远端 ECS 此时往往只有目录和 compose 文件，容器尚未真正进入稳定运行态。

---

## 四、根因分析

根因不在 OpenClaw 镜像、不在新 ECS 初始化脚本，也不在 Docker 本身，而是在 Core 的 SSH 连接复用逻辑。

### 4.1 部署链路本身是正确的

`deploy_service.py` 的远端部署步骤本身没有问题：

1. 通过 SSH 在目标机生成配置目录、workspace 和 compose 文件
2. 通过 SFTP 上传 `soul-agent` 镜像 tar 包
3. 在目标机执行 `docker load -i /tmp/soul-agent-xxxx.tar`
4. 再执行 `docker compose up -d`

也就是说，失败点发生在第 3 步之前后，而不是 compose 编排错误。

### 4.2 详情页文件请求会走 SSH direct-tcpip

实例详情页包含 `OpenClawFileManager`，组件挂载时会主动加载根目录。

对应前端行为：

- `OpenClawDetailView.vue` 在 `onMounted()` 时加载各个 tab 的数据
- `OpenClawFileManager.vue` 在 `onMounted(loadRoots)` 时请求 `/api/v1/openclaw/{instanceId}/files`

后端文件代理通过 `ssh_service.proxy_file_request()` 走 SSH `direct-tcpip` 到目标 ECS 的本地端口：

- `127.0.0.1:<host_port> -> soul-agent:8081`

当 `soul-agent` 还没启动完成时，这个端口会返回 `Connection refused`。这本来只应该导致一次普通的 `503`。

### 4.3 旧逻辑错误地失效了整个 SSH 连接池条目

旧代码位于 `soulstore-core/app/services/ssh_service.py`：

```python
try:
    reader, writer = await ssh_conn.open_connection(container_name, container_port)
except Exception as e:
    ssh_pool.invalidate(ecs_key)
    raise HTTPException(status_code=503, detail=...)
```

这里的问题是：

1. `proxy_file_request()` 和部署命令 `execute_command()` 共用同一个 `ssh_pool`
2. 文件代理里的 `direct-tcpip` 失败并不表示底层 SSH 会话不可用，只表示容器端口尚未起来
3. 但旧逻辑会调用 `ssh_pool.invalidate(ecs_key)`，直接关闭整条 SSH 连接
4. 同一 SSH 连接上正在执行的 `docker load` / `sftp.put` 也被连带打断

于是故障链变成：

```text
前端详情页自动请求 /files
        ↓
Core 通过 SSH direct-tcpip 访问 127.0.0.1:22737
        ↓
soul-agent 尚未启动，返回 Connection refused
        ↓
proxy_file_request() 失效整个 ssh_pool 条目
        ↓
正在进行中的 docker load / SFTP 传输被中断
        ↓
部署接口返回 500
```

这就是典型的共享资源竞态，而不是单个 API 的普通失败。

---

## 五、修复方案

修复原则是：`direct-tcpip` 到容器端口失败时，只返回 `503`，不能据此判定整条 SSH 连接不可用。

实际修复：

1. 删除 `proxy_file_request()` 中这条失败路径上的 `ssh_pool.invalidate(ecs_key)`
2. 保留日志记录和 `503` 返回，让上层明确知道 `soul-agent` 尚未就绪
3. 补充回归检查，明确这类失败不应关闭整条 SSH 连接

修复后的关键代码：

```python
try:
    reader, writer = await ssh_conn.open_connection(container_name, container_port)
except Exception as e:
    # direct-tcpip 到容器端口失败通常只是目标服务未就绪，
    # 不代表底层 SSH 连接不可用。这里不能失效整个连接池条目，
    # 否则会连带中断同一 SSH 连接上正在执行的部署命令。
    logger.warning(...)
    raise HTTPException(status_code=503, detail=...)
```

对应回归检查已加到：

- `soulstore-core/tests/test_phase6.py`

---

## 六、验证结果

修复后做了两类验证。

### 6.1 本地回归

执行：

```bash
cd soulstore-core
uv run pytest tests/test_phase6.py -q -k 'proxy_file_request or channel_failure'
uv run python -m py_compile app/services/ssh_service.py
```

结果：

- `2 passed`
- `py_compile` 通过

### 6.2 生产环境复验

在生产 Core 上热修后，重新部署同一实例，并故意并发请求 `/openclaw/{id}/files`：

1. `/files` 在 `soul-agent` 尚未启动时持续返回 `503`
2. 但部署链路没有再被打断
3. `docker load` 成功
4. `docker compose up -d` 成功
5. 实例最终进入：
   - `deploy_status=online`
   - `bridge_connected=true`

说明修复点和根因吻合。

---

## 七、结论与后续建议

本次问题暴露出一个重要原则：

1. SSH 连接池是跨能力共享的基础设施，任何子流程都不能轻易把整条连接判死
2. “容器服务未就绪”和“SSH 连接不可用”必须严格区分
3. 对于实例详情页这类会自动轮询的界面，要默认假设它可能与部署流程并发发生

后续建议：

1. 为部署态页面增加更明确的“文件管理暂不可用”提示，减少无意义轮询
2. 继续为 `ssh_service` 增加更靠近真实行为的并发测试，而不只做源码断言
3. 对共享连接池的其他调用点做一次同类审查，避免出现第二个类似竞态

---

*Issue 记录时间：2026-03-10*

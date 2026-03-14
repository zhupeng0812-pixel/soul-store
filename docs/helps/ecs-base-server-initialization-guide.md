# ECS 基础服务器初始化指南

适用目标：

1. 准备一台可复制的阿里云 ECS 基础模板
2. 作为 SoulStore Core 宿主机
3. 作为 OpenClaw / soul-agent worker 宿主机
4. 作为同时具备 Core + worker 能力的通用模板机

对应脚本：

- [bootstrap-ecs-base.sh](/Users/damon/works2/soul-store/scripts/bootstrap-ecs-base.sh)

## 1. 角色划分

脚本支持 3 种角色：

1. `worker`
   - 用于承载 OpenClaw 实例
   - 安装 Docker、docker compose、SSH/运维常用工具
   - 预拉取 `ghcr.io/openclaw/openclaw:latest`
   - 预拉取 `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`
   - 不安装 Node.js / uv / 前后端构建工具链

2. `core`
   - 用于承载 `soulstore-core` / `soul-ui`
   - 除通用工具外，还安装 `Node.js`、`uv`、Python 运行时
   - 适合直接在服务器上执行 `scripts/deploy/build-release.sh`

3. `all`
   - 同时具备 `core + worker` 能力
   - 适合单机部署 Core，并在本机同时跑 OpenClaw 实例的场景

建议：

1. 如果这台机器只打算作为资源池节点，使用 `worker`
2. 如果这台机器只打算作为平台主机，使用 `core`
3. 如果这台机器既跑平台又跑实例，使用 `all`

## 2. 脚本安装了什么

### 2.1 通用软件

所有角色都会安装：

1. `git`
2. `curl`
3. `rsync`
4. `jq`
5. `unzip`
6. `tar`
7. `gzip`
8. `vim`
9. `htop`
10. `python3`

### 2.2 Docker 运行时

默认会安装：

1. `docker`
2. `docker compose`
3. 启动并启用 `docker.service`
4. 将指定用户加入 `docker` 组

### 2.3 Core 工具链

在 `core` / `all` 角色下额外安装：

1. `Node.js`
2. `npm`
3. `uv`
4. Python 3.12 runtime
5. C/C++ 编译工具链与常见 Python 构建依赖

### 2.4 预拉取镜像

默认预拉取：

1. `ghcr.io/openclaw/openclaw:latest`
2. `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`

可选预拉取：

1. `postgres:16-alpine`

说明：

1. `soulstore/soul-agent:latest` 不在初始化阶段预拉取，因为它是项目侧构建产物，不是公共镜像
2. 首次部署本机 OpenClaw 实例时，Core 会按当前 release 自带的 `soul-agent/` 进行构建；如果你已经有预制镜像，也可以直接 `docker load`
3. 预拉取 `ghcr.io/openclaw/openclaw:latest` 的目的，是让新机器首次部署更快；当前实例部署不会在每次部署时自动再次 `docker pull`
4. 也就是说，后续实例如果继续使用 `ghcr.io/openclaw/openclaw:latest`，实际使用的是这台机器本地缓存中的 `latest`
5. 如果你想更新到远端仓库里的最新 `latest`，需要先在这台机器上手动执行：

```bash
docker pull ghcr.io/openclaw/openclaw:latest
```

6. 然后再重新部署实例

## 3. 初始化后目录

脚本会确保以下目录存在：

```text
/opt/soulstore/
/opt/soulstore/instances/
/opt/soulstore/plugins/soul-bridge/
/opt/soulstore/cache/images/
```

用途：

1. `/opt/soulstore/instances/`
   - OpenClaw 实例 compose、workspace、config 的默认落盘目录

2. `/opt/soulstore/plugins/soul-bridge/`
   - 预留 bridge 插件目录
   - 当前 release 模式下，平台更常用的是挂载 release 包内的 `soul-bridge-plugin/dist`
   - 这个目录更多是给手工调试或独立 worker 机器预留

3. `/opt/soulstore/cache/images/`
   - 预留镜像归档 / 导入缓存

## 4. 服务器应提前准备什么

在脚本之外，你还应该确认：

1. 操作系统建议统一为 `Ubuntu 22.04/24.04` 或阿里云常见的 `Alibaba Cloud Linux`
2. SSH 可正常登录，且你知道后续要在 SoulStore 里登记的 SSH 用户和密钥
3. 磁盘空间足够，至少预留：
   - `20GB+` 给基础系统和 Docker
   - 如果会跑多个 OpenClaw 实例，建议 `50GB+`
4. 安全组策略明确

## 5. 安全组 / 网络建议

### 5.1 Core 宿主机

至少考虑这些端口：

1. `22/tcp`
   - 供运维 SSH 登录

2. `8000/tcp`
   - `soulstore-core` HTTP / WebSocket
   - 如果 worker 通过公网回连，这个端口必须对 worker 可达

3. `7174/tcp`
   - 仅在你直接暴露前端时需要
   - 如果走 `nginx 80/443`，可以不对外暴露 `7174`

### 5.2 Worker 宿主机

通常只需要：

1. `22/tcp`
   - 供 Core 通过 SSH 执行部署命令、上传文件、拉日志

2. 出站访问能力
   - 访问 `ghcr.io`
   - 访问 Core 的 `8000`
   - 访问实际模型 provider API

说明：

1. OpenClaw Gateway 本身不需要暴露公网端口
2. bridge-plugin 是主动连回 Core 的客户端
3. soul-agent 对 Core 的同步接口也是主动访问 Core

## 6. 使用方式

### 6.1 worker 模板机

```bash
bash scripts/bootstrap-ecs-base.sh --role worker
```

### 6.2 Core 模板机

```bash
bash scripts/bootstrap-ecs-base.sh --role core
```

### 6.3 单机全功能模板

```bash
bash scripts/bootstrap-ecs-base.sh --role all
```

### 6.4 额外预拉 PostgreSQL 镜像

```bash
bash scripts/bootstrap-ecs-base.sh --role core --pull-postgres-image
```

### 6.5 跳过镜像预拉取

```bash
bash scripts/bootstrap-ecs-base.sh --role worker --skip-image-pull
```

## 7. 初始化后的下一步

### 7.1 如果它是 Core 机器

1. 克隆仓库
2. 执行：

```bash
bash scripts/deploy/init.sh
```

3. 配置 `output/deploy/shared/env/*.env`
4. 执行：

```bash
bash scripts/deploy/build-release.sh
bash scripts/deploy/activate-release.sh
bash scripts/deploy/start.sh
```

### 7.2 如果它是 worker 机器

1. 在 SoulStore 后台创建 ECS 记录
2. 填写 SSH 地址、端口、用户名、密钥
3. 确认 Core 上的：
   - `SOULSTORE_BRIDGE_WS_URL_PUBLIC`
   - `SOULSTORE_CORE_URL_FOR_SIDECAR`
   已经配置成 worker 可访问的地址
4. 再创建并部署 OpenClaw 实例

## 8. 做模板复制前的检查清单

建议在生成镜像 / 快照前确认：

1. `docker --version`
2. `docker compose version`
3. `/opt/soulstore/instances` 存在
4. `/opt/soulstore/plugins/soul-bridge` 存在
5. `ghcr.io/openclaw/openclaw:latest` 已在本机缓存
6. `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` 已在本机缓存
7. `systemctl status docker` 正常
8. 安全组模板已经整理好

## 9. 备注

这份脚本的目标是“把机器准备成稳定模板”，不是直接部署业务。  
真正的业务发布仍然建议继续走现有的：

- [server-deployment-guide.md](/Users/damon/works2/soul-store/docs/helps/server-deployment-guide.md)
- [scripts/deploy/README.md](/Users/damon/works2/soul-store/scripts/deploy/README.md)

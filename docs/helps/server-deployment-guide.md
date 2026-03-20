# SoulStore 服务端统一部署指南

> 适用范围：`soulstore-core`、`soul-ui`、`PostgreSQL`
> 目标：给当前 monorepo 提供一套可执行、可回滚、可维护的统一宿主机发布方案

## 1. 方案结论

当前项目最适合的统一部署方式，不是现在就把所有服务硬塞进一套复杂容器编排，而是采用：

1. `PostgreSQL` 用 `docker compose`
2. `soulstore-core` 用宿主机 `uvicorn`
3. `soul-ui` 先构建成静态产物，再用轻量静态服务托管
4. 用 release 目录、current 软链、shared env、PID 和日志做版本管理

这样做的原因是：

1. 后端本身已经基于 `uv` 和 `uvicorn`，天然适合宿主机进程方式
2. 前端是标准 Vite 静态产物，不需要为了发布引入额外 Node 常驻服务
3. 数据库已经有现成 `docker compose` 基础
4. 现阶段项目还没有完整的容器镜像、反向代理、证书和观测体系，直接做完整生产容器编排成本偏高

## 2. 目录结构

统一发布目录约定为：

```text
output/deploy/
  current -> releases/<release-id>
  releases/
    <release-id>/
      soulstore-core/
      soul-ui/dist/
      support/serve_spa.py
      release.txt
  shared/
    env/
      postgres.env
      soulstore-core.env
      soul-ui.env
    logs/
      soulstore-core.log
      soul-ui.log
    run/
      soulstore-core.pid
      soul-ui.pid
```

含义如下：

1. `releases/` 保存每次构建出来的可发布版本
2. `current` 指向当前正在运行的版本，便于切换和回滚
3. `shared/env` 保存环境文件，不随 release 覆盖
4. `shared/logs` 和 `shared/run` 统一保存日志与 PID

## 3. 生命周期脚本

已落地脚本位于：

- `scripts/deploy/init.sh`
- `scripts/deploy/build-release.sh`
- `scripts/deploy/activate-release.sh`
- `scripts/deploy/start.sh`
- `scripts/deploy/stop.sh`
- `scripts/deploy/restart.sh`
- `scripts/deploy/status.sh`
- `scripts/deploy/logs.sh`

对应职责：

1. `init.sh`：创建部署目录和 env 模板
2. `build-release.sh`：构建 UI，组装 release
3. `activate-release.sh`：切换当前 release
4. `start.sh`：启动数据库、迁移、bootstrap superadmin、按需 seed、拉起前后端
5. `stop.sh`：停止前后端，可选停止数据库
6. `restart.sh`：重启前后端
7. `status.sh`：查看当前版本和运行状态
8. `logs.sh`：查看服务日志

## 4. 配置文件

模板文件位于：

- `deploy/env/postgres.env.example`
- `deploy/env/soulstore-core.env.example`
- `deploy/env/soul-ui.env.example`

初始化后会被复制到：

- `output/deploy/shared/env/postgres.env`
- `output/deploy/shared/env/soulstore-core.env`
- `output/deploy/shared/env/soul-ui.env`

其中最关键的是：

1. `postgres.env`：定义数据库容器、端口、用户名、密码、volume
2. `soulstore-core.env`：定义 API 绑定地址、JWT 密钥、数据库 URL 等
3. `soul-ui.env`：定义 UI 绑定地址和 `VITE_API_BASE_URL`
4. 若需要 `soul-desktop` 的 ONLYOFFICE 在线编辑，`soulstore-core.env` 还必须配置：
   - `SOULSTORE_ONLYOFFICE_DOCS_BASE_URL`
   - `SOULSTORE_ONLYOFFICE_DOCS_JWT_SECRET`
   - `SOULSTORE_SERVER_PUBLIC_BASE_URL`

说明：

1. 如果 `soulstore-core.env` 不显式设置 `SOULSTORE_DATABASE_URL`，启动脚本会从 `postgres.env` 自动推导
2. `VITE_API_BASE_URL` 是构建时变量，改动后必须重新构建 release
3. 当前仓库若出现 `soul-ui/package-lock.json` 与 `package.json` 漂移，构建脚本会从 `npm ci` 自动回退到 `npm install`
4. `postgres.env` 里的 `SOUL_DEPLOY_START_POSTGRES` 支持三种模式：
   - `auto`：端口空闲时托管启动；端口已被本机数据库占用时，自动视为外部 PostgreSQL
   - `1/true/yes`：强制托管启动 compose postgres
   - `0/false/no`：完全跳过 compose postgres
5. `SOUL_DEPLOY_BOOTSTRAP_SUPERADMIN=1` 时，`start.sh` 会确保 superadmin 存在；默认不重置已有密码，除非显式设置 `SOUL_DEPLOY_RESET_SUPERADMIN_PASSWORD=1`
6. `SOUL_DEPLOY_RUN_SEED=1` 只建议用于开发/演示环境；它会创建 Demo Soul、本地 ECS 和 OpenClaw 实例，正式环境应保持 `0`

## 4.1 OpenClaw `latest` 镜像的重要行为

当前实例如果使用 `ghcr.io/openclaw/openclaw:latest` 这类 `registry` 镜像，需要明确：

1. 当前部署链路不会在每次实例部署时自动执行 `docker pull`
2. `docker compose up -d` 对这类镜像通常会直接复用目标机本地已有的 `latest`
3. 所以这里的 `latest` 实际表示“目标机当前缓存的 latest”，不是“仓库里的远端最新内容”
4. 如果你希望实例升级到远端仓库中的最新 `ghcr.io/openclaw/openclaw:latest`，必须先在目标机手动执行：

```bash
docker pull ghcr.io/openclaw/openclaw:latest
```

5. 然后再重新部署实例，新的镜像才会被使用

## 5. 推荐发布流程

### 5.1 首次部署

如果目标服务器还没有开发/构建工具链，先执行：

```bash
bash scripts/bootstrap-dev-server.sh
```

再继续部署初始化：

```bash
bash scripts/deploy/init.sh
```

编辑生成的 env 文件后，执行：

```bash
bash scripts/deploy/build-release.sh
bash scripts/deploy/activate-release.sh
bash scripts/deploy/start.sh
```

### 5.2 日常发版

```bash
bash scripts/deploy/build-release.sh 20260309-01
bash scripts/deploy/activate-release.sh 20260309-01
bash scripts/deploy/restart.sh
```

### 5.3 回滚

```bash
bash scripts/deploy/activate-release.sh <旧版本号>
bash scripts/deploy/restart.sh
```

## 6. 为什么当前不直接上全量 Docker 化

不是不能做，而是当前时点没必要先把复杂度拉满。

如果现在立刻把整个项目改成“Core 镜像 + UI 镜像 + Nginx + Compose + 证书 + 健康检查 + 升级策略”，会同时引入：

1. Python 镜像构建与缓存策略
2. Node 构建镜像与静态资源镜像
3. 反向代理和跨域策略
4. WebSocket / SSE 透传
5. 镜像仓库和版本分发
6. 生产配置注入和 secrets 管理

这些问题未来大概率都要做，但当前仓库还没到必须靠容器编排才能交付的程度。

所以当前方案优先目标是：

1. 把发布结构标准化
2. 把环境变量入口标准化
3. 把启动、停止、状态、日志动作标准化
4. 为以后接 `systemd`、`nginx` 或完整 Docker 化保留升级空间

## 7. 后续可继续增强的方向

这套方案的下一阶段增强点建议是：

1. 增加 `systemd` service 模板
2. 增加 `nginx` 反向代理模板
3. 增加健康检查和 smoke test 脚本
4. 增加备份和迁移前检查
5. 增加 CI 自动构建 release 包
6. 再视情况决定是否改成完整镜像化部署

# Deploy Scripts

这组脚本提供一套适合当前仓库的宿主机发布方案：

1. `PostgreSQL` 继续走 `docker compose`
2. `soulstore-core` 用 `uvicorn` 作为常驻进程
3. `soul-ui` 先构建为静态产物，再由轻量 Python SPA 服务器托管

## 目录和产物

- 发布根目录：`output/deploy/`
- 版本目录：`output/deploy/releases/<release-id>/`
- 当前版本软链：`output/deploy/current`
- 共享 env：`output/deploy/shared/env/`
- 日志：`output/deploy/shared/logs/`
- PID：`output/deploy/shared/run/`

## 脚本说明

- `scripts/deploy/init.sh`
  - 初始化部署目录和 env 文件模板
- `scripts/deploy/build-release.sh [release-id]`
  - 构建 `soul-ui`
  - 组装可发布 release 目录
  - 一并打包 `soul-agent/` 与 `soul-bridge-plugin/dist/`，供 OpenClaw 实例部署使用
- `scripts/deploy/activate-release.sh [release-id]`
  - 切换 `current` 指向的 release
- `scripts/deploy/start.sh`
  - 按 `SOUL_DEPLOY_START_POSTGRES` 决定是否托管 PostgreSQL
  - 对当前 release 执行 `uv sync --frozen --no-dev`
  - 执行数据库迁移
  - 默认确保 superadmin 存在
  - 按 `SOUL_DEPLOY_RUN_SEED` 决定是否执行 demo seed
  - 启动 `soulstore-core` 与 `soul-ui`
- `scripts/deploy/stop.sh [--with-db]`
  - 停止前后端进程
  - 可选顺带停止 PostgreSQL
- `scripts/deploy/restart.sh`
  - 重启前后端进程
- `scripts/deploy/status.sh`
  - 查看当前 release、PID、日志和 PostgreSQL 状态
- `scripts/deploy/logs.sh [core|ui|postgres]`
  - 查看日志

## 最短使用路径

```bash
bash scripts/deploy/init.sh

# 编辑 output/deploy/shared/env/*.env

bash scripts/deploy/build-release.sh
bash scripts/deploy/activate-release.sh
bash scripts/deploy/start.sh

bash scripts/deploy/status.sh
bash scripts/deploy/logs.sh core
```

## 重要说明

1. 当前 `OpenClaw` 的 `registry` 镜像部署不会在每次部署时自动执行 `docker pull`
2. 即使实例镜像写的是 `ghcr.io/openclaw/openclaw:latest`，`docker compose up -d` 也通常会直接复用目标机上已经存在的本地镜像
3. 这意味着 `latest` 在当前方案里不是“每次部署自动刷新到远端最新版本”，而是“当前机器本地缓存里的 latest”
4. 如果你想让实例升级到仓库里的最新 `ghcr.io/openclaw/openclaw:latest`，必须先在目标机显式执行：

```bash
docker pull ghcr.io/openclaw/openclaw:latest
```

5. 拉取完成后，再重新部署对应实例，新的本地镜像才会生效

## 依赖

- `docker` + `docker compose` 或 `docker-compose`
- `uv`
- `npm`
- `python3`
- `rsync`

## 说明

1. 这套脚本优先保证“仓库内可自举”和“部署结构清晰”，没有强依赖 `systemd` 或 `nginx`
2. `soul-ui` 的 `VITE_API_BASE_URL` 是构建时变量，修改 API 地址后需要重新执行 `build-release.sh`
3. 如果 `soul-ui/package-lock.json` 与 `package.json` 暂时漂移，`build-release.sh` 会优先尝试 `npm ci`，失败后自动回退到 `npm install`
4. `postgres.env` 里的 `SOUL_DEPLOY_START_POSTGRES=auto` 会在端口空闲时自动拉起 compose postgres；如果本机已经有数据库占用了同端口，则自动按外部 PostgreSQL 处理
5. `SOUL_DEPLOY_BOOTSTRAP_SUPERADMIN=1` 时，`start.sh` 会确保配置中的 superadmin 账号存在；已存在时默认不重置密码，除非显式设置 `SOUL_DEPLOY_RESET_SUPERADMIN_PASSWORD=1`
6. `SOUL_DEPLOY_RUN_SEED=1` 会执行开发/演示 seed，创建 Demo Soul、本地 ECS 和 OpenClaw 实例；正式环境应保持 `0`
7. OpenClaw 实例的运行时仍由实例部署逻辑负责，但 release 包必须包含 `soul-agent/` 与 `soul-bridge-plugin/dist/`，否则 Core 无法在 release 模式下自动构建 sidecar 镜像或挂载 bridge 插件
8. 如需覆盖 release 自带路径，可在 `soulstore-core.env` 中显式设置 `SOULSTORE_PLUGIN_DIR` 和 `SOULSTORE_SOUL_AGENT_SOURCE_DIR`
9. 首次在新服务器上部署带 sidecar 的 OpenClaw 实例时，`soul-agent` 可能需要先拉取基础镜像；可通过 `SOULSTORE_SOUL_AGENT_DOCKER_BUILD_TIMEOUT_SECONDS` 放宽 Core 的构建超时

## DingTalk Gateway Vertex 部署

如果要把独立的 DingTalk gateway 部署到 `vertex阿里云转发` 服务器，使用：

```bash
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh dry-run
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh remote-check
bash scripts/deploy/deploy-dingtalk-gateway-vertex.sh deploy --note "manual deploy"
```

约定：

- 目标服务器：`vertex阿里云转发`
- 远端目录：`/opt/dingtalk-gateway`
- 暴露端口：`8096`
- 运行镜像：`core-soulstore-core:latest`（复用远端已缓存 Python/FastAPI runtime，避免首版依赖远端拉 Docker Hub）
- 部署记录：`docs/skills/dingtalk/deployment-records.md`

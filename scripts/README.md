# Scripts

## bootstrap-ecs-base.sh — 初始化可复制的 ECS 基础模板

用于新服务器初始化，支持：

1. `worker`：OpenClaw / Docker 运行节点
2. `core`：SoulStore Core / UI 宿主机
3. `all`：单机同时具备 `core + worker` 能力

脚本会按角色安装基础工具、Docker、可选 Core 工具链，并预拉取 OpenClaw 相关公共镜像。

**用法：**

```bash
# 作为 OpenClaw worker 模板机
bash scripts/bootstrap-ecs-base.sh --role worker

# 作为 Core 宿主机模板
bash scripts/bootstrap-ecs-base.sh --role core

# 作为全功能模板
bash scripts/bootstrap-ecs-base.sh --role all
```

详细说明见：

`docs/helps/ecs-base-server-initialization-guide.md`

---

## bootstrap-dev-server.sh — 一键准备服务器开发环境

在 Linux 服务器上安装项目开发常用工具链，并按 profile 安装仓库依赖。

默认 `server` profile 会安装：

1. 系统工具：`git`、`curl`、`rsync`、编译工具链等
2. `python3`
3. `uv`
4. `node` / `npm`
5. `docker` / `docker compose`
6. 项目依赖：
   - `soulstore-core`
   - `soul-agent`
   - `soul-desktop/runtime-python`
   - `soul-ui`
   - `soul-bridge-plugin`

可选 `full` profile 会额外安装：

1. `soul-desktop`
2. `soul-mobile`

**用法：**

```bash
# 默认服务器开发环境
bash scripts/bootstrap-dev-server.sh

# 全量安装所有前后端依赖
bash scripts/bootstrap-dev-server.sh --profile full

# 只装工具链，不装项目依赖
bash scripts/bootstrap-dev-server.sh --profile toolchain

# 跳过 Docker
bash scripts/bootstrap-dev-server.sh --skip-docker
```

**说明：**

1. 当前脚本支持 Debian / Ubuntu 和常见 RPM 系（RHEL / Rocky / AlmaLinux / Fedora / Alibaba Cloud Linux）
2. Python 项目依赖统一通过 `uv sync --python 3.12` 安装
3. Node 项目优先尝试 `npm ci`，失败回退到 `npm install`
4. 服务器初始化完成后，可继续执行 `bash scripts/dev-start.sh` 或 `bash scripts/deploy/init.sh`

---

## run-api-tests.sh — 一键接口测试

运行 SoulStore Core 全部 API 测试，并将结果写入 **output/** 目录。

**用法：**

```bash
# 在 soul-store 项目根目录
./scripts/run-api-tests.sh
# 或
bash scripts/run-api-tests.sh
```

**前置条件：** 数据库已就绪（可先执行一次 `./scripts/dev-start.sh`，待服务启动后 Ctrl+C 停止，再执行本脚本；或手动完成 docker-compose、迁移与 seed）。

**输出文件（均在 `output/` 下）：**

| 文件 | 说明 |
|------|------|
| test-report.txt | 完整控制台输出 |
| test-results.xml | JUnit XML（供 CI 解析） |
| test-summary.txt | 简要摘要（结果、退出码、最后几行） |
| test-report-{时间戳}.txt | 带时间戳的副本，便于保留历史 |
| test-results-{时间戳}.xml | 带时间戳的 JUnit 副本 |

---

## soulstore-core/scripts/token_governance_validate.py — Token 治理联调辅助脚本

用于 `sec-008` 真实联调验证，支持：

1. 从 OTel JSON 导出中抽取 usage
2. 将 usage / session snapshot 批量写入 SoulStore ingest 接口
3. 查询 reconciliation 结果

**用法：**

```bash
cd soulstore-core
uv run python scripts/token_governance_validate.py --help
```

联调步骤详见：

`docs/tests/sec/sec-008-real-openclaw-validation-guide-20260309.md`

---

## dev-start.sh — 一键启动开发服务

在项目根目录执行，自动完成：

1. 启动 PostgreSQL（Docker）
2. 等待数据库就绪
3. 安装 soulstore-core 依赖（`uv sync`）
4. 执行数据库迁移（`alembic upgrade head`）
5. 初始化种子数据（superadmin + 内置模板）
6. 启动 API 服务（`uvicorn --reload`，端口 8000）

**用法：**

```bash
# 在 soul-store 项目根目录
./scripts/dev-start.sh
# 或
bash scripts/dev-start.sh
```

**前置条件：** 已安装 [Docker](https://docs.docker.com/get-docker/) 与 [uv](https://docs.astral.sh/uv/)。

启动后：

- API: http://127.0.0.1:8000
- 文档: http://127.0.0.1:8000/docs
- 默认账号: `admin` / `admin123`

---

## deploy/ — 服务端统一发布脚本

用于统一管理 `soulstore-core`、`soul-ui` 与 `PostgreSQL` 的宿主机部署。

推荐顺序：

```bash
bash scripts/deploy/init.sh
# 编辑 output/deploy/shared/env/*.env

bash scripts/deploy/build-release.sh
bash scripts/deploy/activate-release.sh
bash scripts/deploy/start.sh

bash scripts/deploy/status.sh
bash scripts/deploy/logs.sh core
```

更多说明见：`scripts/deploy/README.md`

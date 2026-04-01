# OpenClaw 运行时镜像说明

这个目录维护 SoulStore 管理的 OpenClaw 运行时镜像定义。

## 目录与镜像映射

- `openclaw-base` -> `docker/openclaw/base/Dockerfile`
- `openclaw-devtools` -> `docker/openclaw/devtools/Dockerfile`
- `openclaw-browser` -> `docker/openclaw/browser/Dockerfile`
- `openclaw-ocr` -> 预留，暂未落地

## 默认办公白名单 skill 集

这三个 OpenClaw 运行时镜像默认只保留下面这组办公白名单 skill：

- `coding-agent`
- `github`
- `gh-issues`
- `healthcheck`
- `session-logs`
- `skill-creator`
- `summarize`
- `tmux`

白名单重建逻辑会先清空 `/app/skills`，再按这份名单重建镜像里的技能目录，避免把上游镜像里不需要的 skill 一并带进来。

## 非白名单 skill 的处理方式

非白名单 skill 需要按需安装，不会默认进入这三个镜像。需要某个 skill 时，应在对应镜像或运行环境中显式安装，避免默认镜像膨胀并保留最小办公运行集。

## 构建顺序

1. 先构建 `base`
2. 再构建 `devtools`
3. 最后构建 `browser`

概念上，`devtools` 在最小运行时之上增加常用开发工具，`browser` 再继续补浏览器能力。

当前 ACR 的 canary 路径里，`devtools` 和 `browser` 仍保持“可独立构建”的写法，而不是强依赖 `FROM` 中的自定义 `ARG` 替换。这是因为 `2026-03-13` 的 ACR 控制台验证表明，控制台构建规则对 `FROM` 里的自定义构建参数替换并不稳定。

## 当前 ACR 构建口径

仓库已经配置了阿里云 `ACR` 镜像管理，当前应优先走受控的 ACR 构建发布链路，而不是开发者本地手工 `docker build && docker push`。

当前已经配置了三个 ACR 镜像仓库，对应 `docker/openclaw` 下的三个镜像配置：

- `openclaw-base`
- `openclaw-devtools`
- `openclaw-browser`

当前打包方式不是在本地手工构建，而是通过新建并推送命名符合规则的 Git 分支，触发对应仓库的 ACR 自动构建。

这些镜像当前兼容三种构建上下文：

- 仓库根目录 `.`：
  这是当前 ACR 自动构建实际使用的口径。
- `docker/openclaw`：
  这是本地做快速单镜像验证时也常用的口径。
- 各镜像子目录自身：
  例如 `docker/openclaw/browser`。这也是部分 ACR 规则直接把镜像目录作为上下文时的口径。

因此，Dockerfile 里引用的白名单、脚本、runtime skill 和 `metaso` 插件资源，在仓库根、`docker/openclaw` 以及各镜像子目录下都保留了同步副本，避免 ACR 与本地验证因为上下文差异再次失败。

分支规则如下：

1. `openclaw-base-(?<imageTag>[A-Za-z0-9._-]+)`
2. `openclaw-devtools-(?<imageTag>[A-Za-z0-9._-]+)`
3. `openclaw-browser-(?<imageTag>[A-Za-z0-9._-]+)`

通用发布步骤：

1. 新建目标分支，分支名匹配对应镜像规则
2. 把需要发布的改动提交到该分支
3. 将该分支推送到远端
4. 由已配置好的 ACR 构建规则自动触发对应镜像构建

分支名中的 `imageTag` 会作为本次镜像发布标签使用。示例：

- `openclaw-base-release-20260324-a1b2c3d`
- `openclaw-devtools-v1.0.0`
- `openclaw-browser-canary.20260324`

如果后续补上 `openclaw-ocr`，也应采用同样的命名思路单独配置，不要和现有三个仓库共用模糊规则。

## 推荐的 ACR 构建输入

- `openclaw-base`
  - Dockerfile: `docker/openclaw/base/Dockerfile`
  - 可选 build arg: `OPENCLAW_UPSTREAM_IMAGE`
  - Build context: `.` 或 `docker/openclaw`
- `openclaw-devtools`
  - Dockerfile: `docker/openclaw/devtools/Dockerfile`
  - Build context: `.` 或 `docker/openclaw`
- `openclaw-browser`
  - Dockerfile: `docker/openclaw/browser/Dockerfile`
  - Build context: `.` 或 `docker/openclaw`

本地验证时可以直接按 ACR 口径从仓库根构建：

```bash
docker build -f docker/openclaw/base/Dockerfile -t soulstore/openclaw-base:local .
docker build -f docker/openclaw/devtools/Dockerfile -t soulstore/openclaw-devtools:local .
docker build -f docker/openclaw/browser/Dockerfile -t soulstore/openclaw-browser:local .
```

如果只想快速验证 `docker/openclaw` 子目录内的自包含资产，也可以这样构建：

```bash
docker build -f docker/openclaw/base/Dockerfile -t soulstore/openclaw-base:local docker/openclaw
docker build -f docker/openclaw/devtools/Dockerfile -t soulstore/openclaw-devtools:local docker/openclaw
docker build -f docker/openclaw/browser/Dockerfile -t soulstore/openclaw-browser:local docker/openclaw
```

如果构建系统直接把镜像子目录作为上下文，也可以这样执行：

```bash
cd docker/openclaw/base && docker build -f Dockerfile -t soulstore/openclaw-base:local .
cd docker/openclaw/devtools && docker build -f Dockerfile -t soulstore/openclaw-devtools:local .
cd docker/openclaw/browser && docker build -f Dockerfile -t soulstore/openclaw-browser:local .
```

## Smoke Tests

- `docker/openclaw/base/smoke.sh`
- `docker/openclaw/devtools/smoke.sh`
- `docker/openclaw/browser/smoke.sh`

## 备注

- OpenClaw 上游 Docker 镜像默认以非 root 的 `node` 用户运行。
- 系统包需要在镜像构建阶段烘焙完成，随后再切回 `node` 用户。
- 正式环境应优先消费 ACR 中受控镜像，不应继续把外部 `latest` 当作唯一交付物。
- `openclaw-ocr` 仍是需求内镜像，但当前刻意延后，等前三个镜像链路验证稳定后再补。

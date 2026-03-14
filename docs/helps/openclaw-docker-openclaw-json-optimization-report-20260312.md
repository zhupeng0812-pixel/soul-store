# OpenClaw Docker 与 `openclaw.json` 优化报告

日期：2026-03-12

## 1. 结论摘要

当前 SoulStore 的 OpenClaw 实例方案已经能稳定跑通，但还有 6 个高优先级优化点：

1. `openclaw.json` 与 compose 中的密钥落盘范围过大，且当前远端配置文件权限比 OpenClaw 官方建议更宽。
2. 远端实例没有对外暴露端口，却仍使用 `gateway.bind=lan`，暴露面偏大。
3. `controlUi.dangerouslyAllowHostHeaderOriginFallback=true` 现在是全局默认，应该只在确有反代/跨源需求时启用。
4. `deploy.resources.limits` 写在 compose 里，但当前是普通 `docker compose up`，这类限制不应只依赖 `deploy.*`。
5. 配置更新接口现在只是把文件同步到远端；在 `gateway.reload.mode=off` 下，变更通常不会立即生效。
6. 当前仍默认使用 `ghcr.io/openclaw/openclaw:latest`，不利于可重复部署与回滚。

从 OpenClaw 官方文档看，当前“每个业务实例一个 OpenClaw Gateway 容器”的方案可以工作，但不是官方最推荐的常态形态。官方更推荐：

1. 一台主机一个 Gateway。
2. 一个 Gateway 下挂多个 agent。
3. Docker 主要用来承载 Gateway 容器或工具沙箱，而不是把“多租户隔离”完全寄托在同一台主机上的多个 Gateway 容器上。

所以建议分两层推进：

1. 先把现有 Docker 方案补齐安全与运维基线。
2. 再评估是否把“同一 ECS 上的多个实例”收敛为“单 Gateway + 多 agent”的更轻量模型。

## 2. 当前实现梳理

### 2.1 自动化部署链路

当前生产链路主要在：

- `soulstore-core/app/services/deploy_service.py`
- `soulstore-core/app/api/shells.py`

关键点：

1. `generate_compose()` 会为同一台 ECS 生成一个包含所有 OpenClaw 实例的 compose 文件。
2. 每个 OpenClaw 实例都是一个独立容器，默认镜像是 `ghcr.io/openclaw/openclaw:latest`。
3. `generate_openclaw_config()` 直接把解密后的 gateway token、provider api key、bridge token 写进 `openclaw.json`。
4. 配置更新 API 目前只负责把新配置同步到远端，不负责通过 OpenClaw 官方配置 RPC 原子生效。

对应代码位置：

- `generate_compose()`：`soulstore-core/app/services/deploy_service.py:352`
- `generate_openclaw_config()`：`soulstore-core/app/services/deploy_service.py:447`
- 远端写入 `openclaw.json` 并 `chmod 444`：`soulstore-core/app/services/deploy_service.py:967-994`
- 更新渠道/手工配置后仅同步远端文件：`soulstore-core/app/api/shells.py:440-548`

### 2.2 当前 compose 生成特征

当前自动生成的 OpenClaw service 具备这些特征：

1. `command` 固定为 `node openclaw.mjs gateway --bind lan --port 18789`
2. 容器挂载：
   - `{instance}/config -> /home/node/.openclaw`
   - `{instance}/config/openclaw.json -> /home/node/.openclaw/openclaw.json:ro`
   - `{instance}/workspace -> /home/node/.openclaw/workspace`
   - `plugin_dir -> /app/plugins/soul-bridge:ro`
3. 使用 `deploy.resources.limits` 配 CPU/内存。
4. 使用自定义 `healthcheck`。
5. 所有实例加入同一个 `soulstore-net`。

对应位置：`soulstore-core/app/services/deploy_service.py:382-443`

### 2.3 当前本地开发 compose

本地开发版 `openclaw-local/docker-compose.yml` 与生产思路基本一致，但多了：

1. `init: true`
2. `extra_hosts: host.docker.internal:host-gateway`
3. 端口发布：`"${OPENCLAW_GATEWAY_PORT:-18789}:18789"`

对应位置：`openclaw-local/docker-compose.yml:1-41`

### 2.4 当前 `openclaw.json` 的优点

当前生成器已经比旧文档描述更完整，下面这些项都已经对齐：

1. `gateway.reload.mode = "off"`
2. `commands.native = "auto"` / `nativeSkills = "auto"`
3. provider `baseUrl`
4. provider `models`
5. `controlUi.dangerouslyAllowHostHeaderOriginFallback = true`

也就是说，`docs/helps/openclaw-deploy-analysis.md` 里“自动部署仍缺失这些配置”的那段结论已经过时，当前代码已同步了这些修复。

## 3. OpenClaw 官方文档关键信息

下面是和你们当前方案最相关的官方结论。

### 3.1 Docker 是可选方案，不是唯一推荐方案

OpenClaw 官方 Docker 文档明确说：

1. Docker 适合隔离、可丢弃的 Gateway 环境，或者目标主机不方便本地安装时。
2. 如果是在自己的机器上追求最快开发循环，不建议默认把整个 Gateway 跑进 Docker。
3. 即使要用 Docker 做工具沙箱，也不要求完整 Gateway 必须跑在 Docker 里。

这意味着：你们现在的“Gateway 容器化”方案是成立的，但它更像“平台隔离实现”，不是 OpenClaw 官方默认的最佳开发/运维路径。

### 3.2 官方推荐基线仍是“一主机一个 Gateway”

OpenClaw 官方多处文档都强调：

1. 大多数场景推荐一台主机一个 Gateway。
2. 一个 Gateway 可以承载多个 messaging connections 和多个 agents。
3. 多 Gateway 主要用于严格隔离、冗余、rescue bot。

这和你们当前“同一 ECS 多个实例，各跑一个 Gateway 容器”的模式存在偏差。当前模式不是错，但更适合：

1. 每个实例就是一个强隔离边界。
2. 每个实例确实需要独立 token、独立 workspace、独立生命周期。

如果只是“一个用户/一个组织下多个 agent”，单 Gateway 多 agent 往往更省资源。

### 3.3 官方对网络暴露非常保守

官方配置与安全文档明确建议：

1. `gateway.bind` 默认应为 `loopback`。
2. 非 loopback 绑定会显著扩大攻击面。
3. 若必须非 loopback，必须同时具备认证与真实防火墙。
4. 在 Docker 场景下，发布端口还要注意 `DOCKER-USER` 防火墙链。

这直接影响你们当前配置：

1. 远端实例根本没有 `ports:` 暴露给主机，但仍然 `bind=lan`，没有必要。
2. 本地开发 compose 发布端口时没有加 `127.0.0.1:` 前缀，默认会暴露到宿主机所有网卡。

### 3.4 `controlUi` 有更安全的做法

OpenClaw 官方配置参考明确指出：

1. `controlUi.allowedOrigins` 是非 loopback 浏览器来源的显式 allowlist。
2. `dangerouslyAllowHostHeaderOriginFallback` 是危险模式。
3. 安全文档甚至会把“非 loopback 但没有明确 `allowedOrigins`”和“启用了 host-header fallback”作为高风险项。

所以当前把 `dangerouslyAllowHostHeaderOriginFallback: true` 作为默认生成配置，不适合长期保留。

### 3.5 配置更新官方更推荐 `config.apply` / `config.patch`

OpenClaw 官方 `gateway/configuration` 文档提供了：

1. `config.apply`：校验 + 写入整份配置 + 重启 Gateway
2. `config.patch`：合并部分配置

而你们当前更新配置的做法是：

1. 数据库存配置
2. 远端覆盖 `openclaw.json`
3. 不调用官方配置 RPC
4. 不自动重启容器

这在 `reload.mode=off` 下会产生“磁盘已更新，进程未生效”的语义偏差。

### 3.6 插件与沙箱也有官方约束

官方插件文档强调：

1. 插件是 in-process trusted code。
2. 应优先使用 `plugins.allow` 明确信任名单。
3. 非 bundled 插件目录如果 world-writable、来源不明，会被告警甚至拦截。

官方沙箱文档强调：

1. sandbox 关闭时，工具就在“host”上运行。
2. 对容器化 Gateway 来说，这个“host”其实就是 Gateway 容器本身。
3. 如果要在 Docker 内部再启用 OpenClaw sandbox，需要 Docker CLI、docker.sock、合适的镜像和更复杂的安全边界设计。

## 4. 当前方案的主要问题

### 4.1 密钥与配置文件权限过宽

当前自动部署会：

1. 把解密后的 token/key 写进 `openclaw.json`
2. 把 token/key 再写进 compose `environment`
3. 远端最终把 `openclaw.json` 设成 `444`

这与 OpenClaw 官方安全基线不一致。官方建议：

1. `~/.openclaw/openclaw.json` 应为 `600`
2. `~/.openclaw` 应为 `700`

而当前实现相当于：

1. `openclaw.json` 任何本机用户可读
2. compose 文件中也可能含明文 secrets
3. secrets 被重复存放在多处

这属于 P0 级问题。

### 4.2 远端实例的 `bind=lan` 不必要

当前远端实例没有 `ports:` 对外映射，`soul-bridge` 也是容器内通过 `127.0.0.1:18789` 访问 Gateway。

这说明：

1. 远端实例完全可以改成 `gateway.bind=loopback`
2. `command` 也可以改成 `--bind loopback`
3. 改完后，同一 compose 网络里的其他容器也无法直接打到 Gateway 端口

这会显著降低横向暴露面。

### 4.3 `dangerouslyAllowHostHeaderOriginFallback` 被过度使用

当前生成器默认总是打开：

```json
"controlUi": {
  "dangerouslyAllowHostHeaderOriginFallback": true
}
```

但官方文档已经把它明确标成危险模式。更合理的策略是：

1. 如果实例不对外暴露 Control UI：删除整个 `controlUi` 配置。
2. 如果实例通过域名/反代提供 UI：配置 `controlUi.allowedOrigins`。
3. 只有明确依赖 Host Header 回退策略时才临时保留该危险选项。

### 4.4 `deploy.resources` 不应是唯一资源约束

当前 compose 里 CPU/内存限制写在：

```yaml
deploy:
  resources:
    limits:
      cpus: "2.0"
      memory: 2G
```

但当前实际启动方式是普通 `docker compose up -d`，不是 swarm。根据 Docker 官方 compose 文档，`deploy` 部分在未实现时可能被忽略。

建议不要只依赖 `deploy.*`，而应显式补上 service-level 资源限制，例如：

1. `cpus`
2. `mem_limit`
3. `memswap_limit`
4. `pids_limit`
5. `ulimits`

### 4.5 当前配置更新链路不是“生效链路”

当前 `/openclaw/{id}/channels` 和 `/openclaw/{id}/openclaw-config` 更新后，只做了远端同步：

1. 数据库更新
2. 远端上传新 `openclaw.json`
3. 返回 `remote_synced`

但没有：

1. `config.apply`
2. `config.patch`
3. `docker compose restart`
4. 任何“变更已生效”的确认

在 `reload.mode=off` 下，这等价于“只改磁盘，不改进程”。这是一个明显的运维/产品语义问题。

### 4.6 `latest` 镜像不利于回滚和审计

当前默认镜像仍是：

```text
ghcr.io/openclaw/openclaw:latest
```

问题在于：

1. 同样的配置重新部署，不一定还是同样的运行时。
2. 出问题时很难精确回滚。
3. 多台 ECS 上的 `latest` 可能实际不是同一个 digest。

更好的做法是：

1. 平台默认保存版本号或 digest。
2. 生产环境默认用版本 tag 或 digest。
3. `latest` 只保留给开发或手动升级流程。

## 5. Docker 层面的优化建议

### 5.1 P0：先改这些

#### 建议 1：把 secrets 从 compose 明文环境中抽离

建议做法：

1. 在实例目录下生成 `runtime.env`，权限 `600`。
2. compose 使用 `env_file` 引入。
3. `openclaw.json` 里全部使用 `${VAR_NAME}` 占位，而不是直接写明文。

原因：

1. 官方配置支持任意字符串中的环境变量替换。
2. 可以减少 secrets 重复落盘。
3. 便于后续轮换与比对差异。

建议替换的字段：

1. `gateway.auth.token`
2. `models.providers.*.apiKey`
3. `plugins.entries.soul-bridge.config.bridge.token`
4. 渠道侧 app secret / client secret

#### 建议 2：远端实例默认改成 loopback 绑定

建议：

1. 自动部署生成 compose 时，如果 service 没有 `ports:`，则用 `--bind loopback`
2. `openclaw.json.gateway.bind` 同步改为 `loopback`
3. 仅本地开发或明确要发布端口的场景才用 `lan`

#### 建议 3：文件权限收紧

建议：

1. `{instance}/config` 或 `{instance}/state` 目录权限改成 `700`
2. `openclaw.json` 改成 `600`
3. `runtime.env` 改成 `600`
4. compose 文件如果含 secrets，也至少应 `600`

如果继续挂载 `/home/node/.openclaw`，那这个目录本身就应视为 OpenClaw 官方定义的 state/config boundary。

#### 建议 4：生产镜像版本化

建议：

1. 平台默认镜像改成明确版本 tag 或 digest
2. 升级时显式 `docker pull`
3. 在实例记录里保留真实 image ref

#### 建议 5：不要继续默认启用 Host Header fallback

建议：

1. 远端不暴露 UI：删除 `controlUi`
2. 暴露 UI 但走固定域名：设置 `controlUi.allowedOrigins`
3. 不再把 `dangerouslyAllowHostHeaderOriginFallback` 作为默认值

#### 建议 6：把资源限制挪到 service 级

建议至少补：

1. `cpus`
2. `mem_limit`
3. `memswap_limit`
4. `pids_limit`
5. `ulimits.nofile`

### 5.2 P1：建议尽快补齐

#### 建议 7：补齐容器基础硬化

建议给自动生成 compose 增加：

1. `init: true`
2. `security_opt: ["no-new-privileges:true"]`
3. `cap_drop: ["ALL"]`
4. `stop_grace_period: 30s`
5. `logging` 轮转

说明：

1. `init: true` 本地 compose 已有，生产 compose 没有。
2. `cap_drop` / `no-new-privileges` 对 Node 型长跑容器是低成本强化。
3. 容器日志不做轮转，长期运行后会吃磁盘。

#### 建议 8：把 plugin trust 显式化

建议：

1. `plugins.allow` 至少显式列出 `soul-bridge`
2. 如果启用 diagnostics / dingtalk connector，也一并列出
3. 插件目录确保非 world-writable，且 owner 为 root 或运行用户

当前 `soul-bridge` 是自定义 load path 插件，官方会更偏向你显式 pin trust。

#### 建议 9：把常用二进制烘焙进镜像

如果 OpenClaw 实例要承担代码/工具执行，不应依赖运行时临时安装二进制。官方 Hetzner 文档明确指出：

1. 运行时在容器里装二进制是陷阱
2. 外部二进制都应该在 image build 阶段装好

建议按实例能力做镜像分层：

1. `openclaw-runtime-base`
2. `openclaw-runtime-devtools`：`git`, `curl`, `jq`, `ripgrep`, `python3`, `bash`, `zip`, `unzip`
3. 针对特定 skill/channel 的扩展镜像

#### 建议 10：本地开发端口仅绑定到宿主机 loopback

当前 `openclaw-local/docker-compose.yml`：

```yaml
ports:
  - "${OPENCLAW_GATEWAY_PORT:-18789}:18789"
```

更优写法：

```yaml
ports:
  - "127.0.0.1:${OPENCLAW_GATEWAY_PORT:-18789}:18789"
```

这样不会把本地开发网关直接暴露给同局域网。

### 5.3 P2：结构性优化

#### 建议 11：把“一台 ECS 一个大 compose”改成“单实例 compose”或“实例级 project”

当前同一 ECS 上任何实例 redeploy，都会重写整份 compose 文件。

问题：

1. 并发部署有竞争
2. 默认共享一个 Docker 网络
3. 排障时粒度不够清晰

更优方案：

1. 一个实例一个 compose 文件
2. 或至少一个实例一个 compose project name / network

#### 建议 12：评估单 Gateway 多 agent 架构

如果同一 ECS 上的多个 OpenClaw 实例属于同一 trust boundary，可以评估：

1. 一台 ECS 一个 Gateway
2. 同一 Gateway 下多个 agent/workspace
3. SoulStore 侧把“实例”映射成 agent 维度而非 gateway 维度

好处：

1. 资源占用更低
2. 运维对象更少
3. 更符合 OpenClaw 官方主流用法

前提：

1. 这些实例确实属于同一 trust boundary
2. 不需要独立容器级生命周期
3. 不需要以“每实例一个独立 OpenClaw 运行时”作为产品能力

## 6. `openclaw.json` 层面的优化建议

### 6.1 建议保留的当前配置

当前这些项建议继续保留：

1. `gateway.reload.mode = "off"`
2. `commands.native = "auto"`
3. `commands.nativeSkills = "auto"`
4. provider `baseUrl`
5. provider `models`
6. `workspace = /home/node/.openclaw/workspace`

### 6.2 建议修改的配置点

#### 建议 1：用 env 占位替代明文

目标形态：

```json5
{
  gateway: {
    auth: {
      mode: "token",
      token: "${OPENCLAW_GATEWAY_TOKEN}"
    }
  },
  models: {
    providers: {
      google: {
        apiKey: "${GOOGLE_API_KEY}"
      }
    }
  }
}
```

#### 建议 2：按场景切换 `gateway.bind`

建议分两档：

1. 远端内部运行、无对外 `ports:`：`loopback`
2. 需要发布端口给宿主机浏览器或反代：`lan`

不要把 `lan` 当默认值。

#### 建议 3：并发配置按硬件动态生成

当前固定：

1. `maxConcurrent = 4`
2. `subagents.maxConcurrent = 8`

这对小规格 ECS 偏激进。建议根据实例硬件生成，例如：

1. 1-2 vCPU / 2-4 GB：`maxConcurrent=1~2`
2. 4 vCPU / 8 GB：`maxConcurrent=2~4`
3. 更高规格再提高 `subagents.maxConcurrent`

这是平台侧经验优化，不是 OpenClaw 官方硬性要求，但对稳定性有帮助。

#### 建议 4：按需启用 `contextPruning`

长会话或高 token 成本场景，可以考虑启用：

1. `agents.defaults.contextPruning.mode = "cache-ttl"`
2. 合理的 `ttl`
3. 只裁剪大体积工具输出

这样能减少长会话下的上下文膨胀与 token 成本。

#### 建议 5：显示声明 `plugins.allow`

当前只有 diagnostics 场景会填 `plugins.allow`。建议常态化输出：

```json5
{
  plugins: {
    allow: ["soul-bridge"],
    load: {
      paths: ["/app/plugins/soul-bridge"]
    }
  }
}
```

如果启用其他插件，再显式加入 allowlist。

### 6.3 关于 `reload.mode`

当前 `reload.mode = "off"` 是合理的，但要接受一个配套事实：

1. 配置文件修改不会自动热生效
2. 更新流程必须显式 apply / restart

因此二选一即可：

1. 继续 `off`，但把配置更新流程改成 `config.apply` 或自动重启
2. 重新评估官方当前版本对 `hybrid`/`hot` 的稳定性，再决定是否恢复局部热更新

就当前平台状态看，建议优先走方案 1。

## 7. Docker 容器内使用的主要限制

### 7.1 如果不启用 OpenClaw sandbox，工具就在 Gateway 容器里运行

官方沙箱文档明确说明：sandbox 关闭时，工具运行在 host。

对你们当前“Gateway 本身在 Docker 中”的模式来说，这个 host 就是 OpenClaw 容器。

这意味着：

1. 代码工具能碰到的不是宿主机，而是 Gateway 容器文件系统
2. 但容器里挂载的 `/home/node/.openclaw`、`workspace`、插件路径都属于可触达边界
3. 如果工具权限没收紧，配置目录与 token 文件的暴露风险仍在

### 7.2 容器里的能力上限取决于镜像，而不是 OpenClaw 配置

即使 `commands.native="auto"`，也不代表容器里就有足够的系统工具。

限制包括：

1. 没有的二进制无法凭空出现
2. 运行时临时安装的包/二进制会在容器重建后丢失
3. 浏览器、OCR、语言运行时、特定 CLI 都要靠镜像预装

所以“能否用”主要取决于镜像，不是单纯取决于 `openclaw.json`。

### 7.3 在 Docker 里的 Gateway 再启用 OpenClaw sandbox，会变成更复杂的双层 Docker

如果将来希望在实例里启用官方 sandbox：

1. 需要给 Gateway 容器提供 Docker CLI
2. 还需要 docker socket 或等价远程 Docker 能力
3. 工具沙箱镜像也要预先准备
4. 安全面会变复杂，因为一旦挂载 docker.sock，本质上把宿主机 Docker 控制权部分暴露给容器

所以在你们当前架构里，建议明确二选一：

1. 外层 Docker 容器作为主要隔离边界，OpenClaw 内部 sandbox 默认关闭
2. 或者把 Gateway 回到宿主机，Docker 只保留给 OpenClaw sandbox 使用

官方总体上更偏向第 2 种。

### 7.4 `host.docker.internal` 不是通用生产依赖

当前本地开发模板依赖：

```text
host.docker.internal
```

这在 Docker Desktop / `host-gateway` 场景可用，但不应成为远端 ECS 的默认生产依赖。远端更稳妥的方式是：

1. 使用 `bridge_ws_url_public`
2. 使用固定域名
3. 或通过 SSH tunnel / Tailscale 访问

### 7.5 当前多实例共享一台 ECS，不等于官方意义上的多租户隔离

OpenClaw 官方安全模型强调：

1. 一个 Gateway 对应一个 trust boundary
2. 对抗性多租户不推荐共享同一个 Gateway
3. 更高强度的隔离应拆到独立 Gateway、独立 OS user、最好独立 host

你们当前是“多个 Gateway 容器共享一台 ECS”。这比“多个 agent 共享一个 Gateway”更强一点，但仍然不是强多租户边界，因为它们仍共享：

1. Docker daemon
2. 宿主机内核
3. 插件发布链路
4. 平台运维权限

如果未来用户之间是对抗性隔离需求，建议拆到独立 ECS。

## 8. 建议的目标配置

### 8.1 远端生产实例建议的 compose 形态

适用于“不直接暴露 OpenClaw UI 端口，只让 `soul-bridge` 回连 Core”的场景。

```yaml
services:
  openclaw-<inst>:
    image: ghcr.io/openclaw/openclaw:2026.2.26
    container_name: openclaw-<inst>
    restart: unless-stopped
    init: true
    env_file:
      - /opt/soulstore/instances/<id>/config/runtime.env
    environment:
      HOME: /home/node
      NODE_ENV: production
      TERM: xterm-256color
    volumes:
      - /opt/soulstore/instances/<id>/state:/home/node/.openclaw
      - /opt/soulstore/instances/<id>/workspace:/home/node/.openclaw/workspace
      - /opt/soulstore/instances/<id>/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
      - /opt/soulstore/plugins/soul-bridge:/app/plugins/soul-bridge:ro
    command: ["node", "openclaw.mjs", "gateway", "--bind", "loopback", "--port", "18789"]
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cpus: 2.0
    mem_limit: 2g
    memswap_limit: 2g
    pids_limit: 512
    stop_grace_period: 30s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

说明：

1. 这里不需要 `ports:`
2. 这里不需要 `bind=lan`
3. 这里不建议继续默认加入共享业务网络

### 8.2 本地开发 compose 建议

如果仍需从宿主机浏览器直接访问容器内 Gateway：

```yaml
ports:
  - "127.0.0.1:${OPENCLAW_GATEWAY_PORT:-18789}:18789"
command:
  - node
  - openclaw.mjs
  - gateway
  - --bind
  - lan
  - --port
  - "18789"
```

这里 `lan` 是合理的，因为 Docker 发布端口时，容器内进程需要监听容器网络接口，而不仅是容器 loopback。

### 8.3 建议的 `openclaw.json` 形态

```json5
{
  models: {
    mode: "merge",
    providers: {
      google: {
        apiKey: "${GOOGLE_API_KEY}",
        baseUrl: "https://generativelanguage.googleapis.com/v1beta",
        models: [
          { id: "gemini-2.5-flash", name: "gemini-2.5-flash" }
        ]
      }
    }
  },
  agents: {
    defaults: {
      model: { primary: "google/gemini-2.5-flash" },
      workspace: "/home/node/.openclaw/workspace",
      compaction: { mode: "safeguard" },
      maxConcurrent: 2,
      subagents: { maxConcurrent: 4 }
    },
    list: [
      {
        id: "main",
        default: true,
        subagents: { allowAgents: ["*"] }
      }
    ]
  },
  gateway: {
    port: 18789,
    mode: "local",
    bind: "loopback",
    auth: {
      mode: "token",
      token: "${OPENCLAW_GATEWAY_TOKEN}"
    },
    reload: {
      mode: "off",
      debounceMs: 300
    }
  },
  plugins: {
    allow: ["soul-bridge"],
    load: {
      paths: ["/app/plugins/soul-bridge"]
    },
    entries: {
      "soul-bridge": {
        config: {
          bridge: {
            url: "${CORE_BRIDGE_WS_URL}",
            token: "${BRIDGE_TOKEN}",
            userId: "${INSTANCE_ID}"
          },
          gateway: {
            url: "ws://127.0.0.1:18789",
            token: "${OPENCLAW_GATEWAY_TOKEN}",
            clientId: "bridge-${INSTANCE_ID}"
          },
          retry: {
            baseMs: 1000,
            maxMs: 30000,
            maxAttempts: 0
          }
        }
      }
    }
  },
  commands: {
    native: "auto",
    nativeSkills: "auto"
  }
}
```

如果某个实例确实要通过域名暴露 Control UI，再额外补：

```json5
controlUi: {
  allowedOrigins: ["https://openclaw.example.com"]
}
```

不要优先使用 `dangerouslyAllowHostHeaderOriginFallback`。

## 9. 推荐落地顺序

### 第一阶段：不改架构，只补齐基线

1. `openclaw.json` / `runtime.env` 改为 env 占位 + 600/700 权限
2. 远端实例默认改 `bind=loopback`
3. 本地开发端口改成 `127.0.0.1:...`
4. 取消默认 `dangerouslyAllowHostHeaderOriginFallback`
5. service-level 资源限制、`init: true`、日志轮转补齐
6. 默认镜像从 `latest` 改成版本 tag / digest

### 第二阶段：把“配置同步”升级为“配置生效”

1. 在线实例优先尝试 `config.patch` / `config.apply`
2. 失败时退回“同步文件 + restart”
3. UI 明确区分“已同步到磁盘”和“已生效”

### 第三阶段：按产品边界评估架构

1. 如果目标是“每个用户/实例强隔离”，继续 per-instance Gateway，但尽量一实例一 compose/project
2. 如果目标是“同一 trust boundary 下多个 agent”，评估单 Gateway 多 agent
3. 如果目标是“强多租户隔离”，拆分到独立 ECS

## 10. 参考资料

### 仓库内代码

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/api/shells.py`
3. `openclaw-local/docker-compose.yml`
4. `openclaw-local/openclaw.json.template`

### OpenClaw 官方文档

1. Docker（可选）  
   https://docs.openclaw.ai/install/docker
2. Configuration  
   https://docs.openclaw.ai/gateway/configuration
3. Configuration Reference  
   https://docs.openclaw.ai/gateway/configuration-reference
4. Security  
   https://docs.openclaw.ai/gateway/security
5. Sandboxing  
   https://docs.openclaw.ai/gateway/sandboxing
6. Multiple Gateways  
   https://docs.openclaw.ai/gateway/multiple-gateways
7. Network model  
   https://docs.openclaw.ai/gateway/network-model
8. Hetzner（Docker VPS Guide）  
   https://docs.openclaw.ai/install/hetzner
9. Plugins  
   https://docs.openclaw.ai/tools/plugin


# 将宿主机上的 OpenClaw 注册为 SoulStore 本地手动实例

本文档对应当前仓库已经验证通过的链路：

1. Core 中先创建一个 `source=local_manual` 的 OpenClaw 实例
2. 宿主机上的 `soul-agent` 使用 `attach + sync --daemon` 认领实例并同步 Soul
3. 宿主机上的 `openclaw` 从 `~/.openclaw/openclaw.json` 加载 `soul-bridge-plugin`
4. 不启 `soul-agent serve`，不使用文件服务，不要求 Core 反向访问本机

本文档适用的运行方式是：

- `openclaw` 通过 `npm` 全局安装，直接运行在宿主机
- OpenClaw 工作目录在 `~/.openclaw`
- 实际 workspace 路径是 `~/.openclaw/workspace`

## 一、前提

确保以下条件成立：

1. 本地 `soulstore-core` 已运行，例如 `http://127.0.0.1:8000`
2. 目标 Soul 已绑定到真实用户
3. 你本机已经存在可用的 `~/.openclaw/openclaw.json`
4. `soul-bridge-plugin` 已经编译
5. `soul-agent` 可访问当前 Core

建议额外确认：

```bash
which openclaw
openclaw --help
```

如果命令输出里提示：

- `Config was last written by a newer OpenClaw`

说明你本机全局 `openclaw` 版本低于当前配置文件写入版本。链路不一定立刻失败，但如果后面启动或解析配置异常，应先升级全局 `openclaw`。

## 二、在 Core 中创建本地手动实例

优先使用 `soul-ui`：

1. 打开 OpenClaw 创建页
2. 选择“本地手动”
3. 填写实例名称
4. 绑定目标 Soul
5. 创建成功后进入实例详情页

你最终需要拿到 3 个值：

- `INSTANCE_ID`
- `SOUL_ID`
- `BRIDGE_TOKEN`

如果你要直接走 API，也可以这样创建：

```bash
CORE=http://127.0.0.1:8000

TOKEN=$(
  curl -s "$CORE/api/v1/auth/login" \
    -H 'Content-Type: application/json' \
    -d '{"username":"admin","password":"admin123"}' \
  | jq -r '.access_token'
)

CREATE_RESP=$(
  curl -s -X POST "$CORE/api/v1/shells/openclaw" \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' \
    -d "{
      \"name\": \"my-local-openclaw\",
      \"source\": \"local_manual\",
      \"soul_id\": \"<SOUL_ID>\"
    }"
)

INSTANCE_ID=$(echo "$CREATE_RESP" | jq -r '.id')
BRIDGE_TOKEN=$(echo "$CREATE_RESP" | jq -r '.bridge_token')

echo "$INSTANCE_ID"
echo "$BRIDGE_TOKEN"
```

创建完成后，这条实例应满足：

1. `source=local_manual`
2. `ecs_id=null`
3. `chat_ready=false`
4. `chat_ready_blockers` 至少包含 `bridge_offline`

## 三、准备宿主机 OpenClaw 目录

先备份当前配置：

```bash
cp ~/.openclaw/openclaw.json ~/.openclaw/openclaw.json.bak.$(date +%Y%m%d%H%M%S)
```

宿主机场景下，真正需要同步 Soul 的路径通常不是 `~/.openclaw` 根目录，而是：

```bash
~/.openclaw/workspace
```

后续 `soul-agent sync --path` 要对准这个目录。

## 四、编译并挂载 soul-bridge-plugin

先编译插件：

```bash
cd /Users/damon/works2/soul-store/soul-bridge-plugin
npm install
npm run build
```

然后给宿主机创建一个稳定的插件入口：

```bash
mkdir -p ~/.openclaw/plugins
ln -sfn /Users/damon/works2/soul-store/soul-bridge-plugin/dist ~/.openclaw/plugins/soul-bridge
```

这样做有两个目的：

1. `openclaw.json` 不需要直接引用仓库里的 `dist` 目录
2. 避免插件扫描时出现不必要的路径歧义

## 五、修改 `~/.openclaw/openclaw.json`

宿主机场景下，推荐最小配置如下。把占位符替换成你的真实值：

```json
{
  "gateway": {
    "port": 18789,
    "mode": "local",
    "bind": "loopback",
    "auth": {
      "mode": "token",
      "token": "<OPENCLAW_GATEWAY_TOKEN>"
    }
  },
  "plugins": {
    "allow": [
      "soul-bridge"
    ],
    "load": {
      "paths": [
        "/Users/<you>/.openclaw/plugins/soul-bridge"
      ]
    },
    "entries": {
      "soul-bridge": {
        "config": {
          "bridge": {
            "url": "ws://127.0.0.1:8000/api/v1/bridge/ws",
            "token": "<BRIDGE_TOKEN>",
            "userId": "<INSTANCE_ID>"
          },
          "gateway": {
            "url": "ws://127.0.0.1:18789",
            "token": "<OPENCLAW_GATEWAY_TOKEN>",
            "clientId": "bridge-local-host"
          },
          "retry": {
            "baseMs": 1000,
            "maxMs": 30000,
            "maxAttempts": 0
          }
        }
      }
    }
  }
}
```

注意：

1. `plugins.allow` 必须显式包含 `soul-bridge`
2. `plugins.load.paths` 建议指向 `~/.openclaw/plugins/soul-bridge`
3. `bridge.token` 使用 Core 返回的 `bridge_token`
4. `bridge.userId` 实际填的是 `instance_id`
5. `gateway.token` 使用你本机 OpenClaw Gateway 自己的 token，不是 Core 的 token
6. 本场景不需要配置任何 `soul-agent serve` 地址

如果你想通过命令行直接打补丁，可以用下面的方式：

```bash
INSTANCE_ID="<instance-id>"
BRIDGE_TOKEN="<bridge-token>"
PLUGIN_PATH="$HOME/.openclaw/plugins/soul-bridge"
GATEWAY_TOKEN="$(jq -r '.gateway.auth.token' ~/.openclaw/openclaw.json)"

jq \
  --arg pluginPath "$PLUGIN_PATH" \
  --arg bridgeUrl "ws://127.0.0.1:8000/api/v1/bridge/ws" \
  --arg bridgeToken "$BRIDGE_TOKEN" \
  --arg instanceId "$INSTANCE_ID" \
  --arg gatewayToken "$GATEWAY_TOKEN" \
  '
  .plugins.allow = ["soul-bridge"] |
  .plugins.load.paths = [$pluginPath] |
  .plugins.entries["soul-bridge"].config.bridge = {
    "url": $bridgeUrl,
    "token": $bridgeToken,
    "userId": $instanceId
  } |
  .plugins.entries["soul-bridge"].config.gateway = {
    "url": "ws://127.0.0.1:18789",
    "token": $gatewayToken,
    "clientId": "bridge-local-host"
  } |
  .plugins.entries["soul-bridge"].config.retry = {
    "baseMs": 1000,
    "maxMs": 30000,
    "maxAttempts": 0
  }
  ' \
  ~/.openclaw/openclaw.json > /tmp/openclaw.json && mv /tmp/openclaw.json ~/.openclaw/openclaw.json
```

## 六、使用 soul-agent 认领实例并同步 Soul

建议先使用独立的 `SOUL_AGENT_HOME`，避免污染已有环境：

```bash
export SOUL_AGENT_HOME=~/.soul-agent
cd /Users/damon/works2/soul-store/soul-agent
uv sync
```

### 1. 登录

```bash
uv run soul-agent login \
  --server http://127.0.0.1:8000 \
  --username admin \
  --password admin123
```

### 2. attach 到既有实例

```bash
uv run soul-agent attach \
  --instance-id "$INSTANCE_ID" \
  --name "$(hostname)"
```

`attach` 会：

1. 校验实例必须是 `local_manual`
2. 把本机平台、网络和能力信息回写给 Core
3. 在本地缓存 attached `instance_id`
4. 打印该实例绑定的 `soul_id`

### 3. 启动 sync-only 守护进程

```bash
uv run soul-agent sync \
  --daemon \
  --soul-id "$SOUL_ID" \
  --instance-id "$INSTANCE_ID" \
  --path ~/.openclaw/workspace \
  --interval 5
```

说明：

1. `--path` 要对准 `~/.openclaw/workspace`
2. 不要写成 `~/.openclaw`
3. 不需要执行 `soul-agent serve`
4. `sync --daemon` 会持续上报 heartbeat，用于满足聊天 ready 条件

## 七、启动宿主机 OpenClaw Gateway

宿主机版 OpenClaw 直接启动即可：

```bash
openclaw gateway --bind loopback --port 18789 --force
```

如果端口已被别的 OpenClaw 进程占用，先停掉旧进程，避免两个 runtime 争抢同一个 Gateway 端口。

## 八、验证链路是否就绪

### 1. 验证 bridge 已连接

```bash
curl -s \
  -H "Authorization: Bearer $TOKEN" \
  "$CORE/api/v1/bridge/connections/$INSTANCE_ID" \
  | jq
```

预期应看到：

```json
{
  "instance_id": "...",
  "connected": true
}
```

### 2. 验证实例进入聊天 ready

```bash
curl -s \
  -H "Authorization: Bearer $TOKEN" \
  "$CORE/api/v1/shells/openclaw/$INSTANCE_ID" \
  | jq '{source, bridge_connected, chat_ready, chat_ready_blockers, soul_agent_status, soul_agent_last_sync}'
```

预期应看到：

```json
{
  "source": "local_manual",
  "bridge_connected": true,
  "chat_ready": true,
  "chat_ready_blockers": [],
  "soul_agent_status": "online",
  "soul_agent_last_sync": "..."
}
```

### 3. 直接发聊天 smoke

```bash
curl -s -X POST "$CORE/api/v1/chat/send" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{
    \"instance_id\": \"$INSTANCE_ID\",
    \"session_key\": \"local-manual-smoke\",
    \"message\": \"Reply with exactly OK.\"
  }" \
  | jq
```

再拉消息：

```bash
curl -sG "$CORE/api/v1/chat/messages" \
  -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "instance_id=$INSTANCE_ID" \
  --data-urlencode "session_key=local-manual-smoke" \
  | jq 'map({role, content})'
```

如果链路正常，你会看到 assistant 回复 `OK`。

## 九、常见问题

### 1. `chat_ready=false`，并且 blockers 含 `soul_agent_offline`

通常说明：

1. `sync --daemon` 没启动
2. `sync --daemon` 没带 `--instance-id`
3. `soul-agent` 登录到了错误的 Core

### 2. `chat_ready=false`，并且 blockers 含 `soul_not_synced`

通常说明：

1. `sync --daemon` 还没完成第一次拉取
2. `--path` 指向错了，没有对准实际 workspace
3. attach 过的实例和当前同步的 `instance_id` 不是同一个

### 3. `chat_ready=false`，并且 blockers 含 `bridge_offline`

通常说明：

1. OpenClaw 没按最新 `openclaw.json` 重启
2. `soul-bridge-plugin` 没加载成功
3. `bridge_token` 或 `instance_id` 填错
4. Gateway 端口 `18789` 被别的进程占用

### 4. `openclaw --help` 报配置由更高版本写入

说明当前 CLI 版本落后于配置文件写入版本。先升级全局 `openclaw`，再继续排查运行时问题。

### 5. `/chat/send` 返回数据库列缺失，例如 `chat_sessions.model does not exist`

说明本地 Core 数据库没升级到当前代码所需的 Alembic 版本：

```bash
cd /Users/damon/works2/soul-store/soulstore-core
uv run alembic upgrade head
```

## 十、最小命令清单

```bash
# 1. 编译插件
cd /Users/damon/works2/soul-store/soul-bridge-plugin
npm install
npm run build

# 2. 建立宿主机插件入口
mkdir -p ~/.openclaw/plugins
ln -sfn /Users/damon/works2/soul-store/soul-bridge-plugin/dist ~/.openclaw/plugins/soul-bridge

# 3. soul-agent 登录 + attach + sync
export SOUL_AGENT_HOME=~/.soul-agent
cd /Users/damon/works2/soul-store/soul-agent
uv sync
uv run soul-agent login --server http://127.0.0.1:8000 --username admin --password admin123
uv run soul-agent attach --instance-id "$INSTANCE_ID" --name "$(hostname)"
uv run soul-agent sync --daemon --soul-id "$SOUL_ID" --instance-id "$INSTANCE_ID" --path ~/.openclaw/workspace --interval 5

# 4. 启动宿主机 OpenClaw Gateway
openclaw gateway --bind loopback --port 18789 --force
```

完成后，这条 `local_manual` 实例就是 SoulStore 中一条正式可聊天的 OpenClaw shell。

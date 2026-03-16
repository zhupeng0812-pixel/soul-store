# ISS-008：soul-bridge 未实现 `connect.challenge` / device auth，导致 Gateway 连接表面成功但 `chat.send` 缺少 `operator.write`

> 状态：**已修复（本地，未发布）**
> 发现日期：2026-03-13
> 修复日期：2026-03-13
> 影响范围：OpenClaw 本地/远端实例通过 `soul-bridge-plugin` 与本地 Gateway 通信的所有写操作
> 关联模块：`soul-bridge-plugin`

---

## 一、问题描述

OpenClaw 实例启动后，Bridge 与 Core 看起来都能连通：

1. `soul-bridge` 能连上 Core 的 `/api/v1/bridge/ws`
2. 插件也能连上容器内 Gateway `ws://127.0.0.1:18789`
3. 实例 `bridge_connected=true`

但真正发送聊天请求时，Gateway 持续返回：

```text
INVALID_REQUEST errorMessage=missing scope: operator.write
```

表现上是“连接成功但没有写权限”，导致：

1. `/api/v1/chat/send` 失败
2. OpenClaw 容器日志中持续出现 `chat.send` / `send` 被拒绝
3. Bridge 只能建立连接，无法承担真实交互流量

---

## 二、复现条件

以下组合下可稳定复现：

1. 使用当前仓库中的 `soul-bridge-plugin`
2. OpenClaw Gateway 已升级到当前协议版本
3. 插件仍按旧逻辑只发送静态 `connect` 帧：
   - 只带 `auth.token`
   - 不处理 `connect.challenge`
   - 不发送 `device.id/publicKey/signature/nonce`
   - 不持久化 `deviceToken`

这时即使实例在线，也会在发送消息时被 Gateway 拒绝。

---

## 三、根因分析

根因不是模型配置、不是 Core bridge token，也不是单纯少写了 scope 字段，而是插件协议实现已经落后于 OpenClaw 当前 Gateway 握手模型。

### 3.1 旧插件仍停留在“静态 token connect”模型

旧实现中，Gateway 侧连接只做了：

1. socket open 后立即发送 `connect`
2. 帧里带 `auth.token`
3. 声明 `role/scopes`

但没有实现当前 Gateway 必需的设备鉴权链路。

### 3.2 当前 Gateway 要求 `connect.challenge + device auth`

本次对照 OpenClaw 容器内运行时代码和官方文档确认，当前 Gateway 协议要求：

1. 先由服务端下发 `connect.challenge`
2. 客户端在 `connect` 中带：
   - `device.id`
   - `device.publicKey`
   - `device.signature`
   - `device.signedAt`
   - `device.nonce`
3. 签名内容绑定：
   - device id
   - client id / mode
   - role / scopes
   - 当前 auth token
   - challenge nonce
4. Gateway 在 `hello-ok.auth.deviceToken` 中返回设备 token，供后续复用

旧插件缺失整条链路，因此 Gateway 不会把这条连接视为“已完成当前协议认证的 operator device”。

### 3.3 只补 `operator.write` scope 仍然无效

本次联调里已经验证过：

1. 仅把插件声明 scope 从 `operator.admin` 改成 `operator.read/write/admin`
2. 甚至把实例设备 token 轮换成包含 `operator.write`
3. `chat.send` 仍然继续报 `missing scope: operator.write`

这说明问题不在“scope 文本缺失”，而在“当前连接没有完成官方 device auth 握手，因此没有被授予对应有效权限”。

### 3.4 部署侧自定义 `clientId` 也与新协议不兼容

现有部署配置里给插件注入的是实例级 `clientId`，形如：

```text
bridge-ab7b3b0c
```

但当前 Gateway 对 `client.id` 做了 schema 限制，只接受官方枚举值，例如：

1. `cli`
2. `gateway-client`
3. `openclaw-control-ui`

因此即使补了 challenge/device auth，如果仍直接使用自定义 `clientId`，连接也会被 schema 校验拒绝。

---

## 四、修复方案

本次修复把 `soul-bridge-plugin` 的 Gateway 客户端升级为最小可用的当前协议实现。

### 4.1 新增设备身份与 token 持久化

新增：

1. `src/device-auth.ts`

实现内容：

1. 生成或加载 `identity/device.json`
2. 读取与写入 `identity/device-auth.json`
3. Ed25519 签名
4. `deviceToken` 的本地持久化与清理

### 4.2 新增 challenge-aware Gateway 客户端

新增：

1. `src/gateway-ws-client.ts`

实现内容：

1. socket open 后先等待 `connect.challenge`
2. challenge 超时则主动断开并重连
3. 收到 nonce 后构造带 `device` 的 `connect` 请求
4. 仅在 `connect ok` 后才标记连接 ready
5. 从 `hello-ok.auth.deviceToken` 持久化设备 token
6. 对 `AUTH_TOKEN_MISMATCH` 支持使用已存储 device token 自动重试

### 4.3 BridgeService 改为使用新的 Gateway 客户端

`src/bridge-service.ts`

1. Gateway 连接不再复用通用 `WsClient`
2. 改为使用新的 `GatewayWsClient`
3. 只有在 Gateway 真正完成认证后，才允许把 Core 请求转发到本地 Gateway

### 4.4 非法自定义 `clientId` 自动收敛

由于现有部署侧仍会传实例级自定义 `clientId`，本次先在插件内做兼容：

1. 若 `clientId` 属于 Gateway 允许的官方枚举，则原样使用
2. 若是自定义值，例如 `bridge-ab7b3b0c`
3. 自动回退为 `gateway-client`

这样可以在不先改部署侧的前提下，让现有实例直接恢复可用。

---

## 五、修改文件

本次本地改动涉及：

1. `soul-bridge-plugin/src/bridge-service.ts`
2. `soul-bridge-plugin/src/device-auth.ts`
3. `soul-bridge-plugin/src/gateway-ws-client.ts`

---

## 六、验证结果

本次在本地使用实例 `ab7b3b0c-5f1c-4c37-ba22-7d7ee8cc55bc` 完成了完整联调。

### 6.1 构建验证

执行：

```bash
cd soul-bridge-plugin
npm run build
```

结果：通过。

### 6.2 握手验证

重启本地实例容器后，OpenClaw 容器日志出现：

```text
[gateway-1] socket open ..., waiting for connect.challenge
gateway connect authenticated
connected: ws://127.0.0.1:18789
```

说明插件已经不再是“socket open 即视为连接成功”，而是真正完成了 Gateway 认证。

### 6.3 端到端聊天验证

本地调用：

```bash
POST /api/v1/chat/send
```

返回：

```json
{"message_id":"258d8066-0a0b-4ec6-9665-8d5f70603954","session_key":"bridge-fix-smoke"}
```

随后查询同一会话消息历史，得到：

```json
[
  {"role":"user","content":"Reply with exactly OK."},
  {"role":"assistant","content":"OK"}
]
```

同时容器日志显示：

```text
[gw->bridge] forwarding res id=chat-d8e1bb07 ok=true
[gw->bridge] forwarding event=chat
```

并且未再出现：

```text
missing scope: operator.write
```

---

## 七、上线注意事项

1. 这次修复只在本地完成，服务器尚未替换插件产物
2. 生产生效需要同步新的 `soul-bridge-plugin/dist`
3. 已运行实例需要重启或重部署，才能让插件重新走一次新的 Gateway 握手
4. 现阶段插件内部已兼容部署侧的自定义 `clientId`，但更长期仍建议后续把部署配置统一收敛到官方允许的 client id 语义

---

## 八、结论

这次问题的本质不是“缺一个 scope”，而是 `soul-bridge-plugin` 仍按旧协议连接当前 OpenClaw Gateway。

修复后，插件已经补齐：

1. `connect.challenge`
2. `device auth`
3. `deviceToken` 持久化
4. 合法 `clientId` 兼容

本地端到端验证已证明：

1. Bridge 可正常建立已认证连接
2. `chat.send` 可成功转发
3. assistant 回复可以正常回流到 Core

---

*Issue 记录时间：2026-03-13*

# Bridge Plugin

一个简化版的 OpenClaw 桥接插件，实现远程桥接服务与本地 OpenClaw Gateway 的双向连接。

## 架构

```
┌─────────────────┐      WS      ┌─────────────┐      WS      ┌─────────────────┐
│  远程桥接服务    │◄────────────►│ bridge-plugin│◄────────────►│ OpenClaw Gateway│
│ (你的消息服务)   │              │  插件        │              │ (本地 18789)    │
└─────────────────┘              └─────────────┘              └─────────────────┘
```

## 功能特性

- **双向消息转发**：自动将远程服务的消息转发到本地 Gateway，反之亦然
- **自动重连**：指数退避重连策略
- **心跳保活**：15秒 ping，60秒超时检测
- **认证支持**：支持 token 认证

## 安装

```bash
cd bridge-plugin
npm install
npm run build
```

## 配置

在 `~/.openclaw/openclaw.json` 中添加：

```json
{
  "plugins": {
    "entries": {
      "bridge-plugin": {
        "path": "/root/.openclaw/workspace/bridge-plugin",
        "config": {
          "bridge": {
            "url": "wss://your-bridge-service.com/ws",
            "token": "your-bridge-token",
            "userId": "your-user-id"
          },
          "gateway": {
            "url": "ws://127.0.0.1:18789",
            "token": "your-gateway-token",
            "clientId": "bridge-connector-1"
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

## 核心组件

### 1. WsClient (`src/ws-client.ts`)

通用的 WebSocket 客户端，处理：
- 连接建立和断开
- 自动重连（指数退避）
- 心跳保活（ping/pong）
- 认证头

### 2. BridgeService (`src/bridge-service.ts`)

桥接服务核心，维护两个 WebSocket 连接：
- `bridgeClient`: 连接远程桥接服务
- `gatewayClient`: 连接本地 OpenClaw Gateway

消息流向：
```
远程服务 ──► bridgeClient ──► gatewayClient ──► 本地 Gateway
远程服务 ◄── bridgeClient ◄── gatewayClient ◄── 本地 Gateway
```

### 3. Plugin Entry (`src/index.ts`)

OpenClaw 插件入口，负责：
- 配置解析和验证
- 服务注册
- 生命周期管理

## 协议帧格式

### 连接帧

```json
{
  "type": "req",
  "id": "connect",
  "method": "connect",
  "params": {
    "client": {
      "id": "im:user_xxx",
      "version": "1.0.0",
      "platform": "linux",
      "mode": "backend"
    },
    "role": "operator",
    "scopes": ["operator.read", "operator.write"],
    "auth": { "token": "..." }
  }
}
```

### 消息帧

```json
{
  "type": "req",
  "id": "uuid",
  "method": "agent",
  "params": { ... }
}
```

## 与 kimi-claw 的对比

| 特性 | kimi-claw | bridge-plugin (简化版) |
|------|-----------|------------------------|
| 代码量 | ~3000+ 行 | ~600 行 |
| 模式 | bridge + acp | bridge only |
| 终端功能 | 完整 shell | 无 |
| 文件上传 | 支持 | 无 |
| 可观测性 | 详细日志 | 基础日志 |
| 重连策略 | 指数退避 + 通知 | 指数退避 |
| 协议版本 | 多版本兼容 | 单版本 |

## License

MIT

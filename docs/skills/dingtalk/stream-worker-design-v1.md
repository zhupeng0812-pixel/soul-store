# DingTalk Gateway Stream Worker Design V1

## 1. Goal

在保持三层结构不变的前提下，为 `services/dingtalk-gateway` 增加 Stream 入站能力，使钉钉机器人消息与应用事件可以通过 Stream 模式进入现有 gateway 的 store 与内部 API。

## 2. Boundary

`stream worker` 不是新的产品层，而是 `DingTalk gateway service` 的第二个 ingress 进程。

- `gateway api`：继续负责内部 API、主动发送、reply、ops、健康检查
- `stream worker`：负责注册连接凭证、建立 WebSocket 长连、接收 Stream 消息、写入 `GatewayStore`

## 3. Protocol Scope

首版仅实现这些消息类型：

- `CALLBACK` / topic `/v1.0/im/bot/messages/get`
- `EVENT` / topic `*`
- `SYSTEM` / topic `ping`
- `SYSTEM` / topic `disconnect`

ACK 策略：

- 机器人消息：`{"response": null}`
- 事件推送：`{"status":"SUCCESS","message":"success"}`
- ping：回传原始 `opaque`
- disconnect：不回复，等待断连后重建连接

## 4. Code Shape

新增模块建议：

- `app/ingest.py`
  - 统一封装消息/事件入箱逻辑
- `app/stream_worker.py`
  - Stream 长连客户端与主循环
- `tests/test_stream_worker.py`
  - Stream 帧处理与 ACK 单测

复用现有模块：

- `app/config.py`
- `app/normalizer.py`
- `app/store.py`
- `app/main.py`

## 5. Deployment Shape

vertex 服务器上的 compose 从单服务扩成双服务：

- `dingtalk-gateway-api`
- `dingtalk-gateway-stream`

两者共享：

- 同一个 `.env`
- 同一个 `/opt/dingtalk-gateway/app`
- 同一个 SQLite 文件

## 6. Non-Goals

本版不做：

- 卡片回调 Stream
- 文档与日程执行面
- 多 worker 负载均衡
- 完整的 Stream SDK 封装层

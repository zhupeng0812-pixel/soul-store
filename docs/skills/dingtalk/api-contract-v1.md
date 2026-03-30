# DingTalk Skill API Contract V1

## Scope

当前契约只覆盖仍保留的 gateway 能力：

- 回调接收
- 事件入箱
- 内部事件查询/ack/replay
- 最小消息发送与 reply
- Stream mode 接入

自研的 docs / cool-app / workbook 契约已移除，不再作为当前实现的一部分。

## Public API

- `GET /healthz`
- `POST /api/v1/dingtalk/callbacks/messages`
- `POST /api/v1/dingtalk/callbacks/events`

## Internal API

- `GET /api/v1/internal/events`
- `GET /api/v1/internal/events/{event_id}`
- `POST /api/v1/internal/events/{event_id}/ack`
- `POST /api/v1/internal/events/{event_id}/replay`
- `GET /api/v1/internal/dingtalk/verify-config`
- `GET /api/v1/internal/messages/{message_id}/context`
- `POST /api/v1/internal/messages/send`
- `POST /api/v1/internal/messages/reply`

## Shared Headers

所有内部 API 统一要求：

- `Authorization: Bearer <gateway internal token>`
- `X-Request-Id: <optional trace id>`

## Shared Response Shape

成功响应示例：

```json
{
  "ok": true,
  "data": {
    "id": "evt_01"
  }
}
```

失败响应示例：

```json
{
  "ok": false,
  "error": {
    "code": "event_not_found",
    "message": "event was not found"
  }
}
```

## Event Status Model

- `received`
- `dispatched`
- `acknowledged`
- `failed`
- `dead_letter`

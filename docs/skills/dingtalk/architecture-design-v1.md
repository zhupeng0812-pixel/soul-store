# DingTalk Skill Architecture Design V1

## 1. Goal

为 OpenClaw 提供一个仅面向单企业内部使用的 DingTalk 接入方案，采用 `skill + DingTalk gateway service + 钉钉应用/机器人配置` 三层结构，满足以下约束：

- 以需求落地为先，旧 skill 可复用则复用，不合适则移除
- 首版目标覆盖消息、事件、文档、日程四类能力，但允许分阶段开发
- 每个 skill 独立建目录，代码放在 `skills/{{skillName}}`
- 每个 skill 文档独立建目录，放在 `docs/skills/{{skillName}}`
- Gateway service 必须独立部署，不嵌入 `soulstore-core`

## 2. Why Three Layers

### 2.1 Skill 不适合承接回调基础设施

OpenClaw runtime skill 更适合封装：

- 工作流与意图路由
- 工具调用策略
- 操作约束与安全边界
- 授权升级提示

它不适合直接承接：

- 持续在线 HTTPS / Stream 接入点
- 回调验签或解密
- token 刷新
- 幂等、重放、死信
- 钉钉事件格式兼容

这些职责统一放在 Gateway service。

### 2.2 Gateway service 的职责边界

Gateway service 是唯一直接面向钉钉开放平台的常驻服务，负责：

- 接收机器人消息与各类事件推送
- 统一归一化外部回调
- 处理鉴权、刷新、授权升级状态
- 去重、幂等、重试、死信
- 审计与可观测性
- 对 skill 暴露稳定的内部能力面

补充说明：

- 对 `HTTP/Webhook` 模式，gateway 通过 HTTP callback ingress 接收
- 对 `Stream` 模式，gateway 通过独立 `stream worker` 进程接收
- 两种入口统一写入同一个内部事件信封和 store

### 2.3 钉钉应用层的职责边界

钉钉侧优先采用单企业、单应用承载：

- 机器人消息入口
- 事件订阅入口
- 文档能力权限
- 日程能力权限

如果后续发现单应用在权限或配额上不足，可拆成多应用，但不改变 skill 和 gateway 对内契约。

## 3. Target Topology

```text
                    +----------------------------------+
                    | DingTalk Enterprise Internal App |
                    | bot + events + docs + calendar   |
                    +----------------+-----------------+
                                     |
                                     v
                    +--------------------------------------+
                    |      services/dingtalk-gateway       |
                    | http ingress + stream ingress + api  |
                    +-------------------+------------------+
                                     |
                   +-----------------+-----------------+
                   |                 |                 |
                   v                 v                 v
        +----------------+ +----------------+ +----------------+
        | skills/dingtalk| |skills/dingtalk-| |skills/dingtalk-|
        | entry skill    | |docs           | |calendar / ops   |
        +----------------+ +----------------+ +----------------+
```

## 4. Skill Split

### 4.1 `dingtalk`

入口 skill，负责：

- 用户消息交互入口
- 会话态与意图判断
- 调用 docs / calendar / ops 子能力
- 需要时提示用户走授权升级链路
- 将结果转为适合钉钉对话的回执

### 4.2 `dingtalk-docs`

文档与文件能力 skill，负责：

- 获取文件或文件夹信息
- 添加文件或文件夹
- 覆写文档
- 响应文档变更事件的后续工作流

### 4.3 `dingtalk-calendar`

日程能力 skill，负责：

- 创建日程
- 查询与修改日程
- 处理日程变更事件
- 对跨人或高敏感操作执行授权升级

### 4.4 `dingtalk-ops`

治理与运维 skill，负责：

- 查询事件投递与失败原因
- 重放事件
- 查询授权状态
- 查询审计日志
- 观察订阅健康情况

## 5. Internal Contract

### 5.1 Event Envelope

所有钉钉回调统一归一化为一套内部事件信封：

```json
{
  "event_id": "evt_01",
  "event_type": "message.received",
  "source": "message",
  "corp_id": "dingcorp123",
  "app_key": "ding_app_key",
  "tenant_key": "corp:dingcorp123",
  "user_ref": {
    "union_id": "union123",
    "staff_id": "staff123",
    "open_id": "open123"
  },
  "conversation_ref": {
    "chat_id": "cid123",
    "thread_key": "thread123",
    "message_id": "msg123"
  },
  "resource_ref": {
    "resource_type": "message",
    "resource_id": "msg123"
  },
  "occurred_at": "2026-03-25T00:00:00Z",
  "dedupe_key": "message:msg123",
  "trace_id": "trace_123",
  "raw_payload": {},
  "normalized_payload": {}
}
```

### 5.2 Internal Commands

Gateway 对 skill 暴露业务能力命令，而不是原始钉钉 API：

- `send_message`
- `reply_message`
- `get_message_context`
- `request_user_authorization`
- `get_authorization_state`
- `search_document`
- `get_document`
- `patch_document`
- `create_file_or_folder`
- `create_calendar_event`
- `update_calendar_event`
- `get_calendar_event`
- `subscribe_resource`
- `ack_event`
- `query_audit_log`
- `replay_event`

## 6. Identity Model

首版采用混合权限模型：

- 默认优先走应用身份
- 当操作属于高敏感或跨人代办场景时，升级为用户授权
- Gateway service 负责持有授权状态机；skill 只消费状态，不处理 OAuth 细节

高敏感操作示例：

- 覆盖他人拥有的重要文档
- 代他人创建或修改日程
- 读取受限文档内容
- 查询或回放带敏感元数据的审计事件

## 7. Phase Plan

### 7.1 Phase 1

交付消息与事件主链路：

- Gateway service 独立项目骨架
- 回调接入、归一化、去重、审计、重放
- `dingtalk` 与 `dingtalk-ops` skill 最小闭环

### 7.2 Phase 2

交付文档能力：

- `dingtalk-docs` skill
- 文档查询、创建、覆写
- 文档变更事件监听

### 7.3 Phase 3

交付日程能力：

- `dingtalk-calendar` skill
- 创建、更新、查询日程
- 日程变更事件处理
- 授权升级闭环

### 7.4 Phase 4

交付 MCP 兼容层：

- 在 Gateway 上补 MCP facade
- 允许 skill 在不改变业务语义的前提下切换调用面

## 8. Non-Goals For Phase 1

- 不在首版做完整钉钉 API 镜像
- 不在 skill 内直接处理钉钉 webhook
- 不把 gateway service 塞进 `soulstore-core`
- 不要求 phase 1 就完成文档和日程的全量 API 覆盖

## 9. Success Criteria

- 钉钉消息可以稳定通过 HTTP 或 Stream 进入 gateway 并归一化入库
- gateway 能对重复消息进行幂等处理
- `dingtalk` skill 能消费消息上下文并发起回复
- `dingtalk-ops` skill 能查询事件与重放失败记录
- 后续新增 `dingtalk-docs` / `dingtalk-calendar` 时无需破坏现有契约

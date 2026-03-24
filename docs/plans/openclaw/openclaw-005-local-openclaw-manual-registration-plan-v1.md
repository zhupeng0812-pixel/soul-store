# OpenClaw 本地手动注册与 Soul 同步实现计划

**文档编号**：openclaw-005  
**版本**：v1  
**日期**：2026-03-24  
**状态**：执行中

## 一、目标

本次改造要把“用户在本地电脑运行 OpenClaw，并手动接入 SoulStore Core”变成正式能力，而不是依赖占位 ECS 和旁路拼接。

本次只做 P0 闭环：

1. Core 支持创建无 `ecs_id` 的 `local_manual` OpenClaw 实例
2. Core 支持本地运行时认领既有实例并上报基础设备信息
3. `soul-agent` 支持 attach 到既有 `instance_id`，并以 sync-only 方式完成 Soul 首次拉取和后续心跳
4. 聊天入口按“bridge + soul + owner + 首次 sync”做 ready 判定
5. 输出一份可执行的本地接入说明文档

## 二、非目标

本轮不做：

1. 本地 OpenClaw 安装器或 GUI 向导
2. Core 反向访问本机文件系统
3. 本地文件服务能力增强
4. 重新设计 bridge 协议
5. 完整前端管理页重构

## 三、现状问题

当前代码存在四个阻塞点：

1. `POST /api/v1/shells/openclaw` 强制要求 `ecs_id`
2. `soul-agent init` 只会创建 generic shell，不能附着既有 `OpenClawInstance`
3. 聊天入口只校验 `bridge_connected`，没有校验 Soul 首次同步和 owner 完整性
4. 本地场景没有正式“认领实例”接口，只能手工拼接 `instance_id + bridge_token`

## 四、方案总览

### 4.1 Core

Core 增加“本地手动实例”模式，复用 `Shell.source` 存储来源：

1. `source="local_manual"` 表示该实例运行在用户本机
2. 该模式下允许 `ecs_id=null`
3. 创建时要求 `soul_id` 必填
4. `owner_id` 优先解析为 `Soul.owner_id`

Core 同时增加本地认领接口：

1. `POST /api/v1/shells/openclaw/{id}/register-local`
2. 仅允许该实例 owner 或管理员调用
3. 更新实例的 `name`、`hardware`、`network`、`capabilities`、`endpoints`、`health`
4. 标记该实例已完成本地认领，并将状态切到 `connecting`

### 4.2 Ready 判定

新增统一 ready 计算逻辑，至少输出：

1. `chat_ready: bool`
2. `chat_ready_blockers: list[str]`

判定条件：

1. `soul_id` 存在
2. `owner_id` 存在
3. 绑定 Soul 存在且 `Soul.owner_id` 存在
4. `bridge_connected = true`
5. `soul_agent_status = "online"`
6. `soul_agent_last_sync` 存在

`POST /api/v1/chat/send` 在实例未 ready 时返回 `409`，并给出 blockers。

### 4.3 soul-agent

新增 attach/注册能力，不再要求本地先创建 generic shell：

1. `soul-agent attach --instance-id <uuid>`
2. attach 时从 Core 读取实例信息
3. 校验实例必须为 `openclaw` 且 `source=local_manual`
4. 调用 `register-local` 上报本机元数据
5. 在本地缓存保存 `instance_id`

同时补一个 sync-only 常用入口：

1. `soul-agent sync --daemon --instance-id <uuid> --soul-id <uuid>`
2. daemon 模式启用 pull/push/heartbeat
3. 不启动文件服务

`serve` 保持兼容，但文档不再作为本地手动接入主入口。

## 五、接口设计

### 5.1 `OpenClawInstanceCreate`

新增/调整字段：

1. `source: Literal["platform", "local_manual"] = "platform"`
2. `ecs_id` 改为可选

规则：

1. `source="platform"` 时维持现状，仍要求 `ecs_id`
2. `source="local_manual"` 时禁止强依赖 `ecs_id`
3. `source="local_manual"` 时要求 `soul_id` 必填

### 5.2 `POST /api/v1/shells/openclaw/{id}/register-local`

请求体字段：

1. `name`
2. `platform_os`
3. `hardware`
4. `network`
5. `endpoints`
6. `capabilities`
7. `health`

处理逻辑：

1. 校验实例存在
2. 校验实例来源是 `local_manual`
3. 更新基础元数据
4. 若当前状态是 `pending`，则置为 `connecting`
5. 返回最新实例详情

### 5.3 实例响应增强

在 `OpenClawInstanceResponse` 与 `OpenClawInstanceListResponse` 中增加：

1. `chat_ready`
2. `chat_ready_blockers`

## 六、实现拆分

### 阶段 1：计划与测试

1. 新增计划文档
2. 补 Core API 测试
3. 补 sync service 测试
4. 补 soul-agent CLI 测试

### 阶段 2：Core 改造

1. schema 支持 `local_manual`
2. create API 支持无 ECS 创建
3. 增加 `register-local` API
4. 增加 ready 判定 helper
5. chat API 使用 ready 判定阻断未就绪实例

### 阶段 3：soul-agent 改造

1. client 补 `get_openclaw_instance` 与 `register_local_openclaw_instance`
2. CLI 增加 `attach`
3. `sync` 命令支持 `--instance-id`
4. daemon heartbeat 透传 `instance_id`

### 阶段 4：文档与验证

1. 输出本地接入说明文档
2. 跑单测
3. 跑本地 smoke test

## 七、测试计划

### 7.1 Core

新增或修改测试覆盖：

1. 可创建 `source=local_manual` 且无 `ecs_id` 的实例
2. `local_manual` 缺少 `soul_id` 时创建失败
3. `platform` 缺少 `ecs_id` 时创建失败
4. `register-local` 能更新本地设备元数据并切到 `connecting`
5. bridge 已连接但未完成首 sync 时，聊天返回 `409`
6. bridge + sync + owner 条件满足后，聊天才继续下发

### 7.2 soul-agent

新增 CLI 测试覆盖：

1. `attach` 成功写入本地缓存中的 `instance_id`
2. `attach` 会调用 Core 的 `register-local`
3. `sync --daemon --instance-id` 会把 `instance_id` 带入 heartbeat

### 7.3 本地 smoke test

至少验证：

1. Core 创建 `local_manual` 实例
2. 本机 `soul-agent attach`
3. 本机 `soul-agent sync --daemon`
4. 本机 OpenClaw + `soul-bridge-plugin` 连上 Core
5. `chat/send` 能收到响应

## 八、风险与取舍

1. 本轮不加数据库迁移，优先复用 `Shell.source` 和现有心跳字段
2. ready 判定中的“首次 Soul 同步成功”先用 `soul_agent_last_sync` 近似表达，不额外加新表字段
3. UI 本轮只消费新增响应字段，不强制做大规模页面改造

## 九、交付物

本轮完成后应产出：

1. Core 代码改造
2. soul-agent 代码改造
3. 自动化测试
4. 一份实现总结报告
5. 一份“将本地电脑注册为 SoulStore OpenClaw shell”的操作说明文档

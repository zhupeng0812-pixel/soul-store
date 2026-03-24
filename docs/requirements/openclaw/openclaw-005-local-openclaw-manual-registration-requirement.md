---
id: openclaw-005
title: Local OpenClaw Manual Registration And Soul Sync Requirement
type: requirement
status: draft
track: openclaw
owner: damon
created: 2026-03-24
updated: 2026-03-24
related_docs:
  - docs/requirements/sec/sec-005-openclaw-create-flow-and-soul-selector-requirement.md
  - docs/requirements/sec/sec-009-personal-center-and-admin-assisted-openclaw-provisioning-requirement.md
  - docs/requirements/openclaw/openclaw-004-chat-runtime-observability-requirement.md
  - soulstore-core/app/api/shells.py
  - soulstore-core/app/api/bridge.py
  - soulstore-core/app/api/chat.py
  - soul-agent/soul_agent/cli.py
  - soul-bridge-plugin/src/index.ts
  - openclaw-local/setup.sh
---

# 本地 OpenClaw 手动注册与 Soul 同步需求说明书

> 版本定位：`Release 1.1.x`
> 文档角色：定义“用户在本地电脑运行 OpenClaw，并接入 SoulStore Core 聊天链路”的正式产品与系统边界
> 适用范围：`soulstore-core`、`soul-agent`、`soul-bridge-plugin`、本地 OpenClaw bootstrap 流程

## 1. 背景

当前仓库里的 OpenClaw 主链路是围绕“平台创建 OpenClawInstance -> 生成 bridge_token -> bridge-plugin 主动连接 Core -> Chat API 按 instance_id 发消息”设计的。

这条链路对远端 ECS 部署是成立的，但对“用户自己的本地电脑运行 OpenClaw”场景存在三个结构性问题：

1. 聊天入口实际消费的是 `OpenClawInstance`，不是 `generic shell`
2. `POST /api/v1/shells/openclaw` 仍要求 `ecs_id`，导致本地场景只能伪造一条占位 ECS
3. `soul-agent init` 只能注册通用 shell，不能把本地运行时直接纳入现有 OpenClaw 实例聊天链路

同时，本地电脑场景还有两个业务前提：

1. 本地 OpenClaw 需要拿到并同步目标 `Soul`，否则本地工作区与 Core 中的 Soul 不一致
2. 该 `Soul` 必须已经绑定到真实用户，实例 `owner_id` 也必须与该用户语义一致，否则普通用户无法稳定进入聊天消费链路

另外，本地电脑通常不具备“被 Core 反向访问”的网络条件，因此：

1. 文件服务不是本场景的 P0 能力
2. `soul-agent serve` 不应再被当作本场景的主入口
3. 真实需要保留的是：
   - `soul-agent` 的 Soul 拉取 / 推送 / 同步能力
   - `soul-bridge-plugin` 的主动连 Core bridge 能力

本需求的目标，是把这条本地运行时链路从“靠假 ECS 和旁路组合出来”改成一条正式、可说明、可验收的产品能力。

## 2. 现状结论

基于当前仓库代码，现状可以归纳为：

1. 聊天接口 `POST /api/v1/chat/send` 首先按 `instance_id` 查 `OpenClawInstance`，然后要求 `bridge_connected=true`；它并不接受“通用 shell id 代理聊天”
2. Core bridge websocket 的插件鉴权逻辑按 `OpenClawInstance.bridge_token` 查实例；也就是说，bridge 连接天然绑定在 OpenClaw 实例模型上
3. `soul-agent init` 创建的是通用 shell 记录，不会自动变成 `OpenClawInstance`
4. `POST /api/v1/shells/openclaw` 当前强制要求 `ecs_id`，本地场景只能先伪造一条 ECS 记录才能创建实例
5. `OpenClawInstance.owner_id` 在现有链路里最好从 `Soul.owner_id` 派生；如果实例没有稳定 owner，普通用户视角下的可见性、聊天权限和 quota 归属都会变脆
6. `soul-agent` 当前主要承担“设备注册 + 文件服务 + Soul 同步”三件事；但本地 OpenClaw 场景真正必须保留的是 Soul 同步，而不是文件服务

因此，本需求不应继续把“本地 OpenClaw 接入”理解成“新增一个 generic shell，然后再想办法把它映射成可聊天实例”，而应直接承认：

**本地电脑场景里的真实主对象，仍然是 `OpenClawInstance`。**

## 3. 目标

本需求必须满足以下目标：

1. 支持平台侧先创建一个“待认领的本地 OpenClaw 实例”，直接获得可用于聊天链路的 `instance_id`
2. 该实例在本地场景下不再要求占位 ECS
3. 本地 OpenClaw 启动后，能直接认领并注册到这个既有 `OpenClawInstance`
4. `soul-agent` 可以在不启动文件服务的前提下完成 Soul 首次拉取与后续同步
5. 只有当 `Soul` 已绑定真实用户、实例 owner 已稳定、bridge 已连接、Soul 已完成首次同步时，实例才进入“可聊天”状态
6. 不破坏现有 ECS 远端部署链路

## 4. 非目标

本文件不覆盖以下内容：

1. 本地 OpenClaw 安装器、桌面安装向导或一键打包
2. Core 直接访问本地电脑文件系统
3. 本地场景下的远程文件管理、上传、下载、Office 协作
4. 用 generic shell 统一抽象所有聊天运行时
5. 重写现有 bridge websocket 协议
6. 完整的本地 Runtime 产品化 UI

## 5. 方案比较与结论

### 方案 A：继续沿用 generic shell + 外挂映射

做法：

1. 本地 `soul-agent init` 先创建 generic shell
2. 再在别处维护 “shell -> openclaw instance” 的映射关系
3. 聊天时做一次额外跳转

问题：

1. 与当前 `chat` 和 `bridge` 的真实模型不一致
2. 会制造两个身份对象：generic shell 和 openclaw instance
3. 需要补大量旁路映射逻辑，长期会更复杂

结论：

**不采用。**

### 方案 B：保留当前模型，但继续伪造本地占位 ECS

做法：

1. 在 Core 里先创建本地 ECS
2. 再创建 OpenClawInstance
3. 本地 runtime 只复用 instance_id 和 bridge_token

问题：

1. ECS 在这个场景里没有真实业务含义
2. 会把“本地电脑运行时”伪装成“平台管理的远端宿主机”
3. 运维、权限、状态展示都容易误导

结论：

**不作为正式方案，只能算过渡期临时绕路。**

### 方案 C：直接支持“本地手动 OpenClawInstance”

做法：

1. 平台先创建一个 `OpenClawInstance`
2. 该实例声明自己是 `local_manual` 或等价模式
3. 不要求 `ecs_id`
4. 本地 OpenClaw 和 `soul-agent` 共同认领该实例

优势：

1. 与当前聊天、bridge、owner、quota 模型一致
2. 不需要再伪造 ECS
3. 能把本地场景的状态显式建模为 OpenClawInstance 生命周期的一部分

结论：

**本需求采用方案 C。**

## 6. 核心产品判断

### 6.1 本地运行时应直接认领 OpenClawInstance，而不是另建 generic shell

本地场景中的“注册到 shell”本质上应解释为：

1. 注册到该 `OpenClawInstance` 对应的 shell 基表记录
2. 更新它的运行时元数据、健康状态和能力声明
3. 让该实例直接进入现有聊天与 bridge 体系

不应再新增第二个壳对象。

### 6.2 Soul 绑定和用户绑定是聊天前置条件，不是可选增强

本地 OpenClaw 如果只连上 bridge，但没有把目标 Soul 拉到本地工作区，聊天虽然“可能能发”，但人格、行为和工具上下文都不可信。

因此本需求要求：

1. 本地手动实例必须绑定 `soul_id`
2. 该 `Soul.owner_id` 必须存在
3. `instance.owner_id` 必须与该 Soul 的 owner 语义一致
4. 首次 Soul 同步成功前，不应把实例视为“聊天已就绪”

### 6.3 文件服务在本场景必须显式降级为可选能力

当前产品里 `soul-agent` 往往同时承担文件服务与 Soul 同步。

但在“本机不可被 Core 访问”的场景下：

1. 文件服务不是失败，而是明确关闭
2. UI 与 API 必须能区分“聊天可用”和“文件能力不可用”
3. `soul-agent` 必须支持 sync-only 运行模式

## 7. 典型场景

### 场景 1：管理员为某个用户准备本地实例

1. 管理员在 Core 中为用户选择一个 Soul
2. 平台创建一条 `local_manual` 的 OpenClawInstance
3. 平台生成并展示 bootstrap 信息
4. 用户拿着这些信息在自己的电脑上启动本地 OpenClaw 和 `soul-agent`

### 场景 2：用户本地首次接入

1. 用户在本地配置 OpenClaw Gateway 与 `soul-bridge-plugin`
2. 用户使用 `soul-agent` 登录 Core，并把目标 Soul 拉到本地工作区
3. 本地 bridge 连上 Core
4. Soul 首次同步成功后，实例进入 ready 状态
5. 用户开始在 Web / Desktop / Mobile 聊天页里使用该实例

### 场景 3：用户离线或本地进程退出

1. bridge 断开
2. Core 将实例标记为离线或未就绪
3. 聊天入口显示不可用
4. 既有实例记录、Soul 绑定、bootstrap 身份继续保留，等待下次重连

## 8. 功能需求

### F1. 平台侧必须支持创建“本地手动实例”

平台必须支持创建一种新的 OpenClaw 实例类型或模式，用于表示：

1. 运行时在用户本地电脑
2. Core 不负责 SSH 部署
3. Core 不要求可访问本地文件服务

最低要求：

1. 创建本地手动实例时，`ecs_id` 不再必填
2. 创建时必须绑定 `soul_id`
3. 创建时必须校验该 Soul 可被当前操作人合法选择
4. 创建完成后必须返回：
   - `instance_id`
   - `bridge_token`
   - Soul 同步所需的最小 bootstrap 信息
5. 创建后默认状态不能直接是 `online` 或 `ready`

### F2. 本地手动实例必须有明确 owner 归属

最低要求：

1. 本地手动实例创建时，`owner_id` 必须优先取 `Soul.owner_id`
2. 如果 Soul 没有 owner，则该实例不能进入 ready 状态
3. 不允许把“没有 owner 的本地手动实例”当成普通用户可消费资源
4. 当实例改绑 Soul 时，owner 归属必须重新计算

### F3. 本地运行时必须支持“认领既有实例”

系统必须提供一条正式的“本地实例认领/注册”链路，而不是要求用户手工拼接多套旁路配置。

最低要求：

1. 本地运行时能基于既有 `instance_id` 完成注册
2. 注册对象就是该 `OpenClawInstance` 对应的 shell 记录
3. 注册时必须允许上报：
   - 设备显示名
   - 平台信息
   - 运行时版本
   - 可用能力
4. 注册时文件服务能力必须允许关闭
5. 注册后平台能看到“本机已认领该实例”的状态

### F4. `soul-agent` 必须支持 sync-only 模式

本需求下，`soul-agent` 的核心职责是 Soul 同步，不是文件服务。

最低要求：

1. `soul-agent` 必须支持附着到既有 `instance_id` 或等价 identity
2. `soul-agent` 必须能在不启动 fileserver 的前提下：
   - 拉取 Soul
   - 建立本地工作区绑定
   - 监听本地修改并推回 Core
3. 首次拉取成功后，必须有机制让 Core 知道该实例的 Soul 已同步完成
4. 若本地只需要聊天，不应强制要求 `serve --port 8081`

### F5. 聊天可用状态必须收敛为明确前置条件

本地手动实例只有在以下条件全部成立时，才应视为“聊天可用”：

1. `OpenClawInstance` 已存在
2. `soul_id` 已绑定
3. `Soul.owner_id` 已存在
4. `instance.owner_id` 已稳定
5. 本地 `soul-agent` 已完成首次 Soul 同步
6. `soul-bridge-plugin` 已成功连接 Core，且 `bridge_connected=true`

要求：

1. 如果缺少其中任一条件，系统必须能展示“为什么当前不可聊天”
2. 不允许把“只连上 bridge 但 Soul 未同步”的实例误标为 ready

### F6. 文件服务必须可选并在 UI 上显式区分

最低要求：

1. 本地手动实例可以声明 `file_management=false`
2. 当文件能力关闭时：
   - 聊天仍然可以可用
   - 远程文件浏览入口必须隐藏或禁用
3. 不允许把“文件能力缺失”误判为“实例整体不可用”

### F7. 平台必须提供 bootstrap 交付物

本需求不要求一键安装器，但平台至少需要有一份正式可交付的 bootstrap 信息。

最低要求：

1. 管理员或用户能获取该实例的最小 bootstrap 配置
2. 交付物至少应包含：
   - `instance_id`
   - `bridge_ws_url`
   - `bridge_token`
   - `soul_id`
   - Soul 同步所需的登录/授权方式
3. 交付物必须能区分：
   - OpenClaw bridge 配置
   - `soul-agent` Soul 同步配置

### F8. 平台必须支持离线与重连状态

最低要求：

1. 当本地 OpenClaw 退出时，实例状态要从 ready 退回 offline 或等价值
2. 当 `soul-agent` 停止同步时，平台要能感知 Soul sync 不再健康
3. 重新启动本地 OpenClaw 与 `soul-agent` 后，不应要求重建实例

## 9. 数据与接口要求

### 9.1 OpenClawInstance 模型要求

系统至少需要支持以下语义：

1. `OpenClawInstance` 允许存在“不绑定 ECS 的本地手动模式”
2. 实例必须能区分：
   - `platform_deployed`
   - `local_manual`
3. 实例必须有“是否已完成本地注册”和“是否已完成首轮 Soul 同步”的状态表达

首版不强制冻结字段名，但语义必须成立。

### 9.2 创建接口要求

创建本地手动实例时，接口至少需要支持：

1. `name`
2. `soul_id`
3. 目标 owner 语义
4. 本地模式标识

并满足：

1. `ecs_id` 在本地模式下可省略
2. 返回结果中包含 bootstrap 所需信息

### 9.3 本地注册接口要求

系统需要一条正式的本地注册或认领接口。

该接口至少应支持：

1. 基于既有 `instance_id` 完成认领
2. 更新 shell 基表中的元数据、health、capabilities、endpoints
3. 显式声明是否启用文件服务
4. 上报本机信息

### 9.4 Soul 同步状态要求

平台必须能区分以下状态：

1. Soul 未绑定
2. Soul 已绑定但未首次同步
3. Soul 首次同步成功
4. Soul 同步中断或落后

这些状态必须能参与实例 ready 判定。

## 10. 对现有模块的改造方向

### 10.1 `soulstore-core`

需要从“OpenClaw 实例必须属于某个 ECS”调整为“OpenClaw 实例可以有多种运行位置”。

重点方向：

1. `POST /api/v1/shells/openclaw` 不再一刀切要求 `ecs_id`
2. 增加本地手动实例的创建与认领语义
3. 把聊天 ready 判定从“bridge_connected”升级为“bridge + Soul + owner + sync”联合判定
4. 列表页、详情页、聊天页需要能读懂本地手动实例状态

### 10.2 `soul-agent`

需要从“默认含文件服务的 sidecar”扩展成“可附着实例的 Soul 同步器”。

重点方向：

1. 支持 sync-only 模式
2. 支持附着到既有 OpenClawInstance
3. 支持把首轮 Soul 同步结果上报 Core
4. 不再要求本场景先执行 generic shell `init`

### 10.3 `soul-bridge-plugin`

bridge 主体可以继续复用现有协议，但 bootstrap 来源和运行时身份说明需要更清晰。

重点方向：

1. 明确 `bridge.userId` 实际承载的是 `instance_id`
2. 让本地手动实例的 bootstrap 交付更可直接消费
3. 保持与现有 Core bridge 鉴权逻辑兼容

### 10.4 UI / DX

重点方向：

1. 管理员需要能创建本地手动实例
2. 用户需要能看到“这个实例是否已经完成本地接入”
3. 当实例只支持聊天、不支持文件时，界面必须清晰表达

## 11. 验收标准

### A1. 无占位 ECS 创建

管理员可以创建一条本地手动 OpenClawInstance，而无需先创建占位 ECS。

### A2. Soul 与 owner 约束成立

该实例未绑定 Soul 或 Soul 没有 owner 时，不能进入聊天 ready 状态。

### A3. 本地注册成立

本地 OpenClaw 启动后，能够基于既有 `instance_id` 和 `bridge_token` 接入 Core，并被平台识别为该实例已在线。

### A4. Soul 首次同步是聊天前置条件

在本地 `soul-agent` 完成首次 Soul 同步前，实例不能被当作 ready 聊天资源；同步完成后进入 ready。

### A5. 文件服务显式可选

本地手动实例在禁用文件服务的情况下，聊天功能仍可正常使用，文件入口不会误报故障。

### A6. 重连不需重建实例

本地 OpenClaw 或 `soul-agent` 重启后，可以继续复用同一实例恢复服务，无需重新创建实例。

## 12. 风险与注意事项

### R1. 不能把“bridge 在线”误当成“实例可用”

如果只看 `bridge_connected`，系统会高估实例可用性。ready 判定必须纳入 Soul sync 和 owner 约束。

### R2. bootstrap 凭证需要明确边界

`bridge_token`、Soul 同步凭证、可能的 API key 都属于 bootstrap 敏感信息，必须考虑一次性展示、轮换和泄露处理。

### R3. 本地长期离线是正常状态，不应被当成部署失败

本地电脑不是平台托管资源，离线、休眠、断网都属于正常运行条件，状态机与告警语义要区别于 ECS 部署失败。

### R4. 改绑 Soul 会影响 owner 与本地工作区语义

本地手动实例一旦改绑 Soul，owner、同步目标和工作区内容都可能变化，需要谨慎设计迁移与提示。

## 13. 最终结论

本地电脑运行 OpenClaw 的正式能力，不应建立在“generic shell + 假 ECS + 旁路映射”上，而应直接建立在：

1. **服务端先创建一个可认领的 `OpenClawInstance`**
2. **本地 OpenClaw 直接认领该实例并连接 Core bridge**
3. **`soul-agent` 以 sync-only 模式完成 Soul 首次拉取与后续同步**
4. **实例只有在 Soul、owner、sync、bridge 四类条件都成立后，才进入聊天 ready**

这条路线与当前代码中的聊天模型、bridge 认证模型和资源归属模型一致，是后续代码改造的推荐主线。

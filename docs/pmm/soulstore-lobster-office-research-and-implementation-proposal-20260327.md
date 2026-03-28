# SoulStore 龙虾办公室方案评估与实现建议

> 日期：`2026-03-27`
> 目标：基于当前 `SoulStore` 架构，评估是否做“龙虾办公室”能力，并给出更优的产品落点与实现路径

## 1. 一句话结论

SoulStore 可以做“龙虾办公室”，但不应该做成一个独立的可爱看板玩具，也不应该复制 `Star-Office-UI` 的 `state.json + 手工 push` 路线。

更好的做法是：

`把它做成 Desktop 优先、Core 兜底、可跳转执行动作的工作区运行态表面。`

也就是说，它的本质不是“像素装饰”，而是：

1. 工作区状态可视化
2. OpenClaw 运行过程可观测
3. 从可视化直接跳转到聊天、文件、运行时、技能、重启、诊断等动作

建议的产品形态不是新产品线，而是：

1. `Desktop Workspace Office`：面向高频用户的单工作区办公室
2. `Fleet Office`：面向管理员/团队负责人的多实例楼层图

## 2. 外部调研的核心结论

本次对比的高相关项目主要有：

1. `ringhyacinth/Star-Office-UI`
2. `vivekchand/clawmetry`
3. `gluk-w/claworc`
4. `cft0808/edict`

### 2.1 每个项目最值得借鉴的点

| 项目 | 核心价值 | 主要实现思路 | 对 SoulStore 的启发 |
| --- | --- | --- | --- |
| `Star-Office-UI` | 把 Agent 当前状态变成有情绪、有空间感的办公室 | Flask + 前端场景；`state.json`、`agents-state.json`、join key、15 秒 push | 视觉表达很强，但状态源过轻，适合个人秀场，不适合平台级真实运行态 |
| `ClawMetry` | OpenClaw 实时观测台 | 直接读 `~/.openclaw` 文件、会话 `jsonl`、gateway websocket | SoulStore 更应该借鉴它的“从真实运行事件推导状态”，而不是只看最终状态 |
| `Claworc` | 多实例编排和统一控制平面 | 以控制平面代理 SSH / VNC / Gateway / Logs | 提醒我们团队视角一定要区分“单办公室”与“实例舰队管理” |
| `Edict` | 流程状态机 + 审计轨迹 + 实时看板 | 任务状态机、文件锁、实时看板、思考/工具过程展示 | SoulStore 如果做办公室，必须把“过程”和“治理”一起带上，而不是只做动效 |

### 2.2 外部调研给出的明确判断

如果只是做一个“可爱页面”，`Star-Office-UI` 路线够快。  
如果要做成 `SoulStore` 的正式能力，必须更接近：

1. `ClawMetry` 的真实遥测思路
2. `Edict` 的状态机与审计思路
3. `Claworc` 的团队/实例管理思路

所以 SoulStore 的办公室，应该是：

`视觉化的 observability + 可执行的 workspace surface`

而不是：

`一个靠手写 state.json 驱动的像素宠物页`

## 3. 当前 SoulStore 已经具备的底座

从现有代码看，SoulStore 其实已经有一套比多数第三方“办公室项目”更强的基础设施，只是还没有被收束成一个统一的办公室能力。

### 3.1 Core 侧已有的状态与治理底座

1. `OpenClawInstance` 已经有 `deploy_status`、`bridge_connected`、`model_name`、`health`、`org_id / owner_id / soul_id` 等平台级字段。
2. `heartbeat_monitor.py` 已经每 30 秒根据 bridge 连接池刷新实例运行状态。
3. `dashboard.py` 已经能汇总实例状态、待关注实例、最近活动、ECS 概览。
4. `graph_service.py` 已经有 `User -> Soul -> Shell -> OpenClaw -> ECS` 的拓扑语义。
5. `bridge_event_handler.py` 已经把运行过程拆成 `chat.status`、`chat.tool`、`chat.reasoning`、`chat.message`、`chat.error` 等实时事件。
6. `sse_manager.py` 已经可以按 `(instance_id, session_key)` 推送会话级实时流。

### 3.2 Desktop 侧已有的工作区承接能力

1. `Desktop` 已经是多工作区工作台，不是单纯聊天壳。
2. `DesktopWorkspaceViewState` 已经有工作区级视图状态持久化能力。
3. `DesktopRemoteWorkspaceSummary` 已经有 `bridgeConnected / deployStatus / modelName / ownerId / orgId` 摘要模型。
4. `cloud-manager.mjs` 已经能做远程工作区列表、远程聊天会话拉取、SSE 流消费、远程文件操作。
5. `DesktopWorkspaceWorkbenchView.vue` 已经承载协作、文件、预览、命令入口。
6. Electron 侧已有 `office-sync-manager.mjs`，说明桌面端已经接受“文档类事件回推 UI”的模式。

### 3.3 当前最重要的现实约束

1. 现在的 SSE 管理器是进程内内存模型，适合单会话流，不适合直接做组织级统一实时 Presence 总线。
2. `token_usage` 里的旧 `openclaw session snapshot ingest` 已明确废弃，不能把办公室建立在旧快照链路上。
3. Desktop 是当前最适合承接“办公室体验”的端，但仍然应视为试点端，而不是正式成熟产品线。
4. 代码里已经有 `office-sync` 概念用于 Office 文档同步，新的办公室能力不宜直接继续叫通用 `office-*`。

## 4. 为什么 SoulStore 不该直接复制 Star-Office-UI

直接复制会出现四个问题。

### 4.1 问题一：状态源太轻

`Star-Office-UI` 的亮点是表达，不是平台治理。  
它的状态模型本质上还是“当前态广播”。

对 SoulStore 来说，这样做会浪费现有的：

1. 会话级事件流
2. 工具调用轨迹
3. bridge 心跳
4. 实例/组织/灵魂/壳拓扑

### 4.2 问题二：无法直接转成生产动作

SoulStore 的优势是控制面和工作台已经存在。  
如果办公室只是展示，就会变成一个“好看但低频”的页面。

更合理的要求应该是：

1. 点 avatar 直接跳聊天会话
2. 点 browser 区直接打开当前页面上下文
3. 点文件柜直接跳文件树当前目录
4. 点告警位直接跳运行时或管理台诊断

### 4.3 问题三：不适合团队规模

`state.json` 模型适合单个 agent 或少量 guest agent。  
SoulStore 已经是：

1. 多实例
2. 多组织
3. 多工作区
4. 带权限边界

所以必须从一开始把“单房间”和“楼层视图”分开。

### 4.4 问题四：会和现有代码语义冲突

当前仓库中的 `office-sync-manager.mjs` 已经把 `office` 用在 Office 文档同步场景。  
如果新能力继续泛命名为 `office-*`，后面代码会变乱。

建议命名上区分为：

1. `workspace presence`
2. `lobster office`
3. `office scene`

而不是继续泛化成单纯 `office`

## 5. 方案选型

### 方案 A：独立 sidecar 办公室服务

做一个类似 `Star-Office-UI` 的独立服务，单独跑接口和场景。

优点：

1. 上线快
2. 原型效果容易出彩
3. 不容易影响现有主链路

缺点：

1. 状态源会再次分裂
2. 容易变成低频玩具
3. 与 SoulStore 控制面、工作区、权限模型脱节

结论：

`不推荐作为主路线，只适合 3 天内做概念原型。`

### 方案 B：Desktop 内嵌单工作区办公室

把办公室作为 `Desktop Workspace` 的新视图，直接吃现有远程工作区摘要、聊天流、文件/浏览器/运行时上下文。

优点：

1. 最符合 `Desktop = 高频工作台` 的现状
2. 复用现有工作区状态、路由、命令系统、聊天流
3. 可直接产生跳转和执行动作
4. 最容易快速验证真实用户价值

缺点：

1. 初期只能很好支持“当前工作区视角”
2. 组织级实时 Presence 仍需要后续 Core 加固

结论：

`推荐作为 V1 主路线。`

### 方案 C：Core 驱动的组织级 Fleet Office

在 Core 中新增 Presence 聚合层，Web 和 Desktop 都用统一办公室接口。

优点：

1. 真正适合团队和管理视角
2. 可以形成统一的办公室语义层
3. 未来适合接 Web 控制面、Home 页、管理看板

缺点：

1. 一开始投入更大
2. 需要解决实时状态持久化和跨进程广播问题

结论：

`应该做，但作为 V2，而不是一上来就做。`

## 6. 推荐路线

推荐路线是：

`先做 B，再补 C。`

也就是：

1. 先在 Desktop 验证“办公室是否真的提升高频工作区体验”
2. 一旦验证成立，再把状态 reducer 和 Presence API 上收至 Core
3. 最后再做团队级 Fleet Office

这是最符合当前 SoulStore 阶段的路线，因为它：

1. 不会先引入新的平台级复杂度
2. 能尽快拿到真实用户反馈
3. 后续又能平滑升级成组织级能力

## 7. 推荐的产品形态

### 7.1 V1 产品定义

V1 不叫“像素宠物”，而叫：

`工作区办公室 / Workspace Office`

它应该是当前远程工作区里的一个新视图，和 `Collaborate / Files / Runtime / Skills / Cron` 同级。

V1 的用户价值应该是：

1. 一眼看懂当前工作区正在干什么
2. 不用读长日志也能判断 Agent 当前处在什么阶段
3. 从办公室里的对象直接跳到相关工作流

### 7.2 V1 视觉与交互原则

1. 办公室不是单纯背景图，而是“状态地图”
2. avatar、终端桌、浏览器位、文件柜、同步台、告警角都必须可点
3. 点击后的动作必须进入现有工作流，而不是弹出无意义卡片
4. 场景可有像素风，但不能过度依赖像素风资产才能成立

### 7.3 建议的区域模型

建议用“区块 + 状态映射”的方式，而不是先做复杂自由走位。

| 区域 | 映射状态 |
| --- | --- |
| 休息区 | `idle`、无事件超时 |
| 书桌区 | `answering / reasoning / drafting` |
| 浏览器区 | `browser.open / web / page` 类工具 |
| 文件柜 / 文档区 | 文件读写、预览、文档同步 |
| 终端台 | shell / command / exec 类工具 |
| 调度墙 | cron、队列、待处理任务 |
| 告警角 | `bridge offline / deploy failed / error` |

## 8. 推荐的技术方案

### 8.1 状态模型

V1 不建议直接把 SSE 原始事件直接喂给 UI 动画。  
应该先做一层 `Office Presence Reducer`，把离散事件约束成统一状态。

建议的 Presence 快照字段：

1. `workspace_id`
2. `instance_id`
3. `session_key`
4. `run_id`
5. `presence_state`
6. `zone`
7. `headline`
8. `tool_name`
9. `bridge_connected`
10. `deploy_status`
11. `attention_level`
12. `updated_at`
13. `expires_at`

### 8.2 V1 事件来源

V1 完全可以建立在现有链路上：

| 事件来源 | 当前已有位置 | 用途 |
| --- | --- | --- |
| 远程工作区摘要 | `DesktopRemoteWorkspaceSummary` | 实例是否在线、部署状态、模型名 |
| bridge 心跳 | `heartbeat_monitor.py` | 决定办公室是否整体离线 |
| 聊天状态流 | `chat.status` | 驱动阶段变化 |
| 工具流 | `chat.tool` | 决定当前在哪个区域工作 |
| reasoning 流 | `chat.reasoning` | 生成 tooltip / detail，不直接驱动位置 |
| 文件/文档同步流 | Electron `office-sync` 状态事件 | 显示文档编辑与同步状态 |
| 现有聊天会话列表 | `listChatSessions` | 用于访客卡片、最近活动、切会话入口 |

### 8.3 状态归约规则

建议优先做简单、稳定的状态机：

1. `bridgeConnected = false` => 整体离线 / 告警角
2. `deployStatus = failed | stopped | needs_redeploy` => 告警态优先
3. 最近事件为 `chat.tool` 且工具命中浏览器类 => 浏览器区
4. 最近事件为 `chat.tool` 且工具命中文件类 => 文件区
5. 最近事件为 `chat.tool` 且工具命中命令类 => 终端区
6. 最近事件为 `chat.status(answering)` 或 `chat.reasoning` => 书桌区
7. 最近 `office-sync` 为 `uploading` => 文档同步台
8. 超过 TTL 无新事件 => 回到休息区

注意：

`TTL 自动回 idle` 必须保留，这是 Star-Office-UI 的正确经验。

### 8.4 Renderer 选择

V1 不建议一上来就引入 `Phaser` 或新后端服务。

更稳的选择是：

1. `Vue + CSS/SVG + 少量 sprite sheet`
2. 单独抽一个 `office scene renderer` 组件层
3. 如果后续确认高频使用成立，再把渲染层替换成 `PixiJS` 或 `Phaser`

原因：

1. 当前 Desktop 已经是 `Vue 3 + Naive UI`
2. 先验证状态模型和交互模型，比先验证游戏引擎更重要
3. DOM/SVG 更容易接入现有命令、Tooltip、上下文菜单、可访问性和测试

## 9. 架构落点建议

### 9.1 V1：Desktop 本地 reducer

V1 建议不改 Core 数据库 schema。  
直接在 Desktop 内通过现有远程聊天流和工作区摘要构建 Presence。

建议新增目录：

1. `soul-desktop/src/desktop/office/`

建议新增文件：

1. `soul-desktop/src/desktop/views/DesktopWorkspaceOfficeView.vue`
2. `soul-desktop/src/desktop/office/use-office-presence.ts`
3. `soul-desktop/src/desktop/office/presence-reducer.ts`
4. `soul-desktop/src/desktop/office/tool-zones.ts`
5. `soul-desktop/src/desktop/components/office/DesktopOfficeStage.vue`
6. `soul-desktop/src/desktop/components/office/DesktopOfficeInspector.vue`
7. `soul-desktop/src/desktop/components/office/DesktopOfficeActivityRail.vue`

同时修改：

1. `soul-desktop/src/router/index.ts`
2. `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
3. `soul-desktop/src/desktop/workspace/context.ts`

### 9.2 V2：Core Presence 服务

当 Desktop V1 证明有价值后，再把 Presence 上收进 Core。

建议新增：

1. `soulstore-core/app/services/office_presence_service.py`
2. `soulstore-core/app/api/office_presence.py`
3. `soulstore-core/app/models/office_presence_snapshot.py`
4. `soulstore-core/app/schemas/office_presence.py`

建议接入点：

1. `bridge_event_handler.py` 写入会话级 Presence 事件
2. `heartbeat_monitor.py` 写入实例在线/离线变化
3. `dashboard.py` / `graph_service.py` 读取 Presence 生成聚合态

V2 的 API 形态建议为：

1. `GET /api/v1/office-presence/workspaces/{workspace_id}`
2. `GET /api/v1/office-presence/instances/{instance_id}`
3. `GET /api/v1/office-presence/orgs/{org_id}/fleet`
4. `GET /api/v1/office-presence/stream?...`

### 9.3 V3：Web Fleet Office

只有在 V2 稳定后，才建议在 `soul-ui` 加：

1. 组织级办公室楼层图
2. 管理员视角的实例集群运行态
3. 从办公室直接跳到 `OpenClawDetail`、`RuntimeHealth`、`Graph`、`Dashboard`

## 10. 这个方案为什么比第三方项目更适合 SoulStore

### 10.1 它建立在 SoulStore 已有的真实对象模型上

SoulStore 不是单 Agent 工具，而是：

1. 用户
2. 灵魂
3. 壳
4. OpenClaw 实例
5. ECS
6. 工作区

办公室应该复用这套对象语义，而不是绕开它重新造一份轻量状态。

### 10.2 它是可操作的，不只是可观看的

SoulStore 的真正差异化不在“可爱”，而在：

1. 看见
2. 判断
3. 跳转
4. 处理

办公室如果不能帮助用户更快进入聊天、文件、运行时、重启、诊断，就只是装饰层。

### 10.3 它更适合团队规模扩展

先做 `workspace office`，再扩成 `fleet office`，是自然扩展。  
反过来如果先做个人秀场，再想扩成组织级控制面，状态模型会推倒重来。

## 11. 分阶段实现建议

### Phase 0：定义 Presence 语义

目标：

1. 确认 `zone / state / headline / ttl` 统一语义
2. 定义工具到区域的映射表
3. 定义点击后跳转动作

产出：

1. Presence 状态机文档
2. 工具映射表
3. V1 交互线框

### Phase 1：Desktop 单工作区办公室

目标：

1. 当前工作区可视化
2. 实时响应现有远程聊天流
3. 从办公室跳转聊天、文件、运行时

不做：

1. 组织级统一 Presence API
2. 多人协作楼层图
3. 复杂自定义装修系统

### Phase 2：Core Presence 聚合

目标：

1. Presence 不再只活在 Desktop 进程内
2. Home / Workspaces / Runtime / Web 管理台都能读同一份办公室状态
3. 最后状态可回放、可审计、可聚合

### Phase 3：Fleet Office

目标：

1. 管理员可看全组织实例分布
2. 异常实例可一眼定位
3. 从楼层图直接进入处置动作

## 12. 成功标准

建议用下面四类指标判断这件事值不值得继续投入。

### 12.1 使用指标

1. Desktop 试点用户中，办公室视图周活渗透率
2. 办公室视图打开后的后续点击率
3. 从办公室跳转聊天/文件/运行时的转化率

### 12.2 诊断效率指标

1. 发现 `bridge offline` 的平均时间是否下降
2. 判断当前 Agent 正在做什么的平均时间是否下降
3. 处理远程实例异常的路径是否更短

### 12.3 正确性指标

1. 办公室状态与真实聊天流不一致的比例
2. TTL 回 idle 的误判率
3. bridge 断连后状态恢复延迟

### 12.4 成本指标

1. Desktop 渲染 CPU / 内存开销
2. 是否增加明显网络轮询
3. 是否引入新的后端稳定性风险

## 13. 不建议做的事情

1. 不建议一开始做独立 Flask/Phaser sidecar。
2. 不建议用手写 `state.json` 当主真相源。
3. 不建议把办公室先做成 Web 大屏，而忽略 Desktop 高频场景。
4. 不建议把“装修系统”“AI 生成背景”“访客 join key”当第一优先级。
5. 不建议继续使用过于泛化的 `office-*` 命名，避免和现有 Office 文档同步语义冲突。

## 14. 最终建议

如果 SoulStore 要做“龙虾办公室”，最好的切口不是“再做一个好看的页”，而是：

`把它做成 Desktop 中的 Workspace Presence Surface。`

第一阶段只做当前工作区，先证明三件事：

1. 它比纯日志/列表更快地帮助用户理解当前状态
2. 它能带来真实操作，而不是只带来新奇感
3. 它的状态模型可以稳定归约现有事件流

只要这三件事成立，第二阶段再把 Presence 收敛进 Core，SoulStore 才有资格做真正的团队级办公室和楼层图。

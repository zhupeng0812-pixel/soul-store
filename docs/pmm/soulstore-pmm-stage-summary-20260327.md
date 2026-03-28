# SoulStore PMM 视角阶段总结

> 日期：2026-03-27
> 范围：基于 `docs/` 当前有效文档，以及 `soulstore-core`、`soul-ui`、`soul-desktop`、`soul-mobile` 的核心入口与路由实现

## 1. 一句话结论

SoulStore 当前不缺功能面，缺的是一个可以稳定试用放量的主叙事和治理底座。  
从文档与代码同时看，当前真正已经成型的主产品不是“多端 AI 全家桶”，而是：

`Web 控制面（Core + UI） + OpenClaw 运行时 + 渐成型的 Desktop 工作台`

因此，PMM 视角下最重要的事不是继续扩边界，而是先把“可治理、可交付、可试用、可复用”的主线做实。

## 2. 基于文档与代码的现状判断

### 2.1 文档给出的统一口径

`docs/pmm/product-roadmap-20260307.md` 和 `docs/summary/project-stage-summary-and-internal-trial-plan-20260315.md` 已经把版本节奏收得比较清楚：

1. `Release 1.0.x`：先解决可发布、可治理、可运维、可内部试用。
2. `Release 1.1`：再解决企业身份接入、协作、数据导出、多端可用。
3. `Release 1.2`：聚焦 `OpenClaw + Desktop` 的基础能力底座，重点是信息接入、内容处理、分发治理。
4. `Release 1.3`：才考虑协作工作台深化、多壳平台、数字员工、多层记忆。

这个路线图本身是合理的，问题不在方向，而在执行上仍容易被多条支线分散。

### 2.2 从代码看，当前真实主产品已经是谁

当前代码实现清楚说明了主产品成熟度排序：

#### A. `soulstore-core + soul-ui` 已经是实际主产品

后端 `soulstore-core/app/api/router.py` 已经挂载了大量平台级能力：

1. 认证、用户、组织、角色、权限相关接口
2. `souls / templates / shells / ecs / openclaw`
3. `chat / playground / bridge / llm-gateway`
4. `skills / token-usage / model-providers / models`
5. `runtime-health / dashboard / graph / client-releases / integrations`

前端 `soul-ui/src/router/index.ts` 也已经形成完整控制面：

1. 总览与个人中心
2. 灵魂、模板、壳、OpenClaw、聊天
3. 技能库与审核队列
4. 模型管理、LLM Gateway、Token 统计、数据库运行态
5. 客户端发布、组织/部门/角色、图谱视图

PMM 含义很明确：  
现在最接近“能卖/能试用/能承诺”的，不是桌面端，也不是移动端，而是 Web 控制面。

#### B. `soul-desktop` 是方向正确、但仍应视为 Alpha 的工作台产品

`soul-desktop/src/router/index.ts` 和 README 展示出的能力已经不再是壳层 Demo，而是一个真实工作台：

1. 云端登录
2. 远程工作区
3. 工作区协作、文件、运行时
4. 定时任务面板
5. 技能中心
6. 设置与诊断

这说明 Desktop 已经从“概念客户端”进入“高价值工作台雏形”。  
但文档也持续强调它还是 `alpha baseline`，因此 PMM 上不能把它包装成稳定产品线，更适合定位为：

`面向高频用户和内部试点团队的工作台前沿产品`

#### C. `soul-mobile` 是补充渠道，不应主导近期叙事

`soul-mobile/App.js` 和 README 表明移动端已具备：

1. 登录
2. Shell 列表
3. 聊天
4. 文件浏览/查看
5. 设置

它更像“陪伴式接入端”，而不是当前平台价值的核心承载体。  
PMM 上不应让移动端反客为主，否则会分散本就紧张的发布与治理资源。

### 2.3 当前项目的真实产品形态

如果用更清晰的 PMM 语言定义，SoulStore 当前最真实的产品形态不是“AI 应用集合”，而是三层结构：

1. `Control Plane`：`soulstore-core + soul-ui`
2. `Runtime Workspace`：`OpenClaw + soul-desktop`
3. `Companion Access`：`soul-mobile`

这个结构比“Web / Desktop / Mobile / Nanobot / 数字员工并列推进”更符合仓库现实，也更利于对外讲清楚价值。

## 3. PMM 视角下的产品定位建议

### 3.1 当前最合理的定位

当前最合理的产品定位应该是：

`面向企业内部团队的可治理 AI 运行时与工作区平台`

关键词应该放在：

1. 可治理
2. 可部署
3. 可控成本
4. 可审计
5. 可分发技能
6. 可承接高频工作区使用

而不应该放在：

1. 数字员工愿景
2. 多壳宇宙
3. 复杂协作对象模型
4. 一次性全媒体多模态平台

### 3.2 当前真正的买方、使用者与冠军用户

从文档和代码看，SoulStore 的角色模型已经很清楚：

1. 买方/推动者：企业内部 IT、平台负责人、创新团队负责人
2. 管理者：组织管理员、运维管理员、模型/配额治理负责人
3. 高频使用者：需要远程工作区、聊天、文件、技能、运行时能力的知识工作者

所以 PMM 叙事不应该只讲“AI 很强”，而应该讲：

1. 管理员如何安全地发放与治理 AI 能力
2. 用户如何在受控环境中持续完成工作
3. 平台如何在成本、权限、运行时稳定性上可控

## 4. 版本规划建议

### 4.1 `Release 1.0.x`：只做一件事，赢得“可试用”的资格

`docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md` 已经把目标说得很准确：  
不是继续加功能，而是让 100 名内部用户在受控条件下稳定使用。

PMM 上建议将 `1.0.x` 收口为四个结果：

1. 标准化部署可复用
2. 权限与组织隔离可相信
3. 配额、监控、运行态、告警可感知
4. 内部试用流程和支持流程可运转

这阶段不应再引入新的大叙事。

### 4.2 `Release 1.1`：企业接入与协作，但前提是 1.0 稳住

`1.1` 的方向没有问题：

1. 钉钉登录与组织同步
2. 实例共享与协作
3. 个人数据导出
4. 多端可用性补齐

但它的前提必须是：

1. 权限边界先站稳
2. 审计能力先补齐
3. 当前运行时链路先稳定

否则协作能力会把权限复杂度和故障面一起放大。

### 4.3 `Release 1.2`：应该押注 `OpenClaw + Desktop`，但要选小切口

`docs/pmm/openclaw-desktop-core-capability-layers-20260324.md` 给出的三层能力框架是对的：

1. 信息接入层
2. 内容处理层
3. 分发治理层

PMM 建议不要把 `1.2` 做成“大而全”的多模态扩张，而是优先选能形成用户感知闭环的少量能力：

1. 结构化 `web_search` 与引用
2. browser worker / 页面取证 / 正文抓取
3. 文档与文件接入
4. skills 生命周期与分发治理闭环

这几项一旦成型，Desktop 才有资格被讲成“真正的 AI 工作台”，而不只是远程操作面板。

## 5. 当前项目最重要的问题

下面是 PMM 视角下最值得优先解决的问题，按影响排序。

### 5.1 第一问题：稳定性与可扩展性仍然是最大阻塞

这不是技术洁癖问题，而是产品能不能扩试用规模的问题。

高信号证据包括：

1. `docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md`
2. `docs/issues/iss-023-iss-022-stream-db-hardening-plan-20260323.md`
3. `docs/issues/iss-024-openclaw-cross-region-deploy-db-session-timeout-20260327.md`

综合判断：

1. 当前不适合承诺“100 人高频混合并发”
2. 实时链路仍受单进程内存状态约束
3. 长连接与数据库会话治理虽然在补强，但仍未完全收口
4. 跨地域部署最近仍会触发长事务导致的状态写回失败

PMM 含义：

1. 这会直接影响内部试用口碑
2. 这会限制增长节奏
3. 这会让销售/推广口径无法建立可信预期

### 5.2 第二问题：安全与信任底座还没完全过线

高信号证据包括：

1. `docs/issues/iss-020-soulstore-core-cors-credential-any-origin-20260321.md`
2. `docs/issues/iss-018-soul-ui-markdown-xss-chat-playground-20260321.md`
3. `docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md`

同时，代码中 `soulstore-core/app/main.py` 仍存在：

1. `allow_origins=["*"]`
2. `allow_credentials=True`

这说明平台虽然已经有治理与安全方向，但仍有明显未闭环点。

PMM 含义：

1. 企业内部平台首先卖的是信任，不是炫技
2. 安全问题会让管理员与 IT 团队直接降级平台信用
3. 一旦进入组织级协作和身份同步阶段，这些问题的影响会更大

### 5.3 第三问题：产品主线仍有被“太多方向”拉散的风险

文档已经在收口，但仓库层面仍能看到很多容易让团队分心的方向：

1. Web
2. Desktop
3. Mobile
4. OpenClaw
5. Skills
6. 多模态
7. Nanobot
8. 数字员工 / 多层记忆

PMM 上如果没有明确的主包装，很容易变成“什么都做一点，但用户记不住你到底是什么”。

当前建议只保留一个主叙事：

`SoulStore 是企业内部可治理的 AI 运行时与工作区平台`

其他方向都应服从这个叙事，而不是并列抢资源。

### 5.4 第四问题：Desktop 很有潜力，但还不到正式承诺阶段

Desktop 方向是对的，因为它比 Web 更接近高频工作场景。  
但从文档与实现成熟度一起看，当前更适合：

1. 做内部试点
2. 打磨高频工作链路
3. 作为 `1.2` 的战略抓手

不适合：

1. 当成当前版本的对外主承诺
2. 抢走 `1.0.x` 的稳定性资源

### 5.5 第五问题：Skills 闭环有战略价值，但还没完全打通

仓库已经有明显的技能主线：

1. `core` 有 `skills` API
2. `web` 有技能库和审核队列
3. `desktop` 有技能中心与工作区技能页

这说明 SoulStore 的差异化方向不是空谈。  
但文档也反复提到安装、分发、artifact、跨运行时加载、真实联调仍有缺口。

PMM 含义：

1. Skills 是未来差异化能力
2. 但在闭环没打通前，不应过度承诺“生态”
3. 近期更应该把它作为“受控能力分发”而不是“开放市场”

### 5.6 第六问题：运营闭环仍偏弱，试用反馈体系还不够完整

代码里已经能看到：

1. `token_reconciliation_loop`
2. `db_guard_loop`
3. `heartbeat_loop`
4. `runtime-health`
5. `token-usage`

说明系统已经开始做运行态治理。  
但从 `1.0` 需求与阶段总结看，通知中心、审计、运营看板、onboarding、灰度支持等仍未形成完整闭环。

PMM 含义：

1. 这会影响内部试用效率
2. 会让团队难以复盘用户问题
3. 会削弱产品经理对真实使用数据的掌控力

## 6. PMM 建议的近期策略

### 6.1 主包装建议

建议统一采用下面的产品包装：

1. `SoulStore Control Plane`：治理、权限、模型、配额、技能、发布、运行态
2. `OpenClaw Runtime Workspace`：远程实例、聊天、文件、任务执行
3. `Soul Desktop`：高频工作台客户端
4. `Soul Mobile`：补充接入端

这样能把“平台治理”和“工作区使用”两条价值线讲清楚。

### 6.2 未来 6-8 周建议只盯四个结果

1. 把 `1.0.x` 的稳定性和安全问题清掉一批真正会阻塞试用放量的项
2. 明确内部试用成功指标：部署成功率、聊天成功率、实例健康率、活跃用户数、问题恢复时长
3. 将 Desktop 只用于高频试点用户，不把它当成熟产品对外承诺
4. 为 `1.2` 提前筛选 2-3 个高价值能力切口，而不是铺开所有信息源和多模态

## 7. 最终判断

SoulStore 当前最值得坚持的，不是“功能越来越多”，而是下面这个更清晰的方向：

`先把 Web 控制面和 OpenClaw 运行时做成一个可信的企业内部 AI 平台，再让 Desktop 成为高频工作台，再谈更大的协作与多壳叙事。`

如果按这个顺序推进，项目的商业叙事、产品节奏和工程投入会重新一致。  
如果继续让多条远期方向并行争抢主线，当前最宝贵的窗口期会被稳定性、安全性和叙事分散一起拖慢。

## 8. 参考文档与代码

### 文档

1. `docs/README.md`
2. `docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md`
3. `docs/pmm/product-roadmap-20260307.md`
4. `docs/pmm/openclaw-desktop-core-capability-layers-20260324.md`
5. `docs/summary/project-stage-summary-and-internal-trial-plan-20260315.md`
6. `docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md`
7. `docs/issues/iss-023-iss-022-stream-db-hardening-plan-20260323.md`
8. `docs/issues/iss-024-openclaw-cross-region-deploy-db-session-timeout-20260327.md`
9. `docs/issues/iss-020-soulstore-core-cors-credential-any-origin-20260321.md`
10. `docs/issues/iss-018-soul-ui-markdown-xss-chat-playground-20260321.md`

### 代码

1. `soulstore-core/app/main.py`
2. `soulstore-core/app/api/router.py`
3. `soul-ui/src/router/index.ts`
4. `soul-desktop/src/router/index.ts`
5. `soul-mobile/App.js`

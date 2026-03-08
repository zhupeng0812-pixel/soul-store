# MCP 协议、工程实践与典型实现参考

> 文档角色：给产品、架构和工程同学做 MCP 学习与落地参考
> 更新时间：2026-03-08
> 说明：本文主要基于 MCP 官方文档、2025-06-18 版规范、官方 SDK、Inspector 和官方 servers 仓库整理

---

## 1. 先记住的结论

1. MCP 不是“某家模型的 tool calling 方言”，而是一套独立的开放协议。
2. MCP 的标准角色是 `host -> client -> server`，不是简单的“模型直连工具”。
3. `tools / resources / prompts` 是三种不同原语，不能混为一类。
4. 本地开发最常见的是 `stdio`；生产远程接入更适合 `Streamable HTTP`。
5. HTTP 授权走 OAuth 2.1 相关规范；`stdio` 场景不应照搬 HTTP OAuth 流程。
6. MCP 的安全边界主要由 `host` 负责，不是由单个 server 自己兜底。
7. 所有可变更外部状态的工具都应默认视为高风险能力，保留人工确认入口。
8. 官方 servers 仓库里的 reference servers 主要用于教学和示范，不应直接当生产方案。
9. 典型的 MCP server 并不只是“工具列表”，还可能暴露资源、prompt、日志、订阅和采样能力。
10. 对桌面产品来说，MCP 不是“多加几个工具”，而是一层新的运行时治理系统。

## 2. MCP 是什么

MCP，`Model Context Protocol`，是一个让 AI 应用标准化接入外部上下文和能力的开放协议。官方给出的抽象很清楚：它让 AI 应用能够接入数据源、工具和工作流，而不是每个客户端都各自维护一套私有插件协议。

它解决的核心问题不是“模型能不能调函数”，而是：

1. 不同 AI 客户端如何用统一协议接入外部能力
2. 同一个能力提供方如何被多个客户端复用
3. 工具、资源、Prompt、授权、订阅、日志如何标准化
4. 本地进程和远程服务如何以一致方式暴露给 AI 应用

## 3. 角色模型：谁是 Host，谁是 Client，谁是 Server

官方规范把架构明确拆成三层：

1. `Host`
2. `Client`
3. `Server`

### 3.1 Host

`Host` 是最终承载 AI 产品体验的容器和协调者，例如：

- Claude Desktop
- IDE
- 桌面 AI 工作台
- 我们的 `Soul Desktop`

`Host` 负责：

1. 创建和管理多个 MCP client 实例
2. 控制连接权限、生命周期和用户授权
3. 聚合上下文
4. 协调模型和采样
5. 维持 server 之间的隔离边界

### 3.2 Client

`Client` 是 host 内部面向某一个 MCP server 的协议连接器。

关键点是：一个 client 通常只对应一个 server 会话。client 负责：

1. 建立连接
2. 初始化和 capability negotiation
3. 发 `tools/list`、`resources/read`、`prompts/get` 等请求
4. 接收通知、日志和资源变更
5. 维持单个 server 的会话边界

### 3.3 Server

`Server` 是能力提供方。它可以是：

- 本地子进程
- 本机服务
- 局域网服务
- 云端 HTTP 服务

server 向 client 暴露能力，典型内容包括：

1. `tools`
2. `resources`
3. `prompts`
4. `logging`
5. 某些扩展能力，例如 `sampling` 相关协作

### 3.4 对 Soul Desktop 的翻译

如果未来在 `Soul Desktop` 中接入 MCP，更合理的映射应该是：

1. `Soul Desktop` 整体是 `host`
2. `runtime-python` 中的 MCP 会话层是 `client`
3. 外部文件系统服务、GitHub 服务、Notion 服务、浏览器服务等是 `server`

Electron Main 更适合做配置和进程管理，不应成为主要的协议语义承载层。

## 4. MCP 的三个核心原语

MCP 最容易被误解的点，是把所有能力都叫做“工具”。实际上至少要区分下面三类。

### 4.1 Tools

`Tools` 是给模型执行动作的函数接口，偏“可调用能力”。

典型例子：

- 查询天气
- 搜索 issue
- 创建任务
- 读写数据库
- 拉取网页

它的特点是：

1. 由模型自动发现和调用
2. 通过 schema 描述输入
3. 可返回文本、结构化内容、资源链接、嵌入资源
4. 涉及副作用时需要更严格的审批和权限控制

### 4.2 Resources

`Resources` 偏“可读取上下文”，本质是给 host 或模型消费的数据源。

典型例子：

- 文件
- 数据库 schema
- 文档页面
- 某个对象的只读详情

它的特点是：

1. 用 URI 标识
2. 更适合做显式上下文装配
3. 支持订阅变化
4. 可携带 `audience / priority / lastModified` 注解，方便 host 决定如何纳入上下文

### 4.3 Prompts

`Prompts` 是结构化的提示模板，偏“用户可选择的工作流入口”。

典型例子：

- 代码审查模板
- 会议纪要整理模板
- PRD 生成模板
- 故障排查模板

它的特点是：

1. 更偏用户控制，而不是模型自动调用
2. 支持参数化
3. 适合作为 slash command 或 skill 模板
4. 非常适合拿来做本地 `skills` 的第一阶段能力封装

### 4.4 一个简单判断法

如果你在设计某个能力，可以用下面这个判断法：

- 要让模型“做事”，优先设计成 `tool`
- 要让系统“拿资料”，优先设计成 `resource`
- 要让用户“选模板”，优先设计成 `prompt`

## 5. 生命周期和消息流

MCP 建立在 `JSON-RPC 2.0` 之上，但不是“只发几个 RPC 方法”那么简单。它要求严格的初始化和能力协商。

### 5.1 初始化阶段

初始化必须先发生。标准过程是：

1. client 发送 `initialize`
2. 声明自己支持的协议版本和 client capabilities
3. server 返回协议版本、server capabilities 和 server info
4. client 再发 `notifications/initialized`
5. 双方进入正常运行阶段

这意味着：

1. 不能跳过 capability negotiation
2. 不能假设对方一定支持 tools、resources、prompts
3. 每个会话必须有明确的协议版本

### 5.2 正常运行阶段

进入 operation 后，典型消息包括：

1. `tools/list`
2. `tools/call`
3. `resources/list`
4. `resources/read`
5. `resources/subscribe`
6. `prompts/list`
7. `prompts/get`
8. 日志、进度、更新通知

### 5.3 关闭阶段

MCP 没有额外定义复杂的 shutdown RPC。关闭主要依赖底层传输本身：

- `stdio`：通常由 client 关闭子进程输入流并结束进程
- `HTTP`：由连接终止和会话结束语义处理

因此工程上要自己补：

1. 超时管理
2. 重连策略
3. 会话回收
4. 失败后的状态清理

## 6. 传输：stdio 和 Streamable HTTP

截至 2026-03-08，官方规范定义了两个标准传输：

1. `stdio`
2. `Streamable HTTP`

### 6.1 stdio

`stdio` 是本地集成最常见的方式：

1. client 拉起 server 子进程
2. client 通过 `stdin` 写 JSON-RPC
3. server 通过 `stdout` 回 JSON-RPC
4. `stderr` 可用于日志

优点：

1. 本地开发简单
2. 权限和生命周期更直观
3. 无需额外开放网络端口
4. 很适合桌面端和 IDE 场景

注意点：

1. `stdout` 不能混入非协议输出
2. 进程崩溃和死锁需要 host 自己处理
3. 环境变量、工作目录、依赖路径都要显式控制

### 6.2 Streamable HTTP

`Streamable HTTP` 是当前远程部署更值得优先考虑的方案。Python 官方 SDK 文档已经明确把它标成 production 推荐传输，并推荐 `stateless_http=True` 与 `json_response=True` 的组合用于更好的可扩展性。

适合：

1. 远程 server
2. SaaS 集成
3. 企业内网服务
4. 多实例部署和网关治理

注意点：

1. 要补齐认证、反向代理和会话治理
2. 要处理 401、重试、授权发现、断线恢复
3. 需要明确 URL、Host 头和协议版本头

### 6.3 SSE 的位置

在 Python 官方 SDK 文档中，SSE 相关能力已经被明确标注为“正在被 Streamable HTTP 取代”。因此新的生产方案不应再优先围绕 SSE 做长期设计，除非是兼容旧生态。

### 6.4 一个务实建议

如果你在做新产品：

1. 本地 server：先用 `stdio`
2. 远程 server：优先 `Streamable HTTP`
3. 不要在第一版里自己发明第三套传输

## 7. 授权与安全：MCP 最容易被低估的部分

MCP 的难点不在 RPC 本身，而在授权、安全边界和用户控制。

### 7.1 HTTP 授权不是随便带个 token 就行

官方授权规范把 HTTP 场景和 `stdio` 场景明确区分开：

1. HTTP 传输应遵循 MCP 的授权规范和 OAuth 2.1 相关约束
2. `stdio` 不应照搬这套 HTTP OAuth 流程，通常从环境中获取凭据

对 HTTP client 来说，重要要求包括：

1. 使用受保护资源元数据发现授权服务
2. 解析 `WWW-Authenticate`
3. 使用 Authorization Server Metadata
4. token 放在 `Authorization: Bearer ...` 头里，而不是 query string
5. 使用 `resource` 参数做 audience 绑定

### 7.2 Host 必须保留最终控制权

规范里对 tool 的安全建议非常明确：应保留人在回路中，并向用户清楚展示当前暴露了哪些工具、什么时候调用了工具、哪些操作需要确认。

这意味着桌面产品不应该：

1. 让模型静默调用高风险工具
2. 把 server 自己的说明文字当成可信安全声明
3. 把“启用某个 MCP server”直接等价成“允许一切动作”

### 7.3 三个必须单独防的风险

#### 7.3.1 Confused Deputy

如果 MCP proxy server 代表 client 去访问第三方 OAuth 资源，但没有做 per-client consent，就可能出现“用户在不知情下替攻击者完成授权”的问题。

工程上要点是：

1. 按 `client_id` 做独立授权记录
2. 明确展示请求方、scope 和 redirect URI
3. 做严格的 state 校验和 CSRF 防护

#### 7.3.2 Token Passthrough

官方安全文档把 token passthrough 定义为反模式，并明确禁止。

意思是：

1. MCP server 不能盲接 client 给的上游 token
2. 也不能不校验 audience 就转发给下游 API

否则会破坏：

1. 审计链路
2. 权限边界
3. 风控策略
4. 未来安全演进空间

#### 7.3.3 SSRF

远程 HTTP 场景里，client 在做 OAuth metadata discovery 时，会去请求若干由 server 提供的 URL。如果不做限制，容易被恶意 server 利用去探测内网、云 metadata 或 localhost 服务。

官方建议包括：

1. 生产环境优先要求 HTTPS
2. 阻断私网和保留地址访问
3. 不要手写脆弱的 IP 校验
4. 对 redirect 目标同样做校验
5. 服务端部署的 MCP client 应考虑走 egress proxy

## 8. 工程实践最佳实践

下面这些不是协议强制条文，但基本属于真正要上线时的“最低工程常识”。

### 8.1 把 Host 做厚，把 Server 做薄

MCP 的官方架构哲学就是：

1. `server` 应该容易实现
2. 复杂编排责任由 `host` 承担

因此生产系统里，复杂逻辑更适合放在 host/client 一侧：

1. 权限判定
2. 审批流
3. 工具过滤
4. 上下文裁剪
5. 并发和重试
6. 审计和可观测性

不要把这些关键治理逻辑寄托给第三方 server 自己实现。

### 8.2 把只读上下文和有副作用操作分层

最常见的错误是把一切都包装成 tool。

更稳的做法是：

1. 文件、文档、schema、检索结果优先暴露成 `resources`
2. 真正会修改外部系统状态的才暴露成 `tools`
3. 常用工作流模板暴露成 `prompts`

这样做有几个好处：

1. 审批边界更清楚
2. 模型更不容易滥调动作类工具
3. 上下文装配和动作执行能被独立治理

### 8.3 所有 Tool 都要有严格 schema

最佳实践不是“先做一个 `payload: any` 再说”，而是：

1. 输入 schema 清晰
2. 输出尽量结构化
3. 有条件时补 `outputSchema`

理由很简单：

1. 便于 client 校验
2. 便于模型稳定调用
3. 便于前端生成调试和审批 UI
4. 便于后续做自动化测试

### 8.4 对能力做白名单暴露，而不是全量直通

在 host 中，应该基于下面几层做工具可见性裁剪：

1. 运行模式
2. 工作区范围
3. 用户显式启用的 server
4. 企业或组织策略
5. 风险等级
6. 是否需要人工确认

不要把某个 MCP server 的所有 tool 一股脑全部喂给模型。

### 8.5 本地 server 必须有最小权限

本地 `stdio` server 常见误区是“反正只是本机进程，所以安全”。

实际要控制：

1. 工作目录
2. allowed paths
3. 环境变量
4. 可执行文件来源
5. 超时和资源上限
6. 崩溃后的进程清理

例如文件系统类 server，第一原则不是“能操作文件”，而是“只能操作允许的那部分文件”。

### 8.6 远程 server 要按零信任思路接入

远程 `Streamable HTTP` server 即便来自官方或大厂，也不应直接默认可信。

至少要做：

1. 来源校验和版本固定
2. 认证与 token audience 校验
3. 最小 scope
4. 失败隔离
5. 限流、超时、重试
6. 明确的用户授权 UI

### 8.7 使用 Inspector 做协议级调试

MCP Inspector 是官方提供的非常重要的开发工具。

它适合拿来验证：

1. 能否成功握手
2. capability negotiation 是否正确
3. resources / prompts / tools 是否按预期暴露
4. 输入 schema 和输出结果是否合理
5. 错误返回是否规范

建议开发流程：

1. 先用 Inspector 跑通基础连接
2. 再逐个验证 resources、prompts、tools
3. 最后再接入真实产品 UI

### 8.8 生产前一定要补的非功能能力

真正要上线时，还需要补齐这些能力：

1. 连接健康检查
2. 结构化日志
3. trace / request id
4. 超时、取消和重试
5. server 版本管理
6. 配置诊断
7. 审计日志
8. 回退和禁用机制

## 9. 目前最典型的 MCP 实现类型

截至 2026-03-08，官方 servers 仓库把自己定位为两类东西：

1. steering group 维护的少量 reference servers
2. 指向更广泛生态的官方和社区实现入口

同时它也明确提醒：reference servers 主要是教学示例，不应默认当生产方案。

### 9.1 官方 reference servers

这些是最适合学习协议本体的实现。

#### 9.1.1 Everything

用途：

1. 综合演示 prompts、resources、tools
2. 适合做兼容性测试
3. 适合拿来理解“一个 server 不一定只暴露 tools”

学习价值：

1. 最快理解 MCP 全能力面
2. 适合做 client 端联调基线

#### 9.1.2 Filesystem

用途：

1. 受控文件访问
2. 受限目录下的读写和浏览

学习价值：

1. 最适合理解本地 `stdio` 集成
2. 最适合理解 allowed paths 和安全边界

典型适用：

- 桌面端
- IDE
- 本地工作区助手

#### 9.1.3 Git

用途：

1. 仓库读取
2. 搜索
3. Git 操作

学习价值：

1. 演示“结构化开发工具”如何暴露给模型
2. 说明 MCP 很适合包裹成熟 CLI 或库，而不是从零重写业务逻辑

#### 9.1.4 Fetch

用途：

1. 拉取网页
2. 转换为更适合 LLM 消费的内容

学习价值：

1. 演示“网络读取工具”模式
2. 很适合对比 `resource` 和 `tool` 的边界

#### 9.1.5 Memory

用途：

1. 持久化记忆
2. 基于知识图谱或语义结构保存上下文

学习价值：

1. 适合理解“长期记忆能力如何通过 MCP 暴露”
2. 对 agent 产品和桌面助手都很有启发

#### 9.1.6 Sequential Thinking

用途：

1. 为复杂推理提供阶段化思路组织
2. 支持反思式问题拆解

学习价值：

1. 演示“推理辅助能力”也能以 MCP server 形式存在
2. 说明 MCP 不只是连接外部 API，也能连接认知型中间能力

#### 9.1.7 Time

用途：

1. 时间和时区转换
2. 简单实用工具能力

学习价值：

1. 最适合做最小可运行样例
2. 便于验证工具调用链而不引入复杂依赖

### 9.2 生产里最常见的几类 MCP server

除了 reference servers，当前 MCP 生态里最典型的实现大致分成下面几类。

#### 9.2.1 文件和知识上下文类

代表：

- Filesystem
- Google Drive
- Notion
- 企业知识库
- 文档管理系统

价值：

1. 提供高质量上下文
2. 让 AI 能围绕用户真实资料工作

风险点：

1. 目录越界
2. 敏感文档暴露
3. 大上下文注入导致噪声过高

#### 9.2.2 开发与仓库协作类

代表：

- Git
- GitHub
- GitLab
- Figma

价值：

1. 让 AI 能读 issue、PR、代码、设计稿
2. 很适合 IDE、桌面协作和交付场景

风险点：

1. 写操作副作用大
2. 仓库权限和组织权限复杂
3. 容易把“读取”与“提交修改”混在一起

#### 9.2.3 浏览器和网页提取类

代表：

- Fetch
- Puppeteer vision
- Firecrawl

价值：

1. 提供实时网页信息
2. 支持抓取、解析和自动化浏览

风险点：

1. SSRF 和网络边界
2. 登录态和 cookie 管理
3. 网页自动化副作用不可低估

#### 9.2.4 数据库和分析类

代表：

- PostgreSQL
- SQLite
- MotherDuck
- Neon
- Neo4j

价值：

1. 对 BI、数据分析、运维排查很有价值
2. 适合把 schema、查询和结果分层暴露

风险点：

1. 读写权限混淆
2. 高成本查询
3. 数据外泄

#### 9.2.5 工作流和 SaaS 编排类

代表：

- Paragon ActionKit
- n8n 相关实现
- 多 SaaS 聚合服务

价值：

1. 可把 Slack、Salesforce、Gmail、Notion 等能力统一接进来
2. 对非程序员用户很有吸引力

风险点：

1. scope 非常复杂
2. 跨系统写操作链很长
3. 审批和审计要求高

#### 9.2.6 观测、安全和运维类

代表：

- Grafana
- AgentOps
- GitGuardian
- Sentry

价值：

1. 让 AI 能参与排障、观测和安全分析
2. 适合企业内部场景

风险点：

1. 数据敏感度高
2. 容易暴露内部拓扑和密钥信息

## 10. 学习 MCP 的推荐顺序

如果是第一次系统学习 MCP，建议顺序如下：

### 10.1 先读协议骨架

优先读：

1. `What is MCP`
2. `Architecture`
3. `Specification`
4. `Lifecycle`
5. `Transports`

目标是先搞清楚：

1. 角色边界
2. 原语分类
3. 会话初始化
4. 传输方式

### 10.2 再看三类原语

依次读：

1. `Tools`
2. `Resources`
3. `Prompts`

目标是搞清楚：

1. 哪些能力适合做 tool
2. 哪些适合做 resource
3. 哪些更适合做 prompt 或 skill 模板

### 10.3 然后跑官方 Inspector

建议先拿下面几类 server 联调：

1. `Time`
2. `Filesystem`
3. `Git`

这三类组合已经足够覆盖：

1. 最小工具调用
2. 本地权限控制
3. 开发工作流集成

### 10.4 最后再看授权和远程部署

优先把本地 `stdio` 跑顺，再上：

1. `Streamable HTTP`
2. OAuth 相关授权
3. 远程发现与元数据
4. SSRF 和 token audience 防护

不要一开始就把远程 OAuth、企业 SSO、工具市场全堆在一起。

## 11. 对 Soul Desktop 的直接启发

结合我们当前的桌面端架构，MCP 最值得吸收的不是“有很多现成工具”，而是这几条工程原则：

1. `host` 负责安全、审批和治理，不能把控制权交给 server
2. 本地先用 `stdio`，远程再做 `Streamable HTTP`
3. 把 `resources`、`tools`、`prompts` 区分开，避免一切都堆成工具
4. 对外部能力做按模式、按风险、按来源的白名单暴露
5. 在 agent loop 外再叠一层运行时策略和审批系统

如果未来 Soul Desktop 接 MCP，最稳的落地方向应是：

1. Electron 管配置和进程生命周期
2. `runtime-python` 管 MCP client 会话、权限过滤和 tool exposure
3. UI 负责 server 启用、授权、诊断和审批

## 12. 官方参考资料

### 12.1 官方文档和规范

- MCP 介绍：https://modelcontextprotocol.io/docs/getting-started/intro
- MCP 规范总览（2025-06-18）：https://modelcontextprotocol.io/specification/2025-06-18
- 架构：https://modelcontextprotocol.io/specification/2025-06-18/architecture
- 生命周期：https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle
- 传输：https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
- 授权：https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization
- Tools：https://modelcontextprotocol.io/specification/2025-06-18/server/tools
- Resources：https://modelcontextprotocol.io/specification/2025-06-18/server/resources
- Prompts：https://modelcontextprotocol.io/specification/2025-06-18/server/prompts
- Security Best Practices：https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices
- MCP Inspector：https://modelcontextprotocol.io/docs/tools/inspector

### 12.2 官方 SDK

- TypeScript SDK：https://github.com/modelcontextprotocol/typescript-sdk
- Python SDK：https://github.com/modelcontextprotocol/python-sdk

补充说明：

1. 截至 2026-03-08，TypeScript SDK `main` 分支对应 v2，官方 README 仍提示 v2 处于 pre-alpha，生产环境优先看 v1.x 文档和稳定分支。
2. Python SDK 文档已明确把 `Streamable HTTP` 标为 production 推荐传输，并指出 SSE 正在被其替代。

### 12.3 参考实现和生态入口

- 官方 servers 仓库：https://github.com/modelcontextprotocol/servers
- 官方 registry：https://registry.modelcontextprotocol.io/

补充说明：

1. 官方 servers 仓库主要维护少量 reference servers，用于教学和示范。
2. 如果要找更广泛的生产实现，registry 比 README 列表更适合作为入口。

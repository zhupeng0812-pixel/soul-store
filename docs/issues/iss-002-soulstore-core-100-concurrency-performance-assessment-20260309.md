# ISS-002：`soulstore-core` 100 人并发性能评估

> 状态：**评估完成，未做正式压测**
> 日期：2026-03-09
> 范围：`soulstore-core` API、数据库访问、SSE/Bridge WebSocket、文件代理、部署链路
> 评估方式：**基于代码和当前部署脚本的静态评估，不是压测结论**
> 版本决策：**本项不纳入当前 `1.0.0`，延期到 `1.0.x`**

---

## 零、版本决策

本次评估结论用于：

1. 记录 `soulstore-core` 当前距离“100 人高并发”还有哪些结构差距
2. 为 `1.0.x` 留出明确的整改入口

本次**不启动**以下工作：

- realtime state 外移
- 查询重写与数据库索引专项
- 重操作异步化改造
- 正式压测链路

当前 `1.0.0` 只保留：

- 风险认知
- 文档记录
- 后续待办钩子

---

## 一、结论摘要

结论先说：

1. 当前 `soulstore-core` **不适合直接承诺“100 人同时高频操作”**。
2. 如果“100 人并发”指的是 **100 人在线、少量人同时做普通 CRUD / 列表 / 详情查询**，在数据库正常、关闭 debug、避免重操作扎堆的前提下，**有机会支撑**。
3. 如果“100 人并发”指的是 **100 人同时聊天流式、同时文件代理、同时部署/SSH、同时看 Dashboard/Graph**，当前实现 **风险很高**。
4. 当前最关键的结构性问题不是单个 SQL 慢，而是：
   - **实时链路完全依赖进程内内存状态**
   - **部署默认单 worker**
   - **多个热点接口存在全量加载 / N+1 / Python 端聚合**
   - **重操作直接走同步请求链路**

更严格地说，当前系统更接近：

- 可以支撑 `100` 个用户账号同时存在
- 可以支撑 `100` 个用户中少量活跃用户同时做普通管理操作
- **还不能稳妥支撑** `100` 个用户同时做高实时、长连接、重 I/O 的混合负载

---

## 二、评估口径

这份评估把“100 人并发”拆成 4 类场景：

1. **后台管理并发**
   - 列表、详情、创建、更新、少量搜索
2. **可视化与统计并发**
   - Dashboard、Graph、资源概览、Token 汇总
3. **实时会话并发**
   - Chat SSE、Playground SSE、Bridge WebSocket
4. **重操作并发**
   - 部署、停止、重启、文件代理、镜像上传、SSH 执行

如果不区分这 4 类场景，只说“100 并发”，结论会失真。

---

## 三、当前架构现状

### 3.1 运行形态

当前服务是：

- `FastAPI`
- `SQLAlchemy Async + asyncpg`
- `uvicorn`
- `PostgreSQL`
- 无 `Redis`
- 无独立任务队列
- 无独立实时网关

参考：

- `soulstore-core/app/main.py`
- `soulstore-core/app/db/database.py`
- `scripts/deploy/start.sh`

### 3.2 部署默认值

当前部署脚本默认：

- `uvicorn --workers 1`

见：

- `scripts/deploy/start.sh:82`
- `scripts/deploy/start.sh:92`

这不是偶然配置，实际上和当前代码结构强相关，因为实时状态是单进程内存单例。

### 3.3 当前有利因素

也不是全是坏消息，当前代码有一些对性能有利的点：

1. 主框架是 async 栈，普通 I/O 型接口比同步 Flask/Django 形态更有基础优势。
2. LLM 适配层复用了一个全局 `httpx.AsyncClient`，这一点是对的。
   - `soulstore-core/app/services/llm_adapter.py:29`
3. SSH 有连接池复用，而不是每次都重新建连接。
   - `soulstore-core/app/services/ssh_service.py:31`
4. 多数 CRUD 接口是短事务、短 SQL，基础管理接口本身并不算重。

所以问题不是“完全跑不起来”，而是 **一旦并发和数据规模同时上来，当前瓶颈会非常集中地暴露出来**。

---

## 四、核心风险清单

以下按严重度排序。

### 4.1 P0：多 worker 扩容与当前实时架构冲突

这是最重要的问题。

当前这些状态都存在 **进程内内存**：

- Bridge 连接池：`soulstore-core/app/services/bridge_connection_pool.py`
- Chat SSE 订阅表：`soulstore-core/app/services/sse_manager.py`
- Playground SSE 订阅表：`soulstore-core/app/services/playground_sse.py`
- 会话到用户的映射：`soulstore-core/app/services/session_registry.py`

这些模块都用了模块级字典 / 单例：

- `bridge_pool`
- `_subscribers`
- `_registry`

这意味着：

1. 如果 `Bridge WS` 连到了 worker A
2. `Chat SSE` 订阅落到了 worker B
3. `POST /chat/send` 又落到了 worker C

那么消息、事件、token 用量归属都可能出现错位或直接丢失。

因此当前部署默认只能保守地使用：

- `--workers 1`

这直接限制了 CPU 利用率和长连接承载能力。  
换句话说，**当前最自然的扩容手段被架构本身限制住了**。

影响：

- 100 个并发 SSE / WS / 长轮询全部压在单 worker
- 无法通过简单加 worker 获得线性扩容
- 后续横向扩容到多进程 / 多实例也会遇到同样问题

建议：

1. 把 SSE/Bridge/session registry 外移到 `Redis pub/sub + Redis KV`
2. 或拆出独立 realtime gateway
3. 在外移完成前，不要把“加 worker”当成主要扩容手段

---

### 4.2 P1：`chat_service.list_sessions()` 明显 N+1

`chat_service.list_sessions()` 先查会话列表，然后对每个 session 再查两次：

1. 聚合消息数 / 最后消息时间 / 总字符数
2. 第一条用户消息

见：

- `soulstore-core/app/services/chat_service.py:115`
- `soulstore-core/app/services/chat_service.py:133`
- `soulstore-core/app/services/chat_service.py:145`

按当前实现：

- 先 1 次查 `ChatSession`
- 每个会话再 2 次查询

如果一个页面默认 20 个 session：

- 总查询数 = `1 + 20 * 2 = 41`

这在 100 人同时刷新聊天侧边栏时会非常吃数据库连接和 RTT。

建议：

1. 用单条聚合 SQL 一次性拿到 `message_count / last_message_at`
2. 用窗口函数或子查询一次性拿到首条用户消息
3. 避免 Python 循环里逐条 `db.execute()`

---

### 4.3 P1：多个热点接口是“先全量拉出，再在 Python 聚合”

这类问题在小数据集没感觉，一旦数据量涨起来会明显放大。

#### Dashboard

`/dashboard/stats` 会先把实例和 ECS 整批加载到内存，然后在 Python 中做：

- 在线数统计
- 状态分布
- attention list
- ECS overview

见：

- `soulstore-core/app/api/dashboard.py:107`
- `soulstore-core/app/api/dashboard.py:117`
- `soulstore-core/app/api/dashboard.py:126`

#### Graph

`graph_service.get_topology()` 会把：

- Souls
- Users
- Shells
- Possessions
- OpenClawInstances
- ECS

分段全部拉出，再在 Python 拼图。  
聚焦视图 `_focused_topology()` 里也有多次串行查询。

见：

- `soulstore-core/app/services/graph_service.py:49`
- `soulstore-core/app/services/graph_service.py:74`
- `soulstore-core/app/services/graph_service.py:95`
- `soulstore-core/app/services/graph_service.py:143`

#### Token Usage Summary

`/token-usage/summary` 直接把统计窗口内的所有记录拉到内存后做汇总。

见：

- `soulstore-core/app/api/token_usage.py:105`
- `soulstore-core/app/api/token_usage.py:110`

#### Heartbeat Loop

每 30 秒一次全表扫描所有 `OpenClawInstance`，再逐条比对连接状态。

见：

- `soulstore-core/app/services/heartbeat_monitor.py:15`
- `soulstore-core/app/services/heartbeat_monitor.py:32`

影响：

- 接口耗时和数据规模线性增长
- 增加 DB -> App 的数据搬运成本
- 单 worker 事件循环更容易被大对象序列化和 Python 聚合拖慢

建议：

1. Dashboard 和 Token Usage 尽量改成 SQL 聚合
2. Graph 默认只返回裁剪视图，完整拓扑改成显式重接口
3. Heartbeat 改成增量更新或以 bridge 事件为主、定时任务兜底
4. 对 Dashboard / Graph 增加短 TTL 缓存（5s~30s）

---

### 4.4 P1：数据库连接池没有按生产并发做显式配置

当前 engine 创建几乎没有任何生产调优：

- 只传了 `echo=settings.debug`

见：

- `soulstore-core/app/db/database.py:8`
- `soulstore-core/app/db/database.py:11`

缺失项包括：

- `pool_size`
- `max_overflow`
- `pool_timeout`
- `pool_pre_ping`
- `pool_recycle`

风险：

1. 默认连接池容量对 100 并发可能偏小
2. 高峰时容易排队
3. 数据库短抖动后没有明显的连接健康保护

建议起步值：

- `pool_size = 20`
- `max_overflow = 20`
- `pool_timeout = 30`
- `pool_pre_ping = True`
- `pool_recycle = 1800`

最终值仍要靠压测和数据库规格确认。

---

### 4.5 P1：部署、SSH、文件代理都在请求链路里做重 I/O

这一类接口不是“慢一点”，而是会直接占用 worker 生命周期。

典型包括：

- `deploy_openclaw_instance()`
- `stop_openclaw_instance()`
- `restart_openclaw_instance()`
- `get_openclaw_instance_logs()`
- 文件代理接口

见：

- `soulstore-core/app/api/shells.py:483`
- `soulstore-core/app/services/deploy_service.py:844`
- `soulstore-core/app/api/openclaw_files.py:54`
- `soulstore-core/app/services/ssh_service.py:213`

这些路径里会做：

- SSH 连接与远程命令
- docker compose
- 配置文件写入
- 文件读写
- sidecar 代理

而且多数仍然是同步等待 HTTP 返回。

影响：

- 一个慢部署请求就会长时间占着 worker
- 高峰期管理面会明显卡顿
- 100 并发里只要混入少量这类请求，就会放大尾延迟

建议：

1. 部署类操作改成任务队列，不在 API 请求里长时间等待
2. 文件上传/下载改成真正流式代理，避免整包进内存
3. 管理面接口和实时聊天接口最好做隔离

---

### 4.6 P1：当前文件接口存在整包读内存

两个明显点：

#### Shell Files

`put_shell_file()` 先 `await request.body()`，整包读入内存，再转发。

见：

- `soulstore-core/app/api/shell_files.py:98`

#### OpenClaw Files

`proxy_file_request()` 也是整包 HTTP 请求/响应拼接处理，不是端到端 streaming。

见：

- `soulstore-core/app/services/ssh_service.py:213`
- `soulstore-core/app/api/openclaw_files.py:80`

这类实现对 100 人并发做大文件操作时很危险：

- 内存放大
- GC 压力
- 单 worker 阻塞时间变长

---

### 4.7 P1：缺少针对查询模式的复合索引

从模型定义看，很多热点过滤条件没有对应复合索引。

典型例子：

#### Chat

查询常见条件是：

- `(instance_id, session_key)` 取消息
- `(instance_id, session_key, created_at)` 排序
- `(instance_id, owner_id, deleted_at, updated_at)` 取会话列表

但模型里当前明显看到的只有：

- `ChatMessage.session_key index=True`
- `AgentRun.session_key index=True`
- `AgentRun.run_id index=True`

见：

- `soulstore-core/app/models/chat.py:27`

#### Playground

常见过滤是：

- `session_id + created_at`
- `user_id + deleted_at + updated_at`

但 `model_test_sessions` / `model_test_messages` 里没看到对应索引。

见：

- `soulstore-core/app/models/model_test.py:11`
- `soulstore-core/app/models/model_test.py:34`

#### Shell / OpenClaw

常见过滤是：

- `org_id`
- `owner_id`
- `ecs_id`
- `shell_type`

但模型层没有显式索引。

见：

- `soulstore-core/app/models/shell.py:10`
- `soulstore-core/app/models/openclaw_instance.py:21`

短期内数据量小不明显，数据一上来会直接影响 100 并发下的 P95/P99。

---

### 4.8 P2：部分接口反复创建短生命周期 `httpx.AsyncClient`

这不是最致命的问题，但在中高并发下会浪费连接建立和 TLS 复用机会。

典型位置：

- `shell_files.py`
- `dingtalk_service.py`

见：

- `soulstore-core/app/api/shell_files.py:43`
- `soulstore-core/app/api/shell_files.py:71`
- `soulstore-core/app/services/dingtalk_service.py:23`

相对而言，`llm_adapter` 的做法更合理，它复用了一个全局 `AsyncClient`：

- `soulstore-core/app/services/llm_adapter.py:29`

---

### 4.9 P2：`BackgroundTasks` 不是可靠队列，也没有并发治理

当前几个异步任务是直接依赖 FastAPI 的 `BackgroundTasks` 或本地协程：

- soul sync background
- playground LLM stream

见：

- `soulstore-core/app/api/souls.py`
- `soulstore-core/app/api/playground.py:173`

问题在于：

1. 它不是持久任务队列
2. 没有重试
3. 没有并发上限
4. worker 崩了任务就没了

对 100 并发来说，这会让“系统看起来还能跑”，但稳定性和可预测性都不够。

---

### 4.10 P2：默认 `debug=True`，生产若忘记关闭会拖吞吐

配置默认：

- `debug = True`

见：

- `soulstore-core/app/config.py:11`

同时 `database.py` 会把这个值传给 engine echo：

- `soulstore-core/app/db/database.py:8`

如果线上忘了覆盖环境变量：

- SQL echo
- 大量 debug 日志
- 更高 I/O 压力
- 更难看清真正热点

这不是 100 并发的主因，但会明显放大问题。

---

## 五、按场景给出的支撑判断

### 5.1 100 人在线，后台 CRUD 为主

**判断：谨慎乐观，但需要基本调优。**

前提：

- 生产关闭 debug
- PostgreSQL 正常
- 以列表/详情/编辑类接口为主
- 不大量刷 Dashboard / Graph
- 不混入大量部署和文件操作

这个场景下，当前 async 栈不是完全扛不住。

### 5.2 100 人同时刷新 Dashboard / Graph / 统计

**判断：不建议承诺。**

原因：

- Dashboard 有整批加载 + Python 聚合
- Graph 有多轮查询 + 内存拼图
- Token summary 直接把统计窗口内数据拉到内存

这些接口更像“数据规模敏感型”，不是“纯并发敏感型”。

### 5.3 100 人同时聊天流式

**判断：当前不稳。**

原因：

1. SSE / Bridge / session registry 全是单进程内存态
2. 默认只能单 worker
3. 长连接、DB 写入、外部桥接事件全部堆在同一个进程模型里

如果只是少量并发聊天，能跑。  
如果要把“100 人同时聊天流式”作为承诺口径，当前还不够。

### 5.4 100 人同时做部署 / 文件代理 / SSH

**判断：当前不具备。**

原因：

- 请求路径里直接做 SSH / docker compose / 文件代理
- 大文件和长操作会拖住 worker
- 没有任务队列和资源隔离

这类操作需要单独排队和限流。

---

## 六、优先级建议

### 6.1 要先做的事情（支撑 100 并发的最小前置）

1. **先解决多 worker 不安全**
   - 把 `bridge_pool / sse_manager / playground_sse / session_registry` 外移
   - 或拆出独立 realtime 层

2. **给数据库连接池显式配置**
   - `pool_size / max_overflow / pool_pre_ping / pool_timeout`

3. **修掉明显 N+1 和全量聚合热点**
   - `chat_service.list_sessions()`
   - `dashboard/stats`
   - `token-usage/summary`
   - `graph_service`

4. **补关键索引**
   - chat message / session
   - model test session / message
   - shell / openclaw 常见过滤字段

5. **生产默认关闭 debug**
   - 避免 SQL echo 和过量日志

### 6.2 第二层要做的事情（把“能跑”变成“能稳”）

1. 把部署/重启/停止改成异步任务队列
2. 文件代理改成真正流式透传
3. 给 Dashboard / Graph 增加短缓存
4. 给管理重操作增加限流与并发槽位

### 6.3 第三层要做的事情（真正面向可扩展）

1. 接入 `Redis`
   - pub/sub
   - session mapping
   - 分布式限流
   - 短 TTL 缓存
2. 拆分 realtime 与 admin plane
3. 建立正式压测链路
   - `k6` 或 `Locust`
   - 按 4 类场景分别压

---

## 七、建议的容量口径

在改造前，建议对外和对内统一使用下面的口径：

> `soulstore-core` 当前目标不是“100 人同时重实时操作”，而是“100 人规模团队使用下，后台管理与日常操作稳定，不出现致命错误”。

更保守一点，可以写成：

- 支持 100 用户规模团队
- 支持中低强度并发访问
- 聊天流式、文件代理、部署操作不计入同一并发口径

这样更贴近当前代码现实。

---

## 八、最终判断

如果只问一句“现在能不能支撑 100 人并发”：

- **作为用户规模口径：可以朝这个目标推进**
- **作为同时高频操作口径：当前不能直接背书**

当前最大的限制不是 FastAPI，也不是 Python，而是：

1. **实时状态内存化，导致扩 worker 受阻**
2. **热点接口缺少数据库侧聚合与索引**
3. **重 I/O 管理操作直接走请求链路**

所以接下来的正确顺序不是先盲目压测，而是先做一轮结构性收敛，然后再做正式压测。

---

## 九、建议的下一步落地顺序

建议按下面顺序推进：

1. 先做一轮性能整改计划
2. 先修 `P0/P1` 级结构问题
3. 再补 `k6/Locust` 压测脚本
4. 再给出“100 并发”可验证口径

如果要进入实施阶段，最值得先开的 3 个任务是：

1. `realtime-state` 外移改造（Redis / pubsub）
2. `chat session list + dashboard + token summary` 查询重写
3. `chat / playground / shell / model_test` 相关索引补齐

---

## 十、`1.0.x` 待办钩子

当前先不做实现，后续进入 `1.0.x` 时按下面 5 个钩子展开：

1. `core-perf-001-realtime-state`
   - 外移 `bridge_pool / sse_manager / playground_sse / session_registry`
2. `core-perf-002-hot-query-rewrite`
   - 重写 `chat_service.list_sessions`
   - 重写 `dashboard / token-usage / graph` 热点查询
3. `core-perf-003-db-pool-and-indexes`
   - 补 engine pool 配置
   - 补 chat / playground / shell / openclaw 关键索引
4. `core-perf-004-heavy-ops-async`
   - 部署、重启、文件代理、镜像上传移出同步请求链路
5. `core-perf-005-load-test`
   - 用 `k6` 或 `Locust` 做 100 用户规模压测

在这 5 个钩子完成前，不建议把 `soulstore-core` 的对外口径升级为“100 人同时高频重操作已验证”。

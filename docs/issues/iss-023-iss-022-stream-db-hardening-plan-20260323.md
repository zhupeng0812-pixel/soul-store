# ISS-023：ISS-022 后续补强方案（数据库会话生命周期治理）

> 状态：部分实现（阶段 1-2 已完成，阶段 3-4 待实施）  
> 日期：2026-03-23  
> 关联议题：`ISS-022`  
> 目标环境：生产机 `121.40.85.95` 与后续标准部署环境  
> 范围：`deploy/`、`scripts/deploy/`、`soulstore-core/app/db/`、`soulstore-core/app/api/`、`soulstore-core/app/services/`、`soulstore-core/tests/`

---

## 一、背景

`ISS-022` 已确认并修复了事故主路径：流式接口把请求级 DB session 挂进长连接生命周期，导致 PostgreSQL 出现大量 `idle in transaction`，最终打满 SQLAlchemy 连接池。

当前热修已经让生产恢复，但它本质上仍是“主路径止血”，还没有把以下几类风险彻底收口：

1. 数据库侧没有兜底超时，当前线上 `idle_in_transaction_session_timeout = 0`
2. 应用侧没有针对 `QueuePool TimeoutError` / `idle in transaction` 的持续观测
3. 长连接路由的 DB 依赖约束还主要靠人工约定
4. `get_db()` 仍采用“请求结束统一 commit/rollback”的语义，长连接与普通请求共享同一套会话模型

因此，`ISS-022` 需要一个补强方案，把“这次修好了”推进到“同类问题不容易再次发生”。

---

## 二、目标与非目标

### 2.1 目标

1. 数据库侧具备强制回收闲置事务的保护阀。
2. 应用侧能尽早发现连接池耗尽、闲置事务堆积、长连接误持有 DB session。
3. 流式 / WebSocket / 其他长生命周期路由形成可测试、可回归的约束。
4. 逐步拆开“读接口自动 commit”和“写接口显式事务”的耦合。

### 2.2 非目标

1. 不在本轮直接建设完整通知中心或统一告警平台。
2. 不在本轮一次性重写所有 API 路由的事务管理方式。
3. 不靠单纯调大 SQLAlchemy pool 参数来掩盖会话泄漏问题。

---

## 三、方案对比

### 方案 A：只补 PostgreSQL 超时和连接池参数

做法：

1. 配 `idle_in_transaction_session_timeout`
2. 视情况调大 `pool_size` / `max_overflow`

优点：

1. 变更最小，恢复速度快
2. 对现有代码侵入低

缺点：

1. 只能缓解，不能发现新的路由回归
2. 无法建立应用层可观测性
3. 无法解决 `get_db()` 事务语义过宽的问题

结论：不推荐单独采用。

### 方案 B：一次性重构所有 DB session 语义

做法：

1. 废弃现有 `get_db()`
2. 全仓库切到显式事务 / 读写分离
3. 批量改造所有路由与服务

优点：

1. 模型最干净
2. 长期一致性最好

缺点：

1. 改动面太大，回归成本高
2. 容易在与业务无关的地方引入新故障
3. 不适合作为事故后的第一轮补强

结论：方向正确，但不适合当前窗口。

### 方案 C：分阶段补强，先兜底与观测，再逐步拆语义

做法：

1. 先加数据库侧超时保护
2. 再补应用内监控、健康暴露、回归测试
3. 最后渐进式拆分读写会话语义

优点：

1. 风险可控，能快速提升故障免疫力
2. 每一阶段都可单独上线和验证
3. 符合当前代码基线和生产窗口

缺点：

1. 中间阶段会同时存在旧语义与新语义
2. 需要用规范和测试防止迁移半途而废

结论：**推荐采用方案 C。**

---

## 四、推荐实施方案

### 阶段 1：数据库侧保护阀

目标：即使应用再出现类似缺陷，也不要无限期堆积 `idle in transaction`。

建议：

1. 为 PostgreSQL 配置 `idle_in_transaction_session_timeout=60000`，优先取 `60s`
2. 在部署脚本中把该参数显式化，而不是只在现场手工设置
3. 在部署状态输出中展示当前超时配置，方便验收
4. 对非 compose 托管的外部 PostgreSQL，补一份 DBA/运维侧设置说明，不能假定由应用发布脚本自动生效

建议涉及文件：

1. `deploy/docker-compose.postgres.yml`
2. `deploy/env/postgres.env.example`
3. `scripts/deploy/status.sh`

实现建议：

1. 在 `deploy/docker-compose.postgres.yml` 中为 `postgres` 增加 `command:`，通过环境变量注入 `-c idle_in_transaction_session_timeout=...`
2. 在 `deploy/env/postgres.env.example` 中新增类似 `SOUL_DEPLOY_DB_IDLE_IN_TX_TIMEOUT_MS=60000`
3. 在 `scripts/deploy/status.sh` 中追加当前超时值输出，避免部署后还要人工 `SHOW`
4. 若生产 PostgreSQL 为外部服务，则通过 `SOUL_DEPLOY_DB_*` 环境变量直连查询配置值；若权限不足，则输出“需要 DBA/运维确认”

验收标准：

1. `SHOW idle_in_transaction_session_timeout` 返回 `60s` 或 `1min`
2. 重启 PostgreSQL 后该值仍然生效

### 阶段 2：应用侧可观测性与最小告警

目标：在连接池耗尽前，应用自己能暴露出“快出事了”的信号。

建议：

1. 保持公共 `/health` 简洁，不直接塞过多内部细节
2. 新增一个 admin-only 的数据库运行态接口，暴露：
   - 连接池状态
   - `idle in transaction` 数量
   - 最老闲置事务时长
3. 增加一个后台巡检循环，周期性检查数据库运行态；超过阈值时写结构化 `warning/error` 日志

建议涉及文件：

1. `soulstore-core/app/main.py`
2. `soulstore-core/app/api/health_monitor.py` 或新增 `soulstore-core/app/api/runtime_health.py`
3. `soulstore-core/app/services/` 下新增数据库巡检服务
4. `soulstore-core/tests/test_api.py`

实现建议：

1. 参考 `heartbeat_loop()` 与 `token_reconciliation_loop()` 的模式，在 `lifespan` 中挂一个 `db_guard_loop()`
2. 巡检内容优先做两项：
   - PostgreSQL `pg_stat_activity` 中 `idle in transaction` 统计
   - SQLAlchemy pool 当前状态字符串与关键数值
3. 告警第一版先落结构化日志，不引入额外通知系统
4. 后续如需接入飞书/通知中心，再以这些结构化日志或 admin 接口为上游

验收标准：

1. 人为制造 `idle in transaction` 时，巡检日志能在一个周期内报出
2. admin-only 运行态接口能看到 DB 子状态
3. `/health` 仍保持向后兼容

### 阶段 3：长连接路由约束固化

目标：禁止未来把请求级 `get_db()` / `get_current_user()` 再带回长连接路由。

现状：

1. 当前代码里只有 3 个 `StreamingResponse` 路由，已全部热修
2. 当前只有 1 个 WebSocket 路由 `bridge/ws`，它使用独立 `async_session()`，不持有请求级 `get_db()`
3. 现有测试 `tests/test_stream_db_lifecycle.py` 已覆盖当前 3 条流路由，但仍是“点名式”校验

建议：

1. 扩展 `tests/test_stream_db_lifecycle.py`，把所有长生命周期路由收敛成一个显式清单
2. 对这些路由统一断言：
   - 不能依赖 `get_db`
   - 不能依赖 `get_current_user`
   - 如需鉴权，必须使用短生命周期依赖或路由内局部 `async_session()`
3. 为 WebSocket 路由加入同类约束测试

建议涉及文件：

1. `soulstore-core/tests/test_stream_db_lifecycle.py`
2. `soulstore-core/app/auth/deps.py`
3. `soulstore-core/app/api/chat.py`
4. `soulstore-core/app/api/playground.py`
5. `soulstore-core/app/api/llm_gateway.py`
6. `soulstore-core/app/api/bridge.py`

实现建议：

1. 不做复杂 AST 扫描；改为维护一份明确的“长生命周期路由清单”
2. 这样可读性高，误报少，也便于后续新增 SSE / WebSocket 路由时显式登记

验收标准：

1. 任意长连接路由重新引入 `get_db` 时，测试立即失败
2. 新增长连接路由时，必须同步更新清单，否则 review 视为不完整

### 阶段 4：数据库会话语义渐进式拆分

目标：降低 `get_db()` 的隐式事务语义，把读请求和写请求分开治理。

现状：

`app/db/database.py:get_db()` 仍在依赖退出时统一 `commit/rollback`。  
这对普通请求虽然方便，但会让“事务边界 = 请求生命周期”，属于偏宽的默认语义。

建议：

1. 保留现有 `get_db()` 一段时间，避免一次性大改
2. 新增只读会话依赖，例如 `get_read_db()`：
   - 不做隐式 `commit`
   - 结束时只关闭或回滚
3. 新增显式写事务模式，例如：
   - 路由内 `async with async_session() as db: ... await db.commit()`
   - 或新的 `get_write_db()` 约束写路由显式提交
4. 新代码默认不用“读也 commit”的模式

第一批建议迁移对象：

1. 认证依赖与权限检查链路
2. 所有长连接相关路由
3. 纯读型、调用频繁的列表接口

建议涉及文件：

1. `soulstore-core/app/db/database.py`
2. `soulstore-core/app/auth/deps.py`
3. 高频只读 API 模块
4. 对应测试文件

验收标准：

1. 长连接不再依赖请求生命周期事务
2. 读接口默认不产生无意义 `commit`
3. 写接口事务边界更显式，可单独 review

---

## 五、建议实施顺序

1. 先做阶段 1：数据库保护阀
2. 再做阶段 2：可观测性与最小告警
3. 同时完成阶段 3：把长连接路由约束固化到测试
4. 最后按模块推进阶段 4：读写会话语义拆分

原因：

1. 阶段 1 和阶段 2 见效最快，能先降低再次事故的概率
2. 阶段 3 成本低、收益高，适合和阶段 2 一起补
3. 阶段 4 风险最高，应该在可观测性和测试护栏具备后再做

---

## 六、验证与回滚策略

### 6.1 验证

1. 部署后确认 `SHOW idle_in_transaction_session_timeout`
2. 保持一条真实 SSE，确认 `idle in transaction` 不增长
3. 人工造一个闲置事务，确认巡检日志或 admin 接口能发现
4. 运行 `tests/test_stream_db_lifecycle.py`
5. 扩展 `/health` 或新 admin 接口的 API 测试

### 6.2 回滚

1. 阶段 1 可单独回退 PostgreSQL 参数
2. 阶段 2 和阶段 3 以应用提交粒度回滚
3. 阶段 4 必须按模块小步提交，禁止合并成一次性大改

---

## 七、待确认问题

1. `idle_in_transaction_session_timeout` 取值先定 `60s` 还是 `120s`？
2. 数据库运行态接口放到现有 `health_monitor` 命名空间，还是新建独立 `runtime_health` 路由？
3. 运行态细节是否只放 admin-only 接口，不扩展公共 `/health`？
4. 若未来某些环境不是 compose 托管 PostgreSQL，数据库参数是否需要补一份 DBA 手工变更说明？

---

## 八、建议结论

建议按“**数据库保护阀 + 应用观测 + 长连接测试护栏 + 渐进式事务语义拆分**”四条线推进，不做一次性大改。

这条路径的优点是：

1. 能先把最危险的事故重演路径堵住
2. 能在下一次异常前给出信号
3. 能把“经验性修复”逐步沉淀为系统约束

如果本方案确认，可以再继续拆成正式实施计划和提交顺序。

---

## 九、实施进展（2026-03-23）

已落地：

1. 阶段 1：PostgreSQL compose 配置新增 `idle_in_transaction_session_timeout` 参数入口，并在 deploy 状态输出中展示当前值；对外部 PostgreSQL 也支持基于环境变量直连查询。
2. 阶段 2：新增 admin-only 数据库运行态接口、后台 `db_guard_loop()` 和前端监控页入口，可观测并查询 `idle in transaction` 与连接池占用情况。

本轮新增/修改的主要文件：

1. `deploy/docker-compose.postgres.yml`
2. `deploy/env/postgres.env.example`
3. `deploy/env/soulstore-core.env.example`
4. `scripts/deploy/status.sh`
5. `soulstore-core/app/config.py`
6. `soulstore-core/app/main.py`
7. `soulstore-core/app/api/runtime_health.py`
8. `soulstore-core/app/services/db_guard_service.py`
9. `soulstore-core/app/schemas/runtime_health.py`
10. `soulstore-core/tests/test_db_guard_service.py`

仍待实施：

1. 阶段 3：长连接路由约束清单与扩展回归测试
2. 阶段 4：`get_db()` 语义渐进式拆分

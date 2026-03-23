# ISS-022：soulstore-core 流式接口持有请求级 DB 会话导致生产连接池耗尽

> 状态：已修复  
> 发现日期：2026-03-23  
> 处理日期：2026-03-23  
> 影响环境：生产机 `121.40.85.95`  
> 模块：`soulstore-core/app/auth/deps.py`、`soulstore-core/app/api/chat.py`、`soulstore-core/app/api/playground.py`、`soulstore-core/app/api/llm_gateway.py`

---

## 一、问题现象

`2026-03-23 16:43 CST` 现场排查时，生产机上的 `soulstore-core` 进程、`soul-ui` 进程和 PostgreSQL 进程都还在运行：

1. `uvicorn` 仍监听 `0.0.0.0:8000`
2. `soul-ui` 仍监听 `0.0.0.0:7174`
3. PostgreSQL 仍监听 `127.0.0.1:5432`
4. `GET /health` 返回 `200 OK`

但用户侧已经出现“`soulstore-core` 连不上”的现象，具体表现为：

1. `GET /api/v1/chat/sessions` 间歇性返回 `500`
2. `GET /api/v1/chat/messages` 间歇性返回 `500`
3. chat 页面反复重连 SSE
4. 日志持续出现 SQLAlchemy `QueuePool` 超时

这说明故障不是“进程挂掉”，而是应用层数据库连接池被耗尽后，正常请求无法再拿到连接。

---

## 二、根因分析

根因是：多个流式接口把请求级数据库会话绑定到了整个流响应生命周期，导致连接长期处于 `idle in transaction`，最终耗尽 SQLAlchemy 默认连接池。

### 2.1 请求级 `get_db()` 在流结束前不会释放会话

`soulstore-core/app/db/database.py` 中，`get_db()` 的提交/回滚发生在依赖退出时。  
对于普通短请求，这没有问题；但对 `StreamingResponse` 来说，依赖会一直等到流结束后才退出。

### 2.2 流式接口直接依赖了 `get_db()` / `get_current_user()`

事故发生前，以下路径都直接或间接持有请求级 DB session：

1. `GET /api/v1/chat/stream`
2. `GET /api/v1/playground/sessions/{session_id}/stream`
3. `POST /api/v1/llm-gateway/v1/chat/completions` 的 stream 模式
4. `POST /api/v1/llm-gateway/v1/responses` 的 stream 模式

其中 `get_current_user()` 自身也会查询数据库读取用户，因此即使路由本身不显式声明 `db`，也依然可能把数据库会话带进长连接生命周期。

### 2.3 PostgreSQL 现场证据与代码链路完全一致

排查时，`pg_stat_activity` 中存在 `15` 个 `idle in transaction` 会话，全部等待在 `ClientRead`，最后执行的 SQL 都是：

`SELECT users ...`

这与认证依赖 `get_current_user()` 的用户查询完全吻合。  
同时，应用日志报错为：

`QueuePool limit of size 5 overflow 10 reached`

这与现场的 `15` 个闲置事务会话数量完全对上，说明连接池不是“偶发慢”，而是被泄漏的会话长期占满。

### 2.4 前端重复建流放大了问题

访问日志显示，在普通 `chat/messages` / `chat/sessions` 开始 `500` 前，已经存在多次 `GET /api/v1/chat/stream` 反复建立的记录。  
因此，本次问题的放大链路是：

1. SSE 长连接持有 DB 会话不释放
2. 客户端重连和多实例 chat 使用叠加，持续新增会话
3. PostgreSQL 中出现大量 `idle in transaction`
4. SQLAlchemy 连接池耗尽
5. 普通列表/消息接口开始 `500`

---

## 三、现场证据

### 3.1 健康检查仍正常

故障发生时：

1. `GET /health` 返回 `200`
2. 响应体包含 `{"status":"ok","bridge_connections":44}`，后续恢复后变为 `45`

说明 bridge 与服务主进程本身未崩溃。

### 3.2 `pg_stat_activity` 直接显示连接泄漏

现场查询结果：

1. `idle in transaction = 15`
2. `wait_event_type = Client`
3. `wait_event = ClientRead`
4. 最老事务从 `2026-03-23 11:04 CST` 一直悬挂到排查时

### 3.3 应用日志显示连接池超时

生产日志中持续出现：

1. `sqlalchemy.exc.TimeoutError`
2. `QueuePool limit of size 5 overflow 10 reached`
3. 随后普通 chat 读接口返回 `500 Internal Server Error`

### 3.4 访问日志时序

访问日志可见：

1. 同一批实例的 `GET /api/v1/chat/stream` 被频繁建立
2. 随后 `GET /api/v1/chat/sessions` 开始返回 `500`
3. `GET /api/v1/chat/messages` 也开始返回 `500`

这与“长连接先耗尽池，再拖死短请求”的推断一致。

---

## 四、解决方案

本次采用“最小热修 + 生产恢复”策略，没有先做大范围架构调整。

### 4.1 新增流式认证依赖

在 `soulstore-core/app/auth/deps.py` 中：

1. 抽出 `_resolve_current_user(...)`
2. 保留原有 `get_current_user(...)` 给短请求继续使用
3. 新增 `get_current_user_stream(...)`

`get_current_user_stream(...)` 使用独立短生命周期 `async_session()` 完成鉴权查询，认证完成后立即释放会话，不把请求级 DB session 带进流式响应。

### 4.2 chat SSE 改为短生命周期鉴权 + 短会话实例校验

在 `soulstore-core/app/api/chat.py` 中：

1. `/chat/stream` 改用 `get_current_user_stream`
2. 用一次短生命周期 `async_session()` 做实例权限校验
3. 校验结束后再返回 `StreamingResponse`

这样 SSE 建立后，不再持有请求级数据库连接。

### 4.3 playground SSE 改为流式专用用户依赖

在 `soulstore-core/app/api/playground.py` 中：

1. `/playground/.../stream` 改用 `get_current_user_stream`

该路由原本虽然没有显式 `db` 参数，但仍通过 `get_current_user()` 间接持有了数据库会话。

### 4.4 llm-gateway 流式请求拆成两个短事务阶段

在 `soulstore-core/app/api/llm_gateway.py` 中：

1. 路由级去掉 stream 请求上的 `Depends(get_db)`
2. 流开始前，用一个短生命周期 `async_session()` 完成鉴权、路由解析、配额预留、请求记录创建和 runtime 调用
3. 流结束后，在 `finally` 中重新打开一个短生命周期 `async_session()`，写回 `LLMGatewayRequest` 状态和 token usage

这样不会再把整条流挂在一个数据库事务上。

### 4.5 生产恢复动作

`2026-03-23 16:54-16:59 CST` 完成以下动作：

1. 将热修文件同步到生产仓库和当前 release
2. 首次重启时发现当前 release 的 `chat.py` 与 release 内 `model_names.py` 版本不匹配
3. 再补同步当前仓库版本的 `app/utils/model_names.py`
4. 重新执行 `bash scripts/deploy/start.sh`
5. 服务正常启动

---

## 五、验证结果

### 5.1 本地验证

新增回归测试：

- `soulstore-core/tests/test_stream_db_lifecycle.py`

验证目标：

1. `chat/stream` 路由不再直接依赖请求级 `get_db`
2. `playground stream` 路由不再间接依赖请求级 `get_db`
3. `llm-gateway` 的 stream 路由不再挂请求级 `get_db`

执行结果：

`cd soulstore-core && .venv/bin/pytest tests/test_stream_db_lifecycle.py -q`

结果：`3 passed`

同时执行了：

`python -m py_compile app/auth/deps.py app/api/chat.py app/api/playground.py app/api/llm_gateway.py tests/test_stream_db_lifecycle.py`

结果：通过。

注：依赖真实 PostgreSQL 的本地集成测试在当前沙箱环境中无法连接 `127.0.0.1:5432`，因此未作为本次收尾的最终证据。

### 5.2 生产验证

恢复后在生产机验证：

1. `bash scripts/deploy/status.sh` 显示 `soulstore-core` 与 `soul-ui` 均运行中
2. `GET /health` 返回 `200 OK`
3. PostgreSQL `idle in transaction` 基线值为 `0`
4. 维持一条真实 `GET /api/v1/chat/stream` 连接 1 秒后，再查 `idle in transaction`，结果仍为 `0`
5. 最新日志中未再出现新的 `QueuePool limit of size 5 overflow 10 reached`

这说明本次热修已经覆盖事故主路径，不再复现“流连接建立后数据库会话悬挂”的现象。

---

## 六、后续建议

本次事故已恢复，但建议继续补几项防线：

1. 为 PostgreSQL 设置 `idle_in_transaction_session_timeout`，避免同类问题再次把连接池耗尽。
2. 为 `QueuePool TimeoutError`、`idle in transaction` 数量增加监控与告警。
3. 对全仓库所有 `StreamingResponse` / `WebSocket` 路由做一次审计，确认没有其他请求级 `get_db()` 被长期持有。
4. 评估把“读接口自动 `commit`”与“写接口显式事务”进一步拆开，减少未来长连接与自动事务语义耦合。

---

## 七、结论

本次故障不是“服务进程挂掉”，而是：

1. 流式接口把请求级数据库会话带进了长连接生命周期
2. 会话长期停留在 PostgreSQL `idle in transaction`
3. 连接池达到 `5 + 10` 上限后，普通接口开始持续 `500`

热修后，生产已恢复，且已通过“真实流连接存活时 `idle in transaction` 仍为 `0`”这一关键验证。

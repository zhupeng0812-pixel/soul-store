# ISS-024：OpenClaw 跨地域部署时长事务导致 DB Session 失效，实例状态写回失败

> 状态：已修复，待发布  
> 发现日期：2026-03-27  
> 修复日期：2026-03-27  
> 影响环境：`121.40.85.95` 上的 `soulstore-core` 部署远端东京 ECS `8.216.49.134`  
> 关联模块：`soulstore-core/app/services/deploy_service.py`、`soulstore-core/app/services/ssh_service.py`

---

## 一、问题现象

日本东京 ECS 上重复部署 OpenClaw 实例时，前端和实例健康状态出现如下错误：

```text
Deploy task crashed: This Session's transaction has been rolled back due to a previous exception during flush.
To begin a new transaction with this Session, first issue Session.rollback().
Original exception was: Can't reconnect until invalid transaction is rolled back.
Please rollback() fully before proceeding
```

同时，这台 ECS 之前已经确认可以通过公网访问杭州 ACR，并且在预热镜像后，旧代码有时可以成功部署。这说明问题不是单纯的 ACR 不可达，而是部署链路本身对慢操作不够稳健。

---

## 二、复现条件

满足以下条件时，问题容易稳定出现：

1. 目标 ECS 位于跨地域或海外机房，部署过程中的 SSH / Docker 操作明显慢于同地域 ECS
2. 部署链路包含 `docker login`、镜像检查、镜像传输、`docker load`、`docker compose up` 等长耗时步骤
3. Core 在同一个 SQLAlchemy `AsyncSession` / 同一个数据库事务里串行执行“查库 + 远端操作 + 状态写回”
4. PostgreSQL 配置了较短的 `idle_in_transaction_session_timeout`

在本次现场，`121.40.85.95` 上 PostgreSQL 的该参数为：

```text
idle_in_transaction_session_timeout: 1min
```

---

## 三、直接现象与误导点

从表面看，错误像是数据库写回失败：

1. 实例部署任务最终被标记为 `crashed`
2. 错误信息指向 `Session.rollback()` / `invalid transaction`
3. 前端看到的是部署失败，而不是某条具体的远端命令超时

这类错误很容易误导成：

1. “数据库偶发断连”
2. “SQLAlchemy session 用法有问题，但根因不明”
3. “只要把镜像提前拉好就行”

实际上，这个报错是二次异常，不是第一现场。

---

## 四、根因分析

根因是：部署流程把数据库事务挂进了长时间远端操作，事务在等待期间被 PostgreSQL 空闲事务超时杀掉；随后代码继续使用同一个 session 做 `flush()` / `commit()`，于是抛出了包装后的 `PendingRollbackError` 类错误。

### 4.1 旧部署流程的事务边界过大

`deploy_instance(...)` 的旧逻辑大致是：

1. 创建 deploy log 并 `flush()`
2. 查询 ECS / 实例 / 镜像 / 运行时配置
3. 直接进入远端 SSH / SFTP / Docker 操作
4. 远端步骤完成后，再继续 `flush()` 写实例状态、deploy log、同步时间等字段

问题在于：第 2 步和第 4 步之间，事务一直没有结束。

### 4.2 远端步骤越慢，越容易触发空闲事务超时

部署里虽然 CPU 不忙，但数据库事务已经打开。  
当代码在等待这些远端动作时：

1. `docker login`
2. 远端镜像检查
3. 归档上传 / `docker load`
4. 运行时配置文件上传
5. 渠道插件安装
6. `docker compose up -d`

数据库连接对 PostgreSQL 来说就是一个“打开但空闲的事务”。

在东京链路下，这些步骤更容易超过 1 分钟，于是 PostgreSQL 主动关闭该事务。

### 4.3 当前报错不是根因，而是“坏事务被继续使用”

真正的故障链是：

```text
deploy_instance 打开事务
        ↓
进入长时间 SSH / Docker 远端步骤
        ↓
PostgreSQL 触发 idle_in_transaction_session_timeout
        ↓
当前事务失效
        ↓
代码后续继续 await db.flush()
        ↓
SQLAlchemy 抛出：
  Can't reconnect until invalid transaction is rolled back
  This Session's transaction has been rolled back ...
```

所以日志里看到的 `rollback()` 报错，只是“第一次异常发生后，session 仍被复用”的结果。

### 4.4 预热镜像只能降低触发概率，不能消除根因

现场先做了两类预热：

1. 东京 ECS 上确认已有 OpenClaw runtime 公网镜像
2. 从 `121.40.85.95` 将 `soulstore/soul-agent:latest` 导入东京 ECS

预热后，旧代码可以成功部署，说明“镜像准备耗时”确实是重要触发因素。  
但这并不意味着问题被解决，因为：

1. 渠道插件安装、运行时文件同步、`docker compose up` 仍然可能很慢
2. 只要还有任何单段远端等待时间足够长，旧事务边界仍可能再次被打爆

也就是说，预热是缓解，不是修复。

---

## 五、修复方案

修复目标不是“再包一层 `rollback()`”，而是缩短事务生命周期，避免把数据库事务跨过远端慢操作。

本次修复包含两部分。

### 5.1 为部署链路引入事务 checkpoint

在 `deploy_service.py` 中新增：

```python
async def _commit_deploy_checkpoint(db: AsyncSession) -> None:
    await db.commit()
```

并在以下关键边界前后显式结束当前事务：

1. 创建 deploy log 后
2. 查询完 ECS / base_dir / plugin_dir / bridge URL 后
3. 进入镜像准备前
4. 每个实例运行时配置写远端前后
5. 渠道插件安装前
6. Soul 文件注入、workspace skills 同步前后
7. 写 compose 前
8. `soul-agent` 镜像准备前
9. `docker compose up -d` 前

这样每次进入远端长操作前，当前数据库事务都已经结束，不再处于 `idle in transaction`。

### 5.2 为部署场景使用隔离的 SSH 凭证查询 session

旧逻辑里，`ssh_service.execute_command()` / `upload_file()` / `upload_directory()` 默认使用调用方传入的 `db session` 查询 SSH 凭证。

这意味着：

1. 部署主 session 会先查一次 SSH 凭证
2. 然后同一个 session 继续进入长时间远端命令

修复后，在 `ssh_service.py` 中增加：

1. `_build_conn_kw_isolated(...)`
2. `isolated_credential_lookup=True` 参数

部署侧统一改为通过包装函数调用：

1. `_deploy_execute_command(...)`
2. `_deploy_upload_file(...)`
3. `_deploy_upload_directory(...)`

这样 SSH 凭证读取发生在一个独立短生命周期 session 中，不再把部署主 session 拖进远端等待。

---

## 六、验证结果

### 6.1 最小复现测试

新增回归测试：

- `soulstore-core/tests/test_deploy_service_recreate.py`

覆盖场景：

1. 先模拟事务已打开
2. 再模拟进入长时间镜像准备步骤
3. 如果没有 checkpoint，后续 `flush()` 会因“事务已失效”而失败
4. 修复后，部署在该模拟场景下应可成功完成

关键用例：

- `test_deploy_instance_commits_before_long_image_prepare_steps`

### 6.2 部署相关回归

执行：

```bash
cd /Users/damon/works2/soul-store
pytest soulstore-core/tests/test_deploy_service_recreate.py soulstore-core/tests/test_openclaw_deploy_baseline.py -q
pytest soulstore-core/tests/test_openclaw_instance_requests.py -q
```

结果：

1. `33 passed`
2. `5 passed`

说明部署主路径、运行时文件同步、插件安装、请求层状态流转都没有被本次修改打坏。

### 6.3 现场交叉验证

在东京 ECS 上做了现场核验：

1. 公网 ACR runtime 镜像可登录、可拉取、可命中本地缓存
2. `soulstore/soul-agent:latest` 已人工预热到东京 ECS
3. 预热后旧代码可以部署成功

这进一步印证了本次问题确实与“慢部署步骤 + 长事务”强相关。

---

## 七、结论

这次故障不是：

1. ACR 公网不可达
2. 东京 ECS Docker 环境异常
3. 单纯的 SQLAlchemy API 使用错误

真正的问题是：

1. OpenClaw 部署把数据库事务跨越了远端慢操作
2. PostgreSQL 用 `idle_in_transaction_session_timeout` 杀掉了空闲事务
3. 后续代码继续使用失效 session 写库，才暴露成 `rollback()` 相关报错

本次修复通过“缩短事务生命周期 + 隔离 SSH 凭证查询 session”对症解决了这一类问题。  
即使后续仍有海外部署、慢链路、插件安装、镜像传输等长耗时步骤，也不应该再因为同一个根因炸成这类事务回滚错误。

---

## 八、上线注意事项

当前代码已在本地修复并通过回归测试，但截至本 issue 记录时，**尚未发布到 `121.40.85.95`**。

因此当前环境的真实状态是：

1. 线上旧代码在“镜像和 `soul-agent` 都已预热”的情况下，成功概率较高
2. 但旧事务边界问题仍然存在，只是更不容易被触发
3. 若要彻底消除同类故障，需要将本次修复发布到生产 Core

---

*Issue 记录时间：2026-03-27*

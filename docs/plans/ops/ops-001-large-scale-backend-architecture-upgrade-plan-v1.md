---
id: ops-001
title: Large Scale Backend Architecture Upgrade Plan
type: plan
status: draft
track: ops
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md
  - docs/issues/iss-003-openclaw-deploy-ssh-pool-race-20260310.md
  - docs/helps/server-deployment-guide.md
  - docs/helps/openclaw-deploy-analysis.md
---

# 面向 1 万 / 10 万用户的后端架构升级方案

> 结论先行：如果目标是稳定支撑 `1 万` 甚至 `10 万` 用户，当前这套“单机 release + Core 单 worker + SSH 到 ECS 执行 docker compose”的模式不能继续作为主架构。
> 必须把平台拆成 `控制面（control plane）` 和 `运行面（runtime plane）`，并用 `Kubernetes` 承接 Core 与标准 OpenClaw 运行时的编排。

## 1. 当前方案能做到什么，做不到什么

当前仓库的部署模式，本质上是：

1. `soulstore-core` 在宿主机进程里运行
2. `soul-ui` 先构建成静态文件，再由轻量服务托管
3. `PostgreSQL` 单机运行
4. OpenClaw 实例由 Core 通过 `SSH + docker compose` 下发到远端 ECS

参考：

- `scripts/deploy/start.sh`
- `scripts/deploy/build-release.sh`
- `soulstore-core/app/api/shells.py`
- `soulstore-core/app/services/deploy_service.py`

这套模式适合：

1. 单机部署
2. 几十到几百活跃用户
3. 少量 OpenClaw 实例
4. 人工运维可接受的环境

这套模式不适合：

1. 多副本 Core 横向扩容
2. 大量长连接和实时事件路由
3. 大规模 OpenClaw 生命周期管理
4. 自动扩缩容、节点漂移、跨可用区容灾
5. 以分钟级甚至秒级完成大批量实例调度

## 2. 当前代码里的结构性瓶颈

不是单个接口慢，而是几类基础假设决定了当前架构的上限很低。

### 2.1 Core 不是无状态服务

当前这些状态都在进程内内存：

1. `bridge_connection_pool.py`
2. `sse_manager.py`
3. `playground_sse.py`
4. `session_registry.py`

这意味着：

1. `Bridge WS` 连到哪个进程，事件就只在那个进程里可见
2. `Chat SSE` 订阅落到别的进程时，消息可能错位或丢失
3. `session_key -> user_id` 映射也不是跨副本共享的

所以当前默认只能保守使用 `uvicorn --workers 1`。  
这点在 `docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md` 已经说明。

### 2.2 OpenClaw 部署方式无法支撑大规模调度

当前 OpenClaw 部署流程是：

1. Core 通过 SSH 登录目标 ECS
2. 上传配置、workspace、镜像 tar
3. 在目标机执行 `docker load`
4. 再执行 `docker compose up -d`

这个流程的问题不是“能不能跑”，而是它天然不适合规模化：

1. Core 需要持有大量 SSH 凭证
2. 部署是同步命令驱动，不是声明式调谐
3. 镜像分发依赖 `docker save/load`，效率和失败恢复都差
4. 文件管理还依赖 `SSH direct-tcpip`
5. 控制面和运行面耦合很深

`docs/issues/iss-003-openclaw-deploy-ssh-pool-race-20260310.md` 这次线上故障已经说明，这条链路在并发下很脆弱。

### 2.3 数据层目前仍是单点设计

当前核心持久层仍以单 PostgreSQL 为主，没有形成：

1. 缓存层
2. 消息总线
3. 分析存储
4. 对象存储主路径

结果是：

1. 热点读写全部打 PostgreSQL
2. 实时事件和异步任务没有统一总线
3. Token、部署日志、监控统计会和主事务库争资源
4. 文件、镜像、workspace 传递效率差

### 2.4 观测和自动恢复能力不够

当前有基础日志和 `/health`，但距离 1 万 / 10 万用户所需的生产能力差距很大：

1. 没有统一 metrics
2. 没有 distributed tracing
3. 没有日志聚合
4. 没有多维告警
5. 没有实例级自动重试和自愈编排

## 3. 规模目标如何定义

“1 万用户”和“10 万用户”如果只看注册账号数，没有技术意义。  
这里给出一个更可落地的规划口径。

### 3.1 1 万用户目标口径

按首个大规模阶段，建议按以下容量设计：

1. 注册用户：`10,000`
2. 峰值在线：`800 ~ 1,500`
3. 同时聊天流：`200 ~ 500`
4. 管理后台并发请求：`300 ~ 800`
5. 同时在线 OpenClaw 实例：`500 ~ 2,000`

### 3.2 10 万用户目标口径

按第二阶段平台化目标，建议按以下容量设计：

1. 注册用户：`100,000`
2. 峰值在线：`8,000 ~ 15,000`
3. 同时聊天流：`2,000 ~ 5,000`
4. 同时在线 OpenClaw 实例：`5,000 ~ 20,000`
5. 跨地域 / 多可用区部署成为默认要求

只有按这种口径定义，K8s、Redis、消息总线、数据库分层才有设计意义。

## 4. 总体升级方向

目标架构不应该是“把现在的脚本塞进 K8s”，而应该改成：

1. `Core` 变成真正的无状态控制面服务
2. `OpenClaw Runtime` 变成声明式管理的运行面服务
3. 所有实时状态外移到共享基础设施
4. 所有重操作改成异步任务和控制器调谐
5. 所有实例文件、镜像、日志改成标准分发链路

推荐目标形态：

```text
                    +-------------------------+
                    |      API Gateway        |
                    |  Ingress / WAF / CDN    |
                    +-----------+-------------+
                                |
         +----------------------+----------------------+
         |                                             |
         v                                             v
+---------------------+                   +----------------------+
|   Control Plane     |                   |   Realtime Plane     |
|  Core API Pods      |                   | Bridge / SSE Gateway |
|  Auth / Admin / BFF |                   | WS / SSE fan-out     |
+----------+----------+                   +----------+-----------+
           |                                             |
           +----------------------+----------------------+
                                  |
                                  v
                    +-----------------------------+
                    | Redis / MQ / Event Bus      |
                    | Redis Cluster + Kafka/NATS  |
                    +-------------+---------------+
                                  |
         +------------------------+-------------------------+
         |                        |                         |
         v                        v                         v
+-------------------+   +---------------------+   +----------------------+
| PostgreSQL / RDS  |   |  OSS / ObjectStore  |   | ClickHouse / OLAP    |
| metadata / txn    |   | workspace / files   |   | token / logs / stats |
+-------------------+   +---------------------+   +----------------------+
                                  |
                                  v
                    +-----------------------------+
                    |      Runtime Plane          |
                    | ACK / Kubernetes NodePools  |
                    | OpenClaw + soul-agent Pods  |
                    +-----------------------------+
```

## 5. 核心技术决策

### 5.1 用 K8s 编排什么，不编排什么

建议结论：

1. `Core`、`Bridge Gateway`、`Worker`、`Cron` 必须放进 K8s
2. 标准 OpenClaw 实例应逐步迁到 K8s 运行面
3. ECS 不再作为“SSH 登录进去手工 docker compose 的机器”，而是作为 `K8s Node`
4. 少量特殊机器如果暂时不能入集群，保留 agent 模式兼容，但不再作为长期主路径

换句话说，不建议继续让 K8s 去“编排 ECS 上的 docker compose”。  
更合理的是：用 ACK 管理一组 ECS 节点，让 Pod 直接调度到这些节点上。

### 5.2 控制面和运行面分离

必须明确分成两层：

#### 控制面

负责：

1. 用户、权限、组织、Soul、实例元数据
2. 配额、账本、审计、管理后台
3. 配置生成、发布记录、调度请求
4. 运行态观测聚合

要求：

1. 无状态
2. 可横向扩容
3. 不直接持有实例内存态
4. 不直接 SSH 驱动运行面

#### 运行面

负责：

1. OpenClaw 容器运行
2. `soul-agent` sidecar
3. 实例本地 workspace
4. Bridge 插件与 Gateway 连接
5. 实例资源隔离和调度

要求：

1. 声明式部署
2. 与控制面弱耦合
3. 实例生命周期由控制器负责收敛
4. 支持节点自动扩缩容

### 5.3 实时链路必须外移

这一步是从“几百并发”走向“几千并发”的前提。

必须改造：

1. `bridge_connection_pool` 不再是单进程字典
2. `sse_manager` 不再是单进程订阅表
3. `session_registry` 不再是单进程缓存

推荐方案：

1. `Bridge Gateway` 独立成单独服务
2. Bridge 连接信息放到 `Redis` 或 `Gateway 自身的分布式路由层`
3. Chat / Playground 事件通过 `Redis Pub/Sub` 或 `Kafka/NATS`
4. `session_key -> user_id -> instance_id` 映射放到 `Redis KV`

这样 Core 才能真正多副本。

### 5.4 重操作改成异步任务，不再走同步请求链路

当前 `deploy / restart / stop / image prepare / reconcile` 都和同步 API 请求绑得太紧。

升级后应该改成：

1. API 只写入“期望状态”或创建“任务”
2. 异步 worker / controller 消费任务
3. 任务状态写回数据库
4. UI 只轮询任务状态或订阅事件

推荐基础设施：

1. 轻量方案：`Redis + arq / dramatiq`
2. 中等规模：`Kafka/NATS + 独立 worker`
3. 长期方案：`controller + job queue + 定时 reconcile`

### 5.5 OpenClaw 实例从“脚本部署单元”升级为“声明式资源”

建议新增类似 `OpenClawRuntime` 的控制对象，哪怕第一版只是平台内部抽象。

实例部署不再是：

1. 渲染 compose
2. SSH 上传
3. docker compose up

而是：

1. 平台生成目标配置
2. 写入 `ConfigMap / Secret / PVC / PodTemplate`
3. 由 `Operator / Controller` 调谐为真实运行状态

对应 Kubernetes 资源建议：

1. `Deployment`：无状态或可重建实例
2. `StatefulSet`：需要稳定身份或持久卷的实例
3. `Secret`：token / api key / channel secret
4. `ConfigMap`：非敏感运行配置
5. `PVC`：workspace / local cache
6. `Service`：实例内访问、探活、sidecar 暴露

### 5.6 文件和 workspace 不再依赖 SSH 代理

当前文件管理走的是：

1. Core -> SSH direct-tcpip -> soul-agent

这在小规模可用，但在大规模下不适合作为主数据通道。

建议演进为：

1. 小文件配置：通过 API / sidecar service
2. 大文件和附件：统一进 `OSS / S3`
3. workspace 同步：`object storage + version manifest`
4. 实例本地只保留运行时缓存

这样可以减少：

1. SSH 连接压力
2. Core 与实例的强耦合
3. 文件代理对 Core 带宽和长连接的占用

### 5.7 镜像分发必须回归标准镜像仓库

`docker save -> 上传 tar -> docker load` 不应再作为主路径。

升级后必须：

1. 所有标准镜像通过私有 registry 分发
2. `soul-agent`、bridge plugin、OpenClaw 定制镜像纳入 CI/CD
3. 平台只引用镜像 tag / digest
4. 节点通过 registry pull，而不是 Core 直传 tar 包

这一步对 1 万用户阶段就是硬要求。

## 6. 推荐目标架构

### 6.1 1 万用户阶段

建议的最小可用目标：

1. `ACK/K8s` 承载 Core、Bridge Gateway、Worker、Cron
2. `Redis` 作为 session / pubsub / rate limit / task broker
3. `RDS PostgreSQL` 承载主事务
4. `OSS` 承载上传文件、workspace 快照、构建产物
5. `Kafka` 或 `NATS JetStream` 承载实时事件和异步任务
6. OpenClaw 实例优先进入 `K8s runtime node pool`

建议服务拆分：

1. `api-core`
2. `bridge-gateway`
3. `chat-event-worker`
4. `runtime-controller`
5. `quota-worker`
6. `sync-worker`

这个阶段的关键不是服务拆得多细，而是先把状态外移、部署异步化、运行面标准化。

### 6.2 10 万用户阶段

到 10 万用户阶段，需要进一步升级为：

1. 多可用区 K8s 集群
2. PostgreSQL 主从或云原生高可用集群
3. Redis Cluster
4. Kafka 分区化
5. `ClickHouse` 承接 Token、部署日志、监控事件等高吞吐分析数据
6. OpenClaw runtime 按模型类型、资源类型、租户类型划分 node pool
7. 入口层接入全局流量治理、限流、WAF、灰度发布

这个阶段的重点是：

1. 控制面高可用
2. 运行面多池化
3. 数据分层
4. 多集群 / 多地域治理

## 7. 关键基础设施选型建议

### 7.1 Kubernetes

推荐：`阿里云 ACK`

理由：

1. 当前环境本来就在阿里云 ECS
2. 可以直接把 ECS 组织为 node pool
3. 自带弹性伸缩、SLB、日志和云产品整合更顺手

### 7.2 数据库

推荐：

1. 主事务：`RDS PostgreSQL` 或云原生 PostgreSQL
2. 分析库：`ClickHouse`

理由：

1. 事务数据和分析数据分开
2. Token、日志、事件、监控不再挤占主库

### 7.3 缓存与分布式状态

推荐：

1. `Redis Cluster`

用途：

1. session registry
2. realtime route state
3. pub/sub
4. rate limit
5. quota reservation hot path
6. task broker

### 7.4 消息总线

推荐二选一：

1. 平台规模先到 1 万：`NATS JetStream`
2. 明确冲 10 万并且事件链很多：`Kafka`

### 7.5 对象存储

推荐：

1. `阿里云 OSS`

用途：

1. 聊天附件
2. workspace 快照
3. 配置归档
4. 构建产物
5. 导出文件

### 7.6 观测体系

至少应包含：

1. `Prometheus + Grafana`
2. `Loki` 或 `ELK`
3. `OpenTelemetry + Tempo/Jaeger`
4. 告警平台

## 8. 对现有代码的具体改造项

### 8.1 Core API 层

需要改：

1. 去掉对进程内状态的依赖
2. 所有长连接事件改成分布式事件总线消费
3. 部署接口改为“创建任务”，不再同步执行 SSH 部署

### 8.2 OpenClaw 部署层

需要改：

1. `deploy_service.py` 从 SSH 命令编排转成控制器 / Job 提交
2. 不再上传 `soul-agent` 镜像 tar
3. 不再渲染 `docker-compose-<ecs>.yml` 作为主产物
4. 配置产物改成 `ConfigMap/Secret/PVC` 描述

### 8.3 文件管理

需要改：

1. `openclaw_files` 主路径从 SSH 代理改成 sidecar service 或对象存储
2. 大文件、附件、静态资源尽量不经过 Core

### 8.4 Token 与运营分析

需要改：

1. `token_usages` 保留主账本职责
2. 高吞吐分析查询逐步同步到 `ClickHouse`
3. Dashboard / 运营看板尽量走聚合层，而不是直接查主事务表

## 9. 迁移路线建议

### 阶段 A：从单机走向可横向扩容

目标：

1. Core 多副本
2. Redis 落地
3. Bridge/SSE/session 外移
4. 部署任务异步化

这是必须先做的基础台阶，不做这一步，谈 K8s 也只是把单点搬进 Pod。

### 阶段 B：控制面上 K8s

目标：

1. Core、Worker、Cron、Gateway 全部容器化
2. ACK 接管控制面部署
3. CI/CD 输出标准镜像和 Helm Chart

### 阶段 C：运行面标准化

目标：

1. OpenClaw 标准实例进入 K8s node pool
2. 实例从 SSH + compose 切到声明式调谐
3. 镜像、配置、workspace、日志都走标准基础设施

### 阶段 D：10 万级多集群

目标：

1. 多可用区 / 多集群
2. 数据分层和读写分担
3. 分集群 runtime plane
4. 全链路观测和自动扩缩容

## 10. 不建议继续走的路线

以下路线不建议作为长期主线：

1. 继续依赖 `SSH + docker compose` 管理大规模 OpenClaw 实例
2. 继续依赖进程内内存保存 bridge / SSE / session 路由状态
3. 继续让 Core 承担文件代理、部署执行、实时 fan-out、后台统计的全部职责
4. 继续使用单 PostgreSQL 同时承接事务、分析、日志统计
5. 继续把 K8s 只当“换一种方式起单机服务”，而不调整系统边界

## 11. 最终建议

如果只是近期支撑几百到一两千活跃用户，当前方案还可以继续演进。  
但如果目标明确是：

1. `1 万` 用户级产品化运行
2. `10 万` 用户级平台化运行

那么建议的主路线应该是：

1. 先做状态外移和异步任务化
2. 再把控制面整体迁入 `ACK/Kubernetes`
3. 再把标准 OpenClaw runtime 迁入 `K8s node pool`
4. 最终形成“控制面 + 运行面 + 数据分层 + 事件总线”的完整平台架构

一句话概括：

`K8s` 值得上，但前提不是把现有脚本塞进 K8s，而是先把当前系统改造成真正可编排、可横向扩容、可观测的分层架构。

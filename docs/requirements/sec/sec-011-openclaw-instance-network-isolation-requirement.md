---
id: sec-011
title: OpenClaw Instance Network Isolation Requirement
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/sec/sec-010-openclaw-deploy-baseline-hardening-requirement.md
  - docs/plans/sec/sec-011-openclaw-instance-network-isolation-plan-v1.md
  - docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md
---

# OpenClaw 实例级网络隔离需求

> 版本定位：`Release 1.0.x`
> 本轮目标：不改 OpenClaw / soul-agent 架构，只把同一 ECS 上的共享 Docker 网络拆成实例级独立网络。

## 背景

`sec-010` 已补齐部署权限、secret 落盘和运行时基线，但当前 compose 仍把同一台 ECS 上的所有 `openclaw-*` 与 `soul-agent-*` 放在一个共享 `bridge` 网络中。

这意味着：

1. 不同实例之间默认处于同一容器二层网络
2. sidecar 文件服务虽然只通过宿主机 `127.0.0.1:{host_port}` 对外发布，但在容器网络层理论上仍可能被同网段其他容器访问
3. 当前隔离主要依赖目录、token 和 loopback bind，网络层仍然偏弱

本轮需要在不改变 “每实例一个 OpenClaw + 一个 soul-agent” 部署模型的前提下，补上一层实例级 Docker 网络隔离。

## 目标

本需求必须满足以下目标：

1. 同一 ECS 上每个实例使用独立 Docker bridge 网络
2. 每个实例的 OpenClaw 与该实例的 soul-agent 只加入自己的实例网络
3. 不同实例之间不再默认共享同一个容器网络
4. 现有出网能力保持不变
5. 现有 sidecar 文件访问链路保持不变
6. 现有部署、重启、日志与文件代理接口保持兼容

## 非目标

本文件不覆盖：

1. 把每个实例拆到独立 ECS
2. 把实例网络改成 `internal: true`
3. 改造 sidecar 文件服务监听模型
4. 改造 OpenClaw 与 Core 之间的网络拓扑
5. Kubernetes / Swarm 编排迁移

## 范围说明

### 本轮包含

1. `generate_compose()` 的 network 生成逻辑
2. compose 输出的 network 命名规则
3. 与实例级 network 相关的单元测试
4. 对应需求与计划文档

### 本轮不包含

1. `openclaw_files` 现有 host port 代理模式改造
2. Docker 防火墙规则或宿主机 `iptables` 级增强
3. sidecar 与 OpenClaw 之间新增显式应用层鉴权

## 功能要求

### F1. 实例级网络命名

每个 OpenClaw 实例必须拥有稳定、可预测、互不冲突的 Docker 网络名。

最低要求：

1. 网络名应由实例 ID 稳定导出
2. 同一实例多次 redeploy 后网络名保持不变
3. 不同实例的网络名不得冲突
4. 网络名长度必须在 Docker Compose 可接受范围内

### F2. OpenClaw / sidecar 绑定规则

每个实例的 OpenClaw 容器和对应 soul-agent 只允许加入该实例自己的网络。

最低要求：

1. `openclaw-<inst>` 的 `networks` 只能引用本实例网络
2. `soul-agent-<inst>` 的 `networks` 只能引用本实例网络
3. compose 中不再继续生成共享 `soulstore-net`

### F3. 兼容性约束

实例级网络隔离不能破坏现有主链路。

最低要求：

1. OpenClaw 仍可访问外网模型与 Core Bridge
2. sidecar 仍通过宿主机固定 `host_port` 提供文件代理能力
3. `docker compose up -d <service>` 仍可正常工作
4. 现有 `restart / stop / logs` 服务名逻辑不需要改动

说明：

1. 本轮不把网络设为 `internal: true`，否则会影响出网
2. 文件代理依赖宿主机 `127.0.0.1:{host_port}`，不是依赖跨容器 DNS

## 最低验收标准

1. compose 中不再出现共享 `soulstore-net`
2. 同一 ECS 上两个实例的 compose 输出包含两个不同的实例网络
3. 每个 `openclaw-*` 与 `soul-agent-*` 都只引用自己的实例网络
4. redeploy 一个现有本地实例后，实例可继续正常启动
5. 现有 sidecar host port 文件代理不受影响

## 风险提示

1. 旧实例不会自动一起迁移到新网络，只有在各自 redeploy 后才会切换
2. 如果一次性重写 compose 但不全量 recreate，ECS 上可能短时间同时存在“新 compose 定义 + 旧网络附着”的混合状态
3. 若后续需要做整机强隔离，还需要继续补宿主机级网络策略

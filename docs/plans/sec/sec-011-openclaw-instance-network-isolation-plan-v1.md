---
id: sec-011
title: OpenClaw Instance Network Isolation Plan
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/sec/sec-011-openclaw-instance-network-isolation-requirement.md
  - docs/requirements/sec/sec-010-openclaw-deploy-baseline-hardening-requirement.md
---

# OpenClaw 实例级网络隔离实施计划

> 目标：保留当前 “每实例一个 OpenClaw + 一个 soul-agent” 架构，只把同一 ECS 上的共享 Docker 网络改成实例级独立网络。

## 1. 需求结论

本轮只解决一个明确问题：

1. 同一 ECS 上多个 OpenClaw / soul-agent 实例共享一个 `bridge` 网络，网络层隔离不足

本轮不处理：

1. 独立 ECS 隔离
2. `internal: true` 无出网网络
3. sidecar 文件服务协议改造

## 2. 当前现状与目标差异

### 2.1 当前现状

1. `generate_compose()` 固定输出 `soulstore-net`
2. 所有 `openclaw-*` 与 `soul-agent-*` 都加入这一个共享网络
3. 目录、token 和 loopback bind 已具备隔离，但网络层仍然共享

### 2.2 目标状态

1. 每个实例拥有独立 `instance-net-<inst_short>`
2. `openclaw-*` 和其对应 `soul-agent-*` 只加入自己的实例网络
3. compose 底部按实例输出多个 network 定义
4. 文件代理链路继续通过宿主机 `127.0.0.1:{host_port}` 工作

## 3. 设计方案

### 3.1 网络命名

方案：

1. 新增 `_instance_network_name(instance_id)` helper
2. 网络名采用稳定短 ID，如 `instance-net-8790150d3868`

取舍：

1. 不使用完整 UUID，避免 network 名过长
2. 不引入随机后缀，避免 redeploy 后 network 名变化

### 3.2 Compose 输出

方案：

1. `generate_compose()` 遍历实例时，为每个实例生成独立 network 名
2. OpenClaw service 的 `networks` 改成实例网络
3. soul-agent service 的 `networks` 改成实例网络
4. compose 底部汇总所有实例网络定义
5. 删除共享 `soulstore-net`

### 3.3 兼容性

保留不变：

1. sidecar host port 映射
2. sidecar 文件代理 API
3. service 名、container 名与 restart / stop / logs 逻辑
4. OpenClaw 的 loopback bind 与出网能力

## 4. 实施步骤

### Phase A：代码改造

1. 新增实例网络命名 helper
2. 调整 `generate_compose()` 的 service network 引用
3. 调整 compose 底部的 `networks:` 生成逻辑

### Phase B：测试

1. 增加双实例 compose 测试
2. 验证 compose 不再包含 `soulstore-net`
3. 回归现有 `TestGenerateCompose`

### Phase C：手动验证

1. 对一个本地实例执行 redeploy
2. 检查 `docker compose ps`
3. 检查 `docker inspect` 中容器附着的 network
4. 验证 OpenClaw 与 sidecar 仍正常启动

## 5. 回滚策略

1. 若发现兼容问题，回滚 `deploy_service.generate_compose()` 到共享 `soulstore-net`
2. 由于本轮不涉及数据库结构变更，回滚成本低

## 6. 迁移说明

1. compose 文件会一次性改写整台 ECS 的 network 定义
2. 但只有被 redeploy 的实例一定会切换到新网络
3. 同一 ECS 上其他实例需在各自后续 redeploy 时完成迁移

## 7. 最小可交付版本

1. 新增 `sec-011` 需求与计划文档
2. compose 输出采用实例级独立网络
3. 单测覆盖双实例网络拆分
4. 本地实例 redeploy 验证可正常运行

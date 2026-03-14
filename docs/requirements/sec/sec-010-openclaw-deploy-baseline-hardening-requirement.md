---
id: sec-010
title: OpenClaw Deploy Baseline Hardening Requirement
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
  - docs/requirements/sec/sec-004-openclaw-runtime-config-and-channel-management-requirement.md
  - docs/requirements/sec/sec-009-personal-center-and-admin-assisted-openclaw-provisioning-requirement.md
---

# OpenClaw 部署基线加固需求

> 版本定位：`Release 1.0.x`
> 本轮范围：只补齐现有 “每实例一个 OpenClaw 容器” 方案的部署与配置生效基线，不改产品架构，不调整默认镜像策略。

## 背景

`2026-03-12` 的 OpenClaw Docker 分析已经确认：当前方案主链路可跑通，但部署基线还有五个缺口：

1. 明文 secret 同时散落在 `openclaw.json`、compose `environment` 和远端宽权限文件中
2. 远端实例没有对外发布端口，却仍然使用 `gateway.bind=lan`
3. `controlUi.dangerouslyAllowHostHeaderOriginFallback=true` 被当成默认值
4. 资源限制只写在 `deploy.resources`，而当前实际启动方式是普通 `docker compose up`
5. 配置保存接口只负责同步磁盘文件，没有保证运行中进程真正生效

这些问题不会立刻阻断实例创建和部署，但会直接影响：

1. secret 暴露面
2. 同机多容器的横向访问面
3. 配置变更的产品语义一致性
4. 运行时资源与日志可控性

因此需要在不改当前架构的前提下，先冻结一版第一阶段基线要求。

## 目标

本需求必须满足以下目标：

1. 远端部署不再把 secret 内联进 compose 文件
2. 远端实例配置目录和运行时密钥文件权限收紧到最小可用范围
3. 远端 OpenClaw Gateway 在未发布端口时默认只绑定容器 loopback
4. 默认生成配置不再启用危险的 `controlUi` host-header fallback
5. 资源限制不能只依赖 `deploy.*`，普通 `docker compose up` 也要生效
6. 配置保存接口必须明确区分“已同步到磁盘”和“已在运行时生效”
7. 对于运行中的实例，平台应尽量自动让配置生效，而不是只留给用户手工重启

## 非目标

本文件不覆盖：

1. 把默认镜像从 `ghcr.io/openclaw/openclaw:latest` 改成固定 tag 或 digest
2. 把当前 “每实例一个 Gateway 容器” 改成 “单 Gateway 多 agent”
3. 多租户强隔离、独立 ECS 拆分
4. 镜像内容审计、SBOM、漏洞扫描
5. OpenClaw 官方 `config.apply / config.patch` 的完整接入

## 范围说明

### 本轮包含

1. `soulstore-core` 的 compose 生成逻辑
2. `soulstore-core` 的 `openclaw.json` 生成和远端同步逻辑
3. OpenClaw 运行时配置保存接口
4. OpenClaw 详情页上的配置保存反馈
5. 本地开发 compose 的默认绑定口径

### 本轮不包含

1. OpenClaw 控制台的固定域名接入流程
2. 复杂的配置 diff、配置版本管理与审计回放
3. 自动化镜像构建与镜像分层产品化

## 功能与安全要求

### F1. Secret 落盘与权限基线

远端实例必须把运行时 secret 从 compose 文件中剥离出来，落到实例自己的受控目录。

最低要求：

1. 每个实例应生成独立 `runtime.env`
2. compose 通过 `env_file` 引用 `runtime.env`
3. compose 不再内联 gateway token、provider api key、bridge token 等 secret
4. `runtime.env` 权限必须收紧为 `600`
5. `openclaw.json` 权限必须收紧为 `600`
6. 实例配置目录权限必须收紧为 `700`
7. 工作目录仍应保留实例运行所需的最小写权限

说明：

1. 对于平台生成配置，优先使用环境变量占位而不是把 secret 再写回 `openclaw.json`
2. 对于手工 `manual` 配置，平台至少也要保证远端目录与文件权限收紧

### F2. Gateway 绑定策略

远端生产实例在没有 `ports:` 暴露时，必须默认绑定 loopback。

最低要求：

1. compose `command` 默认使用 `--bind loopback`
2. 自动生成的 `openclaw.json.gateway.bind` 默认使用 `loopback`
3. 如果未来存在显式端口发布或反向代理场景，再单独扩展 `lan` 口径

### F3. Control UI 默认安全口径

平台不应再把危险的 host-header fallback 作为默认生成配置。

最低要求：

1. 默认生成配置中移除 `controlUi.dangerouslyAllowHostHeaderOriginFallback`
2. 未对外暴露 Control UI 的实例，不默认生成 `controlUi`
3. 如果后续有固定域名场景，应通过 `controlUi.allowedOrigins` 明确声明来源

### F4. Compose 运行时基线

实例运行时限制必须在普通 `docker compose up` 下仍然生效。

最低要求：

1. OpenClaw service 必须使用 service-level 的 `cpus`
2. OpenClaw service 必须使用 service-level 的 `mem_limit`
3. OpenClaw service 必须使用 service-level 的 `memswap_limit`
4. OpenClaw service 必须补齐 `init: true`
5. OpenClaw service 必须补齐基础日志轮转配置
6. 现有 `deploy.resources` 可以保留为兼容信息，但不能再是唯一约束

建议增强：

1. `no-new-privileges`
2. `cap_drop: [\"ALL\"]`
3. `pids_limit`
4. `stop_grace_period`

### F5. 配置保存后的生效语义

渠道配置和 `openclaw.json` 保存后，平台必须明确处理 “磁盘已同步” 和 “运行中实例已生效” 的差异。

最低要求：

1. 保存配置后，平台仍需把最新有效配置同步到远端 `openclaw.json`
2. 如果实例当前处于运行中状态，平台应自动触发一次实例重启，让配置生效
3. 如果实例未运行，平台应明确返回“仅已同步到磁盘，尚未运行时生效”
4. API 返回结果必须包含：
   - 是否已同步远端磁盘
   - 是否已完成运行时生效动作
   - 生效失败时的错误原因
5. 前端提示必须与 API 返回保持一致，不能继续只提示“建议重启或重新部署”

说明：

1. 本轮允许继续使用 `gateway.reload.mode = "off"`
2. 本轮允许先采用“同步文件 + restart”而不是直接接入 `config.apply`

## 接口与状态要求

### 配置保存接口

以下接口都要遵守统一语义：

1. `PUT /api/v1/shells/openclaw/{id}/channels`
2. `PUT /api/v1/shells/openclaw/{id}/openclaw-config`

最低要求：

1. 成功写库后，必须尝试同步远端配置文件
2. 远端同步成功且实例在线时，必须尝试自动重启实例
3. 远端同步失败时，数据库中的最新配置仍应保留
4. 自动重启失败时，必须把失败信息返回给前端

### 实例状态

最低要求：

1. 配置变更失败时，实例仍应保留 “待重新部署/待处理” 语义
2. 自动重启成功时，实例不应继续卡在 `needs_redeploy`
3. 重启中的健康状态应可被后续轮询与 Bridge 回连更新覆盖

## 最低验收标准

1. 远端 compose 文件中不再出现 gateway token、provider api key、bridge token 明文
2. 远端实例目录权限为 `700`，`openclaw.json` 与 `runtime.env` 权限为 `600`
3. 自动生成的远端 `openclaw.json.gateway.bind` 为 `loopback`
4. 自动生成的远端 `openclaw.json` 默认不再包含危险 `controlUi` fallback
5. compose 输出中存在 service-level `cpus`、`mem_limit`、`memswap_limit`、`init` 和日志轮转配置
6. 渠道配置与 `openclaw.json` 保存接口可返回“已同步磁盘 / 已自动生效 / 生效失败”的明确状态
7. 对运行中的实例保存配置后，实例不会继续停留在 `needs_redeploy`

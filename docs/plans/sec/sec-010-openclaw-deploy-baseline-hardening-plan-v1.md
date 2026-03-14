---
id: sec-010
title: OpenClaw Deploy Baseline Hardening Plan
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/sec/sec-010-openclaw-deploy-baseline-hardening-requirement.md
  - docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md
  - docs/requirements/sec/sec-004-openclaw-runtime-config-and-channel-management-requirement.md
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
---

# OpenClaw 部署基线加固实施计划

> 目标：在不改当前 “每实例一个 OpenClaw 容器” 架构的前提下，先落地第一阶段的五个基线目标；默认镜像版本策略本轮不调整。

## 1. 需求结论

本轮只解决以下五个问题：

1. secret 落盘范围过大，compose 中存在明文
2. 远端未对外发布端口却仍然 `bind=lan`
3. 危险 `controlUi` fallback 被设成默认值
4. 资源限制只依赖 `deploy.resources`
5. 配置保存后只同步磁盘，不保证进程生效

本轮不处理：

1. 默认镜像从 `latest` 改为固定版本
2. 单 Gateway 多 agent 架构评估
3. 强多租户隔离

## 2. 当前现状与目标差异

### 2.1 当前现状

1. `generate_compose()` 直接把 gateway token 和模型 api key 写进 compose `environment`
2. 远端 `openclaw.json` 仍使用明文 secret，且权限是 `444`
3. 远端 OpenClaw service 默认 `--bind lan`
4. `generate_openclaw_config()` 默认写入 `controlUi.dangerouslyAllowHostHeaderOriginFallback=true`
5. compose 仅在 `deploy.resources` 下声明 CPU/内存
6. 配置保存接口写库后只同步远端文件，不自动重启

### 2.2 目标状态

1. 每个实例拥有独立 `runtime.env`，compose 通过 `env_file` 引用
2. 远端配置目录与关键配置文件权限收紧为 `700/600`
3. 远端 OpenClaw 默认 `bind=loopback`
4. 默认生成配置移除危险 `controlUi`
5. compose 同时包含 service-level 资源限制和基础运行时配置
6. 配置保存后可明确区分：
   - 仅同步到磁盘
   - 已自动重启并开始生效
   - 生效动作失败

## 3. 实施范围

### 3.1 本轮包含

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/services/openclaw_config_service.py`
3. `soulstore-core/app/services/openclaw_service.py`
4. `soulstore-core/app/api/shells.py`
5. `soulstore-core/app/schemas/shell.py`
6. `soul-ui/src/components/OpenClawChannelConfigPanel.vue`
7. `soul-ui/src/components/OpenClawJsonEditor.vue`
8. `soul-ui/src/types/index.ts`
9. `openclaw-local/docker-compose.yml`

### 3.2 本轮不包含

1. `openclaw_images` 的默认内置镜像记录迁移
2. OpenClaw 官方 `config.apply` 完整接入
3. 配置审计、版本回滚、敏感字段掩码

## 4. 设计方案

### 4.1 Secret 与权限

方案：

1. 新增运行时 env 生成逻辑，按实例生成 `runtime.env`
2. compose 改为 `env_file + 非敏感 environment`
3. 远端写配置时，统一准备实例目录、配置目录和工作目录
4. 远端统一收口权限：
   - 实例目录 `700`
   - `config` 目录 `700`
   - `openclaw.json` `600`
   - `runtime.env` `600`

关键取舍：

1. 本轮优先解决远端落盘和 compose 明文问题
2. 对运行中使用的平台生成配置，优先把常见 secret 改为 env 占位
3. `manual` 模式暂不做复杂 secret 自动抽取，只保证权限基线

### 4.2 远端 bind 与 Control UI

方案：

1. 远端 compose `command` 改成 `--bind loopback`
2. 自动生成的 `gateway.bind` 改成 `loopback`
3. 默认不再生成 `controlUi`
4. 本地开发 compose 继续保留 `lan`，但端口发布改成 `127.0.0.1:...`

### 4.3 Compose 运行时基线

方案：

1. OpenClaw service 增加 `init: true`
2. 增加 `cpus`、`mem_limit`、`memswap_limit`
3. 增加日志轮转配置
4. 保留现有 `healthcheck`
5. 继续保留 `deploy.resources` 作为兼容信息

说明：

1. `no-new-privileges`、`cap_drop` 等强化项若实现成本低，可顺手补齐
2. 本轮不改同一 ECS 的 compose project 结构

### 4.4 配置保存后的自动生效

方案：

1. 渠道配置和 `openclaw.json` 保存后，继续先写数据库
2. 统一调用远端同步逻辑写入最新 `openclaw.json`
3. 如果实例状态处于运行中，自动触发一次 `docker compose restart openclaw-<inst>`
4. API 返回新增运行时生效字段，前端按字段展示状态

运行中状态定义：

1. `deployed`
2. `connecting`
3. `online`

关键取舍：

1. 本轮不直接接 OpenClaw `config.apply`
2. 先使用“同步文件 + restart”保证行为闭环

## 5. 实施顺序

### Phase A：文档冻结

1. 新增 `sec-010` 需求文档
2. 新增 `sec-010` 计划文档

### Phase B：部署链路改造

1. 调整 `generate_compose()` 输出
2. 调整 `generate_openclaw_config()` 默认 bind / controlUi
3. 新增 `runtime.env` 生成与远端权限收口
4. 同步更新本地开发 compose

### Phase C：配置生效链路

1. 抽取“远端同步 + 条件自动重启”公共逻辑
2. 更新渠道配置保存接口
3. 更新 `openclaw.json` 保存接口
4. 修正实例状态，避免自动重启成功后仍停留在 `needs_redeploy`

### Phase D：前端提示

1. 补充类型定义
2. 更新渠道配置面板提示
3. 更新 `openclaw.json` 编辑器提示

### Phase E：测试与验证

1. 补充 compose 生成单测
2. 补充配置保存语义单测
3. 运行针对性 pytest

## 6. 测试策略

### 6.1 单元测试

至少覆盖：

1. compose 中不再内联 secret
2. compose 默认使用 `env_file`
3. compose 默认使用 `--bind loopback`
4. compose 含 service-level 资源限制与日志轮转
5. 生成配置默认不再带危险 `controlUi`
6. 运行中实例配置保存后会触发自动重启
7. 非运行中实例配置保存后不会误报“已生效”

### 6.2 手动验证

建议验证：

1. 部署一个远端实例并检查远端 `runtime.env`、`openclaw.json` 权限
2. 查看生成的 compose，确认 secret 不在文件中
3. 保存渠道配置，确认接口返回“已同步 + 已自动重启”或明确失败原因
4. 保存 `manual` 模式配置，确认前端提示与实例状态一致

## 7. 风险与回滚

### 7.1 主要风险

1. 如果 OpenClaw 实际环境变量替换字段与预期不一致，启动时可能读不到 secret
2. 自动重启会让在线实例出现短暂断连
3. `manual` 模式可能仍包含运维自定义的明文 secret，需要单独文档提示

### 7.2 回滚策略

1. compose 模板问题可直接回滚 `deploy_service.py`
2. 前端提示问题可独立回滚 `soul-ui` 组件
3. 本轮不涉及数据库结构变更，回滚成本较低

## 8. 最小可交付版本

本轮最小可交付版本为：

1. `sec-010` 文档完成
2. 远端 secret 与权限基线收口
3. 远端默认 `bind=loopback`
4. 默认移除危险 `controlUi`
5. compose 补齐 service-level 资源限制
6. 配置保存接口返回“已同步磁盘 / 已自动生效 / 生效失败”的明确状态

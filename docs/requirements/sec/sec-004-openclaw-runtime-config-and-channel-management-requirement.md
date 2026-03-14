---
id: sec-004
title: OpenClaw Runtime Config And Channel Management Requirement
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
  - docs/requirements/rls11/rls11-001-release-1-1-requirement.md
  - docs/summary/release-1.0-foundation-summary-20260303.md
---

# OpenClaw 运行时配置与渠道管理安全需求

> 版本定位：`Release 1.0.x`
> 文档角色：约束 OpenClaw 实例详情页中的渠道配置与 `openclaw.json` 手工维护能力
> 适用范围：`soul-ui`、`soulstore-core`、OpenClaw 实例部署与运维链路

## 背景

现有 OpenClaw 实例详情页已具备基础部署、模型配置、文件管理、日志查看能力，但仍缺少两类典型运维入口：

1. 渠道接入参数的结构化管理
2. 对最终 `openclaw.json` 的直接维护能力

如果没有平台化入口，运维只能通过 SSH 登录目标 ECS 手工改配置。这会带来以下问题：

1. 配置变更分散在机器本地，平台无法追踪真实状态
2. 结构化配置与手工配置容易相互覆盖，责任边界不清晰
3. 密钥、Token、Connector 参数容易以临时脚本或口口相传方式流转
4. 出现故障时无法快速判断“平台生成配置”和“运行中配置”是否一致

因此需要为实例详情页增加独立的运行时配置管理要求，并明确其安全边界。

## 目标

本需求必须保证以下目标：

1. 支持飞书、钉钉、Discord 三类渠道的结构化配置
2. 支持在平台内直接编辑最终 `openclaw.json`
3. 明确“平台生成”与“手工维护”两种配置模式的优先级
4. 配置保存后可同步到目标实例的受控配置文件路径
5. 平台必须提示变更需要重启或重新部署后才能真正生效

## 非目标

本文件不覆盖：

1. 飞书、钉钉、Discord 渠道侧的企业审批流程
2. 渠道账号本身的权限治理与企业安全合规
3. OpenClaw 插件市场、自动升级、版本回滚
4. 配置变更审批流

## 功能边界

### F1. 结构化渠道配置

实例详情页应提供独立“渠道配置”区域，首版仅覆盖以下渠道：

1. `feishu`
2. `dingtalk-connector`
3. `discord`

要求：

1. 表单只暴露常用字段，避免把完整 JSON 配置直接塞进表单
2. 每个渠道应提供对应官方文档或来源说明
3. 高级规则应允许运维转到 `openclaw.json` 手工编辑区补充

### F2. 手工 openclaw.json 维护

实例详情页应提供独立 `openclaw.json` 标签页，支持：

1. 查看平台生成配置预览
2. 切换为“手工维护”模式
3. 格式化与保存合法 JSON
4. 一键恢复为“平台生成”模式

## 配置模式优先级

平台必须定义明确的优先级：

1. `generated`：最终部署配置 = 平台生成配置 + 结构化渠道配置
2. `manual`：最终部署配置 = 运维手工保存的完整 `openclaw.json`

强制要求：

1. 一旦进入 `manual` 模式，结构化渠道配置、模型配置等不再进入最终部署结果
2. 结构化配置仍可继续保存，但只作为“恢复到 generated 模式后的候选配置”
3. 页面必须显式提示当前实例正处于 `generated` 还是 `manual` 模式

## 渠道配置要求

### 飞书

首版结构化表单至少覆盖：

1. `app_id`
2. `app_secret`
3. `connection_mode`
4. `verification_token`
5. `encrypt_key`
6. `dm_policy`
7. `allow_from`
8. `group_policy`
9. `group_allow_from`

说明：

1. 字段来源以 OpenClaw 官方飞书文档为准
2. 群级 `requireMention` 等更细粒度配置可转交 `openclaw.json` 编辑器处理

### Discord

首版结构化表单至少覆盖：

1. `token`
2. `dm_policy`
3. `allow_from`
4. 群聊开关
5. 是否要求 `@mention`

说明：

1. 频道级 allowlist、服务器级更细粒度规则可转交 `openclaw.json` 编辑器处理
2. 表单层应足以覆盖“先接入机器人、先跑通主链路”的场景

### 钉钉

首版结构化表单至少覆盖：

1. `client_id`
2. `client_secret`
3. `session_timeout_ms`

额外要求：

1. 平台应自动注入实例自己的 gateway token，运维无需手填
2. 平台应自动补齐 dingtalk connector 所需的插件安装与启用信息
3. 由于当前仓内以 `dingtalk-connector` 模板为准，后续若官方文档稳定化，应优先切到官方规范

## 远端文件同步要求

配置保存后，平台应尽可能把最终配置同步到目标 ECS 的受控路径：

1. 路径应固定为实例配置目录下的 `openclaw.json`
2. 不允许前端自由指定目标落盘路径
3. 同步失败时，平台必须保留数据库中的最新配置，但同时提示“远端同步失败”
4. 同步成功不代表运行中实例已热更新，仍需提示重启或重部署

## 输入与校验要求

### JSON 编辑

1. 仅允许合法 JSON 对象
2. 不允许空字符串冒充 JSON
3. 保存前必须经过服务端解析

### 渠道表单

1. 渠道启用时，其核心凭据字段必须非空
2. 数值类字段必须为有效正整数
3. allowlist 类输入必须做去空白、去空项处理

## 审计与提示要求

首版至少满足以下可观测性要求：

1. 页面能明确展示“是否已同步到远端配置文件”
2. 页面能明确提示“变更后需重启或重部署”
3. 部署后 `openclaw_instances.openclaw_config` 应记录最新生效配置快照

## 建议增强项

以下能力建议在后续迭代补齐：

1. 配置 diff：展示“平台生成配置”和“手工配置”差异
2. 配置回滚：支持回滚到上一个已保存版本
3. 配置审计：记录谁在什么时间修改了哪些关键字段
4. 敏感字段掩码：默认隐藏 Token / Secret，仅在有明确权限时显示
5. 生效动作一体化：保存后支持“立即重启”或“立即部署”

## 最低验收标准

1. 实例详情页存在独立“渠道配置”标签页
2. 实例详情页存在独立 `openclaw.json` 标签页
3. 飞书、钉钉、Discord 三类配置可被保存并进入最终配置生成链路
4. `manual` 模式下，最终部署配置以手工 JSON 为准
5. 保存配置后页面能明确提示是否已同步远端以及是否需要重启/重部署

---
id: sec-012
title: OpenClaw Runtime Image ACR CI CD Requirement
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-13
related_docs:
  - docs/helps/openclaw-custom-runtime-image-guide-20260312.md
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
  - docs/requirements/sec/sec-010-openclaw-deploy-baseline-hardening-requirement.md
  - docs/plans/openclaw/openclaw-001-image-management-plan-v1.md
  - docs/plans/sec/sec-012-openclaw-runtime-image-acr-cicd-plan-v1.md
---

# OpenClaw 运行时镜像与阿里云 ACR 构建分发需求

> 版本定位：`Release 1.0.x`
> 本轮目标：冻结 SoulStore 需要的 OpenClaw 运行时镜像清单，并明确使用阿里云容器镜像服务 `ACR 企业版` 进行镜像构建、托管、分发和部署的统一口径。

## 背景

`2026-03-12` 的 `docs/helps/openclaw-custom-runtime-image-guide-20260312.md` 已经明确：

1. OpenClaw 运行时不适合在容器启动后临时 `apt install`
2. 常用 CLI、语言运行时和系统依赖应在镜像构建阶段固化
3. 镜像能力应被纳入平台治理，而不是继续依赖人工临时维护

当前平台已经有镜像治理基础，但仍缺少三件关键事情：

1. 没有冻结一套正式的 OpenClaw 镜像目录，管理员不知道哪些镜像应该长期维护
2. 没有形成稳定的企业构建链路，仍停留在本地 `docker build && docker push` 级别
3. 没有把“镜像构建完成后如何进入 SoulStore 部署链路”定义清楚

如果继续直接依赖 `ghcr.io/openclaw/openclaw:latest` 或开发者本地临时构建，会带来这些问题：

1. 版本不可控，难以回滚
2. 国内网络链路不稳定时，构建和部署都容易失败
3. 镜像来源分散，不利于统一权限、审计和安全扫描
4. 实例默认镜像能力不明确，导致不同 OpenClaw 实例行为漂移

因此需要补一份新的 `sec` 需求，把“需要哪些镜像”和“如何通过阿里云 ACR 企业版自动构建并部署”一起冻结。

## 目标

本需求必须满足以下目标：

1. 明确 SoulStore 第一阶段需要维护的 OpenClaw 运行时镜像清单
2. 明确哪些镜像是必备镜像，哪些镜像是扩展镜像
3. 以阿里云 `ACR 企业版` 作为 OpenClaw 自建镜像的权威构建与托管平面
4. OpenClaw 实例部署时，优先使用 ACR 中的受控镜像，而不是直接拉取外部 `latest`
5. 镜像引用、版本、发布通知和部署落点形成统一流程
6. 生产部署不得继续依赖可变 `latest` 标签作为唯一交付物

## 非目标

本文件不覆盖：

1. 完整软件供应链加签、SBOM 和镜像签名体系
2. 全量容器运行时安全沙箱策略
3. ACK / SAE / ACS 的大规模云原生发布编排
4. OpenClaw 官方源代码或官方镜像自身的维护
5. 本轮立即把所有可选能力镜像全部实现

## 范围说明

### 本轮包含

1. OpenClaw 自建运行时镜像的目录定义
2. 阿里云 `ACR 企业版` 的实例、命名空间、仓库和构建规则口径
3. 镜像版本、标签、digest 和发布语义
4. SoulStore 中 `registry` 类型 OpenClaw 镜像的标准登记方式
5. OpenClaw 实例使用 ACR 镜像进行部署的目标流程

### 本轮不包含

1. `uploaded_archive` 和 `remote_archive` 的主交付路线替代
2. 现有所有 OpenClaw 实例的一次性自动迁移
3. 多云镜像仓库统一抽象

## 镜像目录要求

### F1. 必备镜像清单

SoulStore 第一阶段必须明确以下镜像：

| 镜像名 | 是否必备 | 默认用途 | 说明 |
| --- | --- | --- | --- |
| `openclaw-runtime-base` | 必备 | 最小运行时基座 | 只保留 OpenClaw Gateway 必需依赖，用于其他镜像父层 |
| `openclaw-runtime-devtools` | 必备 | 默认增强运行时 | 作为大多数 OpenClaw 实例的默认镜像 |
| `openclaw-runtime-browser` | 必备 | 浏览器自动化 | 在 `devtools` 之上增加 `chromium`、字体和相关系统库 |
| `openclaw-runtime-ocr` | 阶段 1.1 补齐 | 图像/OCR 处理 | 在 `devtools` 之上增加 `imagemagick`、`tesseract` 等 |

说明：

1. 当前首轮 canary 先以 `openclaw-runtime-base`、`openclaw-runtime-devtools`、`openclaw-runtime-browser` 三个仓库打通 `ACR -> SoulStore` 链路
2. `openclaw-runtime-ocr` 仍属于本需求的正式目标，但可在 `browser` 链路稳定后作为阶段 `1.1` 补齐
3. `openclaw-runtime-browser` 应作为平台推荐默认镜像
4. `openclaw-runtime-base` 不建议直接作为大多数实例默认镜像，但必须存在

### F2. 扩展镜像清单

以下镜像允许进入第二阶段或按需补齐：

| 镜像名 | 阶段 | 默认用途 |
| --- | --- | --- |
| `openclaw-runtime-polyglot` | 可选 | Node.js、pnpm、Go、Rust 等多语言构建能力 |
| `openclaw-runtime-media` | 可选 | `ffmpeg` 等媒体处理能力 |

要求：

1. 扩展镜像不得阻塞第一阶段交付
2. 如果暂不实现，文档中应明确为后续能力，不得与必备镜像混淆

### F3. 镜像内容边界

允许烘焙进镜像的内容：

1. CLI
2. 语言运行时
3. 浏览器及其系统依赖
4. 通用系统库

不得烘焙进镜像的内容：

1. `gateway token`
2. `bridge token`
3. 模型 API Key
4. 实例专属 `openclaw.json`
5. 业务侧账号和组织数据

## ACR 企业版要求

### F4. ACR 企业版作为权威镜像平面

OpenClaw 自建运行时镜像必须统一进入阿里云 `ACR 企业版`。

最低要求：

1. 必须使用 `ACR 企业版`，不使用个人版作为正式交付平面
2. ACR 实例必须作为自建 OpenClaw 镜像的权威托管源
3. 部署到 ECS 的 OpenClaw 实例，优先使用 ACR `registry` 镜像
4. 镜像管理页登记的正式运行时镜像，默认来源类型应为 `registry`

说明：

1. 阿里云官方文档当前明确支持企业版绑定源代码托管平台进行镜像构建
2. 阿里云官方文档当前明确支持企业版构建多架构镜像
3. 阿里云官方文档当前明确支持企业版推送和拉取镜像

### F5. 命名空间与仓库口径

必须为 OpenClaw 自建镜像建立独立命名空间和仓库规则。

建议口径：

1. 命名空间：`soulstore-openclaw`
2. 每个镜像一个独立仓库：
   - `openclaw-runtime-base`
   - `openclaw-runtime-devtools`
   - `openclaw-runtime-browser`
   - `openclaw-runtime-ocr`
3. 当前 canary 可先创建前三个仓库，`openclaw-runtime-ocr` 在阶段 `1.1` 补建
4. 不同环境应通过版本标签和发布流程区分，不建议把完全不同用途堆在同一仓库

最低要求：

1. 仓库粒度必须清晰到单镜像
2. 镜像仓库名称必须与 SoulStore 中登记名称保持稳定映射
3. 仓库命名必须避免后续多环境、多版本场景下歧义

### F6. 源代码绑定与自动构建

ACR 企业版构建链路必须能从受控代码仓库自动构建镜像。

最低要求：

1. 企业版实例必须绑定受控源代码托管平台
2. 每个正式镜像仓库必须配置构建规则
3. 构建触发至少支持：
   - 主分支提交后构建候选镜像
   - release tag 构建正式镜像
4. 构建产物必须直接推送到对应 ACR 仓库

### F7. 架构与构建规则

阿里云官方文档已明确 ACR 企业版支持单 Tag 多架构镜像构建。

本项目最低要求：

1. 第一阶段至少保证 `linux/amd64`
2. 如果后续部署目标出现 ARM ECS，应补齐 `linux/arm64`
3. 不得为不同架构手工维护无规律的散乱 tag
4. 多架构正式镜像应优先使用一个统一 Tag 管理

## 版本与发布要求

### F8. 标签与 digest 策略

正式交付不得继续只依赖可变 `latest`。

最低要求：

1. 正式部署镜像必须有明确版本标签
2. 版本标签建议采用以下至少一种：
   - 日期版：`2026.03.12`
   - 语义版：`v1.0.0`
   - 发布版：`release-20260312-<sha>`
3. 进入生产前，SoulStore 中登记的最终 `image_ref` 应支持使用明确 tag 或 digest
4. `latest` 最多作为内部兼容标签，不得作为生产唯一部署依据

### F9. 构建通知与发布可见性

必须对镜像构建、同步和发布事件建立最小可见性。

最低要求：

1. ACR 企业版构建完成后，应有可观察通知
2. 构建失败应能通知到运维或研发
3. 至少记录以下信息：
   - 镜像名
   - 版本标签
   - 构建时间
   - 构建结果
4. 若接入阿里云事件通知或 Webhook，应作为标准能力规划，而不是人工轮询

## 部署与运行要求

### F10. SoulStore 中的镜像登记与部署口径

ACR 构建出的正式镜像必须能顺畅进入 SoulStore 部署链路。

最低要求：

1. 构建出的正式镜像在 SoulStore 中登记为 `source_type=registry`
2. `image_ref` 指向 ACR 中对应仓库的明确版本镜像
3. OpenClaw 实例创建页和详情页能选择这些镜像
4. 重新部署实例后，ECS 实际拉取并运行的是 ACR 镜像，而不是外部 `latest`

### F11. 网络与地域口径

必须明确 ACR 与部署目标 ECS 的网络口径。

最低要求：

1. 正式环境优先保证 ACR 与 ECS 在同地域或可控网络链路下工作
2. 如果使用 VPC 内网拉取镜像，必须确保 ACR 企业版实例和 ECS 的网络连通策略先打通
3. 如果存在多地域部署需求，应优先使用 ACR 企业版的同步能力，而不是让各地域直接依赖外部源站

## 安全要求

### F12. 权限收口

最低要求：

1. 构建权限与部署拉取权限应区分
2. 不允许把 ACR 高权限账号直接散落到各个 ECS 上长期使用
3. 与 ACR 交互的访问凭据必须受控管理

### F13. 最小安全检查

最低要求：

1. 正式镜像至少应经过一次基础 smoke test
2. 条件允许时，应接入阿里云镜像扫描或云安全中心的镜像扫描能力
3. 发现严重问题的镜像不得直接进入默认镜像列表

## 最低验收标准

1. 文档中明确列出第一阶段必备镜像：`base`、`devtools`、`browser`、`ocr`
2. OpenClaw 自建运行时镜像统一进入阿里云 `ACR 企业版`
3. 每个正式镜像都有独立仓库和明确版本标签
4. SoulStore 中登记的正式运行时镜像默认使用 `registry` 类型，并指向 ACR
5. 生产部署不再只依赖 `latest`
6. 至少一条 OpenClaw 实例部署链路能使用 ACR 中的正式镜像成功部署
7. 构建完成后具备最小通知能力，失败不会静默

## 官方参考

1. 阿里云容器镜像服务 ACR 企业版：绑定源代码托管平台
   - <https://help.aliyun.com/zh/acr/user-guide/bind-a-source-code-hosting-platform>
2. 阿里云容器镜像服务 ACR 企业版：构建多架构容器镜像
   - <https://help.aliyun.com/zh/acr/user-guide/build-multi-schema-container-images>
3. 阿里云容器镜像服务 ACR 企业版：创建并配置企业版实例以推送和拉取镜像
   - <https://help.aliyun.com/zh/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images>
4. 阿里云容器镜像服务 ACR：触发器管理
   - <https://help.aliyun.com/zh/acr/user-guide/manage-webhooks>
5. 阿里云容器镜像服务 ACR：事件通知
   - <https://help.aliyun.com/zh/acr/user-guide/create-an-event-notification>

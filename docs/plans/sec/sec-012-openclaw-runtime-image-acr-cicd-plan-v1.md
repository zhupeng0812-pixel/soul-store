---
id: sec-012
title: OpenClaw Runtime Image ACR CI CD Plan
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-12
updated: 2026-03-13
related_docs:
  - docs/requirements/sec/sec-012-openclaw-runtime-image-acr-cicd-requirement.md
  - docs/helps/openclaw-custom-runtime-image-guide-20260312.md
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
  - docs/requirements/sec/sec-010-openclaw-deploy-baseline-hardening-requirement.md
---

# OpenClaw 运行时镜像与阿里云 ACR 构建分发实施计划

> 目标：把 OpenClaw 自建运行时镜像从“本地临时构建”收敛到“阿里云 ACR 企业版自动构建、托管、分发、部署”的标准链路。

## 1. 需求结论

本轮要解决三件事：

1. 冻结第一阶段正式维护的 OpenClaw 运行时镜像目录
2. 用阿里云 `ACR 企业版` 承接这些镜像的自动构建与托管
3. 让 SoulStore 的 OpenClaw 实例部署默认消费这些 ACR 镜像

当前 canary 首批镜像：

1. `openclaw-runtime-base`
2. `openclaw-runtime-devtools`
3. `openclaw-runtime-browser`

阶段 `1.1` 待补镜像：

1. `openclaw-runtime-ocr`

后续可选镜像：

1. `openclaw-runtime-polyglot`
2. `openclaw-runtime-media`

## 2. 当前现状与目标差异

### 2.1 当前现状

1. OpenClaw 默认仍以 `ghcr.io/openclaw/openclaw:latest` 作为主运行时来源
2. 自建镜像只有帮助文档和建议，没有正式仓库、构建规则和发布流程
3. SoulStore 已支持 `registry` 镜像治理，但没有与企业构建链路打通
4. 版本控制仍然容易退化到人工打 tag 或直接用 `latest`

### 2.2 目标状态

1. OpenClaw 正式运行时镜像统一收口到 ACR 企业版
2. 每个正式镜像都有独立仓库和标准命名
3. 构建由 ACR 企业版从受控代码仓库自动完成
4. 发布时使用明确 tag 或 digest
5. SoulStore 中登记的正式镜像默认指向 ACR
6. OpenClaw 实例重新部署后使用的是 ACR 镜像

## 3. 实施范围

### 3.1 本轮包含

1. `docs/requirements/sec/sec-012-*`
2. `docs/plans/sec/sec-012-*`
3. `docker/openclaw/*` 运行时镜像目录与 `Dockerfile`
4. ACR 企业版实例、命名空间、仓库与构建规则
5. SoulStore 中 OpenClaw 镜像登记与默认镜像口径
6. 至少一条从构建到部署的完整验证链路

### 3.2 本轮不包含

1. 多云镜像仓库抽象
2. 全量供应链加签、SBOM、镜像签名
3. 所有历史实例的自动迁移
4. ACK/SAE 侧的大规模自动发布

## 4. 目标架构

### 4.1 ACR 企业版拓扑

建议目标状态：

1. 创建一套 `ACR 企业版` 实例作为 OpenClaw 自建镜像权威仓库
2. 建立独立命名空间，例如 `soulstore-openclaw`
3. 在命名空间下创建仓库：
   - `openclaw-runtime-base`
   - `openclaw-runtime-devtools`
   - `openclaw-runtime-browser`
   - `openclaw-runtime-ocr`
4. 当前 canary 先完成前三个仓库和构建规则，`openclaw-runtime-ocr` 在 `browser` 链路稳定后补齐

### 4.2 镜像源码结构

建议在仓库内形成稳定目录：

```text
docker/
  openclaw/
    base/
      Dockerfile
    devtools/
      Dockerfile
    browser/
      Dockerfile
    ocr/
      Dockerfile
```

构建关系：

1. `devtools` 基于 `base`
2. `browser` 基于 `devtools`
3. `ocr` 基于 `devtools`
4. 当前 canary 先落地 `base/devtools/browser`，`ocr` 目录预留但不阻塞首次打通 ACR 链路
5. 当前 ACR 控制台构建路径不依赖在 `FROM` 中解析自定义构建参数，`devtools` 和 `browser` 先保持独立可构建

### 4.3 发布链路

目标链路：

```text
Git 仓库
  -> ACR 企业版构建规则
  -> 构建并推送镜像到 ACR
  -> 触发构建通知
  -> 管理员在 SoulStore 登记/更新 image_ref
  -> OpenClaw 实例选择镜像并重新部署
  -> ECS 从 ACR 拉取镜像并运行
```

## 5. 实施方案

### 5.1 阶段 A：文档冻结

1. 新增 `sec-012` 需求文档
2. 新增 `sec-012` 计划文档
3. 冻结第一阶段镜像清单和命名规则

### 5.2 阶段 B：ACR 企业版基础设施

1. 创建或确认 OpenClaw 专用 `ACR 企业版` 实例
2. 配置命名空间和仓库
3. 绑定源代码托管平台
4. 明确构建权限与拉取权限的账号边界

交付物：

1. ACR 实例
2. 命名空间
3. 三个 canary 正式仓库
4. `openclaw-runtime-ocr` 作为阶段 `1.1` 待补仓库

### 5.3 阶段 C：镜像目录与 Dockerfile

1. 新建 `docker/openclaw/base`
2. 新建 `docker/openclaw/devtools`
3. 新建 `docker/openclaw/browser`
4. 预留 `docker/openclaw/ocr`
5. 每个已落地镜像补充最小 smoke test 命令

交付标准：

1. `base`、`devtools`、`browser` 目录都可独立构建
2. `devtools` 至少验证 `git`、`rg`、`jq`、`python3`
3. `browser` 至少验证关键二进制存在
4. `ocr` 目录和 smoke test 在阶段 `1.1` 补齐

### 5.4 阶段 D：ACR 构建规则与版本策略

1. 为当前三个仓库配置 ACR 构建规则
2. 约定构建触发：
   - 主分支提交构建候选 tag
   - release tag 构建正式 tag
3. 第一阶段先确保 `linux/amd64`
4. 如果后续需要 ARM ECS，再扩展 `linux/arm64`
5. 明确版本标签规范

建议标签：

1. 候选版：`main-<shortsha>`
2. 发布版：`release-YYYYMMDD-<shortsha>`
3. 稳定版：`vX.Y.Z`

### 5.5 阶段 E：通知、扫描与可见性

1. 配置 ACR Webhook 或事件通知
2. 至少通知构建成功/失败
3. 条件允许时，补接镜像扫描状态通知
4. 建立最小发布记录
5. 当前实现优先使用 ACR 事件通知推送到 SoulStore Core 的 HTTPS 接口，由 Core 记录事件并自动登记/更新 `registry` 类型 OpenClaw 镜像

### 5.6 阶段 F：SoulStore 集成

1. 在 OpenClaw 镜像管理中先创建三条 `registry` 镜像记录
2. `image_ref` 指向 ACR 中的正式 tag 或 digest
3. 把 `openclaw-runtime-devtools` 设为推荐默认镜像
4. 用测试实例完成一次切镜像和重部署验证
5. `openclaw-runtime-ocr` 待镜像补齐后追加登记
6. 当前自动化增强项：ACR 事件通知可直接调用 Core `/api/v1/integrations/acr/events`，在 `BuildCompleted` 成功或 `PushCompleted` 到达时自动 upsert 镜像记录

### 5.7 阶段 G：推广与回滚

1. 先选一台 ECS、一个测试实例验证
2. 再推广到管理员常用实例
3. 如镜像有问题，直接把实例切回上一版 tag 或 digest

## 6. 测试策略

### 6.1 镜像构建测试

至少覆盖：

1. `base` 可构建
2. `devtools` 内关键 CLI 存在
3. `browser` 内浏览器与依赖存在
4. `ocr` 内 OCR 二进制存在，阶段 `1.1` 补测

### 6.2 ACR 验证

至少覆盖：

1. 源代码绑定成功
2. 构建规则能触发
3. 镜像能成功推送到目标仓库
4. 版本标签符合规范

### 6.3 部署验证

至少覆盖：

1. ECS 能从 ACR 成功拉取镜像
2. SoulStore 中 `registry` 镜像可被实例选择
3. OpenClaw 实例重部署后，实际运行的是指定 ACR 镜像
4. 回滚到上一版 tag 可成功恢复

### 6.4 当前 Canary 待验证项

1. `openclaw-runtime-browser` 当前镜像已内置 `chromium`、字体和系统库，但未额外增加 Playwright 专项安装步骤
2. 需要在测试实例中实际验证 `browser status`、`browser start`、页面打开、`snapshot/screenshot` 等能力是否完整可用
3. 如果运行中出现 `Playwright is not available in this gateway build` 或高级浏览器动作不可用，应补一版带完整 Playwright 能力的浏览器镜像
4. ACR 私有镜像当前仍依赖目标 ECS 预先手工 `docker login`；后续应补一组受控环境变量保存 ACR 登录名与密码，并在部署前自动完成 registry 登录

### 6.5 当前 ACR 事件自动化口径

1. ACR 事件通知使用 HTTPS 目标，指向 SoulStore Core `/api/v1/integrations/acr/events`
2. Core 需配置 `SOULSTORE_ACR_OPENCLAW_REGISTRY_HOST` 与 `SOULSTORE_ACR_OPENCLAW_REGISTRY_NAMESPACE`
3. 当前实现不要求额外 header token，事件通知可直接投递到该接口
4. `BuildCompleted` 成功事件会先以 tag 形式自动登记镜像
5. 若后续收到同 tag 的 `PushCompleted` 且带 digest，Core 会把同名镜像记录更新为 digest 引用
6. 当前口径优先打通链路而非来源鉴权；若部署到公网，后续应尽快补充最小来源收口（如 Nginx 白名单、共享密钥或 EventBridge token）

### 6.6 当前 ACR 自动登录口径

1. Core 支持通过环境变量配置 ACR 登录信息：
   - `SOULSTORE_ACR_OPENCLAW_REGISTRY_HOST`
   - `SOULSTORE_ACR_OPENCLAW_REGISTRY_USERNAME`
   - `SOULSTORE_ACR_OPENCLAW_REGISTRY_PASSWORD`
2. 当 OpenClaw 实例选择的 `registry` 镜像命中上述 ACR host 时，部署前会自动执行一次 `docker login`
3. 当前实现仍按 host 精确匹配，不会对其它外部 registry 自动登录

## 7. 风险与缓解

### 7.1 主要风险

1. 若继续从 `ghcr.io/openclaw/openclaw:latest` 直接做父层，构建仍受外部网络影响
2. ACR 与 ECS 网络未打通时，构建成功不代表部署可拉取
3. 若仍允许生产直接用 `latest`，版本治理会继续失效
4. 镜像越多，维护和测试成本越高
5. 当前 ACR 事件接收接口为“先打通链路”的无鉴权模式，若直接公网暴露，存在被伪造事件写入镜像记录的风险

### 7.2 缓解策略

1. 当前 canary 只维护三个首批镜像，`ocr` 延后到阶段 `1.1`
2. 部署必须优先使用明确 tag 或 digest
3. 先做测试实例验证，再扩大使用范围
4. 保留旧镜像版本，确保可回滚
5. ACR 自动登录仅对受控 host 生效，避免误对其它 registry 注入凭证
6. ACR 事件接收在生产收口前应至少增加网络白名单或共享密钥

## 8. 最小可交付版本

本轮最小可交付版本为：

1. `sec-012` 文档完成
2. 三个首批 OpenClaw 运行时镜像目录冻结
3. ACR 企业版实例、命名空间、前三个仓库与构建规则建立
4. 至少一个正式镜像能通过 ACR 构建并推送
5. SoulStore 中至少一条 OpenClaw 实例能使用 ACR 中的正式镜像部署成功
6. `openclaw-runtime-ocr` 纳入阶段 `1.1` 待补清单

## 9. 官方参考

1. 绑定源代码托管平台
   - <https://help.aliyun.com/zh/acr/user-guide/bind-a-source-code-hosting-platform>
2. 构建多架构容器镜像
   - <https://help.aliyun.com/zh/acr/user-guide/build-multi-schema-container-images>
3. 企业版实例推送和拉取镜像
   - <https://help.aliyun.com/zh/acr/getting-started/use-a-container-registry-enterprise-edition-instance-to-push-and-pull-images>
4. 触发器管理
   - <https://help.aliyun.com/zh/acr/user-guide/manage-webhooks>
5. 事件通知
   - <https://help.aliyun.com/zh/acr/user-guide/create-an-event-notification>

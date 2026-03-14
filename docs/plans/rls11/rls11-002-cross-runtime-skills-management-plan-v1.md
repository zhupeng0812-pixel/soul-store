---
id: rls11-002
title: Cross Runtime Skills Management Plan
type: plan
status: draft
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md
  - docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md
  - docs/archives/requirements/legacy-phase-7-skill-management-core-improvements-requirement.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md
  - docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md
  - docs/helps/openclaw-deploy-analysis.md
---

# 跨运行时 Skills 管理实施计划

> 当前决策：Skill 管理不再以“单表 + bridge 事件”为终态，而是演进为“云端 registry/release/artifact + OpenClaw runtime install + Desktop local install”的完整体系。

## 1. 实施原则

1. `SKILL.md` 继续保持 OpenClaw 兼容
2. 平台管理对象从 mutable `Skill` 升级为 `Skill Package + Skill Release`
3. Skill artifact 正式使用阿里云 `OSS`
4. OpenClaw 安装走 pull + reconcile，不再依赖 event-only 推送
5. Desktop 本地安装走 local-first，不依赖持续在线
6. 云端 catalog、OpenClaw 远程安装、Desktop 本地安装共用同一 release artifact
7. 首版只做受控的 Desktop prompt/config 型 skills，不开放任意本地可执行 skill
8. 首版审核只做人工审核 + 基础 bundle 校验，完整自动化审核流水线在 `rls11-003`

## 2. 现状到目标的迁移策略

当前已有对象：

1. `skills`
2. `instance_skills`
3. `skill_content`
4. `extra_files`
5. `review status`

本次不建议直接推倒重来，而是按以下策略迁移：

1. 保留 `skills` 作为逻辑 package 主表
2. 新增 `skill_releases`
3. 新增 `skill_artifacts`
4. 将现有 `skills.skill_content + extra_files` 迁移为 release artifact
5. 将 `instance_skills` 扩展或替换为“指向 release”的实例安装表
6. Desktop 本地安装状态放在 Desktop 本地索引，不把本地离线安装主状态强塞回 Core DB

这样可以兼顾：

1. 当前 Web 技能库和审核 UI 复用
2. 后续 release 化演进
3. Desktop 本地能力的独立节奏

## 3. 目标架构

```text
                +-----------------------------+
                |      SoulStore Core         |
                |  skills catalog / review    |
                |  release / artifact / API   |
                +---------------+-------------+
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
        +-------------------+       +------------------------+
        | OpenClaw Runtime  |       | Soul Desktop Client    |
        | sidecar / agent   |       | local installer/loader |
        +---------+---------+       +-----------+------------+
                  |                             |
                  v                             v
      workspace/skills/<slug>/        ~/.soul-desktop/skills/
      openclaw.json skills.entries    <workspace>/.soul/skills/
```

角色边界：

1. Core 负责 catalog、review、release、artifact、install intent、审计
2. OpenClaw runtime 负责远程实例侧落地和对账
3. Desktop 负责本地目录安装、升级、索引、loader

## 4. 数据模型设计

### 4.1 保留表：`skills`

`skills` 保留为逻辑技能包主表，主要负责：

1. `slug`
2. `display_name`
3. `category`
4. `tags`
5. `owner`
6. `latest_release_id`
7. `latest_approved_release_id`
8. `source_type`
9. `visibility`

现有字段迁移建议：

1. `skill_content` 从主表降级，不再作为长期主存储
2. `extra_files` 从主表降级
3. `version` 从“当前字段”改为“展示 latest”
4. `status` 改成 package 层整体状态，release 另有审核状态

### 4.2 新表：`skill_releases`

建议新增：

```text
skill_releases
  id
  skill_id
  version
  release_status          # draft/pending_review/approved/rejected/deprecated/revoked
  manifest_json
  source_ref_json
  review_note
  reviewed_by
  reviewed_at
  created_by
  created_at
```

关键要求：

1. `skill_id + version` 唯一
2. 发布后 release 不可原地覆盖
3. 所有安装记录必须引用 `skill_release_id`

### 4.3 新表：`skill_artifacts`

由于单个 skill release 可能包含大文件或多种分发单元，不建议把 artifact 信息直接内联在 `skill_releases`。

建议新增：

```text
skill_artifacts
  id
  release_id
  artifact_type          # main_bundle/resource_pack/docs_pack
  oss_bucket
  oss_key
  sha256
  size
  compressed_size
  content_encoding
  install_required       # true/false
  lazy_download          # true/false
  artifact_manifest_json
  created_at
```

关键要求：

1. Skill artifact 正式落阿里云 `OSS`
2. 数据库只保留索引和校验信息
3. 允许一个 release 对应多个 artifact
4. `main_bundle` 与 `resource_pack` 必须分开建模

### 4.4 新表：`skill_review_events`

用于记录审核和治理动作，而不是只把结果写回主表。

建议字段：

1. `release_id`
2. `action`
3. `note`
4. `actor_id`
5. `validation_summary`
6. `created_at`

说明：

1. 当前版本只要求保存基础校验摘要
2. 完整自动化扫描结果和 findings 由 `rls11-003` 追加

### 4.5 实例安装表改造

当前 `instance_skills` 需要升级为 release 级别安装。

有两种实现方式：

#### 方案 A：扩展现有 `instance_skills`

新增：

1. `release_id`
2. `install_state`
3. `runtime_status`
4. `last_synced_at`
5. `last_error`

优点：

1. 兼容现有 API 和 UI 改造成本低

缺点：

1. 历史语义会变复杂

#### 方案 B：新增 `instance_skill_installs`

保留 `instance_skills` 只作为兼容视图或废弃。

建议优先：

1. 新增 `instance_skill_installs`

因为语义更清晰。

### 4.6 Desktop 本地索引

Desktop 本地安装状态不建议以 Core DB 作为主存储。

建议在 Desktop 本地新增：

1. `skills_registry` 表或 `skills.json`
2. 记录：
   - `release_id`
   - `slug`
   - `version`
   - `scope` (`user/workspace`)
   - `install_path`
   - `enabled`
   - `source`
   - `checksum_verified`
   - `installed_at`
   - `last_used_at`

## 5. Artifact 设计

### 5.1 Bundle 结构

统一 bundle 结构建议为：

```text
bundle-root/
  SKILL.md
  soulstore-manifest.json
  files/
    ...
```

其中：

1. `SKILL.md` 保持兼容
2. `files/` 存储辅助文件
3. `soulstore-manifest.json` 存储平台扩展元数据

### 5.2 Manifest 字段

建议至少包含：

```json
{
  "schema_version": 1,
  "slug": "todoist-cli",
  "version": "1.2.0",
  "targets": ["openclaw_instance", "desktop_workspace"],
  "loader_type": "openclaw_skill",
  "requires": {
    "os": ["darwin", "linux"],
    "bins": ["curl"],
    "env": ["TODOIST_API_KEY"]
  },
  "desktop": {
    "supported": false,
    "reason": "openclaw_only"
  }
}
```

### 5.3 大文件与分包策略

正式策略固定为：

1. Skill artifact 使用阿里云 `OSS`
2. 数据库不存大文件正文
3. 单个 release 允许多个 artifact

建议规则：

1. `main_bundle`
   - 只放 `SKILL.md`、轻量模板、少量脚本、小文件配置
2. `resource_pack`
   - 放大文件资源、样例数据、知识库附件、图片等
3. `docs_pack`
   - 可选，只给文档预览用

建议执行边界：

1. `main_bundle` 设定尺寸上限，避免技能系统退化为通用大文件分发
2. 大资源必须拆到 `resource_pack`
3. `resource_pack` 允许 lazy download

### 5.4 OSS 对象组织

建议 OSS key 规范：

```text
skills/<slug>/<version>/main-bundle.zip
skills/<slug>/<version>/resource-pack-001.zip
skills/<slug>/<version>/docs-pack.zip
skills/<slug>/<version>/manifest.json
```

建议额外保存：

1. `sha256`
2. `size`
3. `compressed_size`
4. `content-type`
5. `uploaded_by`
6. `uploaded_at`

### 5.5 下载方式

OpenClaw runtime 和 Desktop 不应直接长期持有 OSS 凭证。

建议：

1. Core 负责校验权限
2. Core 颁发短期签名 OSS 下载地址
3. runtime/desktop 按需下载
4. 下载完成后本地校验 `sha256`

### 5.6 OSS SDK 与接入方式

正式方案固定为：

1. `soulstore-core` 使用阿里云官方 `OSS Python SDK V2`
2. 服务端上传主包和资源包时，优先使用官方 `Uploader.upload_file`
3. 小型 manifest 或元数据对象可使用 `client.put_object`
4. 对外分发下载使用 `client.presign(GetObjectRequest(...))`
5. 当前版本不以 presigned `PUT` 作为默认上传主链路，上传入口仍为 `Web -> Core -> OSS`

网络和 endpoint 约束：

1. Core 部署在阿里云同地域时，访问 OSS 走 internal endpoint
2. 对 `Desktop` 和外部 `OpenClaw` 实例下发的下载地址走公网 CNAME 域名
3. 中国内地新 OSS 用户不能再依赖默认公网 endpoint 做数据 API，必须准备自定义域名
4. 自定义域名只用于公网访问，不能替代 internal endpoint

配置和 SDK 细节统一收口到：

1. `docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md`

## 6. Core API 设计

### 6.1 Catalog 与 Release

建议新增或改造以下接口：

1. `GET /api/v1/skills`
   - 返回 skill package 列表
2. `GET /api/v1/skills/{id}`
   - 返回 package + latest release 摘要
3. `GET /api/v1/skills/{id}/releases`
   - 返回 release 列表
4. `POST /api/v1/skills`
   - 创建 package
5. `POST /api/v1/skills/{id}/releases`
   - 创建 release
6. `POST /api/v1/skills/{id}/import`
   - 从 git / clawhub / upload 导入
7. `POST /api/v1/skill-releases/{id}/submit-review`
8. `POST /api/v1/skill-releases/{id}/review`
9. `GET /api/v1/skill-releases/{id}/artifact`
   - 返回下载地址或二进制流
10. `GET /api/v1/skill-releases/{id}/artifacts`
   - 返回 artifact 列表

### 6.2 OpenClaw 实例安装

建议改造为：

1. `GET /api/v1/instances/{id}/skills`
   - 返回当前实例安装记录
2. `GET /api/v1/instances/{id}/skills/catalog`
   - 按实例能力过滤可安装 catalog
3. `POST /api/v1/instances/{id}/skills`
   - 安装指定 `release_id`
4. `PATCH /api/v1/instances/{id}/skills/{install_id}`
   - enabled/config/upgrade
5. `DELETE /api/v1/instances/{id}/skills/{install_id}`
   - 卸载
6. `GET /api/v1/instances/{id}/skills/effective`
   - 给 runtime 拉取期望状态
7. `POST /api/v1/instances/{id}/skills/sync-report`
   - runtime 回报实际同步结果

### 6.3 Desktop Catalog

Desktop 需要额外的 discovery 参数：

1. `target=desktop`
2. `platform=darwin/linux/win32`
3. `app_version`
4. `workspace_type`
5. `loader_types`

建议统一到：

1. `GET /api/v1/skills/catalog`

由参数区分 openclaw 与 desktop 视角。

## 7. OpenClaw 实例落地方案

### 7.1 不再以 bridge event 直接携带完整 skill 内容为主路径

当前 `skill.install` 事件直接带 `skill_content + extra_files`，问题在于：

1. 包越大越不适合走 WS 帧
2. 重试和断点续传差
3. sidecar 启动恢复困难
4. 难以做 release 校验

因此首版正式路径建议改成：

1. Core 写入 `instance_skill_install`
2. Core 通过 bridge 发 `skills.sync.request` 轻事件
3. runtime/sidecar 调用 `GET /instances/{id}/skills/effective`
4. runtime 请求 release artifact 列表
5. runtime 通过短期签名 OSS 地址下载所需 artifact
5. runtime 解压到 `workspace/skills/<slug>/`
6. runtime 依据 install config 更新 `openclaw.json -> skills.entries`
7. runtime 回报 `sync-report`

### 7.2 Runtime 侧职责

需要在 `soul-agent` 或实例 runtime 侧补齐：

1. artifact downloader
2. checksum verifier
3. unzip/extract
4. active dir writer
5. config injector
6. startup reconcile
7. env scan/report
8. OSS 多 artifact 下载器

### 7.3 对账机制

实例启动时必须执行：

1. 拉取 DB 期望安装列表
2. 扫描本地 `workspace/skills/`
3. 补全缺失
4. 删除多余
5. 更新 enabled/config 差异

这样才能把“event 丢了”从致命错误降为可恢复状态。

## 8. Desktop 落地方案

### 8.1 目录规范

Desktop 首版建议采用双层 managed 目录：

1. 用户级：`~/.soul-desktop/skills`
2. 工作区级：`<workspace>/.soul/skills`

同时支持只读兼容发现：

1. `<workspace>/skills`
2. `<workspace>/.claude/skills`
3. `~/.claude/skills`

原因：

1. managed 目录归 Soul Desktop 自己写入和维护
2. compatible 目录只做读取，不随意写入第三方目录
3. 这样既能兼容外部生态，也不把用户项目目录弄乱

### 8.2 本地安装流程

Desktop 本地安装流程建议为：

1. 用户在 Skills Center 选择 release
2. 选择安装范围：
   - user
   - workspace
3. 客户端调用 artifact list / artifact download
4. 本地校验 sha256
5. 解压到 managed dir：
   - `~/.soul-desktop/skills/<slug>/<version>/`
   - `<workspace>/.soul/skills/<slug>/<version>/`
6. 写入本地索引
7. 如果是当前 workspace scope，通知 runtime reload skills

### 8.3 Runtime Loader

Desktop runtime 需要新增 `skills loader` 层，职责：

1. 扫描 managed dirs
2. 扫描 compatible dirs
3. 解析 `SKILL.md + soulstore-manifest.json`
4. 筛掉本地不支持的 loader type
5. 将可用 skill 转换为 runtime 可消费的 prompt pack / policy pack

首版只要求支持：

1. prompt augmentation
2. mode-specific instruction injection
3. command palette / quick action metadata

### 8.4 首版不做的 Desktop 执行模型

以下内容在本计划首版不做：

1. 任意 shell script skill
2. 自定义 daemon
3. 自动安装系统依赖
4. 本地未审核第三方二进制执行

这些能力应留给后续 `desktop_mcp_pack` 或更严格的 sandbox 方案。

## 9. 兼容性过滤策略

### 9.1 Catalog 过滤

Catalog 层必须在服务端就能给出兼容性判断：

1. `compatible`
2. `compatible_with_warnings`
3. `incompatible`

判断依据：

#### 对 OpenClaw 实例

1. `requires_os`
2. `requires_bins`
3. `requires_env`
4. `requires_runtime.openclaw`
5. `loader_type`

#### 对 Desktop

1. `requires_os`
2. `requires_runtime.desktop`
3. `loader_type`
4. `desktop.supported`

### 9.2 UI 提示

UI 必须明确区分：

1. 可安装
2. 可查看但当前目标不支持
3. 仅远程支持
4. 仅本地支持
5. 缺依赖

## 10. 安全与治理

### 10.1 发布治理

必须落地：

1. checksum
2. provenance
3. reviewer
4. audit log
5. deprecated/revoked

### 10.2 Source Import

`clawhub_import` 和 `git_import` 必须走：

1. import job
2. bundle mirror
3. metadata parse
4. basic validation
5. review

不能直接“URL 一填就安装”。

完整自动化扫描、风险分级和 findings 管理由 `rls11-003` 补充。

### 10.3 Desktop 本地安全

Desktop 首版需要做到：

1. 本地只安装审核通过的官方 artifact
2. 本地导入外部目录默认 read-only，不自动执行
3. 不因为发现到兼容目录就默认启用所有 skill
4. OSS 下载链接必须短期有效，不能长期缓存成公开链接

## 11. 迁移实施顺序

### Step 1：Core Registry / Release 化

交付：

1. `skill_releases`
2. artifact 打包和存储
3. release 审核流
4. catalog/release API

### Step 2：OpenClaw Runtime Pull Sync

交付：

1. `instance_skill_installs`
2. effective state API
3. sync-report API
4. runtime downloader + reconcile

### Step 3：Web 技能中心升级

交付：

1. release 视图
2. import flow
3. compatibility 视图
4. install target 明确化

### Step 4：Desktop Skills Center

交付：

1. catalog + local discovery unified view
2. local install/uninstall/enable/disable
3. managed dir + local index

### Step 5：Desktop Runtime Loader

交付：

1. loader scan
2. prompt pack injection
3. workspace/user precedence

## 12. 测试与验收

### 12.1 Core

必须补齐：

1. package/release CRUD
2. review flow
3. artifact checksum
4. OSS artifact metadata 与签名下载
4. openclaw install state transitions
5. compatibility filtering
6. 权限边界

### 12.2 OpenClaw Runtime

必须补齐：

1. sync after startup
2. install/uninstall/upgrade
3. config apply
4. local/DB reconciliation
5. event 丢失后恢复
6. OSS artifact 下载和校验

### 12.3 Desktop

必须补齐：

1. catalog discovery
2. local dir discovery
3. artifact install/uninstall
4. checksum verification
5. runtime reload
6. 离线可用验证
7. OSS artifact 下载与缓存命中

## 13. 风险与处理

### 风险 1：现有 Skill 表和 UI 已经上线，release 化改动较大

处理：

1. 保留 `skills` 主表
2. 通过新增 `skill_releases` 平滑演进

### 风险 2：OpenClaw runtime 侧实现不在本仓库

处理：

1. 先在 requirement/plan 中把协议和边界钉死
2. Core 侧先补齐 release 与 effective-state API

### 风险 3：Desktop 本地技能如果开放过快，会引入执行安全问题

处理：

1. 首版只做 prompt/config 型
2. 不开放任意可执行 skill

## 14. 最终建议

落地顺序建议非常明确：

1. 先把 Skill 做成真正的 release artifact
2. 再把 OpenClaw 安装做成 pull + reconcile
3. 再做 Desktop 本地 install + discovery
4. 最后再考虑更复杂的 Desktop command/MCP skill

如果跳过前两步，直接做 Desktop 技能中心，只会把当前“半成品 Skill 管理”复制到另一个端上，问题会更大。

---
id: rls11-002
title: Cross Runtime Skills Management Requirement
type: requirement
status: draft
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-001-release-1-1-requirement.md
  - docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md
  - docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md
  - docs/archives/requirements/legacy-phase-7-skill-management-core-improvements-requirement.md
  - docs/drafts/legacy/legacy-001-skills-management-draft-legacy-20260303.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-local-runtime-ask-plan-agent-plan-v1.md
  - docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md
  - docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md
---

# 跨运行时 Skills 管理需求说明

> 版本定位：`Release 1.1.x / 1.2.x`
> 文档角色：把当前 Web 端的 Skill CRUD 雏形，收敛成“云端技能目录 + OpenClaw 实例安装 + Desktop 本地安装”的统一能力

## 1. 背景

SoulStore 当前已经有一套技能管理雏形：

1. `skills` / `instance_skills` 表已存在
2. `SKILL.md` frontmatter 解析已存在
3. 技能库、技能详情、审核队列、实例安装 UI 已存在
4. Core 已支持 `skill.install / skill.uninstall / skill.config / env.refresh` 事件

对应实现主要在：

- `soulstore-core/app/api/skills.py`
- `soulstore-core/app/models/skill.py`
- `soulstore-core/app/schemas/skill.py`
- `soul-ui/src/views/skills/*`
- `soul-ui/src/components/skill/*`

但这套能力目前还停留在“Web 管理后台里的技能库雏形”，距离真正可交付的跨端 Skill 管理还有明显差距。

本需求要解决的问题是：

1. 如何把 Skill 从“数据库里一条记录”升级为“可发现、可安装、可升级、可审计”的技能包
2. 如何同时支持：
   - OpenClaw 实例安装
   - Soul Desktop 本地工作区安装
   - Soul Desktop 远程工作区复用云端安装
3. 如何兼容 OpenClaw / ClawHub 的 `SKILL.md` 生态，同时保住企业场景下的审核和安全边界

当前版本的范围也需要先固定：

1. 本文聚焦跨运行时 skills 的核心管理、发布、发现、安装和追溯闭环
2. 完整的自动化审核流水线不作为当前版本交付阻塞项
3. 自动化审核流水线需求和方案单独拆到 `rls11-003`

## 2. 当前实现评估

### 2.1 已有能力

当前实现已经具备以下基础：

1. `SKILL.md` frontmatter 解析
2. 技能逻辑实体 `Skill`
3. 实例安装关联 `InstanceSkill`
4. 技能状态流转：`draft -> pending_review -> approved/rejected -> deprecated`
5. 后台上传、编辑、审核、安装、卸载入口
6. 基础依赖校验：`requires_bins / requires_env / requires_os`

这说明：

1. Skill 作为“平台管理对象”已经成立
2. 审核模型已经初步成立
3. 实例安装关系已经建立

### 2.2 关键缺口

当前实现仍有几个结构性缺口。

#### 缺口 A：Skill 不是不可变发布物

目前 `skills` 表里存的是一条可被修改的记录：

1. 一个 `slug` 只有一条当前记录
2. `version` 只是字段，不是独立 release
3. 没有 artifact、checksum、signature、source provenance

结果是：

1. 不能稳定回滚
2. 不能做精准升级
3. 不能回答“某台实例 / 某个 Desktop 工作区安装的到底是哪一个 release”

#### 缺口 B：安装包不是目录工件，而是数据库行

当前 Skill 内容主要由：

1. `skill_content`
2. `extra_files`

构成，后者还是内联 JSON。

这意味着：

1. 不是标准目录 bundle
2. 不适合做 artifact 分发
3. 不适合做 ClawHub 导入、Zip 上传、Git 源同步
4. Desktop 本地安装也缺少可下载工件

#### 缺口 C：当前实例安装链路不完整

Core 目前在安装技能时只会：

1. 写入 `instance_skills`
2. 通过 bridge 发送 `skill.install / uninstall / config` 事件

但本仓库内没有对应 sidecar 落盘与对账实现。历史文档也明确写了：

1. Sidecar 事件处理在 `soul-agent` 项目中实现
2. 本仓库只负责发送事件

所以当前仓库视角下，实例安装实际上还不是一个完整闭环。

#### 缺口 D：没有 Desktop 本地技能管理模型

现有 Desktop 规划里，技能中心仍然偏向：

1. 浏览云端 `skills`
2. 给远程实例安装技能

而本地工作区还没有完整的：

1. 本地技能目录规范
2. 本地 Skill discovery
3. 本地 Skill install/uninstall/upgrade
4. 本地 skill loader

#### 缺口 E：权限和审核审计还不完整

当前代码里，Skill CRUD 虽然有状态限制，但还没有完整收口：

1. 作者/管理员边界不完整
2. 没有独立 review event 历史
3. 没有发布物级的自动化审核流水线
4. 没有 source import 审核链路

因此当前实现更像“可演示”，还不是“可治理的发布系统”。

## 3. 外部方案调研结论

本次需求重新整理时，主要参考了三类方案。

### 3.1 OpenClaw / ClawHub

官方资料：

- OpenClaw Skills introduction: https://docs.openclaw.ai/skills/introduction
- ClawHub overview: https://docs.openclaw.ai/skills/clawhub
- Creating Skills: https://docs.openclaw.ai/skills/creating-skills

可借鉴点：

1. Skill 本体是目录，核心是 `SKILL.md`
2. `metadata.openclaw` 中已经定义了 `requires.env / requires.bins / install / os`
3. Skills 有 workspace、user、bundled 多层发现作用域
4. ClawHub 已经有市场、安装、升级的用户心智

不直接照搬的点：

1. ClawHub 面向开放社区，企业审核边界偏弱
2. 先发布后治理不适合 SoulStore 的企业化场景
3. 不能把外部市场当成企业内直接信任源

### 3.2 Dify Plugins

官方资料：

- Dify Plugins: https://docs.dify.ai/plugins/introduction
- Dify manifest: https://docs.dify.ai/plugins/schema-definition/manifest
- Dify publish and review: https://docs.dify.ai/plugins/publish-plugins/publish-plugin

可借鉴点：

1. Plugin 是独立 package，不是单行数据库记录
2. manifest、版本、打包和审核边界清晰
3. 市场发现和运行时安装是两套能力，不混在一起
4. 审核和权限声明是平台一等能力

不直接照搬的点：

1. Dify 更像托管插件平台，运行时隔离模型不同
2. SoulStore 既要支持 OpenClaw 实例，也要支持 Desktop 本地工作区

### 3.3 Claude Code 本地目录发现模型

官方资料：

- Slash commands: https://docs.anthropic.com/en/docs/claude-code/slash-commands
- Subagents: https://docs.anthropic.com/en/docs/claude-code/sub-agents
- MCP prompts discovery: https://docs.anthropic.com/en/docs/claude-code/mcp

可借鉴点：

1. project scope 和 user scope 分层非常清楚
2. 本地目录扫描对 Desktop 很友好
3. workspace 优先级覆盖 user scope 的模型适合开发者产品

对 SoulStore 的启示：

1. Desktop 本地技能不应只依赖云端
2. 需要 user-level 和 workspace-level 两层目录
3. 需要把“本地发现”和“云端市场发现”统一到一个技能中心视图里

## 4. 目标

本需求的目标是建立一套统一的跨运行时 Skills 管理体系。

必须满足：

1. Skill 在平台中有统一目录、审核、版本和发布物模型
2. Skill artifact 正式使用阿里云 `OSS` 管理，大文件不进入数据库主表
3. Skill 可安装到 OpenClaw 实例
4. Skill 可安装到 Desktop 本地工作区或 Desktop 用户作用域
5. Desktop 远程工作区复用云端实例技能安装能力
6. 平台可以导入兼容 OpenClaw / ClawHub 的 Skill bundle
7. 安装、升级、卸载、启用、禁用、配置、审核均可追溯

## 5. 非目标

本需求首版不包含以下内容：

1. 公开社区技能市场
2. 任意第三方可执行脚本的 Desktop 自动安装
3. 自动执行 `brew / npm / uv / curl` 等依赖安装脚本
4. 对 ClawHub 的双向自动同步
5. 评分、评论、排行榜等社区功能
6. Skill 运行时沙箱的完整设计
7. 完整的 bundle 自动化审核流水线
8. AI 驱动的自动审核结论

## 6. 统一概念模型

### 6.1 Skill Package

`Skill Package` 是逻辑概念，代表一个稳定的技能身份。

核心属性：

1. `slug`
2. `display_name`
3. `owner`
4. `category`
5. `tags`
6. `source_type`
7. `review_status`

### 6.2 Skill Release

`Skill Release` 是不可变发布物，是安装和升级的最小单位。

核心属性：

1. `skill_id`
2. `version`
3. `artifact_digest`
4. `artifact_count`
5. `manifest`
6. `review_result`
7. `published_at`

强制要求：

1. Release 一旦发布不可原地修改
2. 任意实例或 Desktop 安装记录都必须指向 release，而不是仅指向 skill

### 6.3 Skill Artifact

Skill artifact 必须是目录 bundle，而不是数据库行。

Skill artifact 的正式存储后端固定为：

1. 阿里云 `OSS`
2. 服务端 SDK 固定使用阿里云官方 `OSS Python SDK V2`
3. 签名版本固定使用 `V4`

数据库只保存：

1. `artifact_id`
2. `release_id`
3. `artifact_type`
4. `oss_bucket`
5. `oss_key`
6. `sha256`
7. `size`
8. `compressed_size`
9. `manifest`

禁止：

1. 把完整 skill 目录长期塞进 `skills` 或 `skill_releases` 表
2. 把大文件以内联 `JSON/Text` 形式长期存放在主库

单个 release 允许包含多个 artifact，而不是假设“一个 release = 一个 zip”。

首版至少支持：

1. `main_bundle`
2. `resource_pack`
3. `docs_pack`

目的：

1. 避免单个 skill 因资源文件过大导致安装和升级链路失控
2. 让 OpenClaw 和 Desktop 都能按需拉取
3. 让数据库继续只承担索引和治理职责

接入约束：

1. `soulstore-core` 负责上传、签名下载地址生成和对象元数据查询
2. `OpenClaw runtime` 与 `Desktop` 不直接持有长期 OSS 凭证
3. 同地域阿里云服务访问 OSS 时，Core 应优先使用 internal endpoint
4. 面向公网分发的下载地址应使用已映射的 OSS 自定义域名

首版要求 bundle 兼容：

```text
<skill-root>/
  SKILL.md
  extra_files...
  soulstore-manifest.json
```

说明：

1. `SKILL.md` 保持 OpenClaw 兼容
2. `soulstore-manifest.json` 用于平台补充 source、digest、targets、desktop loader hints 等管理字段
3. 不要求修改 OpenClaw 标准，但允许 SoulStore 在包外层补充元信息

大文件管理要求：

1. `main_bundle` 只允许包含 `SKILL.md`、轻量配置、模板、小型辅助文件
2. 大资源必须拆到 `resource_pack`
3. 平台必须支持对 `resource_pack` 做延迟下载，不要求安装时一次性全部拉取
4. 平台必须限制 `main_bundle` 尺寸，避免技能系统退化为通用大文件分发系统

### 6.4 Install Target

Skill 的安装目标分成三类：

1. `openclaw_instance`
2. `desktop_user`
3. `desktop_workspace`

说明：

1. `desktop_remote_workspace` 本质上不单独建第四类目标，而是复用 `openclaw_instance`
2. Desktop 打开远程工作区时，只是展示并调用该实例的远程安装能力

## 7. 功能要求

### F1. 技能目录与版本管理

平台必须支持：

1. Skill package 列表
2. 单个 skill 的 release 列表
3. latest/stable 指针
4. release 详情
5. release deprecate / revoke
6. release 下 artifact 列表

禁止：

1. 直接覆盖已发布 release 的 artifact
2. 仅靠修改 `version` 字段模拟升级

### F2. 技能来源管理

平台首版必须支持以下来源：

1. `builtin`
2. `upload_bundle`
3. `git_import`
4. `clawhub_import`

来源要求：

1. 任意外部来源都必须进入 SoulStore 的审核流程
2. 不能把外部仓库或 ClawHub 结果直接视为可安装
3. 必须保存 source URL、source slug、imported_at、imported_by

### F3. 审核与安全治理（当前版本基线）

审核必须细化到 release 级别，而不是只停留在 skill 级别。

首版要求：

1. `draft -> pending_review -> approved/rejected -> deprecated`
2. review note、reviewer、reviewed_at、basic_validation_result 可追溯
3. 平台必须在上传或导入时完成基础 bundle 校验：
   - 结构合法
   - 必需文件存在
   - 不能路径逃逸
   - 尺寸在限制内
4. 平台必须保留 artifact checksum
5. 平台必须保留 OSS object key 与 artifact 来源映射
6. 当前版本以人工审核为主，完整自动化审核流水线单独规划到 `rls11-003`

### F4. OpenClaw 实例技能发现与安装

对于 OpenClaw 实例，平台必须支持：

1. 按实例能力过滤可安装技能
2. 显示 compatibility 结果：
   - bins
   - env
   - os
   - runtime version
3. 安装指定 release 到实例
4. 启用/禁用技能
5. per-instance config 注入
6. 升级到指定 release
7. 卸载技能
8. 通过 OSS artifact 完成主包和资源包下载

实例侧安装目标目录要求：

1. active skill 目录应落到实例工作区可被 OpenClaw 发现的位置
2. 首版以 `workspace/skills/<slug>/` 为标准 active 路径
3. 平台可在 sidecar 本地维护 cache，但不能改变 active 发现路径

### F5. Desktop 本地技能发现与安装

Desktop 首版必须支持两类发现源：

#### 云端发现

1. 调用 SoulStore Skills catalog
2. 根据当前平台、App 版本、workspace 类型、runtime capabilities 过滤
3. 支持搜索、分类、标签、来源、兼容性视图
4. 通过 Core 颁发的短期 OSS 下载地址获取 skill artifact

#### 本地发现

Desktop 必须至少扫描以下目录：

1. 用户管理目录：`~/.soul-desktop/skills`
2. 工作区管理目录：`<workspace>/.soul/skills`
3. 兼容读取目录：`<workspace>/skills`
4. 兼容读取目录：`<workspace>/.claude/skills`
5. 兼容读取目录：`~/.claude/skills`

作用域优先级必须满足：

1. workspace managed
2. workspace compatible
3. user managed
4. user compatible

### F6. Desktop 本地安装边界

Desktop 首版安装支持的 skill 类型必须受控。

首版只要求支持：

1. prompt/config 型 skill
2. 纯文本或 bundle 型 skill
3. 不要求安装本地二进制或启动本地守护进程
4. 可从 OSS 下载并校验 bundle，但不自动执行安装脚本

首版明确不支持：

1. 任意 post-install script
2. Desktop 端自动安装系统依赖
3. 未声明能力边界的可执行 skill

如果 skill 仅支持 `openclaw_instance`，Desktop 技能中心也应能展示，但必须标记：

1. “仅远程实例支持”
2. 不允许安装到本地 workspace

### F7. 统一技能中心视图

Web 和 Desktop 的技能中心都必须统一区分以下视角：

1. `catalog`：云端技能目录
2. `installed`：当前目标已安装技能
3. `local`：本地目录发现的技能
4. `external/importable`：可导入但尚未纳入平台审核的技能来源

### F8. OpenClaw 与 Desktop 的统一兼容性表达

平台必须为 skill release 建立统一 compatibility 描述，至少包括：

1. `targets`: `openclaw_instance / desktop_user / desktop_workspace`
2. `requires_os`
3. `requires_bins`
4. `requires_env`
5. `requires_runtime`
6. `loader_type`

其中：

1. `loader_type=openclaw_skill` 表示主要用于 OpenClaw runtime
2. `loader_type=desktop_prompt_pack` 表示可由 Desktop 本地 runtime 直接加载
3. 未来可扩展 `loader_type=desktop_mcp_pack`

## 8. 技术边界决策

### 8.1 OpenClaw 实例安装的正式链路

首版正式链路不应再把“只发 bridge event”当成最终完成态。

正式要求应为：

1. Core 记录安装意图和目标 release
2. runtime sidecar 或 runtime agent 主动拉取有效技能列表
3. runtime 通过 Core 颁发的短期 OSS 下载地址主动下载 artifact 并解包
4. runtime 上报安装结果和失败原因
5. 启动时做 reconciliation，保证实例本地与 Core DB 一致

### 8.2 Desktop 的正式链路

Desktop 本地安装必须是本地优先、离线可用。

要求：

1. 云端 registry 只负责目录和 artifact 分发
2. skill artifact 正式通过阿里云 OSS 托管
3. Desktop 通过 Core 颁发的短期下载地址获取 OSS 对象
2. 安装状态主记录在 Desktop 本地索引
3. 本地运行时 discovery 不依赖 Core 在线

### 8.3 `SKILL.md` 与 SoulStore 扩展元数据关系

原则：

1. 保持 OpenClaw 兼容
2. 不把所有平台管理字段都塞回 `SKILL.md`
3. 平台特有字段放在独立 manifest 或数据库元数据中

## 9. 验收标准

以下条件同时满足，才视为本需求完成。

### 9.1 云端目录

1. 平台可创建 Skill package 和至少一个 immutable release
2. 同一 skill 可存在多个 release
3. release 可审核、批准、弃用

### 9.2 OpenClaw 实例

1. 在实例详情页可发现兼容技能
2. 安装后实例工作区出现有效 skill 目录
3. 启停、升级、卸载、配置修改都能正确反映到实例侧
4. sidecar/runtime 重启后可与 DB 对账恢复
5. 大资源 skill 的主包和资源包都能通过 OSS 正常获取和校验

### 9.3 Desktop 本地

1. Desktop 可同时展示云端 catalog 与本地目录发现结果
2. 用户可将云端 release 安装到 user scope 或 workspace scope
3. 本地 runtime 能发现并加载首版支持的 prompt/config skill
4. 离线状态下已安装本地 skill 仍可使用
5. Desktop 可从 OSS 下载并校验已审核通过的 skill artifact

### 9.4 安全与审计

1. 所有 release 都有来源、审核、checksum、基础校验结果、发布时间
2. 所有安装/升级/卸载动作都可审计
3. 外部导入技能不会绕过审核直接安装

## 10. 本需求与现有文档关系

本文件对历史技能管理文档的结论是：

1. 保留其关于 `SKILL.md` 兼容、审核流、实例安装方向的判断
2. 废弃其“Skill = 单条 DB 记录 + bridge event 即视为安装完成”的完成标准
3. 新增 Desktop 本地技能目录、云端 release artifact、跨运行时安装模型

一句话总结：

SoulStore 后续要做的，不是继续补一个“技能库页面”，而是建立一套真正可发布、可分发、可安装、可治理的跨运行时技能系统。

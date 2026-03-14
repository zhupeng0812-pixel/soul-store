---
id: rls11-002
title: Rls11-002 Cross Runtime Skills Management Summary
type: summary
status: completed
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md
  - docs/tests/rls11/rls11-002-cross-runtime-skills-management-acceptance-log-20260310.md
---

# rls11-002 当前仓库实施总结

## 结果定位

本次开发已经把 `rls11-002` 在当前 monorepo 内可直接落地的主线收口为：

1. Skill 从单表记录升级为 `package + release + artifact + install`
2. artifact 存储统一抽象为 `local / aliyun_oss`
3. Web 已支持上传完整技能包压缩文件，由 Core 解包、校验并生成 canonical bundle artifact
4. 审核正式下沉到 release 级别
5. OpenClaw 实例安装 API 从“只装 skill”升级为“安装指定 release”
6. Web 技能页和安装弹窗已切到 release 视角

需要明确区分的是：

1. 当前仓库已完成 `Core/Web + 远程安装协议面`
2. `soul-agent` 的 artifact 拉取/解压/对账，以及 Desktop 本地 managed install / loader，还需要后续仓库联动实现

## 已完成项

### 1. 数据模型与迁移

已新增并落地：

1. `skill_releases`
2. `skill_artifacts`
3. `skill_review_events`
4. `instance_skills.release_id / install_state / runtime_status / last_synced_at / last_error`
5. `skills.latest_release_id / latest_approved_release_id / source_type / visibility`

实现决策：

1. 计划中的实例安装表采用了“扩展现有 `instance_skills`”方案，而不是新建 `instance_skill_installs`
2. 这样可以保住现有 API 和 UI 兼容面，先完成 release 化主链路

### 2. Bundle 与存储

已新增：

1. `skill_bundle_service`
2. `skill_storage_service`
3. 阿里云 OSS 配置项和 SDK 依赖

当前行为：

1. `SKILL.md + soulstore-manifest.json + files/*` 会被打成标准 zip bundle
2. Web 上传的 `.zip / .tar.gz` bundle 会在 Core 侧解包校验，再统一整理成 canonical zip artifact
3. release 创建时自动生成 checksum 和 artifact 索引
4. 当 OSS 未启用时，artifact 落本地受控目录
5. 当 OSS 启用时，artifact 走阿里云官方 `OSS Python SDK V2`

### 3. Core API

已补齐的主接口包括：

1. `POST /api/v1/skills/upload-bundle`
2. `PUT /api/v1/skills/{id}/upload-bundle`
3. `GET /api/v1/skills/{id}/releases`
4. `POST /api/v1/skills/{id}/releases`
5. `POST /api/v1/skills/{id}/releases/upload-bundle`
6. `POST /api/v1/skill-releases/{id}/submit-review`
7. `POST /api/v1/skill-releases/{id}/review`
8. `GET /api/v1/skill-releases/{id}/artifacts`
9. `GET /api/v1/skill-releases/{id}/artifact`
10. `GET /api/v1/skill-artifacts/{id}/download`
11. `GET /api/v1/instances/{id}/skills/catalog`
12. `GET /api/v1/instances/{id}/skills/effective`
13. `POST /api/v1/instances/{id}/skills/sync-report`

同时保留了旧接口兼容：

1. `/skills/{id}/submit-review`
2. `/skills/{id}/review`
3. `/instances/{id}/skills`

旧接口现在会自动映射到最新可编辑 release 或最新已审核 release。

### 4. Web 端改造

已完成：

1. 创建技能页支持“上传技能包 / 手动编辑”双模式
2. 现有 Draft Release 支持重新上传 bundle 替换内容
3. 非 Draft 场景支持直接上传 bundle 创建新 Draft Release
4. 技能详情页展示 release 历史
5. 实例安装弹窗改为走实例 catalog
6. 安装优先使用 `release_id`
7. 技能详情页在审核、上下架后自动刷新 release 状态

## 本次开发中修复的真实问题

1. release 审核后 ORM 关系未刷新，导致旧详情接口返回 `latest_approved_release = null`
2. catalog 读取 legacy backfill 结果时，未回查最新 ORM 状态
3. 前端 `SkillInstallRequest` 漏掉 `release_id`
4. OSS 技术说明中的版本号和环境变量名与实际实现不一致
5. 创建技能页最初缺少完整 bundle 上传入口，现已补齐上传 `.zip / .tar.gz`、服务端解包和 canonical artifact 生成
6. bridge 安装事件最初只携带内联内容，现已额外补充 artifact 下载元数据，给后续 sidecar pull-sync 对接预留稳定接口

## 当前边界与剩余工作

当前还没有完成的部分：

1. `git_import / clawhub_import` 的实际导入作业
2. `soul-agent` 侧 artifact downloader、校验、解压、startup reconcile
3. Soul Desktop 本地 managed dir、local discovery、artifact install、runtime loader
4. 真实 OSS bucket / CNAME / STS 联调验证
5. artifact-only 存储的进一步收口，减少对数据库快照字段的兼容依赖
6. 真实 bundle 上传到 OSS 的联调与大文件性能验证

## 下一步建议

1. 先补 `soul-agent` 的 pull + reconcile，实现 OpenClaw 实例真正按 release 拉取 artifact
2. 再做 Soul Desktop 的远程技能中心接线和本地 managed install
3. 之后补 `git_import / clawhub_import`，把 source import 真正接进 release 流
4. 最后做真实阿里云 OSS 环境联调，包括 internal endpoint、CNAME 下载和短期签名验证

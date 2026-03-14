---
id: rls11-002-test
title: Rls11-002 Cross Runtime Skills Management Acceptance Log
type: test
status: completed
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md
  - docs/summary/rls11-002-cross-runtime-skills-management-summary-20260310.md
---

# rls11-002 当前仓库验收记录

## 文档定位

1. 本文记录 `rls11-002` 在当前 monorepo 内可直接交付部分的自动化验收结果
2. 当前验收范围限定为：
   - `soulstore-core`
   - `soul-ui`
3. `soul-agent` 运行时拉取解包、Desktop 本地 managed dir 安装与 loader 不在本次仓库内验收闭环中

## 本次验收范围

### 已纳入验收

1. `Skill Package + Skill Release + Skill Artifact + Review Event` 数据模型
2. Skill bundle 构建、checksum、artifact 存储抽象
3. 本地 artifact 存储和阿里云 OSS 配置接入面
4. release 级审核流和 artifact 下载接口
5. OpenClaw 实例侧 catalog / install / effective / sync-report API
6. Web 技能包上传、Draft Release bundle 替换、Release bundle 新建
7. Web 技能详情 release 历史展示
8. Web 实例安装弹窗改为基于 `latest_approved_release`

### 未纳入本次验收

1. 真实阿里云 OSS bucket 联调
2. `soul-agent` 侧 artifact downloader / unzip / reconcile
3. Soul Desktop 本地目录发现、OSS 下载安装、runtime loader
4. `git_import / clawhub_import` 的实际导入作业

## 验证环境

1. 数据库：本地 Docker PostgreSQL 16
2. `soulstore-core` 使用本地 artifact backend，未注入 OSS 凭证
3. 测试日期：2026-03-10

## 自动化验证

1. `cd soulstore-core && uv run alembic upgrade head`：通过
2. `cd soulstore-core && uv run python -m seeds.seed`：通过
3. `cd soulstore-core && uv run python -m py_compile app/api/skills.py app/models/skill.py app/schemas/skill.py app/services/skill_bundle_service.py app/services/skill_storage_service.py tests/test_skill_release_management.py`：通过
4. `cd soulstore-core && uv run pytest tests/test_skill_release_management.py -q`：`8 passed`
5. `cd soulstore-core && uv run pytest tests/test_phase7.py -q -k 'Skill'`：`29 passed, 46 deselected`
6. `cd soul-ui && npm run build`：通过

## 验收中确认并修正的问题

1. 旧 `/skills/{id}/review` 审核通过后，`latest_approved_release` 关系未被正确刷新，已通过强制 `populate_existing` 和回查 reload 修正
2. 实例 catalog 在 legacy backfill 后直接读取旧 ORM 实例，导致 `latest_approved_release` 可能为空，已补 reload
3. 前端 `SkillInstallRequest` 仍停留在只支持 `skill_id`，导致 `release_id` 构建失败，已修正类型定义
4. 技术说明中的 OSS SDK 版本和环境变量名与实际代码不一致，已同步修正
5. 创建技能页最初只支持 `SKILL.md` 文本录入，缺少完整 bundle 上传链路，现已补齐 multipart 上传、服务端解包校验和 canonical bundle 生成
6. 上传 bundle 后，实例安装事件若仍只携带 `skill_content + extra_files` 会丢失 artifact 语义，现已在 bridge payload 中补充 artifact 下载信息

## 结论

1. `rls11-002` 在当前仓库内的 `Core/Web` 主线已经形成可用闭环
2. release 化、artifact 化、bundle 上传闭环、实例安装归口和 release 级审核已实际落地
3. 真实跨运行时闭环仍需后续补齐：
   - `soul-agent` runtime pull-sync
   - Desktop 本地 managed install / discovery / loader
   - OSS 真实环境联调

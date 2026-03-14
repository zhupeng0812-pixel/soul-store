---
id: help-skills-review-rules-current
title: Skills Review Rules Current Baseline
type: help
status: active
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md
  - docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md
  - soulstore-core/app/api/skills.py
  - soulstore-core/app/schemas/skill.py
  - soulstore-core/app/services/skill_bundle_service.py
---

# Skills 审核规则当前基线

> 文档角色：单独总结当前仓库里已经实际生效的 Skills 审核规则，避免把 `rls11-002` 当前实现和 `rls11-003` 后续自动化审核规划混在一起。

## 1. 适用范围

本文只描述当前 `soulstore-core + soul-ui` 已落地的规则。

不包含：

1. 自动化扫描流水线
2. quarantine bucket 隔离上传
3. secrets / binary / 外链 / 脚本机器扫描
4. AI 审核摘要

这些内容已经单独规划到：

1. `docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md`
2. `docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md`

## 2. 当前审核粒度

当前审核粒度是 `release`，不是 `skill package`。

含义：

1. 一个 `skill` 可以有多个 release
2. 审核状态挂在 `skill_releases.release_status`
3. 平台最终允许安装的是 `approved release`
4. `skill.status` 只是 package 层展示状态，会随最新有效 release 同步

## 3. 当前状态机

当前代码实际生效的状态机如下：

1. `draft -> pending_review`
2. `pending_review -> approved`
3. `pending_review -> rejected`
4. `rejected -> pending_review`
5. `approved -> deprecated`
6. `deprecated -> approved`

说明：

1. 状态机定义在 `app/schemas/skill.py` 的 `VALID_RELEASE_TRANSITIONS`
2. package 层旧状态机与 release 状态机当前保持同构

## 4. 当前审核门禁

### 4.1 上传与创建阶段

当前版本的“初审”只包含基础 bundle 校验，不包含安全扫描。

上传或创建 release 时，平台会校验：

1. `SKILL.md` 必须存在
2. `SKILL.md` 必须包含合法 YAML frontmatter
3. 当前解析兼容：
   - UTF-8 BOM
   - Windows `CRLF`
   - frontmatter 前置空行
4. bundle 仅支持平台当前接受的压缩格式：
   - `zip`
   - `tar.gz` / `tgz` / tar 兼容流
5. bundle 不能包含路径逃逸
   - 不能是绝对路径
   - 不能包含 `../`
6. tar 包中不能包含：
   - symlink
   - hard link
   - device entry
7. bundle 文件数量不能超过当前硬限制
8. bundle 总大小不能超过 `SOULSTORE_SKILL_BUNDLE_MAX_BYTES`
9. 若同时存在 `SKILL.md` frontmatter 与 `soulstore-manifest.json`：
   - `slug` 必须一致
   - `version` 必须一致
10. 对已有 skill 上传新 bundle 时：
   - bundle 内 `slug` 必须与当前 skill 的 `slug` 一致

### 4.2 提交审核阶段

当前 `submit-review` 只做状态合法性检查：

1. 只有可从当前状态流转到 `pending_review` 的 release 才能提交
2. 提交后会写入 `skill_review_events`
3. 事件会保存 `validation_summary`

### 4.3 人工审核阶段

当前人工审核规则是：

1. `approve / reject / deprecate / restore` 必须管理员执行
2. `reject` 必须填写 `review note`
3. 审核动作会写入：
   - `review_note`
   - `reviewed_by`
   - `reviewed_at`
   - `skill_review_events`
4. `approve` 后：
   - release 进入 `approved`
   - `published_at` 被写入
   - package 的 `latest_approved_release_id` 更新
5. `deprecated` 后：
   - release 进入 `deprecated`
   - package 状态同步为 `deprecated`
6. `restore` 本质上是把 `deprecated` release 再切回 `approved`

## 5. 当前可见性与安装规则

当前非管理员只允许看到和使用已审核通过的内容。

### 5.1 列表与详情

非管理员当前只能：

1. 在技能列表里看到 `approved` skill
2. 查看 `approved` skill / release / artifact
3. 下载 `approved` release 的 artifact

### 5.2 安装

实例安装时，当前门禁是：

1. 只能安装 `approved release`
2. 如果按 `skill_id` 安装，则会取 `latest_approved_release`
3. 若 skill 没有 `approved release`，安装会被拒绝

### 5.3 实例 catalog

实例技能 catalog 当前只展示：

1. `approved` skill
2. 对应的 `latest_approved_release`
3. 与实例环境的兼容性结果：
   - `requires_bins`
   - `requires_env`
   - `requires_os`

## 6. 当前审核留痕

当前版本已经会留下这些审核与发布痕迹：

1. release 级 `review_note`
2. release 级 `reviewed_by`
3. release 级 `reviewed_at`
4. release 级 `published_at`
5. release 级 `artifact_digest`
6. release 级 `validation_summary`
7. `skill_review_events`
8. artifact 的：
   - `sha256`
   - `storage_backend`
   - `oss_bucket / oss_key` 或 `local_path`

## 7. 当前不包含的审核能力

这些能力当前还没有实现，不应误判为“已经生效”：

1. 自动 secrets 扫描
2. 危险脚本 / 二进制 / 外链检测
3. dry-run install 校验
4. 风险分级：
   - `scan_pass`
   - `scan_warn`
   - `scan_blocked`
   - `scan_failed`
5. quarantine bucket 隔离上传
6. 审核通过后 artifact promote
7. AI 审核摘要

这些都属于 `rls11-003` 的未来版本范围。

## 8. 当前实现边界与已知缺口

当前有几个边界需要明确：

1. 当前版本是“人工审核 + 基础 bundle 校验”，不是完整安全审核体系
2. `submit-review` 当前代码只校验状态流转，没有额外强制“仅作者或管理员可提交”
3. 当前审核重点仍偏向“发布物正确性”和“平台门禁”，还不是“内容安全自动审查”
4. 当前 bundle 校验只保证：
   - 结构合法
   - frontmatter 合法
   - artifact 可追溯
   不保证 skill 行为本身安全

## 9. 一句话结论

当前 Skills 审核规则可以概括为：

1. 先做基础 bundle 校验
2. release 进入人工审核流
3. 只有管理员能批准/拒绝/弃用
4. 只有 `approved release` 才能被普通用户看到、下载和安装
5. 更完整的自动化审核流水线留到 `rls11-003`

---
id: rls11-003
title: Skill Automated Review Pipeline Plan
type: plan
status: draft
track: release-1.2
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md
---

# Skill 自动化审核流水线实施方案

> 当前定位：该方案不阻塞 `rls11-002` 首版交付，作为后续版本为平台托管 skills 增补自动化初审和正式发布隔离能力。

## 1. 实施原则

1. 自动化审核只做机器初审，不替代人工最终批准
2. 待审 artifact 与正式 artifact 必须物理隔离
3. 审核结果必须先服务于“阻断明显问题”和“降低人工工作量”，而不是追求一次性全覆盖
4. 工具链应以可替换、可扩展的规则执行器为目标，避免把单个扫描器写死进业务状态机
5. 所有 OpenClaw / Desktop 安装门禁仍以 `approved release + 正式 OSS artifact` 为准

## 2. 目标架构

```text
upload/import
    |
    v
quarantine OSS
    |
    v
scan orchestrator (Core)
    |
    +--> safe unpack / manifest validate
    +--> gitleaks
    +--> trivy fs
    +--> semgrep
    +--> optional syft/grype
    |
    v
scan report + findings
    |
    v
manual review UI
    |
    +--> reject / needs_fix
    |
    +--> approve
            |
            v
      promote to release OSS
```

建议把扫描执行与 Web/API 请求线程分开，采用异步 job 模型。

## 3. 数据与接口改造

### 3.1 数据模型

建议新增：

1. `skill_scan_jobs`
   - `release_id`
   - `job_status`
   - `scan_status`
   - `risk_level`
   - `started_at`
   - `finished_at`
   - `scanner_profile`
   - `report_oss_key`
2. `skill_scan_findings`
   - `scan_job_id`
   - `severity`
   - `category`
   - `rule_id`
   - `file_path`
   - `message`
   - `evidence`
3. 扩展 `skill_releases`
   - `validation_status`
   - `scan_status`
   - `risk_level`
   - `quarantine_artifact_manifest`
   - `promoted_at`
4. 扩展 `skill_review_events`
   - 保留 `validation_summary`
   - 新增 `scan_summary`
   - 增加 `scan_job_id`

### 3.2 接口形态

建议新增或扩展：

1. `POST /api/v1/skills/{id}/releases`
   - 上传后进入 `quarantine`
2. `POST /api/v1/skills/{id}/import`
   - 导入源同样进入 `quarantine`
3. `GET /api/v1/skill-releases/{id}/scan-report`
   - 返回机器审核摘要和 findings
4. `POST /api/v1/skill-releases/{id}/re-scan`
   - 管理员重跑扫描
5. `POST /api/v1/skill-releases/{id}/review`
   - 只有 `scan_pass/scan_warn` 才允许批准

## 4. 流程设计

### 4.1 上传和导入

1. bundle 上传到待审 OSS 前缀
2. Core 创建 `skill_release` 和 `skill_scan_job`
3. release 状态进入 `pending_scan`
4. 后台 worker 拉取 job 执行扫描

### 4.2 扫描执行

1. 从待审 OSS 下载 bundle 到隔离工作目录
2. 先做安全解包和结构校验
3. 再运行通用扫描器
4. 输出标准化 findings 和 summary
5. 回写 `scan_status/risk_level`

### 4.3 人工审核门禁

1. `scan_failed/scan_blocked` 的 release 不允许批准
2. `scan_warn` 可以进入人工审核，但 UI 必须高亮复核重点
3. `scan_pass` 可以进入人工审核正常流转
4. 审核通过后，Core 执行 artifact promote

### 4.4 Promote

1. 将待审 OSS 对象复制到正式前缀
2. 校验正式对象 checksum
3. 更新 `skill_artifacts` 指向正式对象 key
4. release 状态进入 `approved`

## 5. 工具选型与规则分层

### 5.1 首选工具组合

建议首版扫描器组合：

1. 自定义 `bundle validator`
2. `gitleaks`
3. `trivy fs`
4. `semgrep`

可选增强：

1. `syft/grype`
2. LLM 风险摘要器

### 5.2 规则层次

建议把规则分成三层：

1. `block`
   - secrets
   - 路径逃逸
   - 非法结构
   - 禁止文件类型
2. `warn`
   - 脚本文件
   - 二进制
   - 外链下载
   - 大文件资源包
3. `info`
   - 兼容性提示
   - 推荐人工关注项

## 6. UI 与运营侧交付

后台审核页需要新增：

1. 扫描状态
2. 风险等级
3. findings 摘要
4. 目录树清单
5. 阻断原因
6. 人工复核提示

运营规则需要明确：

1. 哪些规则命中后可直接拒绝
2. 哪些规则只要求补充说明
3. 官方内置技能是否允许白名单绕过部分低风险告警

## 7. 分阶段落地顺序

### Step 1：隔离区与扫描骨架

交付：

1. quarantine OSS 前缀
2. `skill_scan_jobs`
3. 安全解包和基础结构校验
4. 扫描报告存储

### Step 2：基础扫描器接入

交付：

1. `gitleaks`
2. `trivy fs`
3. `semgrep`
4. findings 标准化

### Step 3：审核门禁与 UI

交付：

1. review gate
2. scan report UI
3. re-scan 能力
4. promote 流程

### Step 4：增强能力

交付：

1. `syft/grype`
2. 风险画像聚合
3. LLM 审核摘要
4. 更细粒度策略配置

## 8. 验收重点

1. 待审 artifact 无法被实例或 Desktop 安装
2. 阻断规则命中时 release 无法批准
3. 审核员可以在 UI 中看到可操作的 findings
4. promote 后 OSS key、checksum、release 记录保持一致
5. re-scan 不会覆盖已批准 release 的历史审计记录

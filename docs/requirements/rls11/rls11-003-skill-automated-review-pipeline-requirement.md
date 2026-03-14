---
id: rls11-003
title: Skill Automated Review Pipeline Requirement
type: requirement
status: draft
track: release-1.2
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
---

# Skill 自动化审核流水线需求说明

> 版本定位：`Release 1.2.x+`
> 文档角色：为 Skills bundle / artifact 建立机器初审、人工复核和正式发布隔离链路，降低人工逐文件审核成本。

## 1. 背景

`rls11-002` 已将当前版本的 skills 管理范围收口为：

1. `package + release + artifact + install`
2. `OSS` 管理 skill artifact
3. 人工审核 + 基础 bundle 校验
4. OpenClaw / Desktop 的统一发现和安装

但一旦平台开始支持：

1. Zip bundle 上传
2. Git 导入
3. ClawHub 导入
4. 大文件 `resource_pack`

人工审核会很快成为瓶颈。

核心问题不是“要不要人工审核”，而是：

1. bundle 文件目录不适合人工逐个解压核对
2. 外部来源技能可能混入 secrets、危险脚本、异常二进制或外链下载
3. 审核员需要先得到结构化风险摘要，再做最终结论
4. 正式可安装 artifact 和待审 artifact 必须隔离，不能混用同一 OSS 路径

因此需要单独建设一条 Skill 自动化审核流水线。

## 2. 目标

本需求的目标是：

1. 为上传或导入的 skill bundle 建立统一的自动化初审流程
2. 把“待审 artifact”和“正式 artifact”隔离管理
3. 输出机器可读的扫描结果和人工可读的审核摘要
4. 为人工审核提供明确的阻断项、告警项和复核重点
5. 在不阻塞 `rls11-002` 首版落地的前提下，为后续版本补上治理能力

## 3. 非目标

本需求不包含：

1. 用机器审核替代人工最终批准
2. 保证 100% 恶意内容识别
3. 作为通用二进制分发平台的完整安全审计
4. Desktop 本地未托管目录的强制远程扫描
5. Skill 运行时沙箱和执行权限隔离的完整设计

## 4. 适用对象

自动化审核流水线应覆盖以下平台托管来源：

1. `upload_bundle`
2. `git_import`
3. `clawhub_import`
4. 官方内置 skill 的重新发布流程

当前不覆盖：

1. Desktop 用户本地手工放入的未托管兼容目录
2. 平台外部、平台不可见的私人 artifact 存储

## 5. 流水线目标模型

### 5.1 处理阶段

一条 release 的自动化审核流水线至少应包含以下阶段：

1. `quarantine_upload`
   - 上传到待审 OSS 隔离区
2. `safe_unpack`
   - 安全解包并生成目录清单
3. `basic_validate`
   - 校验 bundle 结构、必需文件、manifest、大小、文件类型
4. `policy_scan`
   - 运行 secrets、危险模式、二进制/脚本、外链、可执行内容检测
5. `dry_run_validate`
   - 运行 loader / install 的静态或隔离 dry-run 校验
6. `risk_summarize`
   - 汇总 findings、风险等级、人工复核建议
7. `manual_review_gate`
   - 人工根据机器结果做批准或拒绝
8. `promote_release`
   - 审核通过后将 artifact 转入正式 OSS 路径

### 5.2 状态结果

建议至少支持以下自动审核结果：

1. `scan_pass`
2. `scan_warn`
3. `scan_blocked`
4. `scan_failed`

其含义：

1. `scan_pass`：允许进入人工审核
2. `scan_warn`：允许进入人工审核，但必须重点复核
3. `scan_blocked`：命中明确阻断规则，不允许提交批准
4. `scan_failed`：扫描过程失败，不能进入正常审核结论

## 6. 检查内容

### 6.1 基础结构校验

必须包含：

1. `SKILL.md` 是否存在且可解析
2. `soulstore-manifest.json` 是否存在且字段完整
3. `slug/version/targets` 与 release 元数据是否一致
4. 压缩包内路径是否存在：
   - `../`
   - 绝对路径
   - 软链逃逸
5. 单文件大小、总大小、文件数量、目录层级是否超限
6. 是否含不允许的文件类型

### 6.2 安全策略扫描

建议至少覆盖：

1. 明文 secrets / token / private key 检测
2. 危险脚本模式：
   - `curl | sh`
   - `wget | bash`
   - `rm -rf`
   - 下载后执行
3. 未声明的可执行文件、二进制和嵌套压缩包
4. 外部网络下载地址和可疑域名引用
5. Prompt 或说明文本中的高风险指令模式
6. 未声明但实际存在的安装脚本、启动脚本

### 6.3 有效性与兼容性校验

建议至少覆盖：

1. `requires_os / requires_bins / requires_env / targets` 的声明完整性
2. `SKILL.md` 与 manifest 的字段一致性
3. 引用文件是否实际存在
4. Desktop/OpenClaw loader 能否完成 dry-run
5. `main_bundle` 与 `resource_pack` 的拆分是否符合平台限制

## 7. 审核输出

自动化审核流水线至少要生成以下输出：

1. `scan_report.json`
2. `findings`
3. `risk_level`
4. `blocking_reasons`
5. `artifact_tree_manifest`
6. `bundle_sha256`
7. `scanner_versions`
8. `manual_review_hints`

这些结果需要同时满足：

1. 机器可读，可用于状态机和门禁
2. 人工可读，可直接给审核员做复核
3. 可追溯，可用于历史审计和复盘

## 8. 工具选型要求

本需求不强制绑定唯一工具，但建议工具层至少包括：

1. 平台自定义安全解包和 manifest validator
2. `gitleaks`：明文敏感信息扫描
3. `trivy fs`：文件系统和依赖扫描
4. `semgrep`：危险模式规则匹配
5. 可选 `syft/grype`：SBOM 和依赖风险分析
6. 可选 LLM 风险摘要器：只做辅助，不做最终批准依据

## 9. 发布隔离要求

Skill artifact 的 OSS 路径必须拆为两类：

1. 待审隔离区
2. 正式发布区

要求：

1. 待审 artifact 不允许下发给 OpenClaw 或 Desktop 安装
2. 只有人工批准后的 release 才能进入正式路径
3. 正式路径对象必须与批准时的 checksum 一致
4. 任何重新上传都必须重新走审核流水线，不能覆盖既有 approved release

## 10. 人工复核触发条件

以下情况必须标为 `needs_manual_focus`：

1. 包含脚本文件
2. 包含二进制或可执行文件
3. 包含外链下载地址
4. 包含大文件 `resource_pack`
5. 包含未声明环境变量或系统依赖
6. 来自外部导入源
7. 命中 secrets 或危险模式规则

## 11. 验收标准

以下条件同时满足，才视为该需求完成：

1. 平台托管 skill 的 bundle 上传进入待审 OSS 隔离区
2. 自动化扫描结果可阻断明显非法或高风险 bundle
3. 审核员可以在 UI 中查看 scan report、findings 和复核建议
4. 审核通过后 artifact 进入正式 OSS 路径，且 checksum 保持一致
5. OpenClaw 和 Desktop 只能安装正式路径中的 approved release
6. 所有扫描结果和审核动作均可追溯

# SoulStore 开发过程文档规范

> 版本：v1.0
> 状态：生效
> 生效日期：2026-03-07
> 适用范围：`docs/` 下所有新增开发过程文档

---

## 1. 目标

本规范用于解决当前文档体系中的几个实际问题：

1. 文档目录按历史来源分类，未按开发生命周期分类
2. 文件命名同时混用 `phase`、`sprint`、`prd`、`summary`、中文标题和日期，检索成本高
3. 同一主题容易出现多份“最新文档”，多人并行时容易失真
4. `Phase 10` 这类全局编号会随着项目推进发生语义漂移

本规范的目标不是一次性重命名所有旧文档，而是：

- 为后续新增文档提供统一规则
- 明确“草稿 -> 需求 -> 计划 -> 测试 -> 总结”的标准流转
- 支持多人并行开发
- 保证每个开发主题只有一个明确的主文档链路

---

## 2. 适用原则

所有新增开发过程文档遵循以下原则：

1. 一个开发主题必须有唯一的 `work_id`
2. 一个开发主题只能有一份主需求文档
3. 草稿可以有多份，但需求文档只能有一份当前有效版本
4. 计划文档按迭代维护，不允许随意复制出“plan-final-v2”一类文件
5. 测试文档允许多份，但每份必须绑定具体执行日期、环境和结论
6. 总结文档必须绑定具体主题或具体版本，不再新增泛化的“每日总总结”
7. 新文档文件名默认使用 ASCII 小写和连字符，正文标题可以使用中文

---

## 3. 推荐目录结构

从本规范生效后，开发过程文档按生命周期进入以下目录：

```text
docs/
├── drafts/         # 草稿、探索、预研、方案比选
├── requirements/   # 已评审需求文档（新增）
├── plans/          # 开发计划、迭代计划、实施方案（新增）
├── tests/          # 测试计划、测试报告、验收记录（新增）
├── summary/        # 阶段总结、版本总结、里程碑总结（沿用现目录）
├── reports/        # 汇报材料、演示文稿、导出报告
├── archives/
│   ├── requirements/  # 已归档需求/设计
│   ├── plans/         # 已归档实施方案
│   ├── tests/         # 已归档测试文档
│   └── summary/       # 已归档阶段总结
├── issues/         # 问题分析、事故、线上缺陷
├── helps/          # 参考说明、操作手册、技术知识
├── mobile/         # 独立产品线或子项目文档
├── pmm/            # 市场/商业/产品大盘文档
└── aliyun-ecs/     # 外部服务接入资料
```

### 3.1 目录使用规则

- `drafts/`：允许多人各自写方案，不要求唯一
- `requirements/`：存放已经形成共识的需求，不放个人笔记
- `plans/`：存放工程落地方案，不放泛讨论
- `tests/`：存放测试计划和测试结果，不放实现说明
- `summary/`：存放阶段/版本/主题总结，不放需求和测试正文
- `reports/`：存放演示文稿、分享材料和导出型报告，不作为开发主链路文档
- `archives/`：只存最终归档结果，不继续在里面做日常增量编辑；建议按 `requirements / plans / tests / summary` 继续细分

### 3.2 与现有仓库兼容的规则

- 现有 `docs/drafts/`、`docs/summary/`、`docs/reports/`、`docs/archives/`、`docs/helps/` 继续保留
- 现有旧文档不强制立即迁移
- 后续新增过程文档优先使用本规范的目录
- 不再新增新的 `phase-xx` 顶层命名体系；旧 `phase-*` 文档视为历史产物

---

## 4. 文档类型定义

### 4.1 草稿（Draft）

用途：

- 记录初始想法
- 做方案对比
- 预研第三方系统
- 收集开放问题

特点：

- 可以多份并存
- 允许带作者名
- 不作为开发执行依据

进入下一阶段条件：

- 方案边界清晰
- 关键决策明确
- 可转化为正式需求

### 4.2 需求（Requirement）

用途：

- 作为某个主题的唯一需求定义
- 明确目标、范围、非目标、验收标准、依赖与风险

特点：

- 一个 `work_id` 只有一份当前有效的需求文档
- 需求文档一旦生效，就是后续计划、测试、总结的上游来源

进入下一阶段条件：

- 需求评审通过
- 验收标准可执行
- 范围不再频繁变动

### 4.3 计划（Plan）

用途：

- 将需求拆解为工程任务
- 明确负责人、迭代顺序、依赖、风险、回滚策略

特点：

- 一个主题可以有多份计划，但必须按迭代或版本区分
- 计划文档应稳定维护，不应通过复制多个“最终版”解决变更

进入下一阶段条件：

- 任务拆解完成
- 工程边界清晰
- 可以进入开发和验证

### 4.4 测试（Test）

用途：

- 记录测试计划
- 记录测试执行结果
- 记录验收是否通过

特点：

- 测试文档允许多份
- 每份测试文档必须绑定日期、环境、执行人和结果

建议区分两类：

- `test-plan`：测试范围、环境、用例和通过条件
- `test-report`：测试结果、发现的问题、阻塞项和结论

### 4.5 总结（Summary）

用途：

- 对某个主题、某个版本或某次迭代做关闭性总结
- 记录“做了什么、没做什么、偏差在哪里、下一步建议是什么”

特点：

- 总结文档不是需求文档，也不是测试报告
- 总结应面向决策和复盘，而不是重复实现细节

---

## 5. 文档流转规则

标准流转如下：

```text
Draft -> Requirement -> Plan -> Test -> Summary -> Archive
```

补充规则：

1. 草稿阶段允许并行探索
2. 进入需求阶段后，必须收敛到唯一主文档
3. 需求变更优先更新需求文档，不要直接在计划文档里偷偷改范围
4. 测试结论必须回写到总结文档
5. 完成后的最终版本可移入 `archives/`，并在原目录保留索引或引用

---

## 6. `work_id` 规范

每个开发主题必须先定义一个 `work_id`。

格式：

```text
<track>-<nnn>
```

示例：

- `rls1-001`
- `mobile-003`
- `ops-002`
- `nanobot-001`
- `sec-004`

### 6.1 `track` 建议值

| track | 含义 |
|------|------|
| `rls1` | Release 1.0 主线 |
| `rls11` | Release 1.1 主线 |
| `mobile` | 移动端 |
| `desktop` | 桌面端 |
| `nanobot` | Nanobot 方向 |
| `ops` | 部署、运维、基础设施 |
| `sec` | 安全、权限、审计 |
| `data` | 数据、统计、可视化 |
| `exp` | 预研/实验性主题 |
| `legacy` | 历史迁移文档专用 track |

规则：

- `work_id` 一经创建不得修改
- 一个 `work_id` 只能对应一个主题
- 所有过程文档都要复用同一个 `work_id`

### 6.2 历史归档命名

对于已经完成迁移的历史阶段文档，允许保留 `legacy-phase-*` 命名，以避免人为制造新的语义歧义。

推荐格式：

```text
legacy-phase-<n>-<slug>-<doc_type>.md
```

示例：

```text
legacy-phase-6-experience-improvements-requirement.md
legacy-phase-7-sprint-1-test-report.md
legacy-phase-1-summary-and-next-steps.md
```

说明：

- `legacy-phase-*` 只用于历史归档
- 新增文档不得继续使用 `phase-*` 命名

---

## 7. 文件命名规范

### 7.1 通用规则

文件名必须遵循：

```text
<work_id>-<slug>-<doc_type>[-<suffix>].md
```

其中：

- `work_id`：开发主题唯一标识
- `slug`：主题短名，使用英文小写和连字符
- `doc_type`：文档类型
- `suffix`：作者、日期、迭代名或报告类型

### 7.2 命名约束

1. 文件名使用 ASCII 小写
2. 单词之间使用 `-`
3. 不使用空格、中文括号、中文标点
4. 不使用“最终版”“最新版”“修订版2”这类模糊词
5. 日期统一使用 `YYYYMMDD`

### 7.3 各类型命名模板

#### 草稿

```text
docs/drafts/<track>/<work_id>-<slug>-draft-<owner>-<yyyymmdd>.md
```

示例：

```text
docs/drafts/rls1/rls1-001-invite-registration-draft-damon-20260307.md
docs/drafts/mobile/mobile-003-chat-attachments-draft-alice-20260307.md
```

说明：

- 草稿允许多人并行，因此保留 `owner`
- 草稿默认带日期，避免覆盖

#### 需求

```text
docs/requirements/<track>/<work_id>-<slug>-requirement.md
```

示例：

```text
docs/requirements/rls1/rls1-001-invite-registration-requirement.md
docs/requirements/sec/sec-004-audit-log-requirement.md
```

说明：

- 需求文档不带作者名
- 需求文档不带日期
- 同一主题只保留一份当前有效需求文档

#### 计划

```text
docs/plans/<track>/<work_id>-<slug>-plan-<iteration>.md
```

示例：

```text
docs/plans/rls1/rls1-001-invite-registration-plan-sprint-a.md
docs/plans/ops/ops-002-prod-deploy-plan-v1.md
```

说明：

- 计划必须体现迭代名或版本号
- 不允许新增 `plan-final-v2.md` 这类不可追踪命名

#### 测试计划

```text
docs/tests/<track>/<work_id>-<slug>-test-plan.md
```

示例：

```text
docs/tests/rls1/rls1-001-invite-registration-test-plan.md
```

#### 测试报告

```text
docs/tests/<track>/<work_id>-<slug>-test-report-<yyyymmdd>.md
```

示例：

```text
docs/tests/rls1/rls1-001-invite-registration-test-report-20260314.md
docs/tests/mobile/mobile-003-chat-attachments-test-report-20260309.md
```

#### 总结

```text
docs/summary/<work_id>-<slug>-summary-<yyyymmdd>.md
```

示例：

```text
docs/summary/rls1-001-invite-registration-summary-20260315.md
docs/summary/mobile-003-chat-attachments-summary-20260310.md
```

补充建议：

- 如果是版本级总结，可以不使用 `work_id`，而使用版本名
- 示例：`docs/summary/release-1.0-summary-20260331.md`

### 7.4 不推荐命名

以下命名从本规范起不再推荐：

- `phase-10-xxx.md`
- `summary-20260307.md` 这类无主题名的总结
- `prd-xxx.md` 与 `plan-xxx.md` 混用但无边界
- `test-summary-final.md`
- `xxx-最新版.md`

---

## 8. 文档头部元数据规范

所有新增文档建议使用统一元数据头：

```yaml
---
id: rls1-001
title: Invite Registration
type: requirement
status: active
track: release-1.0
owner: damon
reviewers:
  - alice
  - bob
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/drafts/rls1/rls1-001-invite-registration-draft-damon-20260307.md
related_code:
  - soulstore-core/app/api/auth.py
---
```

### 8.1 必填字段

| 字段 | 说明 |
|------|------|
| `id` | `work_id` |
| `title` | 文档标题 |
| `type` | `draft / requirement / plan / test-plan / test-report / summary` |
| `status` | 当前状态 |
| `owner` | 文档负责人 |
| `created` | 创建日期 |
| `updated` | 最近更新日期 |

### 8.2 `status` 建议值

| 类型 | 建议状态 |
|------|------|
| draft | `proposed / exploring / dropped` |
| requirement | `draft / reviewing / approved / superseded` |
| plan | `draft / active / blocked / done / superseded` |
| test-plan | `draft / ready / executing / closed` |
| test-report | `pass / partial / fail` |
| summary | `draft / published / archived` |

---

## 9. 多人开发协作规则

### 9.1 一主题一主链

多人开发时必须遵循：

1. 一个主题先创建一个 `work_id`
2. 草稿可以多人各写各的
3. 一旦进入需求阶段，必须合并为一份主需求文档
4. 后续计划、测试、总结全部绑定这个 `work_id`

### 9.2 角色建议

| 角色 | 责任 |
|------|------|
| 主题 owner | 维护需求文档和最终总结 |
| 技术负责人 | 维护计划文档 |
| 测试执行人 | 维护测试计划和测试报告 |
| Reviewer | 审核范围、方案、风险和结论 |

小团队可以同一人兼任多个角色，但文档责任仍要明确。

### 9.3 并行方案处理

当两个人同时探索同一主题时：

- 允许各自写 draft
- 文件名必须带作者名
- 进入 requirement 之前必须收敛为统一结论
- 不允许保留两份并列生效的 requirement

### 9.4 PR 关联规则

每个代码 PR 建议至少关联一个 `work_id`，并满足以下规则：

- 改范围：更新 requirement
- 改实现路径：更新 plan
- 做验证：更新 test-report
- 收尾闭环：更新 summary

不要只改代码不改对应文档。

### 9.5 变更规则

- requirement 的范围变更必须回写 requirement 本身
- plan 的任务调整必须在原 plan 中更新，不新建无关副本
- test-report 不允许事后覆盖历史结果，新增一份带日期的报告
- summary 一旦发布，若补充内容应在文内写“补充日期”，不要悄悄改结论

---

## 10. 各类型最小模板

### 10.1 Draft 最小结构

```text
# 标题
## 背景
## 问题定义
## 方案选项
## 关键假设
## 开放问题
## 初步建议
```

### 10.2 Requirement 最小结构

```text
# 标题
## 背景
## 目标
## 非目标
## 范围
## 用户场景
## 验收标准
## 依赖与风险
```

### 10.3 Plan 最小结构

```text
# 标题
## 输入文档
## 实现边界
## 任务拆解
## 负责人
## 里程碑
## 风险与回滚
```

### 10.4 Test 最小结构

```text
# 标题
## 测试范围
## 环境
## 用例
## 结果
## 问题清单
## 结论
```

### 10.5 Summary 最小结构

```text
# 标题
## 目标回顾
## 实际完成
## 偏差
## 测试结论
## 遗留问题
## 下一步建议
```

---

## 11. 当前仓库落地建议

针对当前 SoulStore 仓库，建议立即执行以下规则：

1. 历史归档统一迁移到 `docs/archives/{requirements|plans|tests|summary}/legacy-phase-*`，不再继续新增新的 `phase-*` 命名
2. 后续发布主线统一使用 `release-1.0`、`release-1.1` 一类口径
3. 新功能从现在开始按 `drafts -> requirements -> plans -> tests -> summary` 建链
4. `docs/summary/summary-YYYYMMDD.md` 这类无主题名的文件不再继续新增
5. `docs/helps/` 只放参考说明，不再放阶段方案
6. `docs/mobile/`、`docs/pmm/`、`docs/aliyun-ecs/`、`docs/reports/` 视为专题资料，不作为主流程文档目录

---

## 12. 一组推荐示例

以“邀请注册体系”为例：

```text
docs/drafts/rls1/rls1-001-invite-registration-draft-damon-20260307.md
docs/requirements/rls1/rls1-001-invite-registration-requirement.md
docs/plans/rls1/rls1-001-invite-registration-plan-sprint-a.md
docs/tests/rls1/rls1-001-invite-registration-test-plan.md
docs/tests/rls1/rls1-001-invite-registration-test-report-20260314.md
docs/summary/rls1-001-invite-registration-summary-20260315.md
```

以“移动端聊天附件优化”为例：

```text
docs/drafts/mobile/mobile-003-chat-attachments-draft-alice-20260307.md
docs/requirements/mobile/mobile-003-chat-attachments-requirement.md
docs/plans/mobile/mobile-003-chat-attachments-plan-v1.md
docs/tests/mobile/mobile-003-chat-attachments-test-report-20260309.md
docs/summary/mobile-003-chat-attachments-summary-20260310.md
```

---

## 13. 最终规则

从本规范生效后，新增开发过程文档默认按以下原则执行：

1. 先建 `work_id`
2. 先写 draft，再收敛 requirement
3. requirement 是唯一需求源
4. plan 按迭代维护
5. test 必须带日期和结论
6. summary 必须绑定主题或版本
7. 不再新增新的 `phase-*` 命名体系

这份规范优先追求可执行，而不是追求一次性把所有旧文档整理完。旧文档继续保留，新文档从现在开始收敛到统一流程。

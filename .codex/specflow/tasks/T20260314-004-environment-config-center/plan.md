# 执行计划（plan）

## 1. 总体执行顺序
1. 先整理实际用户问题和产品边界，输出需求文档。
2. 再把需求转成增量架构设计，明确 Core 与 Desktop 的边界。
3. 最后补齐 SpecFlow 任务记录与索引，作为后续开发起点。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证方式 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 落库需求文档 | `docs/requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md` | 文档明确背景、目标、范围、功能要求和验收 | 人工阅读文档结构与字段完整性 | 删除新增 requirement 文档 |
| 2 | 落库设计文档 | `docs/plans/desktop/desktop-006-openclaw-environment-configuration-center-design-v1.md` | 文档明确架构、接口、任务模型、页面结构和安全边界 | 人工阅读设计是否能指导后续实现 | 删除新增 design 文档 |
| 3 | 建立 SpecFlow 任务 | `.codex/specflow/tasks/T20260314-004-environment-config-center/*` `.codex/specflow/index.md` `.codex/specflow/ACTIVE_TASK` | 新任务可追踪，后续能继续写 progress / acceptance | 检查索引与 ACTIVE_TASK | 回退新增任务目录与索引改动 |

## 3. 质量门禁
- [ ] 文档与现有 `desktop-*` 命名体系一致
- [ ] 需求与设计都明确“只做增量，不改动 Core 原有功能”
- [ ] 设计文档给出可执行的 API 边界和任务模型
- [ ] SpecFlow 任务已纳入索引

## 4. 下一步建议
- 下一步进入开发计划时，优先细化：
  - Core 环境概览与任务接口
  - Desktop 设置页信息架构
  - 技能中心依赖预检接入顺序

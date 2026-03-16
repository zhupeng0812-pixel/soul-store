# 执行计划（plan）

## 1. 总体执行顺序
1. 先冻结 Core 环境契约与基础模型。
2. 再实现环境诊断与受控安装任务服务。
3. 然后接入 Desktop 设置页环境配置中心。
4. 最后把技能中心预检联动、测试和验收收口。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证方式 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | Core 契约与基础模型 | `soulstore-core/app/schemas/*` `soulstore-core/app/api/*` | 环境 overview / recipe / diagnose / task 契约冻结 | API schema review + 单测 | 回退新增环境 schema 和路由 |
| 2 | Core 诊断与安装任务服务 | `soulstore-core/app/services/*` `soulstore-core/tests/*` | capability probe、recipe 映射、任务日志闭环可用 | pytest | 回退新增服务与任务接线 |
| 3 | Desktop 设置页环境配置中心 | `soul-desktop/src/desktop/views/*` `soul-desktop/electron/*` | 设置页可查看环境概览、发起安装、查看任务日志 | 类型检查 + build + UI smoke | 回退新增 bridge 和 UI 组件 |
| 4 | 技能中心依赖预检联动 | `soul-desktop/src/desktop/views/DesktopSkillsView.vue` 等 | 安装前先诊断，缺依赖时给出修复入口 | 类型检查 + UI smoke | 回退技能中心预检逻辑 |
| 5 | 测试与验收收口 | `docs/tests/*` `.codex/specflow/tasks/T20260314-004-environment-config-center/*` | 测试、文档、验收结论完整 | pytest / vue-tsc / build | 回退文档与验证记录 |

## 3. 质量门禁
- [x] Core 新接口不影响现有 skill 安装主链路
- [x] 安装动作全部走白名单 recipe
- [x] Desktop 设置页可完成环境概览和任务闭环
- [x] 技能中心接入依赖预检
- [x] 关键测试、类型检查和构建验证通过

## 4. 参考文档
- `docs/requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md`
- `docs/plans/desktop/desktop-006-openclaw-environment-configuration-center-design-v1.md`
- `docs/plans/desktop/desktop-006-openclaw-environment-configuration-center-plan-v1.md`

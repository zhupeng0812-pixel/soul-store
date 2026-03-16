---
id: desktop-006
title: Soul Desktop OpenClaw Environment Configuration Center Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md
  - docs/plans/desktop/desktop-006-openclaw-environment-configuration-center-design-v1.md
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/helps/openclaw-custom-runtime-image-guide-20260312.md
---

# Soul Desktop OpenClaw 环境配置中心开发计划

> 使用 `desktop-006` 需求与设计文档作为实现基线。
> 目标：在不破坏 Core 现有技能安装主语义的前提下，增量落地环境概览、依赖诊断、受控安装任务和技能中心预检联动。

## 1. 计划结论

本计划按五个阶段执行：

1. `Phase A：Core 契约与基础模型`
2. `Phase B：Core 诊断与安装任务服务`
3. `Phase C：Desktop 设置页环境配置中心`
4. `Phase D：技能中心依赖预检联动`
5. `Phase E：测试、文档与验收收口`

执行顺序固定为 `A -> B -> C -> D -> E`。

原因：

1. 如果 Core 契约和任务模型不先冻结，前端页面会在字段和状态语义上反复返工。
2. 设置页是主入口，必须先形成完整环境可见性和任务执行闭环。
3. 技能中心预检依赖于前面的诊断接口和环境任务能力，不能先做 UI 壳子。

## 2. 当前现状与目标差距

### 2.1 当前现状

1. Desktop 已有设置页和技能中心，但没有环境配置中心。
2. Core 已有实例管理和远程执行能力，但没有环境概览、recipe、诊断和安装任务 API。
3. OpenClaw skill 具备依赖语义，但平台尚未把这些依赖转化为受控环境修复流程。
4. 用户安装 skill 时遇到缺依赖，只能看到 agent 报“没有 sudo / 没有 brew”。

### 2.2 目标状态

1. Desktop 设置页可以查看实例环境概览和已安装能力。
2. Desktop 可以看到缺失依赖、推荐修复 recipe 和环境任务日志。
3. 技能中心在安装前可以先做依赖诊断，缺依赖时引导修复。
4. Core 能以新增接口承载上述能力，而不改写现有 skill 安装主语义。

## 3. 本轮实施范围

### 3.1 本轮包含

1. Core 新增环境概览、recipe、诊断、任务相关 schema、API 和服务。
2. Desktop 设置页新增环境配置主入口。
3. Desktop 新增环境任务日志查看和诊断结果展示。
4. 技能中心接入安装前依赖诊断与修复跳转。
5. 对应的单元测试、集成测试和文档收口。

### 3.2 本轮不包含

1. 聊天链路中的完整结构化环境修复动作。
2. 多实例统一环境编排。
3. 环境模板、镜像模板和批量修复。
4. 任意命令执行与通用 sudo 面板。

## 4. 阶段拆解

## 4.1 Phase A：Core 契约与基础模型

### 4.1.1 目标

先冻结环境配置中心需要的 Core 接口形状、Pydantic schema 和基础任务模型。

### 4.1.2 预计修改范围

1. `soulstore-core/app/schemas/`
2. `soulstore-core/app/api/`
3. `soulstore-core/app/services/`
4. `soulstore-core/tests/`

### 4.1.3 实施任务

#### A1. 新增环境 schema

建议新增：

1. `EnvironmentCapability`
2. `EnvironmentOverviewResponse`
3. `EnvironmentDiagnosisRequest`
4. `EnvironmentDiagnosisResponse`
5. `EnvironmentRecipe`
6. `EnvironmentTask`
7. `EnvironmentTaskCreateRequest`

#### A2. 新增环境 API 路由

建议新增实例级路由：

1. `GET /api/v1/shells/openclaw/{id}/environment/overview`
2. `GET /api/v1/shells/openclaw/{id}/environment/recipes`
3. `POST /api/v1/shells/openclaw/{id}/environment/diagnose`
4. `POST /api/v1/shells/openclaw/{id}/environment/tasks`
5. `GET /api/v1/shells/openclaw/{id}/environment/tasks`
6. `GET /api/v1/shells/openclaw/{id}/environment/tasks/{task_id}`

#### A3. 冻结字段约定

要求：

1. 服务端继续使用 snake_case。
2. Desktop bridge 层再做 camelCase 映射。
3. `capabilities` 表示能力，不直接暴露底层包管理器实现细节。

### 4.1.4 完成标准

1. Core 新接口契约清晰可测。
2. 相关 schema 稳定，不再反复改字段命名。
3. 不影响现有 skill 安装接口。

## 4.2 Phase B：Core 诊断与安装任务服务

### 4.2.1 目标

把环境能力从“接口定义”推进到“可诊断、可执行、可回查任务日志”。

### 4.2.2 预计修改范围

1. `soulstore-core/app/services/environment_probe_service.py`
2. `soulstore-core/app/services/environment_recipe_service.py`
3. `soulstore-core/app/services/environment_task_service.py`
4. 必要时新增持久化记录模型或复用现有任务记录设施

### 4.2.3 实施任务

#### B1. 实现 capability probe

首批至少探测：

1. `python`
2. `node`
3. `corepack`
4. `pnpm`
5. `uv`
6. `go`
7. `git`
8. `curl`
9. `jq`
10. `ripgrep`
11. `zip/unzip`
12. 浏览器依赖

#### B2. 实现 recipe 白名单

首批 recipe 至少包含：

1. `install-python-runtime`
2. `install-node-and-pnpm`
3. `install-uv`
4. `install-go-toolchain`
5. `install-browser-deps`
6. `install-common-cli-pack`

#### B3. 实现 diagnosis 逻辑

要求：

1. 支持实例全量诊断。
2. 支持按 `skillKey` 做单 skill 诊断。
3. 能把 `brew` 等安装线索映射成平台 recipe 或标记为当前环境不支持。

#### B4. 实现 environment task

要求：

1. 任务有完整状态流转：`pending / running / succeeded / failed`。
2. 有执行日志和错误信息。
3. 能标记 `needsRestart` 或 `requiresRebuild`。
4. 与现有 Core 能力集成，但不破坏现有任务语义。

### 4.2.4 完成标准

1. 设置页可通过 API 拿到真实环境状态。
2. 可发起至少一个受控安装任务并看到结果。
3. 失败日志可供前端展示。

## 4.3 Phase C：Desktop 设置页环境配置中心

### 4.3.1 目标

在 Desktop 中形成环境配置主入口和基础操作闭环。

### 4.3.2 预计修改范围

1. `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
2. `soul-desktop/src/desktop/components/` 新增环境配置相关组件
3. `soul-desktop/src/desktop/types.ts`
4. `soul-desktop/src/desktop/api/desktop.ts`
5. `soul-desktop/electron/preload.mjs`
6. `soul-desktop/electron/main.mjs`
7. `soul-desktop/electron/cloud-manager.mjs`

### 4.3.3 实施任务

#### C1. 新增 Desktop 类型和 bridge

新增：

1. environment overview DTO
2. diagnosis DTO
3. recipe DTO
4. task DTO

并打通 `desktopApi.cloud.*` 对应 bridge。

#### C2. 设置页新增环境配置视图

首版页面建议固定为四块：

1. `环境概览`
2. `缺失依赖`
3. `推荐安装`
4. `安装任务`

#### C3. 任务交互

要求：

1. 发起安装前有确认弹窗。
2. 安装中有明显状态。
3. 可查看失败原因和日志。
4. 可看到是否需要重启或重建实例。

### 4.3.4 完成标准

1. 用户可在 Desktop 设置页看到实例环境状态。
2. 用户可发起受控环境修复并查看任务结果。
3. 不引入 Desktop 全局设置语义混乱。

## 4.4 Phase D：技能中心依赖预检联动

### 4.4.1 目标

把环境配置中心和技能安装链路真正接起来，减少“先失败再排查”。

### 4.4.2 预计修改范围

1. `soul-desktop/src/desktop/views/DesktopSkillsView.vue`
2. 相关技能安装弹窗或安装动作组件
3. 必要的 Desktop bridge 和错误处理辅助模块

### 4.4.3 实施任务

#### D1. 安装前诊断

用户点击安装 skill 时：

1. 先调用 `environment/diagnose`。
2. 无缺失项则继续现有安装流程。
3. 有缺失项则弹出缺依赖说明。

#### D2. 缺依赖说明弹层

至少展示：

1. 缺什么能力。
2. 当前 skill 为什么需要。
3. 推荐修复 recipe。
4. 跳转环境配置中心或直接发起修复。

#### D3. 修复后回流

要求：

1. 修复成功后用户可直接重试安装。
2. 不改变现有 skill 安装接口语义。

### 4.4.4 完成标准

1. 技能中心安装体验不再停在“没有 sudo”类失败文案。
2. 用户有明确修复路径和回流路径。

## 4.5 Phase E：测试、文档与验收收口

### 4.5.1 目标

为新功能补齐最小可维护验证面，并收口文档和验收记录。

### 4.5.2 测试建议

Core：

1. capability probe 单元测试
2. recipe 映射测试
3. diagnosis API 测试
4. task 状态流转测试

Desktop：

1. bridge DTO 映射测试
2. 设置页环境配置渲染测试
3. 技能中心预检和跳转测试
4. 必要的构建和类型检查

### 4.5.3 文档收口

至少补齐：

1. `docs/tests/desktop/desktop-006-openclaw-environment-configuration-center-acceptance-log-YYYYMMDD.md`
2. `.codex/specflow/tasks/T20260314-004-environment-config-center/progress.md`
3. `.codex/specflow/tasks/T20260314-004-environment-config-center/acceptance.md`

### 4.5.4 完成标准

1. 关键测试通过。
2. 验收文档完整。
3. 已知限制和后续项清晰记录。

## 5. 质量门禁

- [ ] Core 新接口不影响现有 skill 安装主链路
- [ ] 所有安装动作都走白名单 recipe
- [ ] Desktop 设置页可完成环境概览和任务闭环
- [ ] 技能中心接入安装前诊断
- [ ] 关键测试、类型检查和构建验证通过

## 6. 风险与缓解

### 6.1 风险：recipe 与实际环境执行面不一致

缓解：

1. Phase A 先冻结 recipe 字典和平台支持矩阵。
2. Phase B 用真实执行面做最小验证，再扩大 recipe 范围。

### 6.2 风险：实例只支持临时热修复，不支持持久化

缓解：

1. 返回明确的 `needsRestart / requiresRebuild`。
2. 在 UI 中显式提示“实例重建后可能失效”。

### 6.3 风险：技能元数据缺失或不规范

缓解：

1. 诊断允许基于平台能力白名单做兜底。
2. 对无法映射的 requirement 明确标记“不支持当前环境”。

## 7. 建议排期

1. 第 1 周：完成 Phase A
2. 第 2 周：完成 Phase B
3. 第 3 周：完成 Phase C
4. 第 4 周：完成 Phase D 与 Phase E

## 8. 下一步建议

开发前再补一份更细的字段草案会更稳，尤其是：

1. Core 环境接口响应字段
2. Desktop bridge camelCase DTO
3. recipe 白名单初始枚举

如果继续推进，下一步建议直接输出这三份字段草案，并开始 Phase A 实现。

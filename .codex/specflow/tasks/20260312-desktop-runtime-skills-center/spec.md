# 任务规格（Spec）
## 1. 任务信息
- 任务ID：20260312-desktop-runtime-skills-center
- 任务标题：重构 Desktop 技能中心为运行时 `/app/skills + agent 启用状态` 视图
- 负责人：Codex
- 创建日期：2026-03-12

## 2. 背景与目标
### 2.1 背景
- 当前 `soul-desktop` 技能中心的 `Installed` 视图混合了平台安装记录、实例目录发现和自动补录逻辑，语义不是“当前 agent 已启用的 skill”。
- 当前 Core 已能读取实例容器内 `/app/skills` 顶层目录，但还不能读取当前运行时 `openclaw.json -> skills.entries`，无法判断当前 agent 实际标记启用的 skill。
- 历史设计约定中，`skill.config` 事件应修改 `openclaw.json -> skills.entries.<slug>.enabled/config`，因此运行时配置才是“agent 启用状态”的真相来源。

### 2.2 目标
- 目标1：技能中心以当前实例 `/app/skills` 下的全部 skill 为主数据源，不再以平台 Catalog 或目录自动补录为主。
- 目标2：`Installed` 明确定义为“当前 agent 已标记为启用的 skill”。
- 目标3：平台 `instance_skills` 记录只做补充信息合并，不再单独决定 `installed`。
- 目标4：平台有记录但 `/app/skills` 中不存在的 skill 以异常 `mismatch/失配` 展示。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `soulstore-core`
  - 新增运行时技能聚合接口：合并 `/app/skills`、远端 `openclaw.json` 技能启用状态、平台 `instance_skills`
  - 提供 `mismatch` 判定
  - 新增对应 schema 与测试
- `soul-desktop`
  - Cloud bridge / preload / types 新增运行时技能接口
  - 重构 `DesktopSkillsView.vue`
  - 移除当前目录发现自动补录平台安装记录逻辑

### 3.2 非目标（Out of Scope）
- 不改 `soul-ui` 管理后台技能库审核/发布流程
- 不修改 sidecar 内部 `skill.install / skill.config / skill.uninstall` 处理逻辑
- 不新增 skill 编辑或导入协议
- 不实现多 agent 切换；当前 agent 默认按 `openclaw.json` 默认 agent 推断，默认回退为 `main`

## 4. 统一定义
- 主数据源：`/app/skills`
- 合并主键：`slug`
- `installed`：`/app/skills` 中存在，且当前 agent 在 `openclaw.json -> skills.entries.<slug>.enabled` 中标记为 `true`
- `uninstalled`：`/app/skills` 中存在，但当前 agent 未标记启用
- `mismatch`：平台 `instance_skills` 有记录，但 `/app/skills` 中不存在对应 `slug`

## 5. 影响面分析
- 后端：
  - `soulstore-core/app/api/openclaw_files.py`
  - `soulstore-core/app/schemas/openclaw_runtime.py`
  - `soulstore-core/tests/test_openclaw_runtime_skills.py`
- 桌面端：
  - `soul-desktop/electron/cloud-manager.mjs`
  - `soul-desktop/electron/main.mjs`
  - `soul-desktop/electron/preload.mjs`
  - `soul-desktop/src/desktop/api/desktop.ts`
  - `soul-desktop/src/desktop/types.ts`
  - `soul-desktop/src/desktop/views/DesktopSkillsView.vue`

## 6. 验收标准（Definition of Done）
- [ ] 技能中心能拉取当前实例 `/app/skills` 下全部 skill
- [ ] `Installed` 只展示当前 agent 已标记启用的 skill
- [ ] `/app/skills` 下未启用的 skill 以未安装状态展示
- [ ] 平台有记录但目录不存在的项以异常“失配”展示
- [ ] 当前目录自动补录平台安装记录逻辑已移除
- [ ] `soulstore-core` 与 `soul-desktop` 相关测试/构建通过

## 7. 风险与缓解
- 风险：远端 `openclaw.json` 可能不存在或无法解析，导致 agent 启用状态不可读。
- 缓解：接口返回 `config_exists/config_loaded/config_error`，UI 显式展示并回退为未启用。
- 风险：平台记录与运行时配置存在短暂同步延迟。
- 缓解：最终展示以运行时配置为准，平台记录只做补充信息与异常诊断。

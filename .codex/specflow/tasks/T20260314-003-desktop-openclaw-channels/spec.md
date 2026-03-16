# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260314-003
- 任务标题：Soul Desktop OpenClaw 渠道配置与 Manual 模式防误导实现
- 负责人：Codex
- 创建日期：2026-03-14

## 2. 背景与目标
### 2.1 背景
- Web 管理台已经具备 OpenClaw 渠道配置和 `openclaw.json` 编辑能力，但 Desktop 远程实例编辑弹窗还没有渠道配置入口。
- 当前后端 `/channels` 接口没有返回 `config_mode`，且 `manual` 模式下仍可能接受结构化渠道表单写入，存在“保存成功但不生效”的误导风险。

### 2.2 目标
- 目标1：在 `soulstore-core` 的 `/channels` 接口中补齐 `config_mode`，并在 `manual` 模式下对 `PUT /channels` 返回 `409`。
- 目标2：在 `soul-desktop` 中打通渠道配置实例级 bridge，并在远程实例编辑弹窗接入 `渠道配置` tab。
- 目标3：在 Desktop 中对 `manual` 模式展示禁用态与 Web raw 配置逃生口，形成完整可验证闭环。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `soulstore-core`：`shell.py` schema、`shells.py` channels API、相关测试。
- `soul-desktop`：types、renderer API、preload、main、cloud-manager、shared cloud URL helper、远程实例编辑弹窗、渠道配置面板、测试。
- `.codex/specflow`：本任务 spec / plan / progress / acceptance 文档。

### 3.2 非目标（Out of Scope）
- 不实现 Desktop 原生 `openclaw.json` 编辑器。
- 不补 OpenClaw 官方 full schema 的高级 channel 字段。
- 不修改数据库 schema，不做自动 merge `manual_config`。
- 不清理当前工作区中与本任务无关的脏改动。

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 禁止数据库 Schema 变更：是
- 其他约束：
  - `manual` 模式风险必须以后端 fail-fast 为主，不允许仅靠前端提示。
  - 只在现有远程实例编辑弹窗内接入渠道配置，不新增 Desktop 独立路由页。
  - 保持现有 Web DTO 范围，不扩展字段模型边界。

## 5. 影响面分析
- 前端模块：`soul-desktop/src/desktop/types.ts`、`desktop.ts`、`preload.mjs`、`main.mjs`、`cloud-manager.mjs`、`DesktopRemoteWorkspaceEditModal.vue`、新增 `DesktopRemoteChannelConfigPanel.vue`、`src/shared/cloud-config.mjs`。
- 后端模块：`soulstore-core/app/schemas/shell.py`、`soulstore-core/app/api/shells.py`、相关测试。
- 接口契约：`GET/PUT /api/v1/shells/openclaw/{id}/channels` 返回体新增 `config_mode`，`manual` 模式写接口返回 `409`。

## 6. 验收标准（Definition of Done）
- [ ] 后端 `/channels` 返回 `config_mode`。
- [ ] `manual` 模式下 `PUT /channels` 返回 `409` 且不触发远端同步。
- [ ] Desktop bridge 能读写实例级渠道配置。
- [ ] Desktop 远程实例编辑弹窗新增 `渠道配置` tab。
- [ ] `generated` 模式可编辑并保存；`manual` 模式禁用并提供 Web 外链。
- [ ] 至少完成后端测试、Desktop 相关测试和必要构建/语法校验。

## 7. 风险与缓解
- 风险：当前工作区已有用户脏改动，可能与 Desktop 相关文件重叠。
- 缓解：修改前逐文件阅读，避免覆盖非本任务改动；若直接冲突则停止并显式记录。
- 风险：Desktop camelCase DTO 与后端 snake_case DTO 映射不一致。
- 缓解：把映射集中收口在 `cloud-manager.mjs`，并补对应测试。
- 风险：Web 外链拼接逻辑与主进程内部 `normalizeServerUrl` 漂移。
- 缓解：新增 shared helper，在 renderer 和未来更多场景统一复用。

## 8. 里程碑
- M1：完成后端 `config_mode` 与 `manual` 模式 `409` 保护。
- M2：完成 Desktop bridge 与渠道配置面板接入。
- M3：完成测试、specflow 文档和验收收口。

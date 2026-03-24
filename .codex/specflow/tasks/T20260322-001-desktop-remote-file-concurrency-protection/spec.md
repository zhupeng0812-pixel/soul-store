# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260322-001
- 任务标题：Soul Desktop 远程文本文件并发写保护与冲突处理
- 负责人：Codex
- 创建日期：2026-03-22

## 2. 背景与目标
### 2.1 背景
- Desktop 远程文本文件当前仍是直接覆盖保存，存在明显的 `last write wins` 风险。
- 同一文件已经可能被用户、OpenClaw、未来的其他 AI 或协作成员同时修改。
- `desktop-018` 与 ONLYOFFICE 协作评估都指出：在进入实时协同前，必须先补并发写保护底座。

### 2.2 目标
- 目标1：远程文本文件读取时返回可靠的 `versionToken`。
- 目标2：保存时携带 `baseVersionToken`，由 Core 执行并发校验。
- 目标3：冲突时返回结构化 `409 conflict`，由 Desktop 提供明确处理入口。
- 目标4：显式保存与静默保存统一纳入并发保护。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 远程文本文件 `versionToken` 设计与链路落地
- Core 远程文件读取/写入接口扩展
- Desktop Electron bridge、renderer 状态与冲突 UI
- 远程文件页、协作页的冲突处理与最小测试

### 3.2 非目标（Out of Scope）
- 不引入 `Yjs / CRDT`
- 不做实时多人协同
- 不改 ONLYOFFICE 文档协作模型
- 不做完整三方 merge 引擎
- 不实现远程文件锁

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 只处理远程文本类文件，不扩大到二进制与 Office 文件
  - 冲突后不得自动覆盖，必须显式操作
  - 不能因为静默保存、切文件、切工作区而绕过版本校验

## 5. 影响面分析
- `docs/requirements/desktop/desktop-019-remote-file-concurrency-protection-requirement.md`
- `docs/plans/desktop/desktop-019-remote-file-concurrency-protection-design-v1.md`
- `.codex/specflow/tasks/T20260322-001-desktop-remote-file-concurrency-protection/*`
- `.codex/specflow/ACTIVE_TASK`
- `.codex/specflow/index.md`
- `soulstore-core/app/api/openclaw_files.py`
- `soulstore-core/app/schemas/*`
- `soul-desktop/electron/cloud-manager.mjs`
- `soul-desktop/src/desktop/types.ts`
- `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`
- 相关测试文件

## 6. 验收标准（Definition of Done）
- [ ] 远程文本文件读取响应中包含 `versionToken`
- [ ] 保存请求携带 `baseVersionToken`
- [ ] Core 在远端已变更时返回 `409 conflict`
- [ ] Desktop 能区分冲突与普通失败
- [ ] 冲突后支持重新加载远端、覆盖保存、另存副本
- [ ] 冲突时本地草稿不会丢失
- [ ] 静默保存路径不会静默覆盖他人修改
- [ ] 有 Core 与 Desktop 的最小回归测试

## 7. 风险与缓解
- 风险：远端哈希计算带来性能开销。
- 缓解：第一版先按文本文件执行，并保留后续缓存/退化策略空间。
- 风险：静默保存冲突会打断当前文件切换流。
- 缓解：将冲突显式提升为阻塞状态，由用户决策后再继续导航。
- 风险：旧接口调用方未携带 `baseVersionToken`。
- 缓解：先梳理 Desktop 唯一保存入口，并通过测试锁定调用路径。

# Desktop Backlog

当前 backlog 只收口已登记、但范围仍未冻结到足以分配单独 `desktop-xxx` 的后续主题，或虽已实现但还没有完成产品化定义的能力。

| 主题 | 当前状态 | 当前参考 | Formalize 触发条件 |
| --- | --- | --- | --- |
| 对话框能力补齐 | `pending-formalize` | [T20260316-001 Spec](../../.codex/specflow/tasks/T20260316-001-desktop-followups/spec.md) / [Progress](../../.codex/specflow/tasks/T20260316-001-desktop-followups/progress.md) | 明确需要迁移的 dialog 列表、交互边界和 Desktop 独有差异 |
| OpenClaw 过程消息持久化 / 任务时间线 | `pending-formalize` | [T20260316-001 Spec](../../.codex/specflow/tasks/T20260316-001-desktop-followups/spec.md) / [Progress](../../.codex/specflow/tasks/T20260316-001-desktop-followups/progress.md) / [0.1.6 Release](../summary/desktop-0.1.6-release-notes-20260327.md) | 冻结 `status / tool / reasoning` 是否进入会话历史、如何重放/筛选/导出，以及与最终 assistant 消息的统一展示模型 |
| macOS 打包与发布问题 | `pending-formalize` | [T20260316-001 Spec](../../.codex/specflow/tasks/T20260316-001-desktop-followups/spec.md) / [Acceptance](../../.codex/specflow/tasks/T20260316-001-desktop-followups/acceptance.md) | 能将问题收敛到明确的失败类型：构建、签名、公证或运行时阻断 |

## 使用规则

1. backlog 条目只记录“主题”和“冻结条件”，不替代正式 `requirement / plan / test / summary`。
2. 任一条目只要范围稳定，就应转成新的 `desktop-xxx`，并从本页移出。
3. backlog 和 [work-items.md](work-items.md) 共同构成 Desktop 文档入口层，但只有 `work-items.md` 中的 `desktop-xxx` 视为正式主题。

# 执行计划（plan）

## 1. 总体策略
先正式化 `desktop-021` 任务，再按“state 元数据 -> cloud-manager freshness -> 对话区 local-first -> 验证与文档”顺序推进。工作区树和文件树保留在后续 phase，不与本轮会话消息改造并行落地。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 建立任务与计划 | `.codex/specflow/tasks/T20260325-001-*`、索引文件 | SpecFlow 任务、ACTIVE_TASK、index | `git diff --check` |
| 2 | 扩 state 与 freshness 元数据 | `state-model.mjs`、`state.mjs`、`types.ts` | 会话缓存元数据结构 | `node --check` |
| 3 | `cloud-manager` 写入会话 freshness 信息 | `cloud-manager.mjs`、测试 | session summary fingerprint、last synced metadata | `node --check`、`node --test` |
| 4 | 对话区切会话改为 local-first | `DesktopRemoteAssistantPanel.vue`、测试 | 本地优先恢复 + 远端静默校验 | `node --test` |
| 5 | 补文档与验收记录 | `progress.md`、`acceptance.md`、`meta.yaml` | 阶段性验收与后续 phase 边界 | 文档级检查 |

## 3. 执行顺序约束
1. 先做会话消息，不提前改工作区树与文件树。
2. 不移除现有 `remoteAssistantWorkspaceCache`，只降低它作为长期真相的职责。
3. 本轮不变更后端接口。
4. 流式回复链路必须兼容现有 `pending remote refresh` 语义。

## 4. 当前优先级
1. 任务初始化
2. state 元数据
3. `cloud-manager` freshness
4. 对话区 local-first
5. 测试与阶段总结

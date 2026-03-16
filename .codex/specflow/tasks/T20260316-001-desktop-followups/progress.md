# 进度记录（progress）

## 1. 看板
- TODO：Step 2 大龙虾信息流式输出修复；Step 3 macOS 打包问题修复
- DOING：Step 1 对话框新功能迁移
- DONE：任务建档与待办收敛
- BLOCKED：无

## 2. 执行日志

### 任务建档
- 开始时间：2026-03-16 13:10
- 改动前说明：
  - 本步目标：把用户口头提出的 3 项 Desktop 待办收敛进 SpecFlow，形成可执行 backlog。
  - 预计修改文件：`.codex/specflow/tasks/T20260316-001-desktop-followups/*`、`.codex/specflow/index.md`
  - 明确不修改边界：不实现任何 Desktop 代码，不变更现有任务执行状态。
  - 风险与回滚点：仅任务文档变更；如任务命名或边界不合适，可删除本任务目录并回退索引。
- 改动后结果：
  - 新建 `T20260316-001` 任务，收录 3 项 Desktop 后续待办。
  - 补齐 `spec.md`、`plan.md`、`progress.md`、`acceptance.md`、`meta.yaml`。
  - 在 SpecFlow 索引中登记为 backlog 任务。
- 验证：
  - 文档自检，未执行代码或测试命令
- 状态：DONE

### Step 1 启动与范围收敛
- 开始时间：2026-03-16 17:14
- 改动前说明：
  - 本步目标：清理 Desktop 活动待办里已经收口的旧问题，并以 `soul-ui` 的 `OpenClawChannelConfigPanel` 为基线，补齐 Desktop 远程实例编辑弹窗中缺失的对话框字段与交互。
  - 预计修改文件：`.codex/specflow/ACTIVE_TASK`、`.codex/specflow/tasks/T20260316-001-desktop-followups/progress.md`、`docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md`、`soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue`、`soul-desktop/src/desktop/types.ts`、`soul-desktop/src/desktop/utils/remote-channel.mjs`，必要时补 `soul-desktop/electron/cloud-manager.mjs`
  - 明确不修改边界：不进入 Step 2/Step 3；不处理 Desktop 流式输出；不改 macOS 打包链路；不改 Core API 语义
  - 风险与回滚点：钉钉渠道字段缺口同时涉及 UI、类型和归一化链路；若 Desktop bridge 返回结构与预期不一致，先回退到已有 3 字段版本，避免把保存链路打断
- 改动后结果：
  - 已把 `ACTIVE_TASK` 切到 `T20260316-001`，并清理 `desktop-003-desktop-experience-checklist-v1.md` 中已收口的 `Cmd/Ctrl+B` 旧 blocker，当前关注项改为仍未验证完成的发送与 remote_shell 文件操作项。
  - 已补齐 Desktop 钉钉渠道配置缺失链路：`DesktopRemoteChannelConfigPanel.vue` 新增私聊/群聊策略、allowFrom、异步回执、系统提示词、会话隔离、共享记忆、媒体上传、异步模式和插件说明入口；`types.ts` 与 `remote-channel.mjs` 同步补齐默认值与归一化。
  - 已补充 `remote-channel.test.mjs`，覆盖新增钉钉字段的 normalize 结果与组件源码断言。
- 验证：
  - `cd soul-desktop && npx vue-tsc -b` 通过
  - `cd soul-desktop && node --test tests/remote-channel.test.mjs` 通过（5/5）
  - `cd soul-desktop && npm run build` 未通过；当前环境缺少 `@rollup/rollup-linux-x64-gnu` 可选依赖，属于本地 Node/npm 安装问题，不是本次 TS/测试回归失败
- 与计划差异：
  - 本轮先完成任务 1 中最明确的 Web -> Desktop 字段迁移缺口，尚未做手工桌面端交互验证
- 遗留风险与下一步：
  - 仍需在真实 Desktop 弹窗里手工验证钉钉新字段的保存与 manual 模式行为
  - 若后续发现还有其它 Web 对话框能力差异，再继续以同一 Step 1 追加补齐
- 状态：DOING

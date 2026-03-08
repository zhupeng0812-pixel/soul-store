# Soul Desktop 1.0 Sprint B 验收记录

## 文档定位

- 文档类型：`test`
- 适用范围：`desktop-001 / Sprint B`
- 目标：持续记录 Sprint B 开发、验收、问题补强、自动测试和下一步建议
- 维护方式：在同一文档内按时间顺序追加，不拆分多份

## 当前验收基线

- 基线提交：`dfd5345`
- 当前阶段定义：`Sprint A 已验收完成，开始 Sprint B 本地 Runtime 与本地共创闭环开发`
- 当前核心目标：
  - 本地工作区接入智能体面板
  - ask / plan / agent 形成统一运行协议
  - 写文件审批、产物落盘、会话恢复、本地 Shell 升级与克隆链路可用

## Sprint B 核心验收项

- 本地工作区可发起 ask / plan / agent 三种模式
- 运行过程具备结构化事件，不再只靠最终文本拼接
- 本地模型支持真实流式输出或等价的结构化事件驱动
- 写文件动作必须进入待审批状态
- 审批后文件正确落盘，并在文件树与预览区刷新
- 会话、运行、事件、产物能在重启后恢复
- 本地临时工作区可升级为本地 Shell 工作区
- 本地 Shell 工作区可克隆为新的本地临时工作区，且不复制 Shell 身份目录
- `npm test`、`npm run build`、`npm run desktop:build` 通过

## 记录模板

### YYYY-MM-DD HH:mm

- 问题/调整：
- 处理结果：
- 自动测试：
- 手动验收：
- 结论：
- 下一步：

## 记录

### 2026-03-08 11:04

- 问题/调整：
  - Sprint B 需要把本地 Runtime 从“原型对话壳”升级为真正可用的本地共创链路。
  - 现状问题包括：事件流依赖假分块、工作区页仍是占位面板、本地 Shell 升级与克隆入口缺失、Runtime 未消费本地 Shell 记忆文件。
- 处理结果：
  - 新增 `runtime-streams.mjs`，补齐 OpenAI 兼容 SSE 与 Ollama NDJSON 的真实流式解析。
  - 重写 `local-runtime.mjs`，引入统一 `run.state_changed / step.started / step.completed / tool.proposed` 事件协议，并按 `ask / plan / agent` 三模式重新组织运行状态机。
  - `DesktopAssistantPanel` 改为正式共创面板，支持会话切换、模型测试、运行取消、审批写入、结果产物查看、会话标题编辑和恢复最近会话。
  - `DesktopWorkspaceView` 接回本地智能体面板，并把 `lastSessionId`、产物落盘后的文件树刷新、当前文件预览刷新接入工作区状态。
  - 增加“注册为本地 Shell”和“克隆为临时工作区”两条 UI 链路。
  - 本地 Shell 初始化补齐 `TOOLS.md`，克隆为临时工作区时排除 `.soul-shell/`，避免把 Shell 身份和长期记忆复制到临时工作区。
  - Runtime 已可在本地 Shell 工作区中自动读取 `SOUL.md / MEMORY.md / TOOLS.md` 作为长期上下文输入。
- 自动测试：
  - `cd soul-desktop && npm test`：`12 passed`
  - `cd soul-desktop && npm run build`：通过
  - `cd soul-desktop && npm run desktop:build`：通过
  - 当前仍有非阻塞告警：`vendor-ui` 包体较大、默认 Electron icon、macOS notarization 未配置
- 手动验收：
  - 待验证 ask / plan / agent 三模式在真实模型配置下的交互体验。
  - 待验证写文件审批后的当前文件预览刷新、覆盖已有文件时的信息提示和本地 Shell 升级/克隆的目录结果。
- 结论：Sprint B 的本地 Runtime 第一轮实装已完成，当前已具备真实流式输出、结构化运行事件和本地 Shell 升级/克隆链路，可以进入功能验收与问题补强阶段。
- 下一步：
  - 手动验证三模式的真实运行效果，重点看计划摘要、审批体验和取消运行。
  - 根据验收反馈补强事件展示、覆盖文件差异说明和会话恢复细节。

### 2026-03-08 11:48

- 问题/调整：
  - 现有 Sprint B 实现深度不足，主要问题是：
    - 模型配置仍然只有单层 `profile`，不支持 `provider -> models`
    - 本地会话界面更像单会话工具栏，缺少稳定的多 session 结构和会话/文件共创关系
    - 本地 Runtime 仍然是 Electron 侧 JS prompt 循环，没有按技术方案落到 Python + `PydanticAI`
  - 本轮补强要求：
    - 模型配置对齐 `soul-ui`，支持多个 provider 和多个 models
    - 会话面板按“session rail + conversation + activity/artifacts/actions”重构
    - 参考 `AionUi` 的交互方向，强化多 session、本地文件上下文和模型入口
    - 本地 Runtime 改为 `PydanticAI` 驱动的 Python daemon
- 处理结果：
  - 桌面端设置页改造为正式模型目录：
    - `DesktopSettings` 改为 `modelProviders + models`
    - 增加 provider / model 的本地管理、编辑、删除、启停和测试入口
    - 状态层增加旧 `modelProfiles -> provider/models` 的兼容迁移
  - 本地会话面板重做：
    - 左侧增加 session rail，支持多 session 搜索、创建、切换、重命名、删除
    - 中间改为对话流，支持历史消息、多轮会话延续、运行中流式消息、上下文文件 chips
    - 下方增加 `activity / artifacts / actions` 三个视图，支持从产物直接“加入上下文”或“打开文件”
    - 工作区页增加 `open-file` 联动，产物可直接回到中间文件共创区
  - 本地 Runtime 改造为 Python daemon：
    - 新增 `soul_agent.desktop_runtime`，采用 `PydanticAI`
    - 运行模式分成：
      - `ask / plan`：文本流式输出，支持按需读取工作区文件
      - `agent`：结构化输出 `assistant_reply / plan_summary / proposed_actions`
    - 写文件改动进入审批流，批准后由 Python daemon 写入文件并产生产物事件
    - Node 侧 `local-runtime.mjs` 改为桥接层，只负责和 Python daemon 做 JSON line 协议转发
  - 会话上下文补强：
    - 运行前会带入当前 session 的历史消息
    - `local_shell` 会自动带入 `.soul-shell/SOUL.md / MEMORY.md / TOOLS.md`
    - Ask 模式限制全工作区搜索，Plan/Agent 模式允许使用读取工具扩展上下文
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `cd soul-desktop && npm run desktop:build`：通过
  - `cd soul-agent && uv sync --extra dev`：通过
  - `cd soul-agent && uv run python -m pytest tests/test_desktop_runtime.py -q`：`3 passed`
  - `cd soul-agent && uv run python -m pytest -q`：`36 passed`
  - `git diff --check`：通过
- 手动验收：
  - 待重点验证：
    - 多 provider / 多 model 的真实配置和连通测试
    - ask / plan / agent 在真实模型上的多轮 session 延续
    - 产物回跳到文件区、审批写入后的文件刷新
    - 本地 Shell 记忆文件对后续多轮共创的影响
- 结论：
  - Sprint B 已从“原型面板 + JS prompt loop”升级为“多模型目录 + 多 session 共创 UI + PydanticAI Python runtime”。
  - 当前实现已符合 Sprint B 的主技术路线，下一步应进入真实模型和真实工作区的手动验收，而不是继续停留在结构搭建阶段。
- 下一步：
  - 手动验收多轮 session、上下文文件、审批写入和本地 Shell 记忆效果。
  - 根据验收结果继续补强消息气泡细节、Diff/覆盖提示和运行取消/失败恢复体验。

### 2026-03-08 12:02

- 问题/调整：
  - “新增 Provider” 弹窗里的“保存”按钮交互不清晰。此前 modal 内的保存只更新前端内存，还需要再点一次“保存模型目录”才真正落盘，验收时会被理解为“保存没反应”。
- 处理结果：
  - 将 Provider / Model modal 的“保存”改为即时持久化。
  - modal 保存后会直接调用设置持久化和 secret 写入，并给出成功提示。
  - 同时给 Provider / Model modal 保存按钮补了显式 loading 态，避免再次出现“点了没响应”的错觉。
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `git diff --check`：通过
- 手动验收：
  - 待重新验证“新增 Provider -> 保存 -> 列表即时出现 -> 重启后仍存在”这条链路。
- 结论：
  - 这次是交互闭环问题，不是数据结构问题。现在 modal 保存已经具备真实落盘行为。
- 下一步：
  - 继续按验收反馈检查 Provider / Model 编辑、删除、重启恢复是否一致。

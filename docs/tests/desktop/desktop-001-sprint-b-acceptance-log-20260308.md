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

### 2026-03-08 12:08

- 问题/调整：
  - Provider / Model 的“测试”按钮点击后没有明显反馈，验收侧会感知为“无响应”。
  - 实际问题有两层：
    - 测试动作没有 loading 态
    - runtime 报错或 provider 下没有模型时，前端没有统一错误提示
- 处理结果：
  - 为 Provider / Model 测试按钮补了独立 loading 态
  - 为两条测试链路补了 `try/catch`，runtime 抛错时会直接给出错误提示
  - Provider 下如果还没有模型，会先给出“请先添加至少一个模型”的明确提示
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
- 手动验收：
  - 待验证：
    - 空 Provider 点击测试时有 warning
    - 已配置模型的 Provider / Model 点击测试时有 loading，并在成功/失败后给出提示
- 结论：
  - 这次是“操作反馈缺失”问题，不是 IPC 没有接通。现在测试链路已经具备明确的状态反馈和错误提示。
- 下一步：
  - 继续验收真实模型下的 Provider / Model 测试结果文案是否足够清晰。

### 2026-03-08 12:13

- 问题/调整：
  - 新增 Provider / 编辑 Provider 的 modal 表单里缺少 `API Key` 字段，配置路径不完整。
  - 当前虽然列表卡片里可以改 `API Key`，但从验收视角看，创建和编辑入口本身就应该是完整表单。
- 处理结果：
  - 在 Provider modal 中补充了 `API Key` 字段
  - modal 打开时会自动带出当前 provider 对应的本地 secret 草稿
  - modal 保存时会同步回写 `draftApiKeys`，再一起落盘到本地安全存储
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
- 手动验收：
  - 待验证：
    - 新增 Provider 时可直接填 `API Key`
    - 编辑 Provider 时能回显并修改已有 `API Key`
    - 保存后重启应用仍然保留
- 结论：
  - Provider 的创建/编辑入口现在已经是完整表单，不再依赖列表区补填关键信息。
- 下一步：
  - 继续验收 Provider / Model 表单的默认值、回显和重启恢复行为。

### 2026-03-08 12:20

- 问题/调整：
  - 验收反馈表明 Provider / Model 在页面重载后会丢失。
  - 排查磁盘状态文件 `~/Library/Application Support/soul-desktop/soul-desktop/desktop-state.json` 后确认：
    - `settings.modelProviders` 和 `settings.models` 实际仍为空
    - 说明此前不是“落盘后又被清空”，而是压根没有真正写入状态文件
- 处理结果：
  - 在 `desktopApi.settings.set(...)` 发送 IPC 前，增加 `JSON.parse(JSON.stringify(...))`，把 Vue 响应式对象显式转为 plain JSON 后再传给主进程
  - 给模型目录持久化补了显式错误提示，后续如果落盘失败，界面会直接报错，不再出现“看起来保存了但磁盘没写入”的假象
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `git diff --check`：通过
- 手动验收：
  - 需要你重新执行一轮：
    - 新增 Provider
    - 新增 Model
    - 重载页面或重启应用
    - 确认 Provider / Model 仍然存在
- 结论：
  - 这次定位到了真正根因：设置持久化链路里传递的是 Vue 响应式对象，而不是稳定的 plain JSON。
  - 之前你丢掉的那批 Provider / Model 数据，磁盘上本来就没有；修复后新保存的数据才应该稳定持久化。
- 下一步：
  - 继续验收“保存 -> 重载 -> 重启”三步持久化链路是否完全稳定。

### 2026-03-08 12:27

- 问题/调整：
  - 本地智能体右侧聊天栏点击“测试模型”时报错：
    - `Exceeded maximum retries (1) for output validation`
  - 根因是模型连通性测试复用了正式共创的 `TEXT_AGENT`。这套 Agent 带有文件读取工具和正式运行时配置，不适合作为最小化连通测试入口。
- 处理结果：
  - 新增独立的 `MODEL_TEST_AGENT`
  - 模型测试现在使用“无工具、最小指令”的专用 `PydanticAI Agent`
  - 正式的 ask / plan / agent 仍然走原来的 `TEXT_AGENT / STRUCTURED_AGENT`
- 自动测试：
  - `cd soul-agent && uv run python -m pytest tests/test_desktop_runtime.py -q`：`3 passed`
  - `cd soul-agent && uv run python -m pytest -q`：`36 passed`
- 手动验收：
  - 待验证：
    - 右侧聊天栏“测试模型”不再出现 output validation retries 报错
    - 成功时返回明确成功提示，失败时返回真实 provider/model 错误
- 结论：
  - 这次问题不是模型本身不可用，而是我们把“连通性测试”和“正式智能体运行”错误地复用了同一套 Agent 配置。
- 下一步：
  - 继续验收真实模型在聊天栏里的测试链路和 ask / plan / agent 正式运行链路是否都稳定。

### 2026-03-08 12:41

- 问题/调整：
  - 本地智能体聊天栏点击“发送”后直接报错，主进程侧没有创建任何 session / message / run。
  - 排查后确认这是桌面桥接层的 payload 序列化问题，不是模型调用本身失败。
- 处理结果：
  - 在 `desktopApi` 中把所有带对象 payload 的 IPC 入口统一先转成 plain JSON，再发送到 Electron 主进程。
  - 这次重点修复了：
    - `runtime.startRun`
    - `runtime.respondTool`
    - `sessions.create / update`
    - `workspaceView.updateState`
    - `workspaces.create / update / upgrade / clone`
    - 以及其他同类桌面桥接入口
  - 根因验证：
    - Vue `ref([]).value` 实际是响应式 Proxy
    - `structuredClone({ contextRefs: ref([]).value })` 会直接报：
      - `[object Array] could not be cloned.`
  - 这和发送消息时的 payload 完全一致：`contextRefs` 是响应式数组，主进程之前根本没收到请求。
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
- 手动验收：
  - 需要验证：
    - 在本地工作区输入一条消息并发送，不再立刻报错

### 2026-03-08 14:02

- 问题/调整：
  - `ask` 模式发出一条消息后，UI 经常仍停留在“运行中/可取消”状态，导致必须先取消后才能继续输入下一轮。
  - 继续排查状态文件后确认，这不是 Python runtime 没有完成，而是桌面端对 `run.completed` 的处理顺序不稳定，旧的 `running` 状态会覆盖终态，面板又完全依赖持久化 `run.state` 判断是否允许继续发送。
- 处理结果：
  - 在 `runtime-manager` 增加运行时事件串行队列，确保 `run.state_changed -> run.completed` 这类事件按收到顺序依次持久化和广播，不再并发写状态。
  - 将“当前 run 的有效状态”抽成 `deriveRunState(...)` helper，优先根据最新事件推导终态，而不是盲信旧的 `run.state`。
  - `DesktopAssistantPanel` 现在会在收到 `run.completed / run.failed / tool.rejected / tool.proposed` 等事件时立即补丁更新当前 run，本轮响应结束后立刻解除“运行中”锁定。
  - 结果上，`ask` 模式现在回到持续多轮会话模型：上一轮完成后，不需要手动取消，直接继续发下一条消息即可。
- 自动测试：
  - `cd soul-desktop && npm test`：`16 passed`
  - `cd soul-desktop && npm run build`：通过
  - `git diff --check`：通过
- 手动验收：
  - 需要验证：
    - `ask` 模式发送一条消息并等待结束后，不用点取消就能继续发送第二条
    - 第二条消息仍进入同一 session，并能正常返回响应
    - `agent` 模式的审批流不受这次状态修复影响
- 结论：
  - 这次修的是 Sprint B 本地会话的状态机问题，不是单纯调按钮显隐。
  - ask 多轮交互现在已经回到正确模型：完成即解锁，而不是“完成了但状态还卡着”。
- 下一步：
  - 继续做手动验收，重点看真实模型下的 ask 多轮连续对话、plan 模式和 agent 审批是否都保持一致状态语义。
    - 发送后能创建 session、写入 user message，并出现 run
    - `ask / plan / agent` 三种模式至少各完成一次启动
- 结论：
  - 这次问题的根因是 Vue 响应式对象跨 Electron IPC 的 structured clone 失败。
  - 修复后，聊天发送链路和同类对象型 IPC 链路都应该稳定很多。
- 下一步：
  - 继续验收真正的运行期行为：消息流、步骤流、审批流，而不是桥接层序列化。

### 2026-03-08 12:46

- 问题/调整：
  - 发送消息时报错：
    - `Error invoking remote method 'desktop:runtime:start-run': ReferenceError: randomUuiD is not defined`
  - 这是会话 / 运行记录持久化链路里的基础错误，不是模型调用失败。
- 处理结果：
  - 修复 `soul-desktop/electron/state.mjs` 缺少 `randomUUID` 导入的问题。
  - 之前该文件在创建：
    - session
    - message
    - run
    - run event
    - artifact
    - action record
    时都直接调用了 `randomUUID()`，但文件头没有从 `node:crypto` 引入。
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `git diff --check`：通过
- 手动验收：
  - 需要验证：
    - 发送消息后不再出现 `randomUUID` / `randomUuiD` 相关报错
    - 首次发送能自动创建 session
    - session 列表、消息列表、运行记录开始出现数据
- 结论：
  - 这是一个明确的实现缺陷，已经修复。
  - 现在发送链路至少不会再卡在本地状态对象的 ID 生成阶段。
- 下一步：
  - 继续验收真正的运行阶段问题，重点看：
    - 模型是否能返回消息流
    - `ask / plan / agent` 的状态机是否正确推进

### 2026-03-08 13:39

- 问题/调整：
  - 发送消息进入新的错误：
    - `Error invoking remote method 'desktop:runtime:start-run': Error: 本地 Runtime 仅支持本地工作区`
  - 排查发现，这不是当前页面真的变成了远程工作区，而是主进程本地状态索引里缺少对应的 workspace 记录时，`startDesktopRun(...)` 会直接失败。
- 处理结果：
  - 发送 run 时，把当前页面已有的 `workspace` 快照一起传给主进程。
  - 主进程启动本地 run 时，如果按 `workspaceId` 读不到本地记录，但 payload 里带了合法的本地 workspace，就会：
    - 用该快照回填/恢复 workspace 记录
    - 再继续启动本地 Runtime
  - 这样即便本地索引暂时缺失，也不会直接把聊天链路打断。
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `git diff --check`：通过
- 手动验收：
  - 需要验证：
    - 在当前打开的本地工作区里再次发送消息，不再出现“仅支持本地工作区”
    - 发送后本地状态文件重新出现对应 workspace 记录
    - session / run 能正常创建
- 结论：
  - 这次问题是“主进程索引缺失导致本地工作区识别失败”，不是会话面板把本地工作区误判成远程工作区。
  - 现在运行链路已经具备 workspace 自恢复能力。
- 下一步：
  - 继续验收真正的 Runtime 行为，确认已经跨过“主进程参数校验 / 本地状态索引缺失”这一层问题。

### 2026-03-08 13:49

- 问题/调整：
  - 用户继续反馈：新建的 Provider / Model / Workspace 仍然会丢失。
  - 这次需要解释清楚“数据是怎么保存的”以及“为什么会丢”。
- 根因结论：
  - 桌面端的状态数据保存在：
    - `desktop-state.json`：workspace、provider/model catalog、session、run、workspace view state
    - `desktop-secrets.bin`：Provider API Key 等 secret
  - 真正导致数据丢失的不是单个表单逻辑，而是状态仓实现本身存在两个缺陷：
    1. `readState()` 里任何异常都会直接把 `desktop-state.json` 重置成空默认值
    2. 状态写入没有串行化，也不是原子写
  - 这意味着：
    - 一个写操作正在覆盖 `desktop-state.json` 时
    - 另一个读操作可能正好读到“半截 JSON / 空文件”
    - `JSON.parse` 失败后，代码会把整份状态直接重置为空
    - 然后下一个 `workspaceView.updateState` 之类的操作再把“空状态 + 少量视图字段”写回去
  - 这和现场数据完全吻合：
    - `workspaceStates` 还在
    - 但 `workspaces / modelProviders / models` 被清空
- 处理结果：
  - 状态写入增加串行队列，避免多个 `mutateState()` 并发覆盖
  - `desktop-state.json` 改成原子写入
  - 新增 `desktop-state.last-good.json` 作为最近一次成功状态备份
  - 读取主状态失败时，优先尝试从 `last-good` 自动恢复，而不是直接清空
  - 如果主状态和备份都不可读，再把坏文件转存到 `diagnostics`，最后才回退到默认状态
  - `desktop-secrets.bin` 也改成原子写，避免另一半状态再次竞态
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
- 结论：
  - 之前数据反复丢失，根因是状态仓读写竞态，不是单个 provider/model 表单没保存。
  - 修复生效后，新创建的数据应该稳定很多；但已经被覆盖掉的 catalog 数据无法凭空恢复，需要重新创建或从后续备份恢复。
- 下一步：
  - 重启 Electron 主进程，让新的状态持久化逻辑真正生效
  - 再重新验证：
    - 新建 Provider / Model
    - 新建或打开本地 Workspace
    - 重载页面 / 重启应用
    - 确认数据仍然存在

### 2026-03-08 14:08

- 问题/调整：
  - `Agent` 模式下出现写文件审批框，但点击“拒绝 / 批准写入”看起来无效。
  - 这不是按钮 DOM 事件失效，而是审批执行仍然依赖 Python daemon 内存里的 `pending_writes`。
- 根因结论：
  - `tool.proposed` 已经被持久化到了状态文件和运行事件里
  - 但真正可执行的写文件 proposal 内容仍然主要存在 daemon 内存
  - 一旦 daemon 退出、主进程重启，或者提议不在当前 daemon 进程里，前端还能看到“待确认”，但点击审批时没有可靠的可执行对象
- 处理结果：
  - 前端审批按钮补了 loading 和显式错误提示
  - `runtime.respondTool(...)` 改成双通道：
    - 优先走 daemon 原链路
    - 如果 daemon 不可用或不认这条 proposal，就自动退回主进程 fallback
  - 主进程 fallback 会直接基于已持久化的 `tool.proposed` 事件完成：
    - `tool.rejected` / `tool.approved`
    - `run.state_changed`
    - `tool.started / tool.completed / tool.failed`
    - `artifact.created`
    - `run.completed / run.failed`
  - `tool.proposed` 事件新增持久化完整 `content`，不再只留 `contentPreview`
- 自动测试：
  - `cd soul-desktop && npm test`：`13 passed`
  - `cd soul-desktop && npm run build`：通过
  - `cd soul-agent && uv run python -m pytest tests/test_desktop_runtime.py -q`：`3 passed`
  - `git diff --check`：通过
- 手动验收：
  - 需要验证：
    - 当前这个已经进入 `tool_pending` 的 Agent 任务，点击“拒绝 / 批准写入”后立即有反馈
    - 批准后目标文件真实落盘，并出现在产物区
    - 拒绝后 run 结束，审批记录变为 `rejected`
- 结论：
  - 这次修复后，审批动作不再依赖单一的 daemon 内存态，主进程具备可恢复执行能力。
- 下一步：
  - 重启 Electron 主进程，让新的审批 fallback 生效，再对当前 `tool_pending` run 做一次真实手动验证。

### 2026-03-08 14:25

- 问题/调整：
  - 拆分本地 runtime 到 `soul-desktop/runtime-python` 后，发送消息报错：
    - `Local runtime daemon exited (unknown)`
- 根因结论：
  - 新 runtime 包入口 `soul_desktop_runtime/__main__.py` 错误地直接调用了异步 `main()`
  - 结果是 Python 进程一启动就退出，并在 stderr 报：
    - `coroutine 'main' was never awaited`
- 处理结果：
  - 修正 `__main__.py`，改为 `asyncio.run(main())`
  - 这样 `uv run --project soul-desktop/runtime-python python -m soul_desktop_runtime` 会正常进入守护循环，不再立即退出
- 自动测试：
  - `cd soul-desktop/runtime-python && uv run --extra dev python -m pytest tests/test_runtime.py -q`：`3 passed`
  - `cd soul-desktop && npm run build`：通过
- 手动验收：
  - 需要验证：
    - 重启 `desktop:dev` 后，发送消息不再出现 `Local runtime daemon exited (unknown)`
    - 本地 ask / plan / agent 能再次正常进入运行态
- 结论：
  - 这是 runtime 新包入口实现错误，已经修复。
- 下一步：
  - 重启桌面端开发进程，让新入口生效，继续验证本地会话发送链路。

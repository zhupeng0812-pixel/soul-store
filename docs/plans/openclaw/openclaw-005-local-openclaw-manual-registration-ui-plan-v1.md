# OpenClaw Local Manual Registration UI Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 补齐 `soul-ui` 对本地手动 OpenClaw 实例的完整前端链路，支持创建、查看 ready 状态、展示 attach/bootstrap 信息，并在聊天页提示阻塞原因。

**Architecture:** 复用现有 `OpenClawCreateView` / `OpenClawDetailView` / `ChatSelectView` / `ChatView`，通过 `source=local_manual` 分支扩展而不是新增一套平行页面。前端仅消费 Core 已提供的 `chat_ready`、`chat_ready_blockers` 与 `register-local` 相关字段，不在 UI 侧重新判断业务状态。

**Tech Stack:** Vue 3、TypeScript、Pinia、Naive UI、Vitest、Vue Test Utils

---

### Task 1: 补测试约束本地手动实例前端行为

**Files:**
- Create: `soul-ui/src/views/openclaw/__tests__/openclawLocalManual.spec.ts`
- Modify: `soul-ui/src/views/chat/__tests__/ChatView.spec.ts`
- Test: `soul-ui/src/views/openclaw/__tests__/openclawLocalManual.spec.ts`
- Test: `soul-ui/src/views/chat/__tests__/ChatView.spec.ts`

**Step 1: Write the failing test**

- 为本地手动模式增加以下断言：
  - blocker code 会被格式化为用户可读中文
  - `local_manual` 创建 payload 不要求 `ecs_id` / `image_id`
  - 聊天页在 `chat_ready=false` 且有 blockers 时显示阻塞提示

**Step 2: Run test to verify it fails**

Run: `cd soul-ui && npm run test -- src/views/openclaw/__tests__/openclawLocalManual.spec.ts src/views/chat/__tests__/ChatView.spec.ts`

Expected: FAIL，因为 helper 和 UI 还不存在对应实现。

**Step 3: Write minimal implementation**

- 提取本地手动实例 helper，集中处理：
  - mode label
  - blocker label
  - attach command / bootstrap 文案
  - create payload 构造
- 在聊天页消费该 helper 输出。

**Step 4: Run test to verify it passes**

Run: `cd soul-ui && npm run test -- src/views/openclaw/__tests__/openclawLocalManual.spec.ts src/views/chat/__tests__/ChatView.spec.ts`

Expected: PASS

### Task 2: 创建页支持 local_manual

**Files:**
- Modify: `soul-ui/src/types/index.ts`
- Modify: `soul-ui/src/api/openclaw.ts`
- Modify: `soul-ui/src/views/openclaw/OpenClawCreateView.vue`
- Test: `soul-ui/src/views/openclaw/__tests__/openclawLocalManual.spec.ts`

**Step 1: Write the failing test**

- 让 helper 测试声明：
  - `source=local_manual` 时 payload 包含 `source` 和 `soul_id`
  - 不包含平台部署专属的 `ecs_id` / `image_id`

**Step 2: Run test to verify it fails**

Run: `cd soul-ui && npm run test -- src/views/openclaw/__tests__/openclawLocalManual.spec.ts`

Expected: FAIL

**Step 3: Write minimal implementation**

- `OpenClawInstanceCreate` 增加 `source`，并将 `ecs_id` 改为可选
- 创建页增加“创建方式”切换：
  - 平台托管
  - 本地手动
- 本地手动模式下：
  - 隐藏 ECS / 镜像 / 部署相关字段
  - 强制要求选择 Soul
  - 创建成功后跳详情页，并展示后续 attach 指引

**Step 4: Run test to verify it passes**

Run: `cd soul-ui && npm run test -- src/views/openclaw/__tests__/openclawLocalManual.spec.ts`

Expected: PASS

### Task 3: 列表页、详情页和聊天页接 ready 状态

**Files:**
- Modify: `soul-ui/src/views/openclaw/OpenClawListView.vue`
- Modify: `soul-ui/src/views/openclaw/OpenClawDetailView.vue`
- Modify: `soul-ui/src/views/chat/ChatSelectView.vue`
- Modify: `soul-ui/src/views/chat/ChatView.vue`
- Test: `soul-ui/src/views/chat/__tests__/ChatView.spec.ts`

**Step 1: Write the failing test**

- 聊天页测试断言 `chat_ready=false` 时出现 blockers 提示

**Step 2: Run test to verify it fails**

Run: `cd soul-ui && npm run test -- src/views/chat/__tests__/ChatView.spec.ts`

Expected: FAIL

**Step 3: Write minimal implementation**

- 列表页显示来源、聊天 ready 状态
- 详情页：
  - 显示来源、平台 OS、`chat_ready`、`chat_ready_blockers`
  - `local_manual` 模式隐藏部署/日志/文件管理等误导入口
  - 展示 attach / sync / bridge bootstrap 信息
- 聊天选择页：
  - 优先展示 `chat_ready=true` 实例
  - 对未 ready 实例显示阻塞原因
- 聊天页：
  - bridge 离线与 chat 未 ready 分开展示
  - 发送输入禁用条件改为 `!chat_ready`

**Step 4: Run test to verify it passes**

Run: `cd soul-ui && npm run test -- src/views/chat/__tests__/ChatView.spec.ts`

Expected: PASS

### Task 4: 验证与本地 smoke

**Files:**
- Verify only

**Step 1: Run targeted frontend tests**

Run: `cd soul-ui && npm run test -- src/views/openclaw/__tests__/openclawLocalManual.spec.ts src/views/chat/__tests__/ChatView.spec.ts`

Expected: PASS

**Step 2: Run broader frontend verification**

Run: `cd soul-ui && npm run test -- src/router/__tests__/index.spec.ts`

Run: `cd soul-ui && npm run build`

Expected: PASS

**Step 3: Run local end-to-end smoke**

- 用本地 Core 创建一个 `local_manual` 实例
- 在 `soul-ui` 中确认详情页能看到 attach / blocker / ready 状态
- 使用本地 `soul-agent attach` + `sync --daemon`
- 确认 bridge 连接后 UI 中 `chat_ready=true`
- 从 `/chat/:instanceId` 发送一条消息并收到回复

**Step 4: Summarize**

- 输出本轮 `soul-ui` 实际改动
- 输出验证命令与结果
- 明确 residual risk

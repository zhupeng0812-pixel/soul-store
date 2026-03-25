# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260325-001
- 任务标题：Soul Desktop 远程工作区统一缓存与静默校验
- 负责人：Codex
- 创建日期：2026-03-25

## 2. 背景与目标
### 2.1 背景
- 远程工作区当前已经零散存在多层缓存：会话消息、本地 sessions/messages 持久化、工作区树内存缓存、文件树运行期状态。
- 这些缓存没有统一的 freshness/dirty 语义，导致切换会话时经常先清空 UI，再依赖远端响应，出现“会话未载入”。
- 工作区会话树与文件树也缺少统一的 local-first 策略，刷新时会出现不必要的抖动和重渲染。

### 2.2 目标
- 目标1：建立 `desktop-021` 的统一缓存架构，并冻结 local-first + silent revalidate 的设计边界。
- 目标2：优先完成远程会话消息链路的 local-first 改造，切会话时先显示本地缓存，再静默校验远端。
- 目标3：为后续工作区树与文件树缓存统一铺好 state 元数据结构和 freshness 标记。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 建立统一缓存任务与阶段计划
- Electron `state` 增加远程会话缓存元数据
- `cloud-manager` 写入/维护远程会话 freshness 信息
- `DesktopRemoteAssistantPanel` 切会话改造成 local-first + silent revalidate

### 3.2 非目标（Out of Scope）
- 本轮不直接改造工作区-会话树 local-first
- 本轮不直接改造文件树目录缓存
- 不引入离线模式
- 不修改后端聊天 API 契约

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 优先复用现有 `state.sessions` / `state.messages`
  - 不重复造第三套长期缓存
  - 远端无变化时不应重刷当前会话 UI

## 5. 影响面分析
- `docs/plans/desktop/desktop-021-remote-workspace-cache-unified-design-v1.md`
- `.codex/specflow/tasks/T20260325-001-desktop-remote-workspace-cache-unified/*`
- `.codex/specflow/ACTIVE_TASK`
- `.codex/specflow/index.md`
- `soul-desktop/electron/state-model.mjs`
- `soul-desktop/electron/state.mjs`
- `soul-desktop/electron/cloud-manager.mjs`
- `soul-desktop/src/desktop/types.ts`
- `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
- `soul-desktop/tests/*remote chat cache related*`

## 6. 验收标准（Definition of Done）
- [ ] 已建立独立任务并同步 ACTIVE_TASK / index
- [ ] Electron state 已支持远程会话缓存元数据
- [ ] 远程会话切换时优先显示本地缓存，不再默认先清空等待远端
- [ ] 远端会话 summary 无变化时，不再重复拉取消息并重刷 UI
- [ ] 补齐测试，至少覆盖 local-first 恢复和静默校验跳过重拉

## 7. 风险与缓解
- 风险：会话 summary fingerprint 设计不当，导致误判无变化
- 缓解：V1 先使用 `model/messageCount/lastMessageAt/totalTokens/title` 组合，保守地倾向于“有变化才刷新”
- 风险：切会话逻辑复杂，容易影响流式回复链路
- 缓解：优先保持现有 `pending remote refresh` 语义，并在测试里覆盖“切回正在回复中的会话”

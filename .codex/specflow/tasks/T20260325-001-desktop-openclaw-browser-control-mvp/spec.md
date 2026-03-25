# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260325-001
- 任务标题：Soul Desktop OpenClaw 控制内置浏览器打开页面 MVP
- 负责人：Codex
- 创建日期：2026-03-25

## 2. 背景与目标
### 2.1 背景
- Desktop 已内置浏览器能力，但 OpenClaw 还无法驱动它打开页面。
- 仅靠一次性会话提示不稳定，长对话后可能因上下文压缩丢失能力认知。
- 需要先建立最小闭环：让 OpenClaw 能稳定知道当前客户端支持 `browser.open`，并通过受控动作提议驱动工作区内置浏览器打开页面。

### 2.2 目标
- 目标1：把 `desktop-022` 设计正式落到 SpecFlow 任务。
- 目标2：在远程对话发送链路中引入 `desktop-only virtual skill + per-turn capability injection`。
- 目标3：为后续 assistant 动作卡和浏览器打开执行事件建立类型与协议基础。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- `desktop-022` 任务初始化与索引同步
- `client_capabilities` 与 `desktop_browser_open` 虚拟 skill 的每轮注入
- chat schema / bridge payload / desktop 类型扩展
- 最小静态或单元测试

### 3.2 非目标（Out of Scope）
- 不在本步骤实现浏览器动作卡 UI
- 不在本步骤实现自动打开页面
- 不做 `browser.click / browser.type / browser.capture`
- 不引入普通 workspace skill

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 只允许 Desktop 客户端注入该能力
  - 不污染 Web / CLI / 普通 OpenClaw runtime skill 列表
  - MVP 仅开放 `browser.open`

## 5. 影响面分析
- `docs/plans/desktop/desktop-022-openclaw-browser-control-mvp-design-v1.md`
- `.codex/specflow/tasks/T20260325-001-desktop-openclaw-browser-control-mvp/*`
- `.codex/specflow/ACTIVE_TASK`
- `.codex/specflow/index.md`
- `docs/desktop/modules/runtime-chat-and-skills.md`
- `soul-desktop/src/desktop/types.ts`
- `soul-desktop/src/desktop/api/desktop.ts`
- `soul-desktop/electron/cloud-manager.mjs`
- `soulstore-core/app/schemas/chat.py`
- `soulstore-core/app/api/chat.py`

## 6. 验收标准（Definition of Done）
- [ ] 已建立独立任务并同步索引
- [ ] Desktop 发送消息时能携带 `client_capabilities`
- [ ] `desktop_browser_open` 以 desktop-only virtual skill 形式进入每轮请求
- [ ] Core 能接收并持久化这组 metadata，不破坏现有聊天发送链路
- [ ] 已有最小测试覆盖并更新 progress / meta

## 7. 风险与缓解
- 风险：把 Desktop 专有能力暴露成普通 runtime skill，污染其他客户端
- 缓解：仅走 per-turn capability injection，不写入实例技能系统
- 风险：metadata 注入破坏现有 chat schema
- 缓解：先以可选字段扩展，保持向后兼容

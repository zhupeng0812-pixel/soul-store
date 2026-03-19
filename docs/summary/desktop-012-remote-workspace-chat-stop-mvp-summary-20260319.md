---
id: desktop-012
title: Soul Desktop Remote Workspace Chat Stop MVP Summary
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-19
updated: 2026-03-19
related_docs:
  - docs/plans/desktop/desktop-012-remote-workspace-top-nav-and-session-tree-plan-v1.md
  - soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue
  - soul-desktop/tests/remote-chat-composer.test.mjs
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# desktop-012 远程对话停止 MVP 增量总结

## 本次增量

1. 远程工作区对话输入框改为 `textarea`，支持多行输入，保留单行起始高度与受控自动增高。
2. 远程对话主按钮新增双态行为：
   - 空闲时显示 `发送`
   - 远程回复进行中时切换为 `停止`
3. 点击 `停止` 后，Desktop 会向当前远程会话发送 `/stop`，用于请求 OpenClaw 中断当前运行。
4. `/stop` 请求被后端接受后，前端立即结束 `等待回复 / 停止中` 状态，并刷新当前会话消息与会话列表，避免按钮长时间卡在 loading。

## 实现边界

1. 本轮是最短链路 MVP，只修改 `soul-desktop` Renderer，不扩展 `soulstore-core` 的 chat cancel API。
2. 当前停止能力依赖 OpenClaw 已支持的 slash 命令 `/stop`，不是平台级硬取消。
3. 现有远程流式通道 `stopChatStream` 仍然只负责断开 SSE，不代表实例侧执行一定终止。

## 用户体验变化

1. 用户执行长时间命令时，不再只能被动等待，可直接在原发送按钮位置发起停止。
2. 停止动作不清空输入框草稿，也不重置当前会话。
3. 停止成功后的反馈从“卡住等待远端补消息”改为“本地立即收口 + 后台继续同步最终状态”。

## 已验证项

1. `remote assistant composer uses a textarea with bounded autosize`
2. `remote assistant primary action switches to stop while awaiting reply`
3. `cd /mnt/d/code/soul-store/soul-desktop && npx vue-tsc -b`

## 当前遗留

1. `/stop` 仍然作为普通聊天命令发送，停止生效时间取决于 OpenClaw 当前会话对 slash 指令的处理延迟。
2. 如需进一步降低停止延迟，下一步应升级为正式 `chat.abort` 链路，而不是继续强化 `/stop` 文本命令。

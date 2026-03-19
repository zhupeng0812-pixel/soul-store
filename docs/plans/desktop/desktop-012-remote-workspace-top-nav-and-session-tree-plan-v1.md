---
id: desktop-012
title: Soul Desktop Remote Workspace Top Navigation And Session Tree Plan V1
type: plan
status: in-progress
track: desktop
owner: codex
created: 2026-03-18
updated: 2026-03-19
related_docs:
  - docs/desktop/work-items.md
  - docs/desktop/mainline.md
  - docs/desktop/modules/workbench-and-workspace.md
  - docs/summary/desktop-012-remote-workspace-chat-stop-mvp-summary-20260319.md
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop 远程工作区顶部导航与会话树计划 V1

## 目标

在不重做当前工作区主内容区的前提下，先完成远程工作区入口层重构：

1. 全局一级导航从左侧竖栏改为顶部横向导航，为主内容区释放横向空间。
2. 远程工作区内部新增 Codex 风格左树，一级为工作区，二级为当前工作区下的会话。
3. 当前工作区标题栏右侧新增 `Cron / 技能 / Runtime` 入口，并全部绑定当前远程实例。
4. 现有协作、文件、split 和 runtime 主体交互保持不变，不在本轮重构。

## 约束

1. 只覆盖远程工作区，本地工作区暂不跟进。
2. 不删除现有 `DesktopWorkspaceWorkbenchView` 的主内容结构。
3. 旧的全局 `Cron` / `skills` 路由先保留兼容，不再作为主入口。
4. `Runtime` 即环境模块，不再引入单独的 `Environment` 页面。

## 模块拆分

### 1. 顶部全局导航

1. 新增顶部横向导航组件，保留 `首页 / 工作区 / 设置` 三个一级入口。
2. 原左侧全局导航退出主布局，不再占用主工作区横向空间。
3. 标题栏动作区改为支持“中间主动作 + 右侧实例入口”并存。

### 2. 远程工作区左树

1. 在远程工作区 shell 内部新增左树，而不是继续使用全局导航承担工作区切换。
2. 一级节点来自已打开的远程工作区列表。
3. 二级节点来自远程会话列表，并支持：
   - 切换会话
   - 新会话
   - 重命名会话
   - 删除会话
4. 原 `DesktopRemoteAssistantPanel` 中的会话选择职责外提，消息面板保留。

### 3. 当前工作区实例入口

1. 为当前远程工作区新增子页面：
   - `/desktop/workspaces/:workspaceId/cron`
   - `/desktop/workspaces/:workspaceId/skills`
   - `/desktop/workspaces/:workspaceId/runtime`
2. 标题栏右侧入口只基于当前工作区 `remoteInstanceId` 跳转，不再要求用户重复选实例。
3. `Cron` 与 `技能` 页面支持 workspace mode，进入该模式后隐藏页面内部实例选择器。

## 实施顺序

1. 先改 `DesktopLayout` 和标题栏动作布局，切到顶部横向导航。
2. 再改 `DesktopWorkspaceView`，把远程工作区左树放到工作区 shell 内。
3. 然后把远程会话列表从 `DesktopRemoteAssistantPanel` 中外提到左树。
4. 最后补工作区级 `Cron / 技能 / Runtime` 路由和标题栏右侧入口。

## 验收口径

1. 登录后桌面端不再显示左侧全局竖导航。
2. 进入任一远程工作区后，左侧能看到“工作区 -> 会话”树，并能直接切换会话。
3. 在远程工作区标题栏右侧可直接进入 `Cron / 技能 / Runtime`。
4. `Cron / 技能` 在工作区模式下不再要求重复选择实例。
5. 现有协作、文件、split、runtime 页面主体布局和核心行为不回归。

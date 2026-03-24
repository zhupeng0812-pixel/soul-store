---
id: desktop-019
title: Soul Desktop Remote File Concurrency Protection Requirement
type: requirement
status: draft
track: desktop
owner: codex
created: 2026-03-22
updated: 2026-03-22
related_docs:
  - docs/desktop/work-items.md
  - docs/desktop/mainline.md
  - docs/desktop/modules/workbench-and-workspace.md
  - docs/summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md
  - docs/pmm/onlyoffice-agent-collaboration-evaluation-20260322.md
  - docs/pmm/ai-human-collaboration-platform-plan-20260318.md
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/electron/cloud-manager.mjs
  - soulstore-core/app/api/openclaw_files.py
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop 远程文件并发写保护需求

> 文档角色：把“用户 / OpenClaw / 未来多人或多 AI 同时修改远程文件”的问题，收敛成正式可开发需求。
> 适用范围：`soul-desktop`、`soulstore-core`、远程工作区文件链路。

## 1. 背景

`Soul Desktop` 当前已经进入“远程工作区作为主工作面”的阶段，文件模块不再只是静态浏览器，而是同时承载：

1. 用户直接编辑远程文本文件
2. OpenClaw / agent 生成或修改文件
3. ONLYOFFICE 在线编辑 Office 文档
4. 未来多人、多 AI 共同围绕同一任务和同一文件协作

但当前普通远程文本文件的读写模型仍然是：

1. 读取远程文件内容
2. 在 Desktop 本地形成草稿
3. 保存时直接覆盖远端文件

这意味着：

1. 用户与 OpenClaw 同时修改同一文件时，后保存的一方会覆盖前者
2. 用户切换文件、重命名文件、打开 HTML 预览、切换工作区时触发的静默保存，也可能在用户无感知的情况下覆盖远端最新内容
3. 如果未来引入多人或多 AI 协作，这条链路无法作为稳定底座继续扩展

根据已有调研：

1. [desktop-018](../../summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md) 结论明确指出，当前最紧急的问题不是“实时协同算法”，而是“并发写保护”
2. [ONLYOFFICE agent 协作评估](../../pmm/onlyoffice-agent-collaboration-evaluation-20260322.md) 指出，ONLYOFFICE 可以继续承担 Office 协作底座，但普通文本文件仍需要平台自建并发控制与冲突处理
3. [AI + 人类协作平台计划](../../pmm/ai-human-collaboration-platform-plan-20260318.md) 将平台下一阶段主线定义为“AI 进入团队协作流程”，这要求文件链路至少具备最基础的可检测冲突能力

因此，需要先为 **远程文本文件** 建立一套最小但可靠的并发写保护机制。

## 2. 问题定义

### 2.1 当前问题

当前远程文本文件存在以下核心缺陷：

1. **保存无版本前提**
   - Desktop 保存远程文本文件时没有提交 `etag / revision / versionToken / if-match`
   - Core 也不会校验“当前保存是否基于最新版本”

2. **静默覆盖不可见**
   - 用户在界面上看到的是“保存成功”
   - 但并不知道期间远端文件是否已被 OpenClaw 或其他协作者修改

3. **冲突没有产品化处理**
   - 当前没有冲突提示、差异展示、覆盖保存、重新加载、另存副本这类交互

4. **协作对象不止人类**
   - 这里的“并发修改者”不仅包括另一个用户，还包括：
     - OpenClaw
     - 其他 agent
     - ONLYOFFICE callback
     - 未来可能的自动化任务

### 2.2 如果不处理的后果

1. 会持续出现“用户文件被 AI 覆盖”或“AI 修改被用户静默覆盖”的数据损失
2. 会阻断未来多人协作与多 AI 协作能力
3. 会让后续 `Yjs / CRDT` 等真正协同底座缺少落地前置条件

## 3. 目标

### 3.1 P0 目标

先让远程文本文件从“静默覆盖”升级为“可检测冲突、可选择处理”。

必须做到：

1. 打开远程文本文件时，Desktop 能拿到该文件的版本令牌
2. 保存远程文本文件时，Desktop 提交保存基线版本
3. Core 在写入前检测远端版本是否变化
4. 如果版本一致则保存
5. 如果版本不一致则拒绝写入并返回冲突
6. Desktop 对冲突给出明确交互，而不是只显示笼统错误

### 3.2 阶段目标

1. **Phase 1**
   - 远程文本文件版本保护与 `409 conflict`
2. **Phase 2**
   - 冲突 UI、差异展示、覆盖保存、另存副本
3. **Phase 3**
   - 文本文件三方 merge
4. **Phase 4**
   - 为 `Yjs + CodeMirror` 协同底座预留接口和状态模型

## 4. 范围

### 4.1 P0 范围

本轮仅覆盖 **远程文本文件**：

1. `md`
2. `txt`
3. `js / ts / jsx / tsx`
4. `py`
5. `html / css / xml`
6. `json / yaml / toml / ini / sh / sql / java / go / rust`
7. 其他当前被识别为 `text-like` 的远程文件

本轮覆盖场景：

1. 用户在文件页编辑并保存
2. 用户在协作页文件面板编辑并保存
3. 用户切文件前触发静默保存
4. 用户切工作区、切会话、重命名前触发的静默保存

### 4.2 非目标

本轮明确不做：

1. ONLYOFFICE 文档实时协同改造
2. Office 文档评论、修订历史、多人 presence
3. 二进制文件 merge
4. 多人实时协同编辑
5. `Yjs / CRDT` 正式引入
6. 远程文件锁定机制
7. 本地工作区文件的同等并发保护

## 5. 用户与协作对象

### 5.1 人类用户

1. 在 Desktop 中直接修改远程文本文件
2. 期望保存安全、不丢内容
3. 冲突发生时希望知道“谁改了”和“我该怎么处理”

### 5.2 OpenClaw / Agent

1. 可能通过任务执行、代码生成、文档生成等方式修改同一文件
2. 当前通常不感知用户本地草稿状态

### 5.3 未来协作者

1. 其他团队成员
2. 其他 AI
3. 自动化任务或后台处理器

本轮需求要先为这些协作对象的并发存在建立统一底座。

## 6. 核心需求

### 6.1 文件读取必须返回版本令牌

读取远程文本文件时，Core 必须在内容之外额外返回：

1. `versionToken`
2. `updatedAt`
3. 可选的 `size`
4. 可选的 `hash`

要求：

1. `versionToken` 必须能代表“此文件在本次读取时的远端状态”
2. `versionToken` 必须在文件内容变化时发生变化
3. `versionToken` 不要求对用户可读，但必须稳定用于保存前置校验

### 6.2 保存必须携带基线版本

Desktop 保存文本文件时，必须提交：

1. `content`
2. `baseVersionToken`

要求：

1. 普通保存与静默保存都必须走同一套并发校验
2. 不允许静默保存绕过版本校验

### 6.3 Core 必须执行乐观并发控制

Core 在写文件前必须：

1. 读取远端当前文件版本
2. 与 `baseVersionToken` 比较
3. 若一致则允许保存
4. 若不一致则拒绝写入，并返回明确冲突响应

要求：

1. 返回状态码使用 `409 conflict`
2. 返回体必须包含：
   - 冲突类型
   - 当前远端版本令牌
   - 可用于 UI 展示的远端更新时间
   - 可选的最新内容或后续拉取标识

### 6.4 Desktop 必须区分“普通失败”和“冲突失败”

当保存失败时，Desktop 不得只显示统一错误。

至少要区分：

1. 网络失败
2. 权限失败
3. 文件不存在
4. 并发冲突

对并发冲突，必须展示专门的冲突处理入口。

### 6.5 Desktop 必须提供冲突处理动作

P0 至少要有以下动作：

1. `重新加载远端版本`
2. `覆盖保存`
3. `另存为副本`

建议允许后续补：

1. `查看差异`
2. `尝试合并`

### 6.6 覆盖保存必须是显式动作

当发生冲突时：

1. 不允许系统自动覆盖远端
2. 用户必须明确点击“覆盖保存”后，才允许写入

### 6.7 另存为副本必须是可用兜底

当用户不想覆盖远端版本时，系统应支持：

1. 将当前本地草稿另存为副本
2. 副本默认建议新文件名，例如：
   - `foo.conflict-20260322-1030.md`
   - `foo.local-copy.md`

### 6.8 冲突后的本地草稿必须保留

无论冲突如何处理：

1. 当前本地编辑内容不能直接丢失
2. 重新加载远端版本前，必须给用户可恢复或可另存的机会

## 7. 产品交互要求

### 7.1 冲突提示位置

优先放在当前编辑面板内，而不是只依赖全局 toast。

建议：

1. 在预览/编辑区顶部显示冲突警示条
2. 在保存按钮附近给出状态提示

### 7.2 冲突文案要求

文案必须回答三个问题：

1. 发生了什么
2. 为什么不能直接保存
3. 接下来用户能做什么

不接受只显示：

1. `保存失败`
2. `请求被拒绝`
3. `409 conflict`

### 7.3 静默保存场景的用户体验

切文件或切工作区触发静默保存时，如果发生冲突：

1. 不能直接悄悄失败
2. 也不能无提示地继续跳转导致草稿丢失

必须：

1. 中断当前跳转
2. 显示冲突处理 UI
3. 由用户决定下一步

## 8. 技术要求

### 8.1 Core

Core 需要：

1. 扩展远程文件读取响应结构
2. 扩展远程文件写入请求结构
3. 在写入前通过远程 stat / 内容摘要计算当前版本
4. 返回标准化冲突响应

### 8.2 Desktop Renderer

Desktop 需要：

1. 在打开文件时缓存 `baseVersionToken`
2. 保存成功后刷新本地基线版本
3. 保存失败时更新冲突状态
4. 在冲突解决前阻止继续静默覆盖

### 8.3 类型与状态模型

Desktop 文件内容对象建议扩展：

1. `versionToken`
2. `remoteUpdatedAt`
3. `conflictState`

建议引入显式保存状态：

1. `idle`
2. `saving`
3. `conflict`
4. `save-error`

## 9. 文件类型策略

### 9.1 文本文件

策略：

1. 乐观并发控制
2. 冲突时不自动覆盖
3. 后续支持 diff / merge

### 9.2 Office 文件

本轮不纳入统一并发保护实现，但需要保证：

1. 不与文本文件并发模型冲突
2. 后续可与 ONLYOFFICE 的版本/回调机制衔接

### 9.3 二进制文件

本轮不做 merge，只保留后续进入“版本冲突 + 覆盖确认”的演进空间。

## 10. 验收标准

### 10.1 功能验收

1. 打开远程文本文件时，可获得文件版本令牌
2. 保存远程文本文件时，Core 会校验基线版本
3. 当 OpenClaw 或其他来源已修改同一文件时，保存返回冲突而不是静默覆盖
4. Desktop 能明确显示冲突状态
5. Desktop 至少支持：
   - 重新加载远端版本
   - 覆盖保存
   - 另存为副本
6. 静默保存场景发生冲突时，不丢失当前草稿

### 10.2 回归验收

1. 现有普通文本编辑保存不回归
2. HTML 预览、文件重命名、切文件等依赖静默保存的路径不回归
3. ONLYOFFICE 在线编辑链路不被本轮破坏

### 10.3 验证方式

至少覆盖：

1. Core API 测试
2. Electron / cloud manager 读写链路测试
3. Renderer 冲突 UI 与静默保存中断测试

## 11. 风险与边界

### 11.1 风险

1. 远端文件系统如果无法稳定提供 `mtime`，版本令牌需要加内容摘要，可能增加读写成本
2. 静默保存路径很多，若接入不统一，容易出现部分入口绕过并发校验
3. 如果 OpenClaw 继续大量直接写文件系统，冲突会更频繁暴露，需同步优化文案与体验

### 11.2 边界判断

本需求的目标不是一步到位做“实时协同”。

本需求只解决：

1. 并发写可检测
2. 冲突不再静默覆盖
3. 用户有明确处理动作

## 12. 下一阶段建议

本需求完成后，下一步再进入：

1. 文本文件 diff / merge
2. 三方合并
3. Presence / 谁在编辑
4. `Yjs + CodeMirror`
5. 多 AI / 多人实时协同

换句话说：

> `desktop-019` 应被视为协同能力的前置底座，而不是最终协同方案本身。

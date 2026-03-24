# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260324-001
- 任务标题：Soul Desktop 文件树拖拽移动重构
- 负责人：Codex
- 创建日期：2026-03-24

## 2. 背景与目标
### 2.1 背景
- Desktop 文件树已经做过一版拖拽移动，但体验不稳定。
- 当前方案把拖拽执行、树刷新和状态同步耦合在树组件内部，导致当前文件、tabs、预览区和树的状态容易分叉。
- 远程工作区是主路径，拖拽移动如果继续不稳定，会直接影响文件模块可信度。

### 2.2 目标
- 目标1：冻结远程文件树拖拽移动的重构方案，明确旧方案失败原因。
- 目标2：定义统一的 move pipeline，让拖拽和右键移动共享同一条 mutation 链路。
- 目标3：明确远程优先、父层统一处理、树组件只上报意图的设计边界。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 远程文件树拖拽移动失败原因分析
- 新拖拽交互和状态架构设计
- 独立 SpecFlow 任务初始化

### 3.2 非目标（Out of Scope）
- 不直接实现拖拽重构代码
- 不改本地文件树实现
- 不调整并发写保护任务 `desktop-019`
- 不引入批量移动或排序语义

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 以远程文件树为优先目标
  - 不沿用树组件内部直接执行 move 的旧架构
  - 不把拖拽和文件排序混在一起

## 5. 影响面分析
- `docs/plans/desktop/desktop-020-file-tree-drag-move-refactor-design-v1.md`
- `.codex/specflow/tasks/T20260324-001-desktop-file-tree-drag-move-refactor/*`
- `.codex/specflow/ACTIVE_TASK`
- `.codex/specflow/index.md`
- `docs/desktop/work-items.md`
- `docs/desktop/mainline.md`
- `docs/desktop/modules/workbench-and-workspace.md`
- `docs/desktop/README.md`

## 6. 验收标准（Definition of Done）
- [ ] 有正式设计文档，明确旧方案失败原因
- [ ] 设计文档明确 Tree / 父层 / API 三层职责
- [ ] 设计文档明确拖拽交互模型、drop 语义、状态同步策略
- [ ] 已建立独立任务并写入 spec / plan / progress / acceptance / meta
- [ ] 索引与 ACTIVE_TASK 同步

## 7. 风险与缓解
- 风险：与当前 `desktop-019` 任务并行时造成 active task 混乱
- 缓解：本次仅切换任务索引，不改 `desktop-019` 内容
- 风险：设计过大，后续实现跨度过长
- 缓解：在 plan 中拆成可独立执行的 4 个 step


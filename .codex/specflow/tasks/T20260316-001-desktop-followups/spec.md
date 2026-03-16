# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260316-001
- 任务标题：Soul Desktop 对话框能力补齐、流式输出修复与 macOS 打包问题收敛
- 负责人：Codex
- 创建日期：2026-03-16

## 2. 背景与目标
### 2.1 背景
- 当前 Desktop 已进入连续联调和打包阶段，但仍存在几个跨模块遗留项，没有统一收敛到任务仓库。
- 用户希望先把这些后续工作作为 Desktop 待办固定下来，便于按优先级逐项推进，而不是散落在对话里。

### 2.2 目标
- 目标1：补齐 `soul-ui` 已有的新对话框能力到 `soul-desktop`。
- 目标2：解决“大龙虾”信息在 Desktop 中无法稳定流式输出的问题。
- 目标3：定位并修复 Desktop 的 macOS 打包问题。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 在 SpecFlow 中正式登记这 3 项 Desktop 后续待办。
- 为后续开发补齐分步计划、边界和验收口径。

### 3.2 非目标（Out of Scope）
- 本轮不直接实现上述 3 项功能或修复。
- 不调整现有已完成任务的 spec / plan / acceptance 内容。
- 不变更 `ACTIVE_TASK` 指向。

## 4. 待办清单
1. Copy `soul-ui` 对话框新功能到 Desktop。
2. 解决“大龙虾”信息流式输出问题。
3. 解决 macOS 打包问题。

## 5. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：默认禁止，除非执行到具体步骤且明确确认为必要条件
- 其他约束：
  - 对话框能力迁移需以现有 `soul-ui` 实现为基线，不做额外功能扩散。
  - 流式输出问题需要先还原链路，再决定是在 renderer、Electron bridge 还是 runtime 层修复。
  - macOS 打包问题必须区分“构建失败”“签名失败”“产物不可运行”三类，不允许模糊表述。

## 6. 影响面分析
- `soul-desktop/src/desktop/components/*`
- `soul-desktop/src/desktop/views/*`
- `soul-desktop/electron/*`
- `soul-desktop/scripts/*`
- 必要时参考 `soul-ui/src/components/*`

## 7. 验收标准（Definition of Done）
- [ ] 3 项待办均已登记到 SpecFlow 任务仓库。
- [ ] 每项待办都有明确 step 和验证口径。
- [ ] 后续开始开发时，可直接按 `plan.md` 顺序执行，不需要重新整理需求。

## 8. 风险与缓解
- 风险：3 项问题分别涉及 UI、消息链路和打包链路，跨度较大。
- 缓解：先按 step 拆分，逐项推进，不在一个 step 内混做多条主线。
- 风险：对“对话框新功能”和“大龙虾流式输出”当前定义可能不够具体。
- 缓解：开始对应 step 前，先以现有代码和复现现象补齐最小问题边界。

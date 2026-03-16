# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260314-004
- 任务标题：Soul Desktop OpenClaw 环境配置中心需求与设计收敛
- 负责人：Codex
- 创建日期：2026-03-14

## 2. 背景与目标
### 2.1 背景
- Desktop 用户在安装 OpenClaw skill 时，频繁遇到 `go`、`brew`、`pnpm`、`python` 等依赖缺失问题。
- 当前实例运行在 Docker 环境，容器内默认没有 sudo，agent 无法自行完成环境安装。
- 现有产品缺少统一的环境总览、依赖预检、受控安装任务和日志反馈能力。

### 2.2 目标
- 目标1：把“skill 安装失败”问题收敛成清晰的环境配置需求，并落成正式需求文档。
- 目标2：在不破坏 Core 原有功能的前提下，给出一份可直接指导增量实现的详细设计。
- 目标3：在 SpecFlow 中建立该任务的规范文档，为后续开发计划和实现留出稳定基线。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 输出 `desktop-006` 需求文档。
- 输出 `desktop-006` 设计文档。
- 创建本任务的 `.codex/specflow` 文档与索引记录。

### 3.2 非目标（Out of Scope）
- 本轮不直接实现 Core 或 Desktop 代码。
- 本轮不新增测试、接口和页面。
- 本轮不调整现有 skill 安装链路实现。

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 设计必须明确“只做增量，不破坏 Core 原有功能”。
  - 文档必须覆盖设置页主入口、技能中心联动和受控安装任务模型。
  - 不能把 sudo 直接暴露给 agent 或用户任意命令输入。

## 5. 影响面分析
- 文档目录：
  - `docs/requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md`
  - `docs/plans/desktop/desktop-006-openclaw-environment-configuration-center-design-v1.md`
- SpecFlow：
  - `.codex/specflow/tasks/T20260314-004-environment-config-center/*`
  - `.codex/specflow/index.md`
  - `.codex/specflow/ACTIVE_TASK`

## 6. 验收标准（Definition of Done）
- [ ] 需求文档落库
- [ ] 设计文档落库
- [ ] 设计中明确 Core 增量接口边界
- [ ] 设计中明确 Desktop 主入口与技能中心联动
- [ ] SpecFlow 任务已建立并切为当前活动任务

## 7. 风险与缓解
- 风险：若文档只描述界面，后续开发仍会在接口边界上反复返工。
  - 缓解：设计文档必须明确 Core 新增 API、任务模型和 recipe 白名单边界。
- 风险：若把 `brew` 当成默认主路径，会把 Linux Docker 环境带偏。
  - 缓解：在需求和设计中明确 `brew` 仅为兼容线索，不是默认方案。

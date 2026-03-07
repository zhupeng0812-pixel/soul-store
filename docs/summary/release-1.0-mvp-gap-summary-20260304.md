# SoulStore Phase 7–9 总结与 Phase 10 (MVP 1.0) 规划

> **日期**：2026-03-04
> **版本**：v2.0
> **范围**：Phase 7–9 阶段回顾 + 当前系统能力全景 + Phase 10 MVP 1.0 发版规划（面向 100 名内测用户）
> **前置**：[Phase 1–6 总结](./release-1.0-foundation-summary-20260303.md)

---

## 一、Phase 7–9 阶段回顾

### Phase 7：技能管理与核心功能完善（已完成）

**主题**：从"能跑通"到"可交付"

**5 个 Sprint，19 个需求（F7-01 ~ F7-19），全部完成。**

| Sprint | 范围 | 关键交付 |
|--------|------|---------|
| Sprint 1 | UI/UX 打磨 | 响应式布局、路由懒加载、全局错误 Toast、Dashboard 数据看板 |
| Sprint 2 | 聊天多模态 | 图片上传/显示/Lightbox 放大、文件发送/下载、聊天记录导出（JSON/MD） |
| Sprint 3 | 技能管理 | Skill CRUD + SKILL.md 兼容 OpenClaw 格式、审核流程（draft→pending→approved→rejected）、安装/卸载/启禁、依赖校验（bins/env/os）、sidecar 同步到 workspace/skills/ |
| Sprint 4 | 运营可观测 | Token 用量统计（用户/实例/模型维度汇总 + 模型拆分）、ECS 基础资源监控（SSH 采集 CPU/内存/磁盘 + 30s 缓存） |
| Sprint 5 | 权限 + 上线 | 路由鉴权（adminOnly 守卫）、ECS 访问收紧为 admin、Token 集成到 Bridge 事件流、TypeScript 0 错误、生产构建通过 |

**技术指标**：
- 测试：124 项（前端 50 + 后端 74），通过率 100%
- 数据库迁移：001–011（新增 skills、instance_skills、token_usages 表）
- 新增后端 API：14 个路由模块
- 新增前端页面/组件：16 个
- 生产构建产物：~806 KB gzip（vendor-ui 391KB + vendor-md 322KB + vendor-http 15KB + 业务 78KB）

---

### Phase 8：聊天体验升级（已完成）

**主题**：从"基本能聊"到"好用的聊天"

**14 个需求（C1–C14）+ 附加优化，全部完成。**

| 优先级 | 需求 | 说明 |
|--------|------|------|
| P0 | SSE 断线自动重连 | 指数退避 1s→16s，最多 5 次，UI 显示"重连中…" |
| P0 | 消息历史分页加载 | 滚动到顶部触发，PAGE_SIZE=50 |
| P0 | 会话标题显示 | 首条消息前 60 字作为标题，后端 sessions 接口返回 `first_message` |
| P1 | 发送后自动聚焦 | 发送成功 / 新建会话后 focus 输入框 |
| P1 | 代码块复制按钮 | `<pre>` 块 hover 显示复制按钮，click 提示"已复制" |
| P1 | 图片 Lightbox | 缩略图点击放大，遮罩 + 居中大图 + 下载按钮 |
| P1 | 会话列表同步 | SSE 消息和 send 同步更新 session count/time |
| P1 | scrollToBottom 节流 | 80ms 节流，streaming 不再每 token 强制滚动 |
| P2 | SSE 去重 + 双触发修复 | onMessage 末条去重 + initialLoaded 标志 |
| P2 | 附件并行上传 | 文件/拖拽/粘贴均 Promise.all 并行 |
| P1 | 消息发送失败重试 | 气泡标红 + 重试按钮 |
| P1 | 用户消息 Markdown 渲染 | 自动检测 Markdown 语法并渲染 |
| P1 | 会话删除 | 侧边栏 hover + 确认弹窗 + 后端 DELETE 软删除 |
| P1 | 会话标题编辑 | 行内编辑 + 后端 PATCH 更新 |

**技术指标**：
- 数据库迁移：012（chat_sessions 表）
- 前端测试：53 passed / 8 files
- 后端测试：289 passed

---

### Phase 9：模型管理（已完成）

**主题**：统一模型供应商与模型目录管理，支持多供应商多模型接入

**核心功能 + 9 个后续建议，全部完成（Bedrock 协议除外）。**

#### 核心功能

| 模块 | 说明 |
|------|------|
| 数据模型 | `model_providers`、`models`、`instance_models`、`model_test_sessions`、`model_test_messages`、`model_provider_health_logs`、`system_prompt_templates` 共 7 张表 |
| 供应商管理 | CRUD + API Key 加密存储 + 4 个内置供应商（Anthropic/OpenAI/Google/DeepSeek）+ 自定义供应商 |
| 模型目录 | CRUD + 8 个内置模型 + reasoning/modality/context_window/cost 全字段 |
| 实例模型关联 | 多模型绑定 + 默认模型 + 实例级 API Key 覆盖 |
| LLM 适配层 | 统一接口支持 OpenAI / Anthropic / Google / Ollama / openai-responses 五种协议 |
| 连通性测试 | 供应商级连接测试 + 模型级 completion 测试 |
| Playground | 会话管理 + SSE 流式聊天 + System Prompt + Temperature/MaxTokens 参数 |
| openclaw.json | 重构为多 provider 多 model 结构，保留旧版 fallback 兼容 |

#### 后续建议实现

| # | 建议 | 状态 |
|---|------|------|
| 1 | 实例详情页「模型配置」Tab（添加/移除/设为默认） | ✅ |
| 2 | openclaw.json 多 provider 多 model 重构 | ✅ |
| 3 | System Prompt 模板库（CRUD API + Playground 集成） | ✅ |
| 4 | Playground 对话导出 Markdown | ✅ |
| 5 | 模型目录多维过滤（供应商/reasoning/modality/关键词） | ✅ |
| 6 | 模型供应商健康监控（单点/批量探测 + 历史日志） | ✅ |
| 7 | 用量成本核算（cost_usd 自动计算 + 会话费用汇总） | ✅ |
| 8 | LLMAdapter 补全 openai-responses 协议 | ✅ |
| 8' | LLMAdapter 补全 Bedrock 协议 | ❌ 复杂度高，延后 |
| 9 | Playground 对比模式（双栏并排，同时发送，独立流式） | ✅ |

**技术指标**：
- 数据库迁移：013–014（7 张新表 + 2 个新字段）
- 后端测试：47 项（9 个测试类），通过率 100%
- 新增后端 API：5 个路由模块（model_providers / models / playground / health_monitor / system_prompts）

---

## 二、当前系统能力全景

### 技术全局指标

| 指标 | 数值 |
|------|------|
| Core API 端点数 | 90+ |
| 数据库迁移 | 14 个（001–014） |
| 数据模型 | 25+ 张表 |
| 自动化测试 | 460+（Core 410+ / Agent 33 / UI 50+） |
| soul-ui 页面 | 35+ 视图组件 |
| 支持 LLM 协议 | 5 种（OpenAI / Anthropic / Google / Ollama / openai-responses） |
| 内置模型供应商 | 4 个，8 个预置模型 |

### 能力矩阵

```
已实现能力（Phase 1–9 交付）
──────────────────────────────────────────────────────────────

[用户管理]     登录/JWT + API Key / 个人信息 / 密码修改 / 头像 / 权限控制（admin/user）
[灵魂管理]     CRUD + 版本管理 + 8 种角色模板 + 在线编辑 + 同步审计
[壳 & ECS]     Shell CRUD + SSH 连接池 + 远程命令 + 前置检查 + 资源监控
[实例部署]     docker-compose 编排 + SSH 自动部署 + sidecar + 部署日志 + 批量更新
[Bridge]       双 WS 帧中继 + 连接池 + 事件持久化 + soul.sync 推送
[聊天]         SSE 实时流式 + 断线重连 + 分页 + 重试 + Markdown + 图片/文件 + 导出
[文件管理]     SSH direct-tcpip 代理 + 浏览/编辑/新建/删除/重命名/上传
[灵魂同步]     Core→Shell SSH + sidecar 持续 pull + fswatch push + 反向策略
[技能管理]     CRUD + SKILL.md 格式 + 审核流程 + 安装/卸载/依赖校验 + sidecar 同步
[Token 统计]   用量记录 + 用户/实例/模型维度汇总 + Bridge 自动采集
[模型管理]     供应商 CRUD + 模型目录 + 多模型实例关联 + API Key 加密 + 健康监控
[LLM 适配]     统一接口 5 种协议 + 连通性测试 + 流式聊天 + cost 计算
[Playground]   会话管理 + 参数调优 + System Prompt 模板 + 对话导出 + 对比模式 + 费用追踪
[UI/UX]        响应式布局 + 路由懒加载 + 全局错误处理 + Dashboard + 代码块复制
[权限]         路由鉴权 + adminOnly 守卫 + 数据隔离（token/ECS）
```

---

## 三、Phase 10 规划 — MVP 1.0 发版

### 3.1 目标

> **让 100 名内测用户能够独立、稳定、安全地使用 SoulStore 平台创建和管理 AI 数字员工。**

当前系统功能已较为完整，Phase 10 重点不在新增大功能，而是**补齐面向多用户运营的基础设施**：用户自助入驻、数据安全、运维监控、使用引导。

### 3.2 核心原则

1. **稳定优先**：100 用户并发场景下不出致命错误
2. **自助化**：减少管理员手动干预，用户能独立完成核心流程
3. **可观测**：管理员能看到平台整体运行状态，快速定位问题
4. **安全底线**：数据隔离、操作审计、敏感信息保护

### 3.3 需求清单

#### P0 — 必须完成（上线硬依赖）

| ID | 需求 | 说明 | 估时 |
|----|------|------|------|
| **P10-01** | 用户邀请注册体系 | 管理员生成邀请码/邀请链接 → 用户凭邀请码自助注册 → 自动加入指定组织。替代当前仅管理员手动创建用户的方式。内测期间不开放公开注册，防止滥用 | 2d |
| **P10-02** | 平台部署方案（Docker Compose 一键部署） | 编写 `docker-compose.prod.yml`（PostgreSQL + Redis + soulstore-core + soul-ui nginx + soul-bridge），配套 `.env.production.example`、`Makefile`、数据卷挂载、健康检查，让运维人员能在一台 4C8G 的机器上 15 分钟内部署完整平台 | 3d |
| **P10-03** | 组织级数据隔离加固 | 系统性审计所有 API，确保 Soul / Skill / 实例 / 聊天 / Token 统计均按 org_id 隔离。普通用户只能看到本组织数据，admin 可跨组织查看。修复当前部分 API 缺少 org_id 过滤的问题 | 2d |
| **P10-04** | API 限流与用户配额 | 基于 Redis 的 API 速率限制（默认 60 req/min/user）；每用户可配置月度 Token 预算，达到 80% 告警，100% 停止 LLM 调用。管理员可在用户管理页设置配额 | 2d |
| **P10-05** | 平台健康检查与告警 | `GET /health` 端点返回 DB/Redis/Bridge/SSH 连接池状态；启动时预检；关键操作失败（部署失败、SSH 断连、LLM 连续失败）写入告警表 + 管理员通知（邮件或 Webhook） | 2d |

#### P1 — 重要（显著影响体验）

| ID | 需求 | 说明 | 估时 |
|----|------|------|------|
| **P10-06** | 通知中心 | 应用内通知：部署完成/失败、Skill 审核结果、Token 配额告警、系统公告。右上角铃铛图标 + 未读计数 + 通知列表页。后端 `notifications` 表 + WebSocket 实时推送 | 2d |
| **P10-07** | 操作审计日志 | 记录关键操作（用户登录/登出、实例创建/部署/停止、Soul 编辑/同步、Skill 安装/审核、Token 配额变更）。`audit_logs` 表（who/what/when/where/detail）。管理员可在设置页查看时间线 | 2d |
| **P10-08** | 管理员运营看板 | 扩展 Dashboard：(1) 用户活跃度（DAU/WAU 趋势图）(2) Token 全局消耗趋势 + 模型分布饼图 (3) 实例在线率/部署成功率 (4) 告警事件时间线。基于现有 token_usages + deploy_logs 聚合 | 2d |
| **P10-09** | 新用户引导流程 | 首次登录引导（Step-by-step Tour）：创建灵魂 → 注册 ECS → 创建实例 → 部署 → 聊天。每步有说明气泡和"跳过"按钮。完成后标记 `user.onboarding_completed = true`，不再显示 | 1.5d |
| **P10-10** | 聊天 WebSocket 升级 | 将 SSE 单向推送升级为 WebSocket 双向通信，支持：(1) 取消生成（发送 cancel 帧中断 LLM 流）(2) 实时 typing indicator (3) 连接状态实时同步。保留 SSE 作为 fallback | 3d |

#### P2 — 锦上添花（时间允许时实现）

| ID | 需求 | 说明 | 估时 |
|----|------|------|------|
| **P10-11** | 个人数据导出 | 用户可导出自己的全部数据（Soul、聊天记录、文件列表、Token 用量）为 ZIP 包。符合数据合规基本要求。管理员可导出全组织数据 | 1.5d |
| **P10-12** | 实例共享与协作 | 实例创建者可邀请本组织其他用户访问该实例（查看/聊天/管理三级权限）。`instance_members` 关联表。被分享用户在实例列表中看到"共享给我的"分组 | 2d |
| **P10-13** | 平台数据备份策略 | 数据库自动备份脚本（pg_dump cron job，保留最近 7 天）；workspace 文件备份方案；恢复文档。Docker volume 备份指南 | 1d |
| **P10-14** | 移动端适配收尾 | 确保所有核心页面（Dashboard、聊天、Soul 列表、实例列表）在手机浏览器可用。聊天页全屏化，底部导航替代侧边栏 | 1.5d |
| **P10-15** | 国际化基础（i18n） | 搭建 vue-i18n 框架，提取中文字符串到 locale 文件，预留英文翻译结构。Phase 10 只做中文，但结构就绪后可快速补充英文 | 1.5d |

### 3.4 明确排除（Phase 10 不做）

| 功能 | 推迟原因 |
|------|---------|
| 桌面端（Electron/Tauri） | 浏览器端已满足内测需求，桌面端工期长 |
| 移动原生 App | 同上，手机浏览器先凑合 |
| 公开注册 | 内测期仅邀请制，防止滥用 |
| 技能市场（公开） | 内测规模不需要公开市场，当前技能管理已够用 |
| 多租户计费 | 内测免费，不涉及计费 |
| Bedrock 协议 | 依赖 aioboto3，复杂度高，用户暂无需求 |
| 语音聊天 | 需 TTS/STT 服务集成，非 MVP 核心 |

### 3.5 Sprint 规划

```
Phase 10（预估 4 周）
───────────────────────────────────────────────

Sprint 1（1 周）：基础设施 — 部署 + 安全
  P10-02  平台 Docker Compose 一键部署
  P10-03  组织级数据隔离加固
  P10-05  平台健康检查与告警

Sprint 2（1 周）：用户体系 — 注册 + 配额 + 通知
  P10-01  用户邀请注册体系
  P10-04  API 限流与用户配额
  P10-06  通知中心

Sprint 3（1 周）：运营能力 — 审计 + 看板 + 引导
  P10-07  操作审计日志
  P10-08  管理员运营看板
  P10-09  新用户引导流程

Sprint 4（1 周）：体验升级 + 收尾
  P10-10  聊天 WebSocket 升级
  P10-11  个人数据导出（P2，视进度）
  P10-13  平台数据备份策略（P2，视进度）
  ──  集成测试 + 内测文档 + 上线准备

───────────────────────────────────────────────
```

### 3.6 100 用户场景关键考量

| 维度 | 现状问题 | Phase 10 解决方案 |
|------|---------|------------------|
| **用户入驻** | 管理员手动创建账号，无法规模化 | P10-01 邀请码自助注册 |
| **数据安全** | 部分 API 缺少 org_id 过滤，存在越权风险 | P10-03 全量审计 + 隔离加固 |
| **滥用防护** | 无速率限制，单用户可无限调用 LLM | P10-04 API 限流 + Token 月度预算 |
| **部署运维** | 需手动一个个启动服务 | P10-02 Docker Compose 一键部署 |
| **故障感知** | 服务异常只能看日志 | P10-05 健康检查 + P10-06 通知告警 |
| **用户上手** | 新用户不知道如何开始 | P10-09 首次登录引导 Tour |
| **运营可见性** | Dashboard 仅展示基础统计 | P10-08 运营看板（DAU/Token 趋势/在线率） |
| **问题追溯** | 无操作日志，出问题难定位 | P10-07 审计日志 |
| **数据保障** | 无备份策略 | P10-13 自动备份 + 恢复文档 |

### 3.7 MVP 1.0 验收标准

1. **自助化**：管理员发出邀请链接 → 用户自助注册 → 创建灵魂 → 创建实例 → 部署 → 安装技能 → 聊天，全程无需管理员介入
2. **稳定性**：100 用户同时在线时 API 响应 P99 < 500ms，SSE/WS 首 token 延迟 < 2s，无内存泄漏
3. **安全性**：普通用户无法访问其他组织数据；Token 配额耗尽后 LLM 调用被拒绝并友好提示
4. **可运维**：Docker Compose 一条命令部署全栈；`GET /health` 返回各组件状态；关键故障自动告警
5. **可追溯**：所有关键操作记录在审计日志中，管理员可查看完整时间线
6. **可导出**：用户可导出个人聊天记录和 Soul 数据

---

## 四、版本路线图更新

```
时间线
──────────────────────────────────────────────────────────────

2026-02 ~ 2026-03（已完成）
  Phase 1-6 ✅  基础设施 + 全链路 + 同步 + 体验优化
  Phase 7   ✅  技能管理 + UI/UX + Token 统计 + 资源监控 + 权限
  Phase 8   ✅  聊天体验升级（14 项优化）
  Phase 9   ✅  模型管理 + Playground + 健康监控 + 对比模式

2026-03 ~ 2026-04（即将开始）
  Phase 10 (MVP 1.0 发版)
  ├── 用户邀请注册体系
  ├── 平台一键部署（Docker Compose）
  ├── 组织数据隔离加固
  ├── API 限流与 Token 配额
  ├── 通知中心 + 操作审计
  ├── 管理员运营看板
  ├── 新用户引导流程
  ├── 聊天 WebSocket 升级
  └── 内测上线准备

2026-05+（后续版本）
  Phase 11+ (V2.0)
  ├── 桌面客户端（Electron/Tauri）
  ├── 移动客户端
  ├── 团队协作模块
  ├── 子智能体（协作者）
  ├── 技能市场（公开）
  ├── 多层 Soul 结构
  └── 多云 / 自动扩缩容

──────────────────────────────────────────────────────────────
```

---

## 五、Phase 1–9 完整交付清单

### 数据库迁移链

```
001 基础表（users/orgs/departments/roles/souls/shells/…）
002 Bridge + 聊天
003 Soul 版本管理
004 灵魂同步事件
005 部署日志
006 个人信息扩展
007 API Key + Shell 扩展
008 SSH 凭证加密
009 文件审计
010 技能管理（skills/instance_skills）
011 Token 用量（token_usages）
012 聊天会话（chat_sessions）
013 模型管理（model_providers/models/instance_models/model_test_*）
014 模型增强（health_logs/system_prompt_templates/cost_usd/last_check）
```

### 核心数据模型

| 域 | 模型 |
|----|------|
| 用户 | User, Organization, Department, Role, ApiKey |
| 灵魂 | Soul, SoulVersion, SoulTemplate |
| 壳 | Shell, OpenClawInstance, EcsServer, Possession |
| 聊天 | ChatMessage, ChatSession |
| Bridge | BridgeEvent, AgentRun |
| 同步 | SoulSyncEvent, DeployLog |
| 技能 | Skill, InstanceSkill |
| 模型 | ModelProvider, Model, InstanceModel |
| 测试 | ModelTestSession, ModelTestMessage |
| 监控 | ModelProviderHealthLog, SystemPromptTemplate |
| 统计 | TokenUsage |

### 文档索引

| 文档 | 说明 |
|------|------|
| `docs/summary/release-1.0-foundation-summary-20260303.md` | Phase 1–6 总结 + V1.0 原始规划 |
| `docs/summary/release-1.0-mvp-gap-summary-20260304.md` | Phase 7–9 总结 + Phase 10 MVP 发版规划（本文） |
| `docs/archives/requirements/legacy-phase-7-skill-management-core-improvements-requirement.md` | Phase 7 需求详细设计（19 个需求） |
| `docs/archives/summary/legacy-phase-7-sprint-{1..5}-implementation-summary.md` | Phase 7 各 Sprint 实现报告 |
| `docs/archives/requirements/legacy-phase-8-chat-experience-upgrade-requirement.md` | Phase 8 需求与实现（14 项） |
| `docs/archives/requirements/legacy-phase-9-model-management-requirement.md` | Phase 9 完整设计与实现（核心 + 9 建议） |
| `docs/archives/tests/legacy-phase-9-model-management-test-report.md` | Phase 9 测试报告（47 项 + 56 步手动测试） |
| `docs/helps/openclaw-model-protocol-reference.md` | LLM 协议对照参考 |

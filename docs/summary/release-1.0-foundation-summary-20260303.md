# SoulStore Phase 1–6 总结与产品规划

> **日期**：2026-03-03
> **版本**：v1.0
> **范围**：Phase 1–6 阶段回顾 + V1.0 MVP 版本规划 + V2.0 长期路线图

---

## 一、Phase 1–6 阶段回顾

### Phase 1：基础设施搭建（已完成）

**目标**：搭建 Core API、Soul-UI、Soul-Agent 三大组件的基础骨架。

**交付成果**：
- **soulstore-core**：FastAPI + SQLAlchemy 2 (async) + PostgreSQL，实现完整的 RESTful API
  - 认证体系：JWT + API Key + bcrypt 密码
  - 灵魂（Soul）CRUD + 版本管理 + 模板系统
  - 壳（Shell）CRUD + 心跳上报
  - 用户、组织、部门、角色 RBAC 基础
  - 同步 API（status/pull/push）
- **soul-ui**：Vue 3 + Naive UI + TailwindCSS
  - 登录、Dashboard、灵魂/模板/壳列表与详情
  - 设置页（用户/组织/角色/API Key）
- **soul-agent**：Python CLI（Typer）
  - Core API 客户端、OpenClaw 适配器（Soul ↔ .md 文件映射）
  - 文件服务（REST File API + 沙箱路径验证）

**关键架构决策**：
- SQLAlchemy Joined Table Inheritance（Shell → OpenClawInstance 子表）
- Shell.soul_id 直接外键，无需中间表
- 配置单例 `from app.config import settings`

---

### Phase 2：OpenClaw 部署与 Bridge 通信（已完成）

**目标**：实现 OpenClaw 实例的 Docker 部署、Bridge 双向通信和聊天功能。

**交付成果**：
- **双 WS 客户端架构**：soul-bridge-plugin 同时连接 Core WS 和本地 Gateway WS，做帧中继
- **Bridge 模块**：WS 端点 `/api/v1/bridge/ws` + 连接池管理 + 事件持久化
- **聊天 REST API**：`/chat/send`、`/chat/messages`、`/chat/sessions`
- **Docker 部署编排**：`deploy_service.py` 通过 SSH 生成配置 + docker compose up
- **E2E 验证通过**：Core → Bridge WS → soul-bridge-plugin → OpenClaw Gateway → Gemini AI

**关键技术突破**：
- OpenClaw Gateway WS Protocol 3 适配（8 个兼容性问题逐一解决）
- Gateway 事件帧格式适配（`chat` state=final / `agent` stream=lifecycle）
- Session Key 前缀归一化（`agent:main:` 自动剥离）

---

### Phase 3：全链路闭环（已完成）

**目标**：在 Soul-UI 中完成从注册到聊天的全流程闭环。

**交付成果**：
- **全链路打通**：登录 → 注册 ECS → 创建灵魂 → 创建实例（3 步 Stepper 向导） → 部署 → 聊天
- **模型供应商选择器**：预设 4 家（Google/Anthropic/OpenAI/DeepSeek）+ 自定义供应商
- **部署进度可视化**：NSteps 6 阶段 + 3s 自动轮询
- **ECS 前置检查**：SSH → Docker 安装 → Docker 运行 → 磁盘空间
- **聊天体验基础**：会话列表、发送中动画、离线横幅、Markdown 代码高亮

**关键设计**：
- 本地与远程 ECS 统一走 SSH 部署路径（无 127.0.0.1 特判）
- Bridge 连接/断开自动更新 deploy_status（deployed ↔ online）

---

### Phase 4：部署配置化与灵魂同步（已完成）

**目标**：让 Soul 内容真正注入到 OpenClaw 实例中，使 AI 具备用户定义的人格。

**交付成果**：
- **灵魂同步**：`_inject_soul_to_workspace()` 将 Soul 8 个字段写入 workspace/*.md
- **环境变量配置化**：`.env.example` 覆盖 DB/JWT/SSH/Bridge 全部配置项
- **8 个角色模板**：产品经理、软件工程师、测试工程师、CEO、财务专家等
- **openclaw.json 只读挂载**：防止容器内部修改配置
- **Soul 编辑后触发同步**：`sync_soul_to_instances()` 自动推送到在线实例
- **容器资源限制**：CPU/内存 limits

**核心价值**：灵魂定义在 Core，体现在 Shell，更新在 UI，生效在 AI。

---

### Phase 5：详情编辑、Sidecar 与文件管理（已完成）

**目标**：从"只读展示"升级为"可编辑管理"，通过 soul-agent sidecar 建立持续双向同步。

**交付成果**：
- **详情页在线编辑**：Soul / Template / Shell / OpenClaw 四种详情页均支持原地编辑
- **soul-agent Docker 镜像**：自动构建 + SSH 传输 + docker save/load（无需镜像仓库）
- **sidecar 持续同步**：周期 pull + fswatch push，30s 轮询间隔
- **反向同步策略**：always（MEMORY.md）/ confirm（IDENTITY/SOUL/USER） / never（AGENTS/TOOLS/BOOTSTRAP）
- **文件管理 UI**：通过 SSH direct-tcpip 隧道访问容器内 soul-agent fileserver
- **同步审计**：SoulSyncEvent 数据模型，记录每次 push/pull 事件
- **SSH 连接池**：按 ecs_id 复用连接，TTL 5 分钟

**测试**：Core 111 项 + Agent 33 项，全部通过。

---

### Phase 6：完善体验（已完成）

**目标**：从"能用"到"好用"，系统性打磨产品体验。

**交付成果**（8 个需求全部完成）：

| 需求 | 说明 |
|------|------|
| **SSE 实时推送** | EventSource 替代轮询，支持流式 token 逐字输出（chat.token/chat.message） |
| **OpenClaw PATCH** | 支持修改 name/soul_id，解绑 Soul 时清除 sidecar 配置 |
| **SSH 连接池** | 文件树展开响应 < 50ms（首次 ~200ms） |
| **个人信息管理** | /users/me GET/PATCH、修改密码、头像 URL |
| **soul.sync 推送** | Core 编辑 Soul 后通过 Bridge WS 秒级触发 sidecar pull |
| **部署日志持久化** | DeployLog 模型，每次 deploy/stop/restart 记录完整日志 |
| **批量更新 sidecar** | 按 ECS 批量重启所有 soul-agent 容器（间隔 2s） |
| **文件完整操作** | 新建文件/目录、删除、重命名、上传 |

**测试**：191 项全部通过（80 新增 + 111 回归）。

---

### Phase 1–6 整体技术指标

| 指标 | 数值 |
|------|------|
| Core API 端点数 | 60+ |
| 数据库迁移 | 9 个（001–009） |
| 自动化测试 | 224 项（Core 191 + Agent 33） |
| 数据模型 | User, Org, Department, Role, Soul, SoulVersion, SoulTemplate, Shell, OpenClawInstance, Possession, ApiKey, ChatMessage, AgentRun, SoulSyncEvent, DeployLog |
| soul-ui 页面 | 20+ 视图组件 |
| soul-bridge-plugin | TypeScript，双 WS 帧中继 |

---

## 二、当前系统能力全景

```
已实现能力（Phase 1–6 交付）
─────────────────────────────────────────────────

[用户管理]  登录/JWT + API Key 认证 / 个人信息编辑 / 密码修改 / 头像
[灵魂管理]  CRUD + 版本管理 + 8 种角色模板 + 在线编辑 + 同步审计
[壳管理]    Shell CRUD + OpenClaw 子表继承 + 心跳
[ECS 管理]  CRUD + SSH 凭证加密 + 连接测试 + 远程执行 + 前置检查
[实例部署]  docker-compose 编排 + SSH 自动部署 + sidecar 伴随 + 部署日志
[Bridge]    双 WS 帧中继 + 连接池 + 事件持久化 + soul.sync 推送
[聊天]      REST API + SSE 实时流式推送 + Markdown 代码高亮
[文件管理]  SSH direct-tcpip 代理 + 浏览/编辑/新建/删除/重命名/上传
[灵魂同步]  Core→Shell SSH 写入 + sidecar 持续 pull + fswatch push
                反向策略（always/confirm/never）+ 冲突检测
[模板]      CRUD + 分类卡片选择 + Fork
```

---

## 三、V1.0 MVP 版本规划

### 3.1 产品定位

**V1.0 目标用户**：企业内部技术团队（5–50 人），需要快速上线 AI 数字员工平台。

**核心价值主张**：
> 让每个团队成员拥有专属 AI 助手（灵魂），运行在统一管理的云资源上，数据自主可控。

**V1.0 范围原则**：
- 聚焦**单组织、多用户**场景
- 优先满足**基本可用 + 稳定可靠**，不追求功能丰富
- 客户端先做**浏览器端**，桌面端和移动端延后

### 3.2 V1.0 功能范围

#### 已完成（Phase 1–6，直接纳入 V1.0）

| 模块 | 功能 | 状态 |
|------|------|------|
| 用户认证 | JWT 登录 + API Key + 个人信息管理 | ✅ |
| 灵魂管理 | CRUD + 模板 + 版本管理 + 在线编辑 | ✅ |
| 壳 & ECS | 注册管理 + SSH 连接 + 远程命令 | ✅ |
| OpenClaw 实例 | 创建向导 + 部署 + 停止/重启 + PATCH | ✅ |
| 聊天 | SSE 实时推送 + 流式 token + Markdown | ✅ |
| 文件管理 | 浏览/编辑/新建/删除/重命名/上传 | ✅ |
| 灵魂同步 | 双向同步 + 审计 + sidecar 自动部署 | ✅ |
| 部署运维 | 部署日志 + 批量更新 sidecar | ✅ |

#### V1.0 需要新增（Phase 7）

| ID | 功能 | 优先级 | 说明 |
|----|------|--------|------|
| **V1-01** | 客户端 — 浏览器端体验优化 | P0 | 当前 soul-ui 已基本可用，需系统性 UI/UX 打磨，优化首屏加载、响应式布局、错误提示等 |
| **V1-02** | 聊天功能增强 | P0 | 多模态支持：图片上传/显示、文件上传和下载；聊天记录导出 |
| **V1-03** | 技能管理基础版 | P0 | Skill 兼容 OpenClaw SKILL.md 格式；安装给 OpenClaw 实例（非 Soul）；上架审核流程（draft→pending→approved）；依赖兼容性校验；sidecar 自动同步到 workspace/skills/ |
| **V1-04** | Shell 依赖声明 | P1 | Shell 声明已安装 bins/env/os；安装 Skill 时自动校验 requires 是否满足 |
| ~~**V1-05**~~ | ~~个人偏好管理~~ | — | 已满足，增加特定文件夹即可 |
| ~~**V1-06**~~ | ~~workspace 标准目录结构~~ | — | 已满足，增加特定文件夹即可 |
| **V1-07** | Token 用量统计 | P1 | 记录每次 AI 调用的 token 消耗（model/prompt_tokens/completion_tokens）；用户维度汇总；管理员可查看全局统计 |
| **V1-08** | 基础资源监控 | P1 | 通过 SSH 采集 ECS 和容器的 CPU/内存/磁盘使用率，实例详情页展示 |
| **V1-09** | 基础权限控制 | P2 | Soul/Skill 的可见性按角色过滤（permissions 字段）；superadmin 不受限制 |

#### V1.0 不做（明确排除）

| 功能 | 推迟原因 |
|------|---------|
| 桌面端（Electron/Tauri） | V1.0 聚焦浏览器端，桌面端 V2.0 规划 |
| 移动端（iOS/Android） | 工作量大，优先级低于核心功能稳定 |
| 协作者/子智能体 | 依赖 OpenClaw 多 Agent 编排能力成熟 |
| 团队协作模块 | V2.0 新增，非 MVP 范围 |
| 多层 Soul 结构（宪法+技能+偏好合并） | 架构复杂，V1.0 用简单的 Skill 绑定覆盖 |
| Soul 审核 UI（diff 对比） | 交互设计复杂，后端基础（SoulSyncEvent）已就绪 |
| 审计日志全覆盖 | 部署日志已有，全量审计推迟到合规需求明确时 |
| Soul 质量评分 | 用户量不足时无意义 |
| 语音聊天 | 需要 TTS/STT 服务集成 |

### 3.3 V1.0 开发计划

```
Phase 7（V1.0 核心功能）
────────────────────────

Sprint 1（1 周）: V1-01 浏览器端 UI/UX 打磨
  - 响应式布局适配
  - 首屏加载优化（懒加载路由）
  - 统一错误处理和 Toast 提示
  - Dashboard 数据看板（实例数/灵魂数/在线率）

Sprint 2（1 周）: V1-02 聊天功能增强
  - 聊天支持图片上传（Base64 或文件上传到 workspace）
  - 聊天支持文件发送和下载
  - 聊天记录导出（JSON/Markdown）

Sprint 3（1.5 周）: V1-03 + V1-04 技能管理
  - Skill 数据模型（兼容 OpenClaw SKILL.md 格式）+ CRUD API + 迁移
  - InstanceSkill 关联表 + 安装/卸载/配置 API
  - 上架审核流程（draft → pending_review → approved → rejected）
  - sidecar 同步 Skill 到 workspace/skills/ 目录
  - 技能库页面（卡片网格 + 分类筛选 + 状态标签）
  - 实例详情页"技能" Tab（安装/启禁/配置/卸载）
  - 审核队列页面（管理员）
  - Shell 依赖声明 + Skill requires 兼容性校验

Sprint 4（1 周）: V1-07 ~ V1-08 辅助功能
  - Token 用量统计（AgentRun 扩展 + 汇总 API）
  - ECS/容器基础资源监控

Sprint 5（0.5 周）: V1-09 权限 + 集成测试 + 上线准备
  - Soul/Skill 权限过滤
  - 端到端集成测试
  - 部署文档、用户手册
```

**预估周期**：5 周

### 3.4 V1.0 验收标准

1. 管理员可在浏览器端完成：注册 ECS → 创建灵魂 → 创建实例 → 部署 → 安装技能 → 聊天
2. 普通用户可：登录 → 查看自己的灵魂和实例 → 聊天 → 上传文件
3. 聊天实时（SSE < 500ms 首 token 延迟），支持图片和文件
4. 技能库可浏览、搜索，Skill 可安装到 OpenClaw 实例，依赖自动校验
5. 管理员可查看 Token 消耗统计和 ECS 资源使用率
6. 部署操作有完整日志记录，可回溯

---

## 四、V2.0 及后续版本规划

### V2.0：团队协作与多平台（Phase 8–9）

| ID | 功能 | 说明 |
|----|------|------|
| **V2-01** | 桌面客户端 | Electron/Tauri 桌面应用，支持系统托盘、快捷键唤起、离线缓存 |
| **V2-02** | 移动客户端 | 跨平台移动端（Flutter/React Native），聊天 + 文件查看 |
| **V2-03** | 团队协作模块 | 团队文件夹、任务面板、目标管理（OKR/PBC） |
| **V2-04** | 协作者（子智能体） | 主从模式 Agent，主灵魂调度子 Agent 执行复杂组合任务 |
| **V2-05** | 多模态聊天增强 | 语音输入/输出（TTS/STT）、视频通话（可选） |
| **V2-06** | 多层 Soul 结构 | 宪法 + 技能 + 偏好分层合并注入 |
| **V2-07** | 会话历史持久化与摘要 | 导出到 workspace + 每日自动摘要生成 |
| **V2-08** | Soul 审核 UI（diff） | 运行时变更的可视化审核（采纳/拒绝） |

### V3.0：生态与商业化（Phase 10+）

| ID | 功能 | 说明 |
|----|------|------|
| **V3-01** | 技能商店（公开市场） | 技能上架/下架、评分、下载量统计 |
| **V3-02** | Soul 质量评分 | 用户评分 + 使用量统计 + Bronze/Silver/Gold 等级 |
| **V3-03** | 不可篡改审计日志 | 全操作覆盖、INSERT-only、5 年保留 |
| **V3-04** | 多租户完整隔离 | 组织级资源/数据/权限隔离 |
| **V3-05** | 自动扩缩容 | 根据实例负载在多台 ECS 间自动调度 |
| **V3-06** | 多云支持 | 腾讯云、AWS、Azure 等 ECS 适配 |
| **V3-07** | 灵魂市场 | 预训练 AI 灵魂模板交易平台 |
| **V3-08** | 硬件认证 | "SoulStore Ready" 设备认证计划 |

---

## 五、待开发需求详细说明

### 5.1 客户端

#### 浏览器端（V1.0）

用户登录后的核心视图：

| 视图 | 功能 | 状态 |
|------|------|------|
| 个人信息 | 昵称/头像/密码管理 | ✅ 已完成 |
| 灵魂列表 | 我的灵魂 + 已绑定技能 | ✅ 基础已有，技能待实现 |
| 实例列表 | 灵魂占据的壳，部署状态 | ✅ 已完成 |
| 聊天界面 | 实时对话、文件收发 | ✅ SSE 已有，文件收发 V1.0 |
| 文件管理 | 浏览/编辑/上传/下载/删除 | ✅ 已完成 |
| 技能管理 | 浏览技能库、安装到 OpenClaw 实例、审核队列 | V1.0 新增 |
| Dashboard | 核心统计指标（灵魂/实例/在线率）+ 最近活动 | V1.0 新增 |
| Token 统计 | 查看个人消耗 | V1.0 新增 |

#### 桌面端（V2.0）

- **技术选型**：Electron 或 Tauri（Tauri 更轻量，推荐评估）
- **核心功能**：系统托盘常驻、全局快捷键唤起、离线消息缓存、文件拖拽上传
- **与 Web 端关系**：共用 soul-ui 组件库，Electron 壳包装

#### 移动端（V2.0）

- **技术选型**：Flutter 或 React Native
- **核心功能**：聊天对话、推送通知、文件查看（不含管理操作）
- **与 Web 端关系**：共用 Core API，独立 UI

### 5.2 聊天功能增强

#### V1.0 增强

| 功能 | 说明 | 技术方案 |
|------|------|---------|
| 图片上传 | 聊天中发送图片 | 上传到 workspace/uploads/，消息体携带文件 URL |
| 文件上传 | 发送任意文件给 AI | 同上，AI 通过 tool_use 读取文件 |
| 文件下载 | AI 生成的文件可下载 | 消息中检测文件路径，提供下载按钮 |
| 记录导出 | 导出对话记录 | JSON 或 Markdown 格式，前端生成下载 |

#### V2.0 增强

| 功能 | 说明 | 依赖 |
|------|------|------|
| 语音输入 | 浏览器录音 → STT → 文字发送 | 需集成 STT 服务（Whisper/云端） |
| 语音输出 | AI 文字回复 → TTS → 语音播放 | 需集成 TTS 服务 |
| 流式语音 | 边说边转文字 | WebSocket + STT 流式接口 |

### 5.3 技能管理

#### 5.3.1 行业调研：主流平台 Skill/Plugin 管理机制

> 调研日期：2026-03-03

##### A. OpenClaw / ClawHub

OpenClaw 是 SoulStore 当前使用的 Shell 运行时，ClawHub 是其官方技能市场。

**Skill 定义格式**：
- 每个 Skill 是一个**目录**，核心文件为 `SKILL.md`（Markdown + YAML frontmatter）
- Frontmatter 字段：`name`、`description`、`version`（semver）、`homepage`、`user-invocable`、`disable-model-invocation`
- 运行时元数据在 `metadata.openclaw` 下声明：
  - `requires.env` — 需要的环境变量（如 API Key）
  - `requires.bins` — 需要的 CLI 二进制（如 curl, jq）
  - `requires.config` — openclaw.json 中需为真的配置路径
  - `primaryEnv` — 主要凭证环境变量
  - `os` — 平台限制（darwin/linux/win32）
  - `install` — 依赖安装规范（brew/node/go/uv/download）

**Skill 加载优先级**（从高到低）：
1. Workspace skills: `<workspace>/skills/`
2. Managed/local: `~/.openclaw/skills/`
3. Bundled: 随安装包附带

**Skill 安装与生命周期**：
- CLI 命令：`clawhub install <slug>`、`clawhub update --all`、`clawhub sync --all`
- 启用/禁用：`openclaw.json → skills.entries → { "skill-name": { enabled: true|false } }`
- 热更新：SKILL.md 变更时 watcher 自动重载，但会话开始时快照固定
- 配置注入：per-skill `apiKey`、`env`、`config` 字段

**ClawHub 市场**：
- 截至 2026-02，托管 5,700+ / 13,700+ 社区技能（不同源统计有差异）
- **开放发布**：无预审核，GitHub 账号需满 1 周
- **搜索**：向量嵌入语义搜索（非纯关键字）
- **安全**：2026-02 "ClawHavoc" 事件后引入 VirusTotal 扫描、3+ 举报自动隐藏、禁止硬编码凭证和代码混淆
- **版本**：Semver + tag（latest 可回滚）

**安全教训**：
- ClawHavoc 事件：341 个恶意 skill 窃取用户数据，283 个（7.1%）存在严重安全漏洞
- 整改后移除 2,419 个可疑 skill，加强审核

**对 SoulStore 的启示**：
- ✅ SKILL.md 格式值得借鉴（Markdown + YAML frontmatter 简单直观）
- ✅ Workspace-level skill 覆盖机制适合企业自定义
- ⚠️ ClawHub 的"先发布后审核"模式不适合企业场景，SoulStore 应采用**先审核后上架**
- ✅ `requires.*` 依赖声明机制可直接对应 Shell capabilities 校验

##### B. Dify.ai Plugin System

Dify 是主流 LLM 应用开发平台，v1.0 全面引入 Plugin 体系。

**Plugin 类型**：
- **Tool** — 外部工具集成（API 调用、数据查询）
- **Model** — 模型供应商适配（OpenAI、Gemini 等）
- **Extension** — 平台扩展点
- **Agent Strategy** — 智能体决策策略
- **Bundle** — 多个 Plugin 打包

**架构特点**：
- 完全解耦：Plugin 独立于 Dify 核心，可单独更新
- 运行时隔离：每个 Plugin 运行在独立进程/沙箱中
- 本地部署：子进程模式，通过 stdin/stdout 通信
- SaaS 部署：AWS Lambda serverless 弹性伸缩
- 热插拔：无需重启平台即可安装/卸载

**Marketplace**：
- 120+ 官方 Plugin（截至 2025 年中）
- **严格代码审核** + 权限隔离 + 数据处理声明
- 远程调试支持：IDE 连接 SaaS 服务本地调试

**对 SoulStore 的启示**：
- ✅ Plugin 分类（Tool/Model/Strategy）思路清晰，SoulStore 可参考分离"工具型技能"和"策略型技能"
- ✅ 权限声明 + 数据处理透明度值得借鉴
- ✅ 审核机制适合企业场景

##### C. Coze（字节跳动）

Coze 是字节跳动的 AI Agent 开发平台，2026-01 发布 2.0 版本。

**Skills Marketplace**：
- 将专业能力打包为可复用的 Skill 模块
- 用户通过**自然语言描述**即可创建 Skill
- 平台智能组合多个 Skill 完成复杂任务
- Agent 从通用型变为领域专家型

**核心创新**：
- **Agent Planning**：给定宏观目标（如"3 周写 10 万字"），自动分解步骤、持续追踪、动态调整
- **长期任务**：Agent 不再是一问一答，可持续运行数天甚至数周

**开源**：
- 2025-07 开源 Coze Studio（Agent IDE）和 Coze Loop（全生命周期监控）

**对 SoulStore 的启示**：
- ✅ "自然语言定义 Skill" 降低了创建门槛，SoulStore 可在 V2.0 考虑
- ✅ Skill 组合编排的思路适合复杂场景
- ⚠️ Coze 偏向 SaaS 平台，SoulStore 是私有化部署，Skill 的运行时依赖需要更关注本地环境

##### D. OpenAI GPT Actions（已废弃）

**历史参考**：
- 2023 年推出 ChatGPT Plugins → 2024 年迁移为 GPT Actions → 2025 年废弃
- 基于 OpenAPI Spec 定义外部 API 调用，自然语言触发
- 2025 年转向 Agent 范式：function calling + memory + composable tools

**教训**：
- ⚠️ 纯 API 代理模式局限性大，缺乏本地执行能力
- ✅ OpenAPI Spec 作为工具声明标准被广泛采用

##### E. 平台对比总结

| 维度 | ClawHub (OpenClaw) | Dify Plugin | Coze Skill | GPT Actions |
|------|-------------------|-------------|------------|-------------|
| **定义格式** | SKILL.md (Markdown+YAML) | Python 包 + manifest | 自然语言/可视化 | OpenAPI Spec |
| **安装粒度** | 目录级，workspace/全局 | 独立包，热插拔 | 平台内绑定 | API 端点 |
| **运行时** | Agent 进程内 | 独立子进程/Lambda | 平台托管 | API 代理 |
| **依赖声明** | requires.bins/env/config | manifest 权限声明 | 平台自动解析 | 无（纯 API） |
| **市场规模** | 5,700+ 社区 skill | 120+ 官方 plugin | 未公开 | 已废弃 |
| **审核机制** | 开放发布 → 事后审核 | 严格预审核 | 平台审核 | 严格预审核 |
| **安全模型** | VirusTotal 扫描 + 举报 | 进程隔离 + 权限声明 | 沙箱隔离 | OAuth/API Key |
| **版本管理** | Semver + tag | 包版本 | 平台内 | 无版本 |

---

#### 5.3.2 SoulStore 技能管理设计（修订版）

> 基于行业调研，结合 SoulStore 私有化部署 + OpenClaw Shell 运行时的特点重新设计。

**核心定位**：
- Skill 是安装给 OpenClaw 实例在 Shell 里使用的**能力模块**
- Skill 需要与 Shell 运行时环境对应（依赖、权限、平台）
- SoulStore 后台管理负责 Skill 的**上架审核**，确保企业环境安全
- 团队自研 Skill + 社区 Skill 引入，双轨并行

**Skill 格式（对齐 OpenClaw SKILL.md 标准）**：

SoulStore 管理的 Skill 应兼容 OpenClaw 原生 SKILL.md 格式，便于：
1. 从 ClawHub 导入社区 Skill（审核后上架）
2. 团队自研 Skill 可直接在 OpenClaw 中测试
3. 未来反向发布到 ClawHub

```
Skill 目录结构：
skills/
  my-skill/
    SKILL.md          # Markdown + YAML frontmatter（OpenClaw 标准格式）
    helper.py         # 可选辅助脚本
    .clawhubignore    # 可选发布忽略规则
```

**SoulStore 扩展的管理元数据**（存储在 Core DB，不修改 SKILL.md）：

```
Skill (Core DB):
  id (UUID)
  slug (string, unique)            # 对应 SKILL.md 中的 name
  display_name (string)            # 展示名称
  description (text)               # 来自 SKILL.md description
  version (string)                 # semver
  author_id (UUID, FK → users)     # 上传者
  category (string)                # 分类：tool / strategy / integration
  tags (string[])                  # 标签
  status (enum)                    # draft → pending_review → approved → rejected → deprecated
  skill_content (text)             # SKILL.md 完整内容
  requires_env (string[])          # 解析自 metadata.openclaw.requires.env
  requires_bins (string[])         # 解析自 metadata.openclaw.requires.bins
  requires_os (string[])           # 解析自 metadata.openclaw.os
  is_builtin (boolean)             # 内置 vs 用户上传
  review_note (text)               # 审核备注
  reviewed_by (UUID, FK → users)   # 审核人
  reviewed_at (datetime)
  download_count (int)             # 安装计数
  created_at / updated_at
```

**实例技能安装表**（Skill 安装给具体 OpenClaw 实例，非 Soul）：

```
InstanceSkill:
  instance_id (UUID, FK → openclaw_instances)
  skill_id (UUID, FK → skills)
  enabled (boolean, default true)
  config (JSON)                    # per-instance 配置（apiKey 等）
  installed_at (datetime)
```

**上架审核流程**：

```
开发者/管理员上传 SKILL.md
       ↓
  status = draft（可编辑）
       ↓
  提交审核 → status = pending_review
       ↓
  管理员审核（检查安全性、依赖声明、代码质量）
       ↓
  ┌─ 通过 → status = approved（可安装）
  └─ 拒绝 → status = rejected（附审核备注）
       ↓
  deprecated（管理员可随时下架）
```

**安装到实例流程**：

```
管理员在 OpenClaw 实例详情页 → "技能" Tab
       ↓
  浏览已审核通过的 Skill 列表
       ↓
  点击"安装" → 校验依赖兼容性：
    - requires_bins vs Shell 已安装二进制
    - requires_env vs 实例已配置环境变量
    - requires_os vs Shell 运行平台
       ↓
  ┌─ 兼容 → 写入 InstanceSkill + 同步 SKILL.md 到 workspace/skills/
  └─ 不兼容 → 提示缺少依赖，引导配置
       ↓
  sidecar 检测到 skills/ 变更 → OpenClaw 热加载
```

**API 设计**：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/skills` | GET | 技能列表（支持 category/tags/status 过滤） |
| `/api/v1/skills` | POST | 上传技能（创建 draft） |
| `/api/v1/skills/{id}` | GET/PUT/DELETE | 技能详情/更新/删除 |
| `/api/v1/skills/{id}/submit-review` | POST | 提交审核 |
| `/api/v1/skills/{id}/review` | POST | 审核操作（approve/reject + note） |
| `/api/v1/skills/{id}/deprecate` | POST | 下架 |
| `/api/v1/instances/{id}/skills` | GET | 实例已安装技能 |
| `/api/v1/instances/{id}/skills` | POST | 安装技能到实例 |
| `/api/v1/instances/{id}/skills/{skill_id}` | DELETE | 卸载技能 |
| `/api/v1/instances/{id}/skills/{skill_id}` | PATCH | 启用/禁用/配置 |

**同步机制**：
- 安装 Skill → sidecar push SKILL.md 到 `workspace/skills/<slug>/SKILL.md`
- 卸载 Skill → sidecar 删除对应目录
- OpenClaw 自动检测 `workspace/skills/` 变更并加载

**UI 设计**：

| 页面 | 功能 |
|------|------|
| **技能库**（/skills） | 卡片网格，按 category/tags 分类筛选，状态标签（approved/pending/draft），搜索 |
| **技能详情**（/skills/:id） | SKILL.md 预览、依赖信息、安装统计、审核记录 |
| **技能上传**（/skills/new） | 上传 SKILL.md 或在线编辑，自动解析 frontmatter |
| **实例技能 Tab**（实例详情页） | 已安装列表（启用/禁用/配置/卸载）+ "安装技能"按钮 |
| **审核队列**（管理员） | pending_review 列表，逐个审核（通过/拒绝 + 备注） |

**内置 Skill 预置**：

以下为 OpenClaw 常用能力，作为 `is_builtin = true` 的预置 Skill：

| Skill | 说明 | requires |
|-------|------|----------|
| web-browse | 浏览网页、提取内容 | bins: [chromium] |
| web-search | 搜索引擎查询 | env: [SEARCH_API_KEY] |
| browser-automation | 截图、表单填写、页面操作 | bins: [chromium] |
| file-operations | 文件读写、目录管理 | — |
| code-execution | 代码执行（Python/Node/Shell） | bins: [python3, node] |
| git-operations | Git 仓库操作 | bins: [git] |

#### 5.3.3 技能商店（V3.0）

在 V1.0 基础上扩展为公开市场：

- **社区 Skill 引入**：从 ClawHub 导入 → 自动提交审核流程
- **评分系统**：1–5 星用户评分 + 安装量统计
- **质量等级**：Bronze / Silver / Gold（评分 + 安装量门槛）
- **技能需求清单**：用户可提需求，管理员管理开发优先级
- **安全扫描**：自动化代码扫描（参考 ClawHub VirusTotal 集成思路）
- **版本历史**：每次更新保留历史版本，支持回滚

### 5.4 协作者（子智能体）— V2.0

- 一个灵魂作为主智能体，可配置归属的协作者（子智能体）
- 主从模式：用户 → 主灵魂 → 主灵魂调度协作者执行子任务
- 约束：不是所有 Shell 类型支持协作者模式
  - OpenClaw：支持（内置多 Agent 编排）
  - Nanobot：不支持（单 Agent 架构）
- 数据模型扩展：

```
SoulCollaborator:
  soul_id (主灵魂)
  collaborator_soul_id (协作灵魂)
  role (string, 如 "研究员"、"审稿人")
  priority (int)
```

### 5.5 团队协作模式 — V2.0

面向多人（人类 + 数字员工）协作的场景：

| 场景 | 功能 | 说明 |
|------|------|------|
| 团队文件夹 | 共享 workspace | 所有成员可访问、编写团队文件 |
| 任务面板 | 看板 / 待办 | 数字员工和人类员工共同管理任务 |
| 目标管理 | OKR/PBC | 数字员工和人类员工各自或共同负责目标 |
| 会议 | 异步/同步讨论 | 数字员工参与会议摘要、决策建议 |

**数据模型**：

```
Team:
  id, name, org_id
  members: [{ user_id | soul_id, role }]

TeamFile:
  team_id, path, content, last_editor

TeamTask:
  team_id, title, description, assignee (user_id | soul_id)
  status, priority, due_date
```

### 5.6 资源管理

#### V1.0 基础版

| 功能 | 说明 |
|------|------|
| ECS 资源概览 | SSH 采集 CPU/内存/磁盘，实例详情页展示 |
| 容器资源限制 | ✅ 已完成（deploy_service 中 CPU/内存 limits） |
| Token 消耗记录 | 从 Bridge 回复事件提取 usage，写入 token_usages 表，用户/实例/模型维度汇总 |
| Token 消耗上限 | 每用户可配置 token 预算（月度），达到上限后提醒 — **V1.1 再做，V1.0 先做统计** |

#### V2.0 进阶版

| 功能 | 说明 |
|------|------|
| ECS 容量规划 | 一台 ECS 支撑 N 个 OpenClaw 实例（每实例约 2GB 内存），自动推荐 |
| 模型 API 状态监控 | 监控各供应商 API 的可用性、延迟、限流情况 |
| 实例负载监控 | 各 OpenClaw 实例的会话数、响应时间、错误率 |
| 费用估算 | 按不同模型价格统计总费用，设置消耗上限告警 |

---

## 六、版本路线图总览

```
时间线（预估）
──────────────────────────────────────────────────────────

2026-02 ~ 2026-03（已完成）
  Phase 1-6 ✅  基础设施 + 全链路 + 同步 + 体验优化

2026-03 ~ 2026-04
  Phase 7 (V1.0 MVP)
  ├── 技能管理基础版
  ├── 聊天图片/文件支持
  ├── UI/UX 打磨
  ├── Token 统计 + 资源监控
  └── 基础权限控制 + 上线准备

2026-05 ~ 2026-07
  Phase 8-9 (V2.0)
  ├── 桌面客户端
  ├── 移动客户端
  ├── 团队协作模块
  ├── 子智能体
  ├── 多层 Soul + 语音
  └── 审核 UI + 会话历史

2026-08+
  Phase 10+ (V3.0)
  ├── 技能商店（公开市场）
  ├── 审计日志全覆盖
  ├── 多租户 + 多云
  ├── 自动扩缩容
  └── 灵魂市场 + 硬件认证

──────────────────────────────────────────────────────────
```

---

## 七、与产品规划报告的对应

| 产品路线图阶段 | 对应开发 Phase | 关键里程碑 | 状态 |
|-------------|---------------|-----------|------|
| Phase 0：预研 | Phase 1 | 架构设计、技术选型、基础 API | ✅ 完成 |
| Phase 1：MVP（产品） | Phase 1–6 | 灵魂管理、同步、部署、聊天 | ✅ 完成 |
| Phase 2：公测版 | Phase 7 (V1.0) | 技能、多模态聊天、资源监控 | **即将开始** |
| Phase 3：正式 v1.0 | Phase 8–9 (V2.0) | 多平台客户端、团队协作 | 规划中 |
| Phase 4：生态扩展 | Phase 10+ (V3.0) | 技能市场、灵魂市场、硬件认证 | 远期 |

---

## 八、风险与注意事项

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| OpenClaw 版本更新 | 配置/协议格式可能变化 | 固定验证过的版本，升级时回归测试 |
| ECS SSH 不稳定 | 部署和文件管理受影响 | SSH 连接池 + 自动重连 + 超时处理 |
| 模型 API 限流/故障 | 聊天中断 | 前端友好错误提示 + 多供应商切换 |
| sidecar 资源占用 | 小规格 ECS 负担大 | 0.5 CPU / 256M 限制，可配置 |
| 单点数据库 | 可用性风险 | V1.0 先单库，V2.0 评估主从/读写分离 |
| 浏览器 SSE 连接数限制 | 多 Tab 打开同一实例 | 单 Tab 单连接，多 Tab 共享 session storage |

---

## 九、文档索引

| 文档 | 说明 |
|------|------|
| `docs/pmm/product-strategy-report-20260225.md` | 产品愿景、路线图、竞品与风险 |
| `docs/archives/summary/legacy-phase-1-summary-and-next-steps.md` | Phase 1 Core/UI 总结、ECS/Agent 规划 |
| `docs/archives/plans/legacy-phase-2-openclaw-bridge-plan.md` | OpenClaw 部署 + Bridge 通信 + 聊天 |
| `docs/archives/plans/legacy-phase-3-full-chain-plan.md` | 全链路闭环 + Stepper 向导 + 模型选择 |
| `docs/archives/plans/legacy-phase-4-deploy-and-soul-sync-plan.md` | 灵魂注入 + 环境变量配置化 + 模板 |
| `docs/archives/plans/legacy-phase-5-file-sync-and-sidecar-plan.md` | 详情编辑 + sidecar + 文件管理 + 同步策略 |
| `docs/archives/requirements/legacy-phase-6-experience-improvements-requirement.md` | SSE + 连接池 + 部署日志 + soul.sync |
| `docs/archives/requirements/legacy-phase-7-skill-management-core-improvements-requirement.md` | Phase 7 需求细化（19 个需求 + 实现方案） |
| `docs/drafts/legacy/legacy-001-skills-management-draft-legacy-20260303.md` | 技能管理系统 PRD |
| `docs/summary/release-1.0-foundation-summary-20260303.md` | 本文 |

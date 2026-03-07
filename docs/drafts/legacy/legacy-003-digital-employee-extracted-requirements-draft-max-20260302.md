# SoulStore 产品需求提炼

> **来源**：`docs/drafts/legacy/legacy-005-digital-employee-framework-draft-max-20260302.md`、`docs/drafts/legacy/legacy-004-digital-employee-memory-system-draft-max-20260302.md`、`docs/drafts/legacy/legacy-002-digital-employee-notes-draft-max-20260302.md`
> **提炼日期**：2026-03-02
> **对应项目**：SoulStore（soul-store 仓库）

---

## 一、背景与映射关系

SoulStore 是国仪量子"数字员工"系统的基础设施平台。原始需求定义的业务概念与 SoulStore 现有模型的对应关系如下：

| 业务概念（原始需求） | SoulStore 对应模型/功能 | 当前状态 |
|---|---|---|
| 宪法层（公司级约束） | Soul 的顶层 system prompt 片段 | 部分（Soul content） |
| 技能层（岗位技能包） | Soul（每个技能一个 Soul） | ✅ 已有 Soul CRUD |
| 本地记忆层（个人偏好+历史） | workspace 下的 preferences.md + conversations/ | ✅ 文件已在 workspace |
| 桌面层（AI 生成文件） | workspace 下的 desktop/ 目录 | ✅ 文件管理已支持 |
| 数字助手（默认常驻会话） | OpenClaw 实例 + Bridge 聊天 | ✅ 已有聊天功能 |
| 技能市场 | Soul 列表 + OpenClaw 实例按 Soul 筛选 | 部分（列表已有） |
| Subagent / 多会话 | 多个 OpenClaw 实例同时运行 | ✅ 架构支持 |
| 宪法注入到 system prompt | Soul 内容在部署时写入 SOUL.md | ✅ 已有 soul-agent 同步 |
| 技能等级（Bronze/Silver/Gold） | 尚无 | ❌ 待规划 |
| 造物主分红 | 与 SoulStore 无直接关系 | — |

---

## 二、提炼需求列表

### P0：与现有架构强相关，对平台价值最高

---

#### REQ-01：多层 Soul 结构（宪法 + 技能 + 个人偏好合并注入）

**业务背景**：
原始需求明确了三层结构的组合方式：系统启动 session 时，system prompt = 宪法全文 + 技能包描述 + 用户偏好摘要。

**SoulStore 现状**：
soul-agent 将 Core 拉取的 Soul 内容写入 `SOUL.md`，OpenClaw 读取该文件作为 system prompt。目前内容是单一的 Soul content，无分层合并机制。

**需求描述**：
- Soul 数据结构增加**分层字段**：
  - `constitution`：公司级宪法文本（只读，全局共享）
  - `skill_prompt`：技能包描述（部门级维护）
  - `personal_preferences`：用户个人偏好摘要（本人可编辑）
- soul-agent 同步时将三段文本按顺序合并写入 `SOUL.md`
- Core 提供独立的宪法管理 API：`GET /api/v1/constitution/current`、`PATCH /api/v1/constitution`（仅 superadmin）
- 修改宪法后，所有新会话自动加载，**正在运行的会话不受影响**

**验收标准**：
- [ ] Soul 详情页展示三段内容（宪法/技能/偏好）分区编辑
- [ ] soul-agent SOUL.md 内容为三段合并后文本
- [ ] 宪法修改后新部署的实例使用新版宪法
- [ ] 每次同步记录使用的宪法版本（审计追溯）

---

#### REQ-02：个人记忆层 — 偏好文件管理

**业务背景**：
每个员工拥有独立的 `preferences.md`，AI 在会话中可建议更新（需用户确认），员工可手动编辑。

**SoulStore 现状**：
workspace 目录已存在且由 soul-agent 管理，文件管理 UI（Phase 6 已完成）支持读写任意文件。技术上可行，但无专门 UI 入口和约定路径。

**需求描述**：
- 在 OpenClaw 实例详情页新增"个人偏好"Tab
- 默认加载并展示 `workspace/preferences.md`（不存在时显示空白模板）
- 提供结构化编辑器（或纯文本编辑器）直接保存到 workspace
- Core 提供 `GET/PUT /api/v1/shells/openclaw/{id}/preferences` 快捷端点（内部调用文件 API）

**验收标准**：
- [ ] 个人偏好 Tab 可读取和保存 preferences.md
- [ ] 保存后 soul-agent 侧文件实时更新

---

#### REQ-03：Desktop 文件分类管理

**业务背景**：
AI 生成的所有文件按技能分类存储到 `desktop/{skill_id}/`，元数据包含生成时间、关联会话。

**SoulStore 现状**：
workspace 目录结构无约束，文件管理 UI 支持任意目录访问。

**需求描述**：
- 约定并文档化 workspace 下的标准目录结构：
  ```
  workspace/
  ├── SOUL.md              # soul-agent 同步的灵魂内容
  ├── preferences.md       # 个人偏好
  ├── conversations/       # 对话历史（JSON）
  └── desktop/             # AI 生成文件（按技能分类）
      ├── {skill_id}/
      └── reports/
  ```
- 文件管理 UI 将 `desktop/` 目录置顶显示，并展示文件元数据（创建时间）
- soul-agent 初始化 workspace 时自动创建上述目录骨架（若不存在）

**验收标准**：
- [ ] 新部署的实例 workspace 包含标准目录骨架
- [ ] 文件管理 UI 中 desktop/ 目录标有"AI 生成"标签

---

### P1：扩展现有功能，支撑多用户/多技能场景

---

#### REQ-04：SkillHub — 技能作为独立实体的管理与分发

**业务背景**：
原始需求中的技能（Skill）与 Soul 是两个独立概念：
- **Soul**：AI 的人格/身份定义（"是谁"）
- **Skill**：可复用的能力包，包含工具代码、prompt 模板、文件模板（"能做什么"）
- **Shell/ECS**：执行环境（"在哪里跑"），其 capability（已安装工具、网络权限等）决定了能加载哪些 Skill

三者关系：

- 一个 Soul 可绑定多个基础 Skill（随 Soul 一起同步到 workspace）
- 一个 Shell 因自身 capability 不同，支持不同的 Skill 子集
- 一个 OpenClaw 实例（Soul + Shell）实际可用 Skill = Soul 基础 Skill ∩ Shell 兼容 Skill

**SoulStore 现状**：
Skill 目前没有对应数据模型。Soul content 是单一 Markdown 文本，无法拆分为可复用的技能包。Shell（ECS）也没有 capability 声明。

**需求描述**：

1. **新增 Skill 数据模型**：

   ```text
   Skill:
     id, name, description, version
     owner (user_id)
     tags (string[])
     permissions (role[])       # 空 = 全员可见
     prompt_template (text)     # 注入到 system prompt 的技能描述
     tools (JSON)               # 工具声明（name, description, input_schema）
     templates (JSON)           # 文件模板路径列表
     required_capabilities (string[])  # 运行此 Skill 需要 Shell 具备的能力
     quality_level (enum: bronze/silver/gold)
   ```

2. **Soul ↔ Skill 多对多关联**：
   - Soul 可绑定多个基础 Skill（`soul_skills` 关联表）
   - soul-agent 同步时将所有绑定 Skill 的 prompt_template 追加到 SOUL.md，将 templates 文件同步到 workspace

3. **Shell capability 声明**：
   - ECS/Shell 增加 `capabilities` 字段（string 数组，如 `["python3", "docker", "internet"]`）
   - Core 在创建 OpenClaw 实例时校验：Soul 绑定的 Skill 所需 capability 是否 Shell 具备
   - 不满足时给出警告（不强制阻止）

4. **SkillHub 管理界面**：
   - 独立的"技能库"页面，展示所有 Skill 卡片（类似 npm/Docker Hub 风格）
   - 支持按 tags、quality_level 过滤
   - 每个 Skill 详情页展示：描述、工具列表、所需 capability、已绑定的 Soul 数量
   - 管理员可 CRUD Skill；普通用户只读

5. **Soul 详情页集成**：
   - Soul 编辑页新增"已绑定技能"区域，支持从 SkillHub 搜索并添加/移除 Skill

**验收标准**：

- [ ] Skill 可独立创建、编辑、删除，与 Soul 解耦
- [ ] Soul 绑定 Skill 后，soul-agent 同步到 workspace 的 SOUL.md 包含所有 Skill 的 prompt_template
- [ ] SkillHub 页面可按 tags 筛选 Skill 卡片
- [ ] Shell 设置 capabilities 后，创建实例时若 Skill 所需 capability 缺失，给出警告提示

---

#### REQ-05：会话历史持久化与摘要

**业务背景**：
每次 Bridge 会话结束后，完整对话历史保存到 `workspace/conversations/`；系统每日生成摘要文件供下次会话快速加载。

**SoulStore 现状**：
Bridge 聊天消息已存储在 Core DB（`chat_messages` 表），但未写入 workspace 文件系统，也无摘要生成机制。

**需求描述**：
- Bridge 会话结束时（实例停止 or 会话超时），Core 触发异步任务：
  - 将完整消息序列导出为 `workspace/conversations/{session_key}.json`
  - 若文件超过 100KB，压缩为 `.json.gz`
- 新增可配置的摘要生成策略（可选，依赖 LLM）：
  - 每日定时任务扫描最近会话，生成 `workspace/memory-summary.md`
  - 摘要注入到下次同步的 `SOUL.md`（作为 personal_preferences 的一部分）

**验收标准**：
- [ ] 会话结束后 workspace/conversations/ 下出现对应 JSON 文件
- [ ] 文件管理 UI 可以查看历史会话文件

---

#### REQ-06：RBAC 权限细粒度控制（技能可见性）

**业务背景**：
不同岗位员工只能看到权限内的技能（如研发可用 FMEA，销售可用 CRM 分析）。

**SoulStore 现状**：
Phase 7 已列入规划（参见 `docs/archives/requirements/legacy-phase-6-experience-improvements-requirement.md` §四），当前单用户场景暂不需要。

**需求描述**（为 Phase 7 做详细规格）：
- 用户模型增加 `roles` 字段（字符串数组，如 `["rd", "quality"]`）
- Soul 的 `permissions` 字段定义可访问该 Soul 的角色列表（空列表 = 全员可见）
- `GET /api/v1/souls` 自动按当前用户角色过滤
- 管理员可在用户管理页为用户分配/删除角色
- 超级管理员（superadmin）不受 Soul 权限限制

**验收标准**：
- [ ] 用户 A（roles=["rd"]）看不到 permissions=["sales"] 的 Soul
- [ ] superadmin 可查看所有 Soul

---

### P2：审计、质量与运营支撑

---

#### REQ-07：不可篡改操作审计日志

**业务背景**：
宪法要求所有操作记录不可篡改日志，保存至少 5 年（宪法第 5 条：全程可追溯）。

**SoulStore 现状**：
部署日志（deploy_logs）已实现（Phase 6），但仅覆盖部署操作，且无防篡改机制。

**需求描述**：
- 扩展审计日志覆盖范围：
  - Soul 内容修改（before/after diff）
  - 宪法修改（版本号、修改人、批准人）
  - 用户登录/登出、API Key 创建/删除
  - 文件管理操作（读、写、删除、上传）
- 审计日志表增加字段：`actor_id`、`action`、`resource_type`、`resource_id`、`diff`（JSON）、`ip_address`
- 审计日志**只允许 INSERT**，禁止 UPDATE/DELETE（DB 层约束 + 应用层权限）
- 管理员可在 UI 查询审计日志（按时间范围、操作类型、操作人过滤）

**验收标准**：
- [ ] Soul 内容每次修改在审计日志中有记录，包含修改前后 diff
- [ ] 审计日志无法通过任何 API 删除
- [ ] 管理员可在 UI 查看按用户/时间过滤的操作记录

---

#### REQ-08：Soul 技能质量评分

**业务背景**：
技能质量评估指标：用户评分（1-5 星）、使用频率、错误率。Gold 级需评分 ≥ 4.5，连续 2 季度使用 < 5 次降级。

**SoulStore 现状**：
Soul 无评分字段，无使用量统计。

**需求描述**：
- Soul 增加字段：`rating`（Float, 默认 null）、`rating_count`（Int）、`usage_count`（Int, 月活会话数）、`quality_level`（Enum: bronze/silver/gold）
- 用户可在实例详情页对当前绑定的 Soul 评分（1-5 星），每个用户每个 Soul 只能评一次
- 系统每月自动统计使用量更新 `usage_count`
- 管理员可在 Soul 管理页看到评分和使用量排行

**验收标准**：
- [ ] 用户可对 Soul 评分，重复评分提示"已评分"
- [ ] Soul 列表可按评分/使用量排序

---

## 三、不纳入 SoulStore 的需求

以下原始需求与 SoulStore 定位无关或属于上层应用层，不建议在 SoulStore 平台实现：

| 原始需求 | 排除原因 |
|---|---|
| 参谋长模式（高管 multi-agent 编排） | 属于上层应用，需独立 AI 编排服务，SoulStore 提供基础设施即可 |
| 技能包 Git PR 审核流程 | 属于内部研发流程，与平台无关 |
| 造物主分红计算与发放 | 属于人事/财务系统，与 SoulStore 无关 |
| 数字员工宪法 10 条内容本身 | 是 Soul content 的一部分，由用户填写，非平台功能 |
| 每日工作汇报、日历集成 | 属于具体技能包的工具调用，非平台核心 |
| 模型选择（step-3.5-flash / Gemini Pro） | 属于 OpenClaw 实例的配置，可通过现有 model provider 设置支持 |

---

## 四、建议迭代计划

| Phase | 主要工作 | 对应需求 |
|---|---|---|
| **Phase 7**（当前规划中）| Soul 审核 UI、ECS 监控、RBAC | REQ-06、REQ-07 |
| **Phase 8** | 多层 Soul 结构、技能市场 | REQ-01、REQ-04 |
| **Phase 9** | 个人记忆层、Desktop 分类、会话历史 | REQ-02、REQ-03、REQ-05 |
| **Phase 10** | Soul 评分、使用量统计、质量认证 | REQ-08 |

---

## 五、与现有 Phase 规划的对应

| 现有 Phase 文档提到 | 对应本文需求 | 备注 |
|---|---|---|
| Phase 7 建议：Soul 变更审核 UI | REQ-07（审计日志扩展） | 审计是基础，diff UI 在上层 |
| Phase 7 建议：RBAC 权限细粒度 | REQ-06 | 已有规划，本文补充详细规格 |
| 产品路线图 Phase 4：灵魂市场 | REQ-04（技能市场）、REQ-08（评分） | 市场需要评分和分类支撑 |
| 产品路线图 Phase 4：能力市场 | REQ-01（多层 Soul）+ 技能包体系 | 能力 = 技能包 = 不同 Soul |

# PRD: SoulStore 技能管理系统

> **版本**：v1.0
> **日期**：2026-03-03
> **需求 ID**：V1-03 / V1-04
> **优先级**：P0
> **状态**：待评审

---

## 1. 背景与目标

### 1.1 背景

SoulStore 当前已完成 Phase 1–6，具备灵魂管理、OpenClaw 实例部署、双向同步、聊天等核心能力。但 OpenClaw 实例的能力扩展（安装 Skill）尚无管理手段，用户需手动操作 Shell 内部文件。

OpenClaw 生态中，ClawHub 已托管 5,700+ 社区 Skill，但其"先发布后审核"模式在 2026-02 爆发 ClawHavoc 安全事件（341 个恶意 Skill），暴露了企业场景下无审核机制的风险。

### 1.2 目标

1. 在 SoulStore 后台实现 Skill 的**全生命周期管理**（上传 → 审核 → 上架 → 安装 → 卸载 → 下架）
2. Skill 安装给 **OpenClaw 实例**（非 Soul），与 Shell 运行时环境对应
3. 兼容 **OpenClaw 原生 SKILL.md 格式**，可从 ClawHub 导入社区 Skill
4. 实现**先审核后上架**的企业级安全管控
5. 安装时自动**校验依赖兼容性**（bins/env/os）

### 1.3 非目标（V1.0 不做）

- Skill 组合编排 / 自动调度（V2.0+）
- 自然语言创建 Skill（V2.0+）
- 公开技能商店 / 评分系统（V3.0）
- ClawHub 自动导入同步（V3.0）
- Skill 沙箱隔离执行（依赖 OpenClaw 运行时，SoulStore 不额外隔离）

---

## 2. 行业调研摘要

> 完整调研见 `docs/summary/release-1.0-foundation-summary-20260303.md` § 5.3.1

| 维度 | ClawHub (OpenClaw) | Dify Plugin | Coze Skill |
|------|-------------------|-------------|------------|
| **定义格式** | SKILL.md (Markdown+YAML) | Python 包 + manifest | 自然语言/可视化 |
| **安装粒度** | 目录级，workspace/全局 | 独立包，热插拔 | 平台内绑定 |
| **运行时** | Agent 进程内 | 独立子进程/Lambda | 平台托管 |
| **依赖声明** | requires.bins/env/config | manifest 权限声明 | 平台自动解析 |
| **审核机制** | 开放发布 → 事后审核 | 严格预审核 | 平台审核 |
| **安全模型** | VirusTotal 扫描 + 举报 | 进程隔离 + 权限声明 | 沙箱隔离 |

**关键决策依据**：
- SoulStore 是私有化部署，必须**先审核后上架**（对标 Dify，而非 ClawHub 开放模式）
- Skill 运行在 OpenClaw Shell 内部，格式必须**兼容 SKILL.md 标准**
- 企业内部团队会自研 Skill + 选择性引入社区 Skill，需**双轨支持**

---

## 3. Skill 格式规范

### 3.1 兼容 OpenClaw SKILL.md 标准

每个 Skill 是一个目录，核心文件为 `SKILL.md`：

```
skills/
  my-skill/
    SKILL.md          # Markdown + YAML frontmatter（OpenClaw 标准格式）
    helper.py         # 可选辅助脚本
    config.json       # 可选配置文件
    .clawhubignore    # 可选发布忽略规则
```

### 3.2 SKILL.md 格式示例

```yaml
---
name: todoist-cli
description: "管理 Todoist 任务：创建、查询、更新、删除待办事项"
version: 1.2.0
metadata:
  openclaw:
    requires:
      env:
        - TODOIST_API_KEY
      bins:
        - curl
    primaryEnv: TODOIST_API_KEY
    emoji: "✅"
    homepage: https://github.com/example/todoist-cli
---

# Todoist CLI

你是一个 Todoist 任务管理助手。当用户需要管理待办事项时，使用以下工具...

## 使用说明

- 创建任务：`todoist add "任务名称"`
- 查看任务：`todoist list`
- 完成任务：`todoist complete <id>`

## 注意事项

- 优先使用用户的自然语言描述理解意图
- 创建任务时默认优先级为 P4（普通）
```

### 3.3 关键 Frontmatter 字段

| 字段 | 必填 | 说明 |
|------|------|------|
| `name` | ✅ | Skill 唯一标识（slug 格式：`^[a-z0-9][a-z0-9-]*$`） |
| `description` | ✅ | 简短描述，用于搜索和 AI 推理 |
| `version` | ✅ | 语义化版本号 |
| `metadata.openclaw.requires.env` | 否 | 需要的环境变量列表 |
| `metadata.openclaw.requires.bins` | 否 | 需要的 CLI 二进制列表 |
| `metadata.openclaw.os` | 否 | 平台限制（darwin/linux/win32） |
| `metadata.openclaw.primaryEnv` | 否 | 主凭证环境变量 |
| `metadata.openclaw.install` | 否 | 依赖自动安装规范 |
| `user-invocable` | 否 | 是否暴露为用户斜杠命令（默认 true） |
| `disable-model-invocation` | 否 | 是否排除出模型提示（默认 false） |

---

## 4. 数据模型

### 4.1 Skill 表

SoulStore 在 Core DB 中维护 Skill 的管理元数据，不修改 SKILL.md 原始内容。

```sql
CREATE TABLE skills (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug            VARCHAR(128) UNIQUE NOT NULL,    -- 对应 SKILL.md name
    display_name    VARCHAR(256) NOT NULL,            -- 展示名称
    description     TEXT,                             -- 来自 SKILL.md description
    version         VARCHAR(32) NOT NULL,             -- semver
    author_id       UUID REFERENCES users(id),        -- 上传者
    category        VARCHAR(32) NOT NULL DEFAULT 'tool',  -- tool / strategy / integration
    tags            VARCHAR(64)[] DEFAULT '{}',       -- 标签数组
    status          VARCHAR(32) NOT NULL DEFAULT 'draft',
        -- draft / pending_review / approved / rejected / deprecated
    skill_content   TEXT NOT NULL,                    -- SKILL.md 完整内容
    extra_files     JSONB DEFAULT '{}',               -- 附加文件 { "helper.py": "content..." }
    requires_env    VARCHAR(128)[] DEFAULT '{}',      -- 解析自 metadata.openclaw.requires.env
    requires_bins   VARCHAR(128)[] DEFAULT '{}',      -- 解析自 metadata.openclaw.requires.bins
    requires_os     VARCHAR(32)[]  DEFAULT '{}',      -- 解析自 metadata.openclaw.os
    is_builtin      BOOLEAN DEFAULT FALSE,            -- 内置 vs 用户上传
    review_note     TEXT,                             -- 审核备注
    reviewed_by     UUID REFERENCES users(id),        -- 审核人
    reviewed_at     TIMESTAMPTZ,
    install_count   INTEGER DEFAULT 0,                -- 安装计数
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_skills_status ON skills(status);
CREATE INDEX idx_skills_category ON skills(category);
CREATE INDEX idx_skills_tags ON skills USING GIN(tags);
```

### 4.2 InstanceSkill 关联表

Skill 安装给具体 OpenClaw 实例（非 Soul）。

```sql
CREATE TABLE instance_skills (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instance_id     UUID NOT NULL REFERENCES openclaw_instances(id) ON DELETE CASCADE,
    skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    enabled         BOOLEAN DEFAULT TRUE,
    config          JSONB DEFAULT '{}',              -- per-instance 配置（apiKey 等）
    installed_at    TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(instance_id, skill_id)
);

CREATE INDEX idx_instance_skills_instance ON instance_skills(instance_id);
```

### 4.3 状态机

```
           ┌──────────────────────────────────┐
           │                                  ▼
  draft ──→ pending_review ──→ approved ──→ deprecated
                │                              ▲
                └──→ rejected ─ (修改后重新提交) ─┘
```

| 状态 | 说明 | 可执行操作 |
|------|------|-----------|
| `draft` | 初始状态，可编辑内容 | 编辑、删除、提交审核 |
| `pending_review` | 等待管理员审核 | 审核通过/拒绝 |
| `approved` | 审核通过，可安装 | 下架、编辑（创建新版本） |
| `rejected` | 审核未通过 | 查看审核备注、修改后重新提交 |
| `deprecated` | 已下架 | 重新上架（回到 approved） |

---

## 5. API 设计

### 5.1 Skill CRUD & 审核

| 端点 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `GET /api/v1/skills` | GET | 认证用户 | 技能列表（支持 category/tags/status 过滤，分页） |
| `POST /api/v1/skills` | POST | 认证用户 | 上传技能（创建 draft） |
| `GET /api/v1/skills/{id}` | GET | 认证用户 | 技能详情 |
| `PUT /api/v1/skills/{id}` | PUT | 作者/管理员 | 更新技能（仅 draft/rejected 状态） |
| `DELETE /api/v1/skills/{id}` | DELETE | 作者/管理员 | 删除技能（仅 draft 状态） |
| `POST /api/v1/skills/{id}/submit-review` | POST | 作者 | 提交审核（draft/rejected → pending_review） |
| `POST /api/v1/skills/{id}/review` | POST | 管理员 | 审核操作（approve/reject + note） |
| `POST /api/v1/skills/{id}/deprecate` | POST | 管理员 | 下架（approved → deprecated） |
| `POST /api/v1/skills/{id}/restore` | POST | 管理员 | 重新上架（deprecated → approved） |

### 5.2 实例技能安装

| 端点 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `GET /api/v1/instances/{id}/skills` | GET | 认证用户 | 实例已安装技能列表 |
| `POST /api/v1/instances/{id}/skills` | POST | 管理员 | 安装技能到实例（自动校验依赖） |
| `DELETE /api/v1/instances/{id}/skills/{skill_id}` | DELETE | 管理员 | 卸载技能 |
| `PATCH /api/v1/instances/{id}/skills/{skill_id}` | PATCH | 管理员 | 启用/禁用/更新配置 |

### 5.3 请求/响应示例

#### 上传技能

```http
POST /api/v1/skills
Content-Type: application/json

{
  "display_name": "Todoist 任务管理",
  "category": "tool",
  "tags": ["productivity", "todo"],
  "skill_content": "---\nname: todoist-cli\ndescription: ...\n---\n# Todoist CLI\n...",
  "extra_files": {
    "config.json": "{\"default_priority\": 4}"
  }
}
```

响应：
```json
{
  "id": "uuid",
  "slug": "todoist-cli",
  "display_name": "Todoist 任务管理",
  "status": "draft",
  "version": "1.0.0",
  "requires_env": ["TODOIST_API_KEY"],
  "requires_bins": ["curl"],
  "requires_os": [],
  "created_at": "2026-03-03T10:00:00Z"
}
```

#### 安装技能到实例

```http
POST /api/v1/instances/{instance_id}/skills
Content-Type: application/json

{
  "skill_id": "uuid",
  "config": {
    "apiKey": "sk-xxx"
  }
}
```

响应（依赖校验通过）：
```json
{
  "id": "uuid",
  "instance_id": "uuid",
  "skill_id": "uuid",
  "enabled": true,
  "config": {"apiKey": "sk-xxx"},
  "installed_at": "2026-03-03T10:05:00Z"
}
```

响应（依赖校验失败，HTTP 422）：
```json
{
  "detail": "依赖兼容性检查未通过",
  "incompatible": {
    "missing_bins": ["curl"],
    "missing_env": ["TODOIST_API_KEY"]
  }
}
```

#### 审核操作

```http
POST /api/v1/skills/{id}/review
Content-Type: application/json

{
  "action": "approve",
  "note": "代码安全，依赖声明完整"
}
```

---

## 6. 同步机制

### 6.1 安装同步

```
Core API (安装 Skill)
       ↓
  写入 instance_skills 表
       ↓
  通过 Bridge WS 发送 skill.install 事件
       ↓
  sidecar 接收事件
       ↓
  写入 workspace/skills/<slug>/SKILL.md（及附加文件）
       ↓
  OpenClaw skills watcher 检测到变更 → 热加载
```

### 6.2 卸载同步

```
Core API (卸载 Skill)
       ↓
  删除 instance_skills 记录
       ↓
  通过 Bridge WS 发送 skill.uninstall 事件
       ↓
  sidecar 接收事件
       ↓
  删除 workspace/skills/<slug>/ 目录
       ↓
  OpenClaw 下次会话不再加载该 Skill
```

### 6.3 启用/禁用同步

```
Core API (PATCH enabled=false)
       ↓
  更新 instance_skills.enabled
       ↓
  通过 Bridge WS 发送 skill.config 事件
       ↓
  sidecar 修改 openclaw.json → skills.entries.<slug>.enabled = false
       ↓
  OpenClaw skills watcher 检测到配置变更
```

### 6.4 sidecar 扩展

soul-agent sidecar 需新增以下能力：

| 能力 | 说明 |
|------|------|
| 处理 `skill.install` 事件 | 将 SKILL.md + extra_files 写入 workspace/skills/ |
| 处理 `skill.uninstall` 事件 | 删除 workspace/skills/<slug>/ 目录 |
| 处理 `skill.config` 事件 | 修改 openclaw.json 中 skill 的 enabled/config |
| 启动时同步 | pull 已安装 Skill 列表，确保 workspace/skills/ 与 DB 一致 |

---

## 7. Shell 依赖声明（V1-04）

### 7.1 OpenClaw 实例新增字段

```sql
ALTER TABLE openclaw_instances ADD COLUMN
    available_bins   VARCHAR(128)[] DEFAULT '{}',   -- Shell 中已安装的二进制
    available_env    VARCHAR(128)[] DEFAULT '{}',   -- Shell 中已配置的环境变量
    platform_os      VARCHAR(32) DEFAULT 'linux';   -- Shell 运行平台
```

### 7.2 依赖采集

实例部署完成后（或手动触发），通过 sidecar 采集 Shell 环境信息：

```bash
# 采集已安装二进制
which curl jq git python3 node chromium 2>/dev/null | xargs -I{} basename {}

# 采集已配置环境变量
env | grep -E '^[A-Z_]+=' | cut -d= -f1

# 采集平台
uname -s | tr '[:upper:]' '[:lower:]'
```

采集结果上报 Core，写入 `openclaw_instances` 表。

### 7.3 兼容性校验逻辑

安装 Skill 时，Core 自动校验：

```python
def check_compatibility(skill: Skill, instance: OpenClawInstance) -> dict:
    missing_bins = [b for b in skill.requires_bins if b not in instance.available_bins]
    missing_env = [e for e in skill.requires_env if e not in instance.available_env]
    os_mismatch = skill.requires_os and instance.platform_os not in skill.requires_os

    if missing_bins or missing_env or os_mismatch:
        return {
            "compatible": False,
            "missing_bins": missing_bins,
            "missing_env": missing_env,
            "os_mismatch": os_mismatch,
        }
    return {"compatible": True}
```

---

## 8. UI 设计

### 8.1 页面清单

| 页面 | 路由 | 说明 |
|------|------|------|
| 技能库 | `/skills` | 所有已上架技能的卡片网格 |
| 技能详情 | `/skills/:id` | SKILL.md 预览、依赖信息、安装统计 |
| 上传技能 | `/skills/new` | 上传或在线编辑 SKILL.md |
| 审核队列 | `/skills/review` | 管理员专用，待审核技能列表 |
| 实例技能 Tab | 实例详情页内 | 已安装 Skill 管理 |

### 8.2 技能库页面

```
┌─────────────────────────────────────────────────────────┐
│  技能库                              [+ 上传技能]       │
│                                                         │
│  分类: [全部] [工具] [策略] [集成]    搜索: [________]  │
│                                                         │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐       │
│  │ ✅ Todoist  │ │ 🔍 Web搜索  │ │ 🌐 浏览网页 │       │
│  │ 任务管理     │ │ 搜索引擎查询 │ │ 网页内容提取 │       │
│  │             │ │             │ │             │       │
│  │ v1.2.0      │ │ v2.0.1      │ │ v1.5.0      │       │
│  │ 📦 12 安装  │ │ 📦 45 安装  │ │ 📦 38 安装  │       │
│  │ [approved]  │ │ [approved]  │ │ [approved]  │       │
│  └─────────────┘ └─────────────┘ └─────────────┘       │
│                                                         │
│  ┌─────────────┐ ┌─────────────┐                       │
│  │ 📝 日报生成 │ │ 📊 数据分析 │                       │
│  │ 自动生成工... │ │ CSV/Excel.. │                       │
│  │             │ │             │                       │
│  │ v0.3.0      │ │ v1.0.0      │                       │
│  │ [draft]     │ │ [pending]   │                       │
│  └─────────────┘ └─────────────┘                       │
└─────────────────────────────────────────────────────────┘
```

### 8.3 实例详情页 — 技能 Tab

```
┌─────────────────────────────────────────────────────────┐
│  OpenClaw 实例: 产品经理助手                            │
│                                                         │
│  [概览] [文件] [技能] [日志] [配置]                     │
│  ─────────────────────────────────────────────          │
│                                                         │
│  已安装技能 (3)                      [+ 安装技能]       │
│                                                         │
│  ┌───────────────────────────────────────────────┐      │
│  │ ✅ Todoist 任务管理  v1.2.0                   │      │
│  │ 状态: 已启用  │  配置: apiKey=sk-***          │      │
│  │                        [配置] [禁用] [卸载]   │      │
│  ├───────────────────────────────────────────────┤      │
│  │ 🔍 Web 搜索  v2.0.1                          │      │
│  │ 状态: 已启用  │  配置: apiKey=sk-***          │      │
│  │                        [配置] [禁用] [卸载]   │      │
│  ├───────────────────────────────────────────────┤      │
│  │ 📁 文件操作  v1.0.0  [内置]                   │      │
│  │ 状态: 已启用  │  无需配置                      │      │
│  │                        [禁用]                 │      │
│  └───────────────────────────────────────────────┘      │
│                                                         │
│  Shell 环境信息                                         │
│  平台: linux │ bins: curl,git,python3,node │ env: 5 个  │
└─────────────────────────────────────────────────────────┘
```

### 8.4 审核队列页面（管理员）

```
┌─────────────────────────────────────────────────────────┐
│  技能审核队列                                           │
│                                                         │
│  待审核 (2)                                             │
│                                                         │
│  ┌───────────────────────────────────────────────┐      │
│  │ 📝 日报生成  v0.3.0        提交人: 张三       │      │
│  │ 提交时间: 2026-03-03 10:00                    │      │
│  │ 依赖: bins=[python3]  env=[]                  │      │
│  │                                               │      │
│  │ [查看 SKILL.md]  [通过 ✓]  [拒绝 ✗]          │      │
│  ├───────────────────────────────────────────────┤      │
│  │ 📊 数据分析  v1.0.0        提交人: 李四       │      │
│  │ 提交时间: 2026-03-03 09:30                    │      │
│  │ 依赖: bins=[python3,pip]  env=[DB_URL]        │      │
│  │                                               │      │
│  │ [查看 SKILL.md]  [通过 ✓]  [拒绝 ✗]          │      │
│  └───────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────┘
```

---

## 9. 内置 Skill 预置

以下为 OpenClaw 常用能力，作为 `is_builtin = true` 预置在系统中，无需审核即可安装：

| Skill Slug | 名称 | 说明 | requires |
|------------|------|------|----------|
| `web-browse` | 浏览网页 | 访问 URL、提取网页内容 | bins: [chromium] |
| `web-search` | 搜索引擎 | 执行搜索查询并返回结果 | env: [SEARCH_API_KEY] |
| `browser-automation` | 浏览器操作 | 截图、表单填写、页面交互 | bins: [chromium] |
| `file-operations` | 文件操作 | 文件/目录的读写和管理 | — |
| `code-execution` | 代码执行 | 运行 Python/Node/Shell 脚本 | bins: [python3, node] |
| `git-operations` | Git 操作 | 仓库克隆、提交、分支管理 | bins: [git] |

---

## 10. 实现计划

### 10.1 后端（soulstore-core）

| 步骤 | 内容 | 预估 |
|------|------|------|
| 1 | DB 迁移：skills + instance_skills 表 | 0.5d |
| 2 | SQLAlchemy 模型：Skill, InstanceSkill | 0.5d |
| 3 | Skill CRUD API + Pydantic schema | 1d |
| 4 | 审核流程 API（submit-review / review / deprecate / restore） | 0.5d |
| 5 | SKILL.md 解析器（frontmatter 提取 requires/version/description） | 0.5d |
| 6 | 实例技能安装/卸载 API + 兼容性校验 | 1d |
| 7 | Shell 依赖声明字段 + 采集上报 API | 0.5d |
| 8 | Bridge WS 事件：skill.install / skill.uninstall / skill.config | 0.5d |
| 9 | 内置 Skill 种子数据 | 0.5d |
| 10 | 单元测试 | 1d |

### 10.2 Sidecar（soul-agent）

| 步骤 | 内容 | 预估 |
|------|------|------|
| 1 | 处理 skill.install/uninstall/config 事件 | 1d |
| 2 | 启动时同步 workspace/skills/ 与 Core 一致 | 0.5d |
| 3 | Shell 环境采集（bins/env/os）上报 | 0.5d |

### 10.3 前端（soul-ui）

| 步骤 | 内容 | 预估 |
|------|------|------|
| 1 | 技能库页面（卡片网格 + 分类筛选 + 搜索） | 1d |
| 2 | 技能详情页（SKILL.md 渲染 + 依赖 + 安装统计） | 0.5d |
| 3 | 上传/编辑技能页面 | 1d |
| 4 | 审核队列页面 | 0.5d |
| 5 | 实例详情页"技能"Tab（安装/卸载/启禁/配置） | 1d |

### 10.4 总预估

- 后端：6.5d
- Sidecar：2d
- 前端：4d
- **合计：约 1.5 周**（含联调测试）

---

## 11. 测试要点

### 11.1 后端测试

- [ ] Skill CRUD（创建/读取/更新/删除）
- [ ] SKILL.md frontmatter 解析（正常 / 缺少字段 / 格式错误）
- [ ] 状态机流转（draft → pending → approved / rejected → deprecated）
- [ ] 非法状态转换拒绝（如 draft 直接到 approved）
- [ ] 安装到实例 + 兼容性校验通过
- [ ] 安装到实例 + 兼容性校验失败（missing_bins / missing_env / os_mismatch）
- [ ] 重复安装幂等性
- [ ] 卸载后 instance_skills 记录清除
- [ ] 内置 Skill 不可删除
- [ ] 权限校验（普通用户不可审核、不可安装到他人实例）

### 11.2 集成测试

- [ ] 安装 Skill → sidecar 写入 workspace/skills/ → OpenClaw 加载
- [ ] 卸载 Skill → sidecar 删除目录
- [ ] 禁用/启用 → sidecar 修改 openclaw.json
- [ ] 实例重启后 Skill 仍存在
- [ ] Shell 环境采集上报准确性

### 11.3 前端测试

- [ ] 技能库列表渲染、分类筛选、搜索
- [ ] 上传 SKILL.md 自动解析 frontmatter
- [ ] 审核通过/拒绝流程
- [ ] 实例安装/卸载技能交互
- [ ] 依赖不兼容时的提示展示

---

## 12. V3.0 技能商店展望

在 V1.0 基础上，V3.0 将扩展为公开市场：

| 功能 | 说明 |
|------|------|
| 社区 Skill 导入 | 从 ClawHub 导入 → 自动进入审核流程 |
| 评分系统 | 1–5 星用户评分 + 安装量统计 |
| 质量等级 | Bronze / Silver / Gold（评分 + 安装量门槛） |
| 技能需求清单 | 用户提需求，管理员管理开发优先级 |
| 安全扫描 | 自动化代码扫描（参考 ClawHub VirusTotal 集成） |
| 版本历史 | 每次更新保留历史版本，支持回滚 |

---

## 附录：参考资料

- [OpenClaw Skills 文档](https://docs.openclaw.ai/tools/skills)
- [ClawHub Skill Format Spec](https://github.com/openclaw/clawhub/blob/main/docs/skill-format.md)
- [ClawHub 官方仓库](https://github.com/openclaw/clawhub)
- [Dify Plugin System Design](https://dify.ai/blog/dify-plugin-system-design-and-implementation)
- [Coze 2.0 发布](https://news.aibase.com/news/24737)

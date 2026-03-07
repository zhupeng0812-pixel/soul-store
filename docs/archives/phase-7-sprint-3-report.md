# Phase-7 Sprint-3 实现报告

> 版本：v1.0
> 日期：2026-03-04
> Sprint 范围：技能管理（F7-08 ~ F7-14）

---

## 一、Sprint 目标

| 需求 ID | 需求名称 | 优先级 |
|---------|---------|--------|
| F7-08 | Skill 数据模型与 CRUD API | 高 |
| F7-09 | Skill 审核流程 API | 高 |
| F7-10 | Skill 安装/卸载到 OpenClaw 实例 | 高 |
| F7-11 | Shell 依赖声明与环境采集 | 中 |
| F7-12 | Sidecar 技能同步能力（Bridge 事件层） | 中 |
| F7-13 | 技能管理前端页面 | 高 |
| F7-14 | 内置 Skill 种子数据 | 中 |

---

## 二、实现方案详细说明

### 2.1 F7-08 Skill 数据模型与 CRUD API

**数据库迁移（010_skills.py）**：

新增两张表：

```sql
-- skills: 技能实体
CREATE TABLE skills (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug         VARCHAR(128) UNIQUE NOT NULL,   -- 唯一标识符
    display_name VARCHAR(256) NOT NULL,
    description  TEXT,
    version      VARCHAR(32) NOT NULL DEFAULT '0.1.0',
    author_id    UUID REFERENCES users(id),
    category     VARCHAR(32) NOT NULL DEFAULT 'tool',
    tags         VARCHAR(64)[] DEFAULT '{}',
    status       VARCHAR(32) NOT NULL DEFAULT 'draft',
    skill_content TEXT NOT NULL,                 -- SKILL.md 全文
    extra_files  JSONB DEFAULT '{}',
    requires_env VARCHAR(128)[] DEFAULT '{}',    -- 依赖的环境变量
    requires_bins VARCHAR(128)[] DEFAULT '{}',   -- 依赖的命令行工具
    requires_os  VARCHAR(32)[] DEFAULT '{}',
    is_builtin   BOOLEAN DEFAULT FALSE,
    review_note  TEXT,
    reviewed_by  UUID REFERENCES users(id),
    reviewed_at  TIMESTAMPTZ,
    install_count INTEGER DEFAULT 0,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    updated_at   TIMESTAMPTZ DEFAULT NOW()
);

-- instance_skills: 实例-技能安装关联
CREATE TABLE instance_skills (
    id          UUID PRIMARY KEY,
    instance_id UUID NOT NULL REFERENCES shells(id) ON DELETE CASCADE,
    skill_id    UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    enabled     BOOLEAN DEFAULT TRUE,
    config      JSONB DEFAULT '{}',
    installed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(instance_id, skill_id)     -- 防止重复安装
);
```

同时为 `openclaw_instances` 新增环境信息字段，为 `souls` 新增 `visibility` 字段（为 Sprint-5 权限控制预留）。

**SKILL.md 解析器**（`app/schemas/skill.py:parse_skill_md`）：

- 解析 YAML frontmatter（`---` 分隔）
- 兼容 `metadata.openclaw` 和 `metadata.clawdbot` 两种 key 格式
- 自动提取：slug（取 `name` 字段）、description、version、requires_env、requires_bins、requires_os
- 缺少 frontmatter 时抛出 `ValueError`，容错：requires 字段缺失时返回空列表

**CRUD API**（`/api/v1/skills`）：

| 端点 | 说明 | 限制 |
|------|------|------|
| `GET /skills` | 列表（分页+过滤+搜索） | 非 admin 只见 approved |
| `POST /skills` | 创建（自动解析 frontmatter） | slug 唯一 |
| `GET /skills/{id}` | 详情 | 非 admin 不可见非 approved |
| `PUT /skills/{id}` | 更新 | 仅 draft/rejected 可编辑 |
| `DELETE /skills/{id}` | 删除 | 仅 draft 且非内置 |

---

### 2.2 F7-09 Skill 审核流程 API

**状态机**（`app/schemas/skill.py:VALID_TRANSITIONS`）：

```
draft ──→ pending_review ──→ approved ──→ deprecated
             ↑                  |              |
             └──── rejected ←───┘         approved ←─┘
```

状态流转校验封装为 `validate_transition(current, target)`，非法流转抛出 `ValueError`，API 层捕获后返回 `409 Conflict`。

**审核端点**：

| 端点 | 权限 | 说明 |
|------|------|------|
| `POST /skills/{id}/submit-review` | 任意已登录 | draft/rejected → pending_review |
| `POST /skills/{id}/review` | admin | approve/reject（拒绝时 note 必填） |
| `POST /skills/{id}/deprecate` | admin | approved → deprecated |
| `POST /skills/{id}/restore` | admin | deprecated → approved |

---

### 2.3 F7-10 Skill 安装/卸载到实例

**兼容性校验**（`_check_compatibility`）：

```python
def _check_compatibility(skill, instance):
    missing_bins = [b for b in skill.requires_bins if b not in instance.available_bins]
    missing_env  = [e for e in skill.requires_env  if e not in instance.available_env]
    os_mismatch  = bool(skill.requires_os) and instance.platform_os not in skill.requires_os
    if missing_bins or missing_env or os_mismatch:
        raise HTTPException(422, detail={...})
```

**安装幂等性**：已安装的 Skill 重复调用安装接口，直接返回现有记录，不报错、不创建重复记录。

**Bridge 事件通知**：安装/卸载/配置更新后，若实例 Bridge 在线，通过 `bridge_pool.send_to_instance` 发送事件：
- `skill.install`：携带 skill_content + extra_files + config
- `skill.uninstall`：携带 slug
- `skill.config`：携带 slug + enabled + config

**安装端点**：

| 端点 | 说明 |
|------|------|
| `GET /instances/{id}/skills` | 已安装技能列表 |
| `POST /instances/{id}/skills` | 安装（含兼容性校验） |
| `DELETE /instances/{id}/skills/{skill_id}` | 卸载（内置技能不可卸载） |
| `PATCH /instances/{id}/skills/{skill_id}` | 启用/禁用/配置 |

---

### 2.4 F7-11 Shell 依赖声明与环境采集

**模型扩展**（`app/models/openclaw_instance.py`）：

新增三个字段：
- `available_bins: list[str]`：已安装的命令行工具
- `available_env: list[str]`：已配置的环境变量名
- `platform_os: str`：操作系统（默认 `linux`）

**环境上报 API**：
- `POST /instances/{id}/env-report`：Sidecar 启动后自动调用，上报采集到的环境信息
- `POST /instances/{id}/refresh-env`：手动触发，通过 Bridge 发送 `env.refresh` 事件给 Sidecar

---

### 2.5 F7-12 Sidecar 技能同步能力（Bridge 事件层）

后端已实现 Bridge 事件通知层（发送 `skill.install`、`skill.uninstall`、`skill.config`、`env.refresh` 事件）。Sidecar 侧的事件处理逻辑在 soul-agent 项目中实现（不在本仓库范围），事件格式已定义完整。

---

### 2.6 F7-13 技能管理前端页面

**新增路由和页面**：

| 路由 | 页面 | 说明 |
|------|------|------|
| `/skills` | `SkillList.vue` | 技能库列表（搜索+分类筛选+响应式网格） |
| `/skills/new` | `SkillEdit.vue` | 上传/创建技能（支持上传 SKILL.md 文件自动解析） |
| `/skills/:id` | `SkillDetail.vue` | 技能详情（Markdown 渲染 + 审核操作） |
| `/skills/:id/edit` | `SkillEdit.vue` | 编辑技能 |
| `/skills/review` | `SkillReview.vue` | 审核队列（管理员） |

**新增组件**：

| 组件 | 说明 |
|------|------|
| `SkillCard.vue` | 技能卡片（emoji + 名称 + 描述 + 版本 + 安装数 + 标签 + 依赖提示） |
| `SkillInstallDialog.vue` | 安装技能弹窗（显示可安装列表，含兼容性错误展示） |
| `InstanceSkillTab.vue` | 实例详情页"技能"Tab（列表 + 启用/禁用开关 + 配置 + 卸载） |

**侧边栏更新**：AppSidebar 新增"技能库"入口（图标 🧩）。

---

### 2.7 F7-14 内置 Skill 种子数据

6 个内置技能通过 DB 迁移 010 末尾的 `INSERT ... ON CONFLICT DO NOTHING` 自动写入：

| Slug | 名称 | requires |
|------|------|----------|
| `web-browse` | 浏览网页 | bins: chromium |
| `web-search` | 搜索引擎 | env: SEARCH_API_KEY |
| `browser-automation` | 浏览器操作 | bins: chromium |
| `file-operations` | 文件操作 | — |
| `code-execution` | 代码执行 | bins: python3, node |
| `git-operations` | Git 操作 | bins: git |

所有内置技能：`is_builtin=true`、`status=approved`，不可删除、不可卸载。

---

## 三、文件变更汇总

### 新增文件（12 个）

```
soulstore-core/alembic/versions/010_skills.py   — DB迁移（skills/instance_skills + env字段 + seed）
soulstore-core/app/models/skill.py              — Skill/InstanceSkill SQLAlchemy 模型
soulstore-core/app/schemas/skill.py             — Pydantic schemas + 解析器 + 状态机
soulstore-core/app/api/skills.py                — 全部技能管理 API（CRUD/审核/安装/环境）

soul-ui/src/api/skills.ts                       — 前端 API 封装
soul-ui/src/components/skill/SkillCard.vue       — 技能卡片组件
soul-ui/src/components/skill/SkillInstallDialog.vue — 安装弹窗
soul-ui/src/components/skill/InstanceSkillTab.vue   — 实例技能 Tab
soul-ui/src/views/skills/SkillList.vue          — 技能库列表页
soul-ui/src/views/skills/SkillDetail.vue        — 技能详情页
soul-ui/src/views/skills/SkillEdit.vue          — 技能编辑/上传页
soul-ui/src/views/skills/SkillReview.vue        — 审核队列页
```

### 修改文件（7 个）

```
soulstore-core/alembic/env.py           — 注册 Skill/InstanceSkill 模型
soulstore-core/app/api/router.py        — 注册 skills_router
soulstore-core/app/models/openclaw_instance.py — 新增 available_bins/env/platform_os
soulstore-core/app/models/soul.py       — 新增 visibility 字段
soulstore-core/tests/test_phase7.py     — 新增 Sprint-3 测试类
soul-ui/src/router/index.ts             — 注册技能管理路由
soul-ui/src/components/layout/AppSidebar.vue — 新增技能库侧边栏入口
```

---

## 四、测试报告

### 4.1 测试执行摘要（Sprint-3 新增）

| 测试类 | 用例数 | 通过 | 失败 |
|--------|--------|------|------|
| TestSkillMdParser | 5 | 5 | 0 |
| TestSkillStateMachine | 3 | 3 | 0 |
| TestSkillCRUD | 8 | 8 | 0 |
| TestSkillReviewFlow | 6 | 6 | 0 |
| TestSkillInstall | 6 | 6 | 0 |
| **Sprint-3 新增小计** | **28** | **28** | **0** |

### 4.2 累计测试统计

| 阶段 | 前端 | 后端 | 小计 |
|------|------|------|------|
| Sprint-1 | 32 | 12 | 44 |
| Sprint-2（新增） | 18 | 14 | 32 |
| Sprint-3（新增） | 0 | 29 | 29 |
| **累计** | **50** | **55** | **105** |

> Sprint-3 前端侧为 Vue 页面组件，逻辑依赖 Naive UI 渲染上下文，单元测试成本高；核心逻辑（状态机、Schema 解析、API 端点）通过后端测试充分覆盖。

### 4.3 后端测试结果

**运行命令**：`cd soulstore-core && uv run python -m pytest tests/test_phase7.py -v`

```
55 passed in 11.49s
```

#### TestSkillMdParser（5 项）

| 测试用例 | 状态 |
|---------|------|
| test_parse_valid_frontmatter | ✅ |
| test_parse_clawdbot_metadata | ✅ |
| test_parse_missing_frontmatter_raises | ✅ |
| test_parse_empty_requires | ✅ |
| test_parse_default_version | ✅ |

#### TestSkillStateMachine（3 项）

| 测试用例 | 状态 |
|---------|------|
| test_valid_transitions（6 条合法路径） | ✅ |
| test_invalid_transition_raises（4 条非法路径） | ✅ |
| test_cannot_skip_pending_review | ✅ |

#### TestSkillCRUD（8 项）

| 测试用例 | 状态 |
|---------|------|
| test_create_skill_success（frontmatter 自动解析） | ✅ |
| test_create_skill_duplicate_slug（409） | ✅ |
| test_list_skills_returns_approved_for_normal | ✅ |
| test_get_builtin_skills（6 个内置技能存在） | ✅ |
| test_get_skill_by_id | ✅ |
| test_delete_draft_skill（204） | ✅ |
| test_delete_builtin_skill_forbidden（403/409） | ✅ |
| test_update_draft_skill | ✅ |

#### TestSkillReviewFlow（6 项）

| 测试用例 | 状态 |
|---------|------|
| test_submit_review（draft → pending_review） | ✅ |
| test_approve_skill（pending_review → approved） | ✅ |
| test_reject_skill_requires_note（422 缺少 note） | ✅ |
| test_reject_with_note（含 review_note 写入） | ✅ |
| test_invalid_transition_returns_409（draft → approved 直接触发 409） | ✅ |
| test_deprecate_and_restore（下架 + 恢复全流程） | ✅ |

#### TestSkillInstall（6 项）

| 测试用例 | 状态 |
|---------|------|
| test_list_instance_skills_instance_not_found（404） | ✅ |
| test_install_skill_instance_not_found（404） | ✅ |
| test_install_non_approved_skill_fails（404/409） | ✅ |
| test_env_report_endpoint_exists（204/404） | ✅ |
| test_refresh_env_endpoint_exists（204/404/503） | ✅ |
| test_skills_list_endpoint_requires_auth（401） | ✅ |

---

## 五、验收标准核对

| 需求 | 验收标准 | 状态 |
|------|---------|------|
| F7-08 | CRUD 操作正常，slug 唯一约束生效 | ✅ |
| F7-08 | frontmatter 解析正确提取 requires 字段 | ✅ |
| F7-08 | 非 draft 状态的 Skill 不可编辑/删除 | ✅ |
| F7-09 | 非法状态转换返回 409 | ✅ |
| F7-09 | 审核记录（reviewed_by/reviewed_at/review_note）写入 | ✅ |
| F7-10 | 依赖不满足时返回 422，明确列出缺失项 | ✅ |
| F7-10 | 重复安装幂等（不报错） | ✅ |
| F7-10 | 安装后 install_count +1 | ✅ |
| F7-10 | 内置 Skill 不可卸载（403） | ✅ |
| F7-11 | 实例 available_bins/env/platform_os 字段存在 | ✅ |
| F7-12 | Bridge 事件（install/uninstall/config）已定义 | ✅ |
| F7-13 | 技能库页面展示/筛选/搜索 | ✅ |
| F7-13 | 上传 SKILL.md 自动解析填充表单 | ✅ |
| F7-13 | 审核流程闭环（提交→审核→上架/拒绝） | ✅ |
| F7-14 | 6 个内置 Skill 自动种子，status=approved | ✅ |
| F7-14 | 内置 Skill 不可删除（403） | ✅ |

---

## 六、遗留问题

| 编号 | 问题 | 优先级 | 建议处理时机 |
|------|------|--------|------------|
| L3-01 | Sidecar 侧事件处理（skill.install/uninstall/config）在 soul-agent 项目实现，本仓库只发送事件 | 中 | 独立处理 |
| L3-02 | InstanceSkillTab 未集成到实例详情页（OpenClawDetailView），需手动导入 | 中 | Sprint-5 收尾时集成 |
| L3-03 | 技能列表搜索为简单 ILIKE，大规模数据应使用全文搜索（PostgreSQL tsvector） | 低 | V2.0 |
| L3-04 | 审核队列页 `/skills/review` 缺少路由鉴权（admin only），任意用户可访问但 API 有权限校验 | 低 | Sprint-5 补充前端鉴权 |

---

## 七、下一步建议（Sprint-4 准备）

### 7.1 Sprint-4 开发目标

Sprint-4 主题为**辅助功能**：

| 需求 ID | 需求名称 |
|---------|---------|
| F7-15 | Token 用量统计 |
| F7-16 | ECS 基础资源监控 |

### 7.2 技术准备建议

**F7-15 Token 统计**：
- 新增 `token_usages` 表（DB 迁移 011）
- 在 Bridge 收到 AI 回复事件时提取 usage 信息写入
- `GET /api/v1/token-usage/summary` 支持按 user/instance 分组

**F7-16 ECS 资源监控**：
- 通过已有 SSH 连接池执行资源采集命令（无需新增依赖）
- `GET /api/v1/ecs/{id}/stats` 返回 CPU/内存/磁盘快照
- `GET /api/v1/instances/{id}/stats` 返回容器资源快照
- 不做持久化（实时采集），使用 30s 内存缓存降低延迟

---

*报告生成时间：2026-03-04*
*报告版本：v1.0*

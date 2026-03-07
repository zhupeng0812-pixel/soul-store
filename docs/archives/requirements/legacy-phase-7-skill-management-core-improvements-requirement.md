# Phase 7 需求规划：技能管理与核心功能完善

> 版本：v1.0
> 日期：2026-03-03
> 阶段定位：在 Phase 1–6 已完成全链路闭环的基础上，新增技能管理系统，增强聊天能力，完善 UI/UX 与运维可观测性，交付 V1.0 MVP。

---

## 一、背景与现状

### 已完成（Phase 1–6）

| 能力 | 状态 |
|------|------|
| 用户认证（JWT + API Key + 个人信息管理） | ✅ |
| 灵魂管理（CRUD + 版本 + 模板 + 在线编辑 + 同步审计） | ✅ |
| Shell / ECS 注册管理 + SSH 连接池 | ✅ |
| OpenClaw 实例（创建向导 + 部署 + PATCH） | ✅ |
| Bridge 双 WS 帧中继 + 事件持久化 | ✅ |
| 聊天（SSE 实时推送 + 流式 token + Markdown） | ✅ |
| 文件管理（浏览/编辑/新建/删除/重命名/上传） | ✅ |
| 灵魂双向同步（sidecar + fswatch + soul.sync 推送） | ✅ |
| 部署日志持久化 + 批量更新 sidecar | ✅ |

### 当前缺口

1. **实例能力无法扩展**：OpenClaw Skill 需手动进入 Shell 安装，无管理界面
2. **聊天缺少多模态**：不支持图片/文件的发送与接收
3. **UI 体验待打磨**：首屏加载慢、无响应式布局、错误提示不统一
4. **运营数据缺失**：无 Token 消耗统计、无资源监控
5. **权限粗放**：所有用户可见所有 Soul/实例，无角色过滤

---

## 二、Phase 7 目标

> **主题**：从"能跑通"到"可交付"

1. 实现技能管理全生命周期（上传 → 审核 → 安装 → 同步 → 卸载）
2. 聊天支持图片和文件的上传、下载
3. 系统性 UI/UX 打磨，达到公测品质
4. Token 用量统计和 ECS 基础资源监控
5. Soul/Skill 基础权限过滤

---

## 三、需求详细说明

### Sprint 1（1 周）：V1-01 浏览器端 UI/UX 打磨

---

#### 需求 F7-01：响应式布局适配

**背景**：当前 soul-ui 仅适配桌面端宽屏，在笔记本（1366px）和平板上布局溢出或挤压。

**需求描述**：
- 侧边栏支持折叠/展开，窄屏（< 1280px）自动折叠为图标模式
- 列表页卡片网格自适应列数（4 → 3 → 2 → 1）
- 聊天页面在窄屏下隐藏会话列表，通过 Drawer 打开
- 详情页表单在窄屏下从双列切换为单列

**实现方案**：
- 使用 TailwindCSS 断点（`sm`/`md`/`lg`/`xl`）替代固定宽度
- `NLayout` 侧边栏增加 `collapsed` prop 绑定，配合 `useBreakpoint()` 或 `window.matchMedia`
- 卡片列表使用 `NGrid` 的 `cols` 响应式参数：`cols="1 s:2 m:3 l:4"`
- 聊天页 `NLayoutSider` 窄屏下切换为 `NDrawer`

**验收标准**：
- 1280px / 1024px / 768px 三个断点下布局正常，无水平滚动条
- 侧边栏折叠状态切换流畅，无闪烁

---

#### 需求 F7-02：首屏加载优化

**背景**：当前所有路由同步加载，初始 JS bundle 较大，首屏白屏时间长。

**需求描述**：
- 路由级懒加载（`() => import('...')`）
- 首屏仅加载 Login 或 Dashboard 所需资源
- 大型依赖（Markdown 渲染、代码高亮）按需加载

**实现方案**：
- `vue-router` 路由配置全部改为动态 `import()`
- Vite 配置 `build.rollupOptions.output.manualChunks` 拆分：
  - `vendor-ui`：naive-ui
  - `vendor-md`：markdown-it + highlight.js
  - `vendor-chart`：图表库（如有）
- 入口增加骨架屏（Skeleton）代替白屏

**验收标准**：
- 首次加载 JS 大小 < 300KB（gzipped）
- FCP（First Contentful Paint）< 1.5s（本地测量）

---

#### 需求 F7-03：统一错误处理和 Toast 提示

**背景**：当前 API 错误处理分散在各组件中，部分页面无错误反馈，部分使用 `console.error`。

**需求描述**：
- 全局 Axios 拦截器统一处理 HTTP 错误（401/403/404/422/500）
- 401 自动跳转登录页（清除 token）
- 422 提取 `detail` 字段展示表单校验错误
- 500 展示通用错误提示 + 重试建议
- 成功操作（创建/更新/删除）统一展示成功 Toast
- 网络断开时展示全局 Offline Banner

**实现方案**：
- 封装 `src/utils/request.ts` Axios 实例，response interceptor 统一错误处理
- 使用 Naive UI `useMessage()` 全局注入，`$message.error()` / `$message.success()`
- 401 拦截器中调用 `router.push('/login')` 并清除 `localStorage` 中的 token
- 网络状态监听 `window.addEventListener('online'/'offline')`

**验收标准**：
- 任何 API 调用失败都有用户可见的错误提示
- 401 后 3s 内跳转到登录页
- 断网 → 恢复后操作可正常继续

---

#### 需求 F7-04：Dashboard 数据看板

**背景**：当前 Dashboard 页面仅展示欢迎信息，缺少运营数据概览。

**需求描述**：
- 顶部统计卡片：灵魂总数、实例总数、在线实例数、ECS 数量
- 最近活动列表：最近 10 条操作记录（部署、同步、聊天）
- 快捷入口：创建灵魂、创建实例、查看技能库

**实现方案**：
- 后端新增 `GET /api/v1/dashboard/stats` 接口，聚合查询返回统计数据：
  ```python
  {
    "souls_count": int,
    "instances_count": int,
    "instances_online": int,
    "ecs_count": int,
    "recent_deploys": [...],
    "recent_syncs": [...]
  }
  ```
- 前端使用 Naive UI `NStatistic` + `NCard` 卡片组合
- 活动列表使用 `NTimeline` 组件
- 数据自动刷新（60s 轮询或页面可见时刷新）

**验收标准**：
- 登录后首页展示 4 个核心统计指标
- 数据准确（与各列表页总数一致）
- 点击统计卡片可跳转到对应列表页

---

### Sprint 2（1 周）：V1-02 聊天功能增强

---

#### 需求 F7-05：聊天图片上传与显示

**背景**：当前聊天仅支持纯文本。用户需要发送截图、图表等图片给 AI 分析。

**需求描述**：
- 聊天输入框支持图片上传（点击按钮或粘贴/拖拽）
- 上传的图片存储到实例 workspace 的 `uploads/` 目录
- 消息体中携带图片文件路径，前端渲染为缩略图
- AI 回复中的图片路径（如 workspace 中生成的截图）也渲染为图片

**实现方案**：
- 前端：
  - 聊天输入区增加 `<input type="file" accept="image/*">` + 粘贴事件监听
  - 选择图片后调用文件上传 API（已有 `PUT /files/{path}`），上传到 `uploads/` 目录
  - 发送消息时，消息体增加 `attachments` 字段：`[{ type: "image", path: "uploads/xxx.png" }]`
  - 消息渲染：检测 `attachments` 中的图片，用 `<img>` 标签展示（通过文件读取 API 获取 Base64）
- 后端：
  - `POST /api/v1/chat/send` 扩展 `attachments` 字段
  - Bridge 转发时将附件信息注入到 AI 的 user message（Base64 或文件路径）
  - 图片大小限制：单张 < 5MB

**验收标准**：
- 可通过按钮、粘贴、拖拽三种方式上传图片
- 上传后图片缩略图显示在消息气泡中
- AI 能够"看到"并分析上传的图片内容

---

#### 需求 F7-06：聊天文件上传与下载

**背景**：用户需要向 AI 发送文件（如 CSV、PDF）供分析，也需要下载 AI 生成的文件。

**需求描述**：
- 聊天输入框支持任意文件上传
- 上传文件存储到 `workspace/uploads/`，消息中展示文件卡片（文件名 + 大小 + 下载按钮）
- AI 回复中检测文件路径（如 `workspace/output/report.csv`），提供下载按钮
- 文件大小限制：单文件 < 20MB

**实现方案**：
- 前端：
  - 输入区增加文件上传按钮（图标区分图片和通用文件）
  - 文件卡片组件 `ChatFileCard.vue`：显示图标（按扩展名）、文件名、大小、下载按钮
  - 下载：通过文件读取 API 获取内容 → `Blob` → `URL.createObjectURL` → `<a download>`
- 后端：
  - 消息 `attachments` 扩展 `type: "file"`
  - AI 收到文件附件时，Bridge 注入提示告知 AI 文件已保存到 `uploads/xxx.csv`，可通过 tool_use 读取

**验收标准**：
- 支持上传 PDF、CSV、TXT、JSON、Excel 等常见格式
- 文件卡片正确显示文件信息
- 下载按钮可正常下载文件

---

#### 需求 F7-07：聊天记录导出

**背景**：用户需要导出对话记录存档或分享。

**需求描述**：
- 会话详情页增加"导出"按钮
- 支持导出为 Markdown 格式（人类消息 + AI 回复，含时间戳）
- 支持导出为 JSON 格式（完整消息结构）

**实现方案**：
- 纯前端实现，无需新增后端 API
- Markdown 导出：
  ```markdown
  # 对话记录：产品经理助手
  导出时间：2026-03-03 15:30

  ---

  **用户** (15:00)：帮我写一份产品需求文档

  **AI** (15:01)：好的，以下是需求文档草稿...
  ```
- JSON 导出：直接序列化 `chatMessages` 数组
- 生成文件后触发浏览器下载

**验收标准**：
- Markdown 格式可读性好，包含角色标识和时间戳
- JSON 格式包含完整消息结构（id, role, content, created_at, attachments）
- 大对话记录（500+ 条）导出不卡顿

---

### Sprint 3（1.5 周）：V1-03 + V1-04 技能管理

> 详细设计见 `docs/drafts/legacy/legacy-001-skills-management-draft-legacy-20260303.md`，以下为实现拆分。

---

#### 需求 F7-08：Skill 数据模型与 CRUD API

**背景**：建立技能管理的数据基础。

**需求描述**：
- 新增 `skills` 表和 `instance_skills` 表（DB 迁移 010）
- Skill SQLAlchemy 模型 + Pydantic Schema
- CRUD API：创建（draft）、读取（列表/详情）、更新、删除

**实现方案**：
- DB 迁移：
  ```sql
  CREATE TABLE skills (
      id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      slug            VARCHAR(128) UNIQUE NOT NULL,
      display_name    VARCHAR(256) NOT NULL,
      description     TEXT,
      version         VARCHAR(32) NOT NULL,
      author_id       UUID REFERENCES users(id),
      category        VARCHAR(32) NOT NULL DEFAULT 'tool',
      tags            VARCHAR(64)[] DEFAULT '{}',
      status          VARCHAR(32) NOT NULL DEFAULT 'draft',
      skill_content   TEXT NOT NULL,
      extra_files     JSONB DEFAULT '{}',
      requires_env    VARCHAR(128)[] DEFAULT '{}',
      requires_bins   VARCHAR(128)[] DEFAULT '{}',
      requires_os     VARCHAR(32)[]  DEFAULT '{}',
      is_builtin      BOOLEAN DEFAULT FALSE,
      review_note     TEXT,
      reviewed_by     UUID REFERENCES users(id),
      reviewed_at     TIMESTAMPTZ,
      install_count   INTEGER DEFAULT 0,
      created_at      TIMESTAMPTZ DEFAULT NOW(),
      updated_at      TIMESTAMPTZ DEFAULT NOW()
  );

  CREATE TABLE instance_skills (
      id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      instance_id     UUID NOT NULL REFERENCES openclaw_instances(id) ON DELETE CASCADE,
      skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
      enabled         BOOLEAN DEFAULT TRUE,
      config          JSONB DEFAULT '{}',
      installed_at    TIMESTAMPTZ DEFAULT NOW(),
      UNIQUE(instance_id, skill_id)
  );
  ```
- 模型文件：`app/models/skill.py`
- Schema 文件：`app/schemas/skill.py`
- Router 文件：`app/api/v1/skills.py`
- 创建时自动解析 SKILL.md frontmatter 提取 `slug`、`description`、`version`、`requires_*`

**SKILL.md 解析器**：
```python
import yaml
import re

def parse_skill_md(content: str) -> dict:
    """解析 SKILL.md frontmatter"""
    match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if not match:
        raise ValueError("Invalid SKILL.md: missing YAML frontmatter")

    meta = yaml.safe_load(match.group(1))
    openclaw_meta = (meta.get("metadata", {}).get("openclaw", {}) or
                     meta.get("metadata", {}).get("clawdbot", {}))
    requires = openclaw_meta.get("requires", {})

    return {
        "slug": meta["name"],
        "description": meta.get("description", ""),
        "version": meta.get("version", "0.1.0"),
        "requires_env": requires.get("env", []),
        "requires_bins": requires.get("bins", []),
        "requires_os": openclaw_meta.get("os", []),
    }
```

**API 端点**：
| 端点 | 方法 | 说明 |
|------|------|------|
| `GET /api/v1/skills` | GET | 列表（分页 + category/tags/status 过滤） |
| `POST /api/v1/skills` | POST | 创建 skill（自动解析 frontmatter，status=draft） |
| `GET /api/v1/skills/{id}` | GET | 详情 |
| `PUT /api/v1/skills/{id}` | PUT | 更新（仅 draft/rejected 状态可编辑） |
| `DELETE /api/v1/skills/{id}` | DELETE | 删除（仅 draft 状态） |

**验收标准**：
- CRUD 操作正常，slug 唯一约束生效
- frontmatter 解析正确提取 requires 字段
- 非 draft 状态的 Skill 不可编辑/删除

---

#### 需求 F7-09：Skill 审核流程 API

**背景**：企业场景需要先审核后上架，防止恶意或低质量 Skill 安装到生产实例。

**需求描述**：
- 提交审核：author 将 draft/rejected → pending_review
- 审核操作：admin 将 pending_review → approved/rejected（附 note）
- 下架/恢复：admin 将 approved → deprecated，deprecated → approved

**实现方案**：
- 状态机校验封装为 `SkillStateMachine`：
  ```python
  VALID_TRANSITIONS = {
      "draft": ["pending_review"],
      "pending_review": ["approved", "rejected"],
      "rejected": ["pending_review"],  # 修改后重新提交
      "approved": ["deprecated"],
      "deprecated": ["approved"],      # 重新上架
  }
  ```
- API 端点：
  | 端点 | 方法 | 权限 | 说明 |
  |------|------|------|------|
  | `POST /skills/{id}/submit-review` | POST | 作者 | draft/rejected → pending_review |
  | `POST /skills/{id}/review` | POST | admin | approve/reject + note |
  | `POST /skills/{id}/deprecate` | POST | admin | approved → deprecated |
  | `POST /skills/{id}/restore` | POST | admin | deprecated → approved |

**验收标准**：
- 非法状态转换返回 409 Conflict
- 审核记录（reviewed_by, reviewed_at, review_note）正确写入
- 非 admin 用户不可执行审核操作（403）

---

#### 需求 F7-10：Skill 安装/卸载到 OpenClaw 实例

**背景**：Skill 安装给具体 OpenClaw 实例，需校验依赖兼容性并同步到 workspace。

**需求描述**：
- 安装：选择 approved 状态的 Skill → 校验依赖 → 写入 instance_skills → 触发 sidecar 同步
- 卸载：删除 instance_skills 记录 → 触发 sidecar 删除 workspace/skills/<slug>/
- 启用/禁用：修改 enabled 字段 → 触发 sidecar 修改 openclaw.json
- 配置更新：修改 config（apiKey 等）→ 触发 sidecar 重写配置

**实现方案**：
- 兼容性校验：
  ```python
  def check_compatibility(skill, instance):
      missing_bins = [b for b in skill.requires_bins if b not in instance.available_bins]
      missing_env = [e for e in skill.requires_env if e not in instance.available_env]
      os_mismatch = skill.requires_os and instance.platform_os not in skill.requires_os

      if missing_bins or missing_env or os_mismatch:
          raise HTTPException(422, detail={
              "message": "依赖兼容性检查未通过",
              "missing_bins": missing_bins,
              "missing_env": missing_env,
              "os_mismatch": os_mismatch
          })
  ```
- Bridge WS 事件：
  - `skill.install`：携带 skill_content + extra_files + config
  - `skill.uninstall`：携带 slug
  - `skill.config`：携带 slug + enabled + config
- API 端点：
  | 端点 | 方法 | 说明 |
  |------|------|------|
  | `GET /instances/{id}/skills` | GET | 已安装技能列表 |
  | `POST /instances/{id}/skills` | POST | 安装技能（含兼容性校验） |
  | `DELETE /instances/{id}/skills/{skill_id}` | DELETE | 卸载 |
  | `PATCH /instances/{id}/skills/{skill_id}` | PATCH | 启用/禁用/配置 |

**验收标准**：
- 依赖不满足时返回 422，明确列出缺失项
- 重复安装幂等（不报错，不创建重复记录）
- 安装后 install_count +1
- 内置 Skill（is_builtin=true）不可卸载

---

#### 需求 F7-11：Shell 依赖声明与环境采集

**背景**：安装 Skill 前需要知道 Shell 中有哪些二进制和环境变量，才能校验兼容性。

**需求描述**：
- OpenClaw 实例新增字段：`available_bins`、`available_env`、`platform_os`
- 实例部署完成后自动采集 Shell 环境信息
- 支持手动触发重新采集

**实现方案**：
- DB 迁移（合并到 010）：
  ```sql
  ALTER TABLE openclaw_instances ADD COLUMN available_bins VARCHAR(128)[] DEFAULT '{}';
  ALTER TABLE openclaw_instances ADD COLUMN available_env VARCHAR(128)[] DEFAULT '{}';
  ALTER TABLE openclaw_instances ADD COLUMN platform_os VARCHAR(32) DEFAULT 'linux';
  ```
- Sidecar 启动时自动采集：
  ```bash
  # 采集常见二进制
  for bin in curl jq git python3 node chromium npm pip docker; do
    command -v "$bin" >/dev/null 2>&1 && echo "$bin"
  done

  # 采集已配置的环境变量名
  env | cut -d= -f1 | grep -E '^[A-Z_]{2,}$'

  # 平台
  uname -s | tr '[:upper:]' '[:lower:]'
  ```
- Sidecar 上报 API：`POST /api/v1/instances/{id}/env-report`
  ```json
  {
    "available_bins": ["curl", "git", "python3", "node"],
    "available_env": ["PATH", "HOME", "SEARCH_API_KEY"],
    "platform_os": "linux"
  }
  ```
- 手动触发：`POST /api/v1/instances/{id}/refresh-env`（通过 Bridge WS 发送 `env.refresh` 事件）

**验收标准**：
- 实例部署后环境信息自动采集并存入 DB
- 安装 Skill 时兼容性校验使用最新环境信息
- 手动刷新按钮可触发重新采集

---

#### 需求 F7-12：Sidecar 技能同步能力

**背景**：soul-agent sidecar 需要处理 Core 下发的技能安装/卸载/配置事件。

**需求描述**：
- 处理 `skill.install` 事件：将 SKILL.md + 附加文件写入 `workspace/skills/<slug>/`
- 处理 `skill.uninstall` 事件：删除 `workspace/skills/<slug>/` 目录
- 处理 `skill.config` 事件：修改 `openclaw.json` 中对应 skill 的 enabled/config
- 启动时同步：拉取已安装 Skill 列表，确保 workspace/skills/ 与 DB 一致

**实现方案**：
- 在 sidecar 的 Bridge WS 消息处理中新增事件分支：
  ```python
  async def handle_bridge_event(event):
      if event["type"] == "skill.install":
          slug = event["slug"]
          skill_dir = workspace / "skills" / slug
          skill_dir.mkdir(parents=True, exist_ok=True)
          (skill_dir / "SKILL.md").write_text(event["skill_content"])
          for fname, content in event.get("extra_files", {}).items():
              (skill_dir / fname).write_text(content)

      elif event["type"] == "skill.uninstall":
          slug = event["slug"]
          skill_dir = workspace / "skills" / slug
          if skill_dir.exists():
              shutil.rmtree(skill_dir)

      elif event["type"] == "skill.config":
          # 修改 openclaw.json → skills.entries
          update_openclaw_config(event["slug"], event["enabled"], event["config"])
  ```
- 启动同步：sidecar 启动时调用 `GET /api/v1/instances/{id}/skills`，对比本地 `workspace/skills/`，补全缺失或删除多余

**验收标准**：
- 安装 Skill 后 `workspace/skills/<slug>/SKILL.md` 文件存在
- 卸载后目录完全删除
- OpenClaw 新会话能自动加载新安装的 Skill
- sidecar 重启后 workspace/skills/ 与 DB 保持一致

---

#### 需求 F7-13：技能管理前端页面

**背景**：提供技能库浏览、上传、审核、实例安装等 UI 能力。

**需求描述**：

**A. 技能库页面（/skills）**：
- 卡片网格展示所有 approved 状态的 Skill（管理员可切换查看全部状态）
- 筛选：按 category（工具/策略/集成）、tags、状态
- 搜索：按名称和描述模糊搜索
- 每张卡片展示：emoji + 名称 + 描述摘要 + 版本 + 安装数 + 状态标签
- 右上角"上传技能"按钮

**B. 技能详情页（/skills/:id）**：
- SKILL.md 内容渲染（Markdown）
- 侧边信息栏：版本、分类、标签、依赖（bins/env/os）、安装数、作者、创建时间
- 审核记录：审核人、审核时间、审核备注
- 操作按钮：编辑（draft/rejected）、提交审核、审核通过/拒绝（admin）

**C. 技能上传/编辑页（/skills/new、/skills/:id/edit）**：
- 方式一：上传 SKILL.md 文件，自动解析 frontmatter 填充表单
- 方式二：在线编辑器（CodeMirror/Monaco），左侧编辑 SKILL.md，右侧实时预览
- 表单字段：展示名称、分类、标签（可手动补充/修正解析结果）
- 保存按钮（draft）+ 提交审核按钮

**D. 审核队列页（/skills/review，管理员）**：
- 列表展示 pending_review 状态的 Skill
- 每项展示：名称、提交人、提交时间、依赖信息
- 操作：查看 SKILL.md → 通过（输入备注可选）/ 拒绝（必须输入备注）

**E. 实例详情页"技能"Tab**：
- 已安装 Skill 列表（名称、版本、状态启用/禁用、配置摘要）
- 每项操作：配置（弹窗编辑 JSON config）、启用/禁用开关、卸载按钮
- "安装技能"按钮 → 弹窗选择已审核通过的 Skill → 依赖校验 → 安装

**实现方案**：
- 新增路由：`/skills`、`/skills/:id`、`/skills/new`、`/skills/:id/edit`、`/skills/review`
- 新增组件：
  - `views/skills/SkillList.vue` — 技能库
  - `views/skills/SkillDetail.vue` — 技能详情
  - `views/skills/SkillEdit.vue` — 上传/编辑
  - `views/skills/SkillReview.vue` — 审核队列
  - `components/skill/SkillCard.vue` — 技能卡片
  - `components/skill/SkillInstallDialog.vue` — 安装弹窗
  - `components/instance/InstanceSkillTab.vue` — 实例技能 Tab
- API 调用封装：`src/api/skills.ts`

**验收标准**：
- 技能库页面正确展示、筛选、搜索
- 上传 SKILL.md 后自动解析并填充表单
- 审核流程闭环（提交 → 审核 → 上架/拒绝）
- 实例安装/卸载 Skill 操作成功，依赖不满足时有明确提示

---

#### 需求 F7-14：内置 Skill 种子数据

**背景**：系统初始化时预置常用 Skill，用户可直接安装。

**需求描述**：
- 预置 6 个内置 Skill（is_builtin=true, status=approved）
- DB 迁移或启动脚本自动导入

**预置列表**：

| slug | 名称 | 描述 | requires |
|------|------|------|----------|
| `web-browse` | 浏览网页 | 访问 URL、提取网页内容 | bins: [chromium] |
| `web-search` | 搜索引擎 | 执行搜索查询并返回结果 | env: [SEARCH_API_KEY] |
| `browser-automation` | 浏览器操作 | 截图、表单填写、页面交互 | bins: [chromium] |
| `file-operations` | 文件操作 | 文件/目录的读写和管理 | — |
| `code-execution` | 代码执行 | 运行 Python/Node/Shell 脚本 | bins: [python3, node] |
| `git-operations` | Git 操作 | 仓库克隆、提交、分支管理 | bins: [git] |

**实现方案**：
- 在迁移文件 010 末尾执行 INSERT 语句
- 或在 `app/db/seed.py` 中实现，通过 CLI `python -m app.db.seed` 执行
- 内置 Skill 的 `skill_content` 为完整的 SKILL.md 内容（包含 frontmatter + 指令说明）

**验收标准**：
- 数据库初始化后 6 个内置 Skill 存在且 status=approved
- 内置 Skill 不可删除（DELETE 返回 403）
- 内置 Skill 可以正常安装到实例

---

### Sprint 4（1 周）：V1-07 ~ V1-08 辅助功能

---

#### 需求 F7-15：Token 用量统计

**背景**：企业需要了解 AI 的使用成本，按用户/实例维度统计 token 消耗。

**需求描述**：
- 扩展 `AgentRun` 或新增 `TokenUsage` 模型，记录每次 AI 调用的 token 消耗
- 字段：instance_id、user_id、model、prompt_tokens、completion_tokens、total_tokens、timestamp
- 汇总 API：按用户/实例/模型/时间段聚合统计
- 管理员可查看全局统计，普通用户只能查看自己的

**实现方案**：
- 新增 `token_usages` 表：
  ```sql
  CREATE TABLE token_usages (
      id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      instance_id     UUID REFERENCES openclaw_instances(id),
      user_id         UUID REFERENCES users(id),
      model           VARCHAR(64) NOT NULL,
      prompt_tokens   INTEGER NOT NULL DEFAULT 0,
      completion_tokens INTEGER NOT NULL DEFAULT 0,
      total_tokens    INTEGER NOT NULL DEFAULT 0,
      created_at      TIMESTAMPTZ DEFAULT NOW()
  );
  CREATE INDEX idx_token_usages_user ON token_usages(user_id, created_at);
  CREATE INDEX idx_token_usages_instance ON token_usages(instance_id, created_at);
  ```
- 数据来源：Bridge 收到 AI 回复时，从 OpenClaw Gateway 的 `agent` 事件中提取 usage 信息，写入 token_usages
- API 端点：
  | 端点 | 方法 | 说明 |
  |------|------|------|
  | `GET /api/v1/token-usage/summary` | GET | 汇总统计（按 user/instance/model 分组，支持 date_from/date_to） |
  | `GET /api/v1/token-usage/my` | GET | 当前用户的 token 消耗汇总 |
- 前端：Dashboard 增加 Token 消耗卡片；Settings 页增加"Token 用量"Tab

**验收标准**：
- 每次 AI 回复后 token_usages 记录正确写入
- 汇总统计数据准确
- 管理员可查看全局，普通用户只能查看自己的

---

#### 需求 F7-16：ECS 基础资源监控

**背景**：管理员需要了解 ECS 服务器和容器的资源使用情况，评估是否需要扩容。

**需求描述**：
- 通过 SSH 采集 ECS 主机的 CPU、内存、磁盘使用率
- 通过 SSH 采集 docker stats 获取各容器的资源使用
- ECS 详情页展示主机资源概览
- 实例详情页展示容器资源使用

**实现方案**：
- 采集脚本（SSH 执行）：
  ```bash
  # 主机资源
  echo "CPU:$(top -bn1 | grep 'Cpu(s)' | awk '{print $2}')"
  echo "MEM:$(free -m | awk 'NR==2{printf "%.1f", $3/$2*100}')"
  echo "DISK:$(df -h / | awk 'NR==2{print $5}')"

  # 容器资源（docker stats --no-stream）
  docker stats --no-stream --format '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}'
  ```
- API 端点：
  | 端点 | 方法 | 说明 |
  |------|------|------|
  | `GET /api/v1/ecs/{id}/stats` | GET | ECS 主机资源快照 |
  | `GET /api/v1/instances/{id}/stats` | GET | 容器资源快照 |
- 不做持久化存储（V1.0），每次请求实时采集（利用 SSH 连接池，延迟 < 500ms）
- 前端：
  - ECS 详情页增加"资源"卡片（CPU/内存/磁盘仪表盘或进度条）
  - 实例详情页增加资源使用小节
  - 使用 Naive UI `NProgress` 环形进度条展示

**验收标准**：
- 资源数据采集准确（误差 < 5%）
- SSH 连接复用，响应 < 500ms
- ECS 详情页和实例详情页正确展示资源数据

---

### Sprint 5（0.5 周）：V1-09 权限 + 集成测试 + 上线准备

---

#### 需求 F7-17：基础权限控制

**背景**：当前所有用户可见所有资源，企业场景需要按角色过滤。

**需求描述**：
- Soul 增加 `visibility` 字段：`public`（全员可见）、`private`（仅创建者和 admin 可见）
- Skill 继承现有 `status` 机制（仅 approved 对普通用户可见）
- superadmin 不受任何可见性限制
- 列表查询自动过滤不可见资源

**实现方案**：
- Soul 表增加 `visibility VARCHAR(16) DEFAULT 'public'`
- 列表查询增加过滤条件：
  ```python
  if not current_user.is_superadmin:
      query = query.where(
          or_(
              Soul.visibility == "public",
              Soul.owner_id == current_user.id
          )
      )
  ```
- Skill 列表非 admin 默认过滤 `status = 'approved'`
- 前端：Soul 编辑页增加"可见性"下拉选择

**验收标准**：
- private Soul 仅创建者和 admin 可见
- 普通用户 Skill 列表只展示 approved 状态
- superadmin 可见所有资源

---

#### 需求 F7-18：集成测试与回归

**背景**：Phase 7 新增大量功能，需要确保不破坏已有功能。

**需求描述**：
- Skill 模块单元测试（CRUD + 状态机 + 兼容性校验 + 安装/卸载）
- 聊天附件测试（图片/文件上传 + 消息结构）
- Token 统计测试
- 全量回归测试（Phase 1–6 已有 191 项 + Agent 33 项）

**实现方案**：
- 测试文件：`tests/test_phase7.py`
- 测试用例组织：
  ```
  TestSkillCRUD:          创建/读取/更新/删除（~10 项）
  TestSkillStateMachine:  状态流转合法/非法（~8 项）
  TestSkillInstall:       安装/卸载/兼容性（~10 项）
  TestSkillFrontmatter:   SKILL.md 解析（~5 项）
  TestChatAttachments:    图片/文件上传消息（~5 项）
  TestTokenUsage:         Token 记录和汇总（~5 项）
  TestDashboardStats:     Dashboard 统计（~3 项）
  TestPermissions:        可见性过滤（~5 项）
  ```
- 预估新增测试：~51 项
- 回归：`uv run pytest tests/ -q` 全量运行

**验收标准**：
- 新增测试全部通过
- 回归测试无破坏（191 + 33 + ~51 = ~275 项全通过）

---

#### 需求 F7-19：上线准备

**背景**：V1.0 MVP 需要完善部署文档和基本用户手册。

**需求描述**：
- 更新部署文档（docker-compose 一键部署指南）
- 编写用户快速入门手册（注册 → 创建灵魂 → 部署 → 聊天 → 安装技能）
- 环境变量配置清单更新（新增 Skill 相关配置）
- CHANGELOG 更新

**交付物**：
- `docs/deployment-guide.md`
- `docs/quickstart.md`
- `.env.example` 更新
- `CHANGELOG.md`

---

## 四、Sprint 计划总览

```
Phase 7（V1.0 MVP）— 预估 5 周
──────────────────────────────────────────────────

Sprint 1（1 周）: UI/UX 打磨
  F7-01  响应式布局适配
  F7-02  首屏加载优化
  F7-03  统一错误处理和 Toast 提示
  F7-04  Dashboard 数据看板

Sprint 2（1 周）: 聊天功能增强
  F7-05  聊天图片上传与显示
  F7-06  聊天文件上传与下载
  F7-07  聊天记录导出

Sprint 3（1.5 周）: 技能管理
  F7-08  Skill 数据模型与 CRUD API
  F7-09  Skill 审核流程 API
  F7-10  Skill 安装/卸载到实例
  F7-11  Shell 依赖声明与环境采集
  F7-12  Sidecar 技能同步能力
  F7-13  技能管理前端页面
  F7-14  内置 Skill 种子数据

Sprint 4（1 周）: 辅助功能
  F7-15  Token 用量统计
  F7-16  ECS 基础资源监控

Sprint 5（0.5 周）: 收尾
  F7-17  基础权限控制
  F7-18  集成测试与回归
  F7-19  上线准备
```

---

## 五、技术方案汇总

### 5.1 新增数据模型

| 模型 | 说明 | 迁移编号 |
|------|------|---------|
| `Skill` | 技能实体 | 010 |
| `InstanceSkill` | 实例-技能关联 | 010 |
| `TokenUsage` | Token 消耗记录 | 010 |
| `Soul.visibility` | 灵魂可见性 | 010 |
| `OpenClawInstance.available_bins/env/os` | Shell 环境声明 | 010 |

### 5.2 新增 API 端点

| 模块 | 端点数 | 说明 |
|------|--------|------|
| Skill CRUD | 5 | 列表/创建/详情/更新/删除 |
| Skill 审核 | 4 | 提交/审核/下架/恢复 |
| 实例技能 | 4 | 列表/安装/卸载/配置 |
| 环境采集 | 2 | 上报/刷新 |
| Dashboard | 1 | 统计数据 |
| Token 统计 | 2 | 汇总/个人 |
| ECS 监控 | 2 | 主机/容器资源 |
| **合计** | **20** | |

### 5.3 新增前端页面/组件

| 类型 | 数量 | 主要组件 |
|------|------|---------|
| 路由页面 | 5 | 技能库/详情/编辑/审核队列/Dashboard 改造 |
| Tab 组件 | 1 | 实例技能 Tab |
| 通用组件 | 4 | SkillCard/SkillInstallDialog/ChatFileCard/ResourceStats |

### 5.4 Sidecar 扩展

| 能力 | 说明 |
|------|------|
| skill.install 事件处理 | 写入 workspace/skills/ |
| skill.uninstall 事件处理 | 删除 workspace/skills/ |
| skill.config 事件处理 | 修改 openclaw.json |
| env.refresh 事件处理 | 重新采集并上报环境信息 |
| 启动时 Skill 同步 | 确保 workspace/skills/ 与 DB 一致 |

### 5.5 Bridge WS 新增事件

| 事件类型 | 方向 | 说明 |
|---------|------|------|
| `skill.install` | Core → Sidecar | 安装技能 |
| `skill.uninstall` | Core → Sidecar | 卸载技能 |
| `skill.config` | Core → Sidecar | 更新技能配置 |
| `env.refresh` | Core → Sidecar | 触发环境采集 |
| `env.report` | Sidecar → Core | 上报环境信息 |

---

## 六、风险与注意事项

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| SKILL.md 格式兼容性 | 社区 Skill 导入可能解析失败 | 解析器容错处理 + 手动修正入口 |
| 图片上传大文件 | 占用 SSH 隧道带宽 | 5MB 单张限制 + 前端压缩 |
| Token 用量数据来源 | 依赖 OpenClaw Gateway 返回 usage 信息 | 如不可用则从聊天消息长度估算 |
| SSH 采集资源延迟 | 多个实例同时采集可能慢 | 利用连接池并行 + 缓存 30s |
| 内置 Skill 内容维护 | OpenClaw 版本更新后内置 Skill 可能过时 | 种子数据版本化管理 |

---

## 七、验收标准（V1.0 整体）

1. 管理员全流程：注册 ECS → 创建灵魂 → 创建实例 → 部署 → 安装技能 → 聊天
2. 普通用户全流程：登录 → 查看灵魂和实例 → 聊天（含图片/文件）→ 上传文件
3. 技能管理闭环：上传 → 审核 → 上架 → 安装到实例 → OpenClaw 加载 → 卸载
4. 聊天实时（SSE < 500ms 首 token），支持图片和文件收发
5. Dashboard 展示核心统计指标，数据准确
6. Token 消耗可统计、可查询
7. ECS/容器资源可监控
8. 权限过滤生效（private Soul 不可见、未审核 Skill 不可见）
9. 全量测试 ~275 项通过
10. 部署文档和用户手册就绪

---

## 八、与 release-1.0-foundation-summary-20260303.md 的对应

| Summary 需求 ID | Phase 7 需求 | 状态 |
|-----------------|-------------|------|
| V1-01 浏览器端体验优化 | F7-01 ~ F7-04 | Sprint 1 |
| V1-02 聊天功能增强 | F7-05 ~ F7-07 | Sprint 2 |
| V1-03 技能管理基础版 | F7-08 ~ F7-14 | Sprint 3 |
| V1-04 Shell 依赖声明 | F7-11（合并到 Sprint 3） | Sprint 3 |
| ~~V1-05 个人偏好管理~~ | 已满足，不纳入 | — |
| ~~V1-06 workspace 目录结构~~ | 已满足，不纳入 | — |
| V1-07 Token 用量统计 | F7-15 | Sprint 4 |
| V1-08 基础资源监控 | F7-16 | Sprint 4 |
| V1-09 基础权限控制 | F7-17 | Sprint 5 |

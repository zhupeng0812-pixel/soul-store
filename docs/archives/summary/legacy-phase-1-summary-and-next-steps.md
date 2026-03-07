# SoulStore Phase 1 阶段总结与下一步规划

**版本**: v0.2  
**日期**: 2026-02-28  
**范围**: soulstore-core、soul-ui 已完成工作总结，ECS 管理、soul-agent 及整体下一步规划

---

## 一、soulstore-core 已完成工作

### 1.1 技术栈与结构

| 项目     | 选型                          |
|----------|-------------------------------|
| 语言     | Python 3.12+                  |
| Web 框架 | FastAPI                       |
| ORM      | SQLAlchemy 2（async）+ Alembic |
| 数据库   | PostgreSQL（asyncpg）         |
| 认证     | JWT + API Key（bcrypt 密码）  |
| 包管理   | uv + pyproject.toml           |

- **入口**: `app/main.py`（FastAPI、lifespan、`GET /health`）
- **路由**: `app/api/router.py` 统一挂载在 `/api/v1`
- **分层**: api → services → models；schemas（Pydantic）；auth（jwt、password、deps）；db（AsyncSession、get_db）

### 1.2 已实现 API

| 模块       | 端点概要 |
|------------|----------|
| **认证**   | `POST /auth/login`、`/auth/refresh`、`/auth/logout`、`GET /auth/me`、`POST /auth/dingtalk`（占位） |
| **灵魂**   | CRUD；`POST /souls/import`、`POST /souls/:id/export`、`POST /souls/:id/save-as-template`；`GET /souls/:id/versions`、`GET /souls/:id/versions/:version` |
| **模板**   | CRUD；`GET /templates/builtin`、`POST /templates/:id/fork` |
| **壳**     | CRUD；`PUT /shells/:id/heartbeat` |
| **壳文件** | `GET/PUT/DELETE /shells/:id/files`、`/shells/:id/files/{path}`（代理到 Soul-Agent File API） |
| **同步**   | `GET /sync/status`、`POST /sync/pull`、`POST /sync/push` |
| **寄生**   | `POST/GET/DELETE /possessions` |
| **用户**   | CRUD；`PUT /users/:id/password`、`PUT /users/:id/roles` |
| **组织**   | CRUD；`POST/GET /orgs/:id/departments`；`POST /orgs/:id/sync-dingtalk`（占位） |
| **部门**   | `GET/PUT/DELETE /departments/:id`、`PUT /departments/:id/members` |
| **角色**   | CRUD |
| **API Key**| CRUD（创建时返回明文 key 一次） |

### 1.3 数据与权限

- **模型**: User、Organization、Department、Role、Soul、SoulVersion、SoulTemplate、Shell、Possession、ApiKey；统一 UUID + 时间戳。
- **权限**: RBAC，`require_permissions` 依赖；内置角色与 seed（如 admin）。
- **种子**: `seeds/seed.py`（如 admin 用户、内置角色）。

### 1.4 测试

- **位置**: `tests/test_api.py`（e2e）、`tests/conftest.py`（AsyncClient、admin 认证）
- **覆盖**: health、auth（login/refresh/me/logout/dingtalk）、orgs、departments、roles、users、souls（含 import）、templates、shells、possessions、sync、apikeys、API Key 认证、401/404、shell files 路径。

---

## 二、soul-ui 已完成工作

### 2.1 技术栈与结构

| 项目     | 选型                |
|----------|---------------------|
| 框架     | Vue 3 + TypeScript  |
| 构建     | Vite                |
| UI       | Naive UI + TailwindCSS |
| 状态     | Pinia               |
| 路由     | Vue Router 4        |
| 请求     | Axios               |

- **入口**: `src/main.ts`、`src/App.vue`
- **布局**: `AppLayout.vue`、`AppHeader.vue`、`AppSidebar.vue`、`BreadcrumbNav.vue`

### 2.2 路由与页面

| 类型   | 路径 | 视图 |
|--------|------|------|
| 公开   | `/login` | LoginView |
| 需登录 | `/` | DashboardView |
| 需登录 | `/souls`、`/souls/create`、`/souls/:id` | SoulListView、SoulCreateView、SoulDetailView |
| 需登录 | `/templates`、`/templates/:id` | TemplateListView、TemplateDetailView |
| 需登录 | `/shells`、`/shells/:id`、`/shells/:id/files` | ShellListView、ShellDetailView、ShellFilesView |
| 需登录 | `/settings/users`、`/settings/orgs`、`/settings/roles`、`/settings/apikeys` | UserListView、OrgSettingsView、RoleListView、ApiKeyListView |
| 需登录 | `/profile` | ProfileView |

- 无 token 重定向到 `/login`；有 token 访问 `/login` 重定向到 `/`。

### 2.3 API 与类型

- **客户端**: `api/client.ts`（Axios、`VITE_API_BASE_URL`、refresh 与 401 处理）
- **模块**: auth、users、orgs、souls、templates、shells、shellFiles、roles、possessions、sync、apikeys，与 Core 端点一一对应
- **类型**: `types/index.ts` 与 Core 模型对齐（LoginRequest、TokenResponse、User、Soul、Template、Shell 等）

### 2.4 状态与能力

- **Pinia**: 仅 `stores/auth.ts`（user、isLoggedIn、displayName、login、logout、loadUser、initTokenFromStorage）
- 灵魂/模板/壳等页面直接调 API，无独立 store
- 壳列表说明"壳由 Soul-Agent 注册"，未提供在 UI 创建壳（与设计一致）

---

## 三、整体完成度与缺口

### 3.1 已完成

- **Core**: Phase 1 规划中的 P0 API、RBAC、壳文件中继代理、同步 pull/push/status 均已完成；钉钉相关为占位。
- **UI**: 登录、Dashboard、灵魂/模板/壳的列表与详情、壳文件浏览、设置（用户/组织/角色/API Key）、个人页均已有；灵魂编辑、绑定管理、同步日志等为 P1，可后续补全。

### 3.2 缺口

| 缺口 | 说明 | 优先级 |
|------|------|--------|
| **Soul-Agent** | Core 的壳文件接口已按"代理到 Soul-Agent File API"实现，但当前无 Agent 可注册壳、提供 File API、拉取/同步灵魂 | P0 |
| **ECS 管理** | 需要管理阿里云 ECS 资源作为壳的资源池；Core 缺少 ECS CRUD、SSH 连接测试、远程命令执行 API；UI 缺少 ECS 管理页面 | P0 |
| **端到端验证** | 壳文件、同步、寄生等能力无法端到端验证（依赖 Soul-Agent） | P0 |
| **灵魂详情壳展示** | 灵魂详情页需展示已占据的壳列表（通过 Possession 查询） | P0 |

---

## 四、下一步规划

### 4.1 近期（优先）

#### 4.1.1 ECS 资源管理（P0 — 新增）

在 Core 和 UI 中实现 ECS 云资源管理模块：

**Core 侧**：
- ECS 实例 CRUD API（`POST/GET/PUT/DELETE /api/v1/ecs`）
- SSH 凭证加密存储（AES-256，密码/私钥）
- SSH 连接测试（`POST /api/v1/ecs/:id/ssh/test`）
- SSH 远程命令执行（`POST /api/v1/ecs/:id/ssh/exec`）
- ECS ↔ Shell 双向关联（`ecs.shell_id` 与 `shell.provision.ecs_id`）
- 新增权限：`ecs:create/read/update/delete/exec`
- 详见：`docs/archives/plans/legacy-phase-1-ecs-mvp-plan.md`

**UI 侧**：
- ECS 列表页（清单管理、壳注册状态展示、筛选搜索）
- ECS 详情页（基本信息、网络、硬件、SSH 测试、壳关联状态、远程终端）
- ECS 创建页（分步表单：基本信息→网络硬件→SSH 配置→标签）
- ECS 编辑功能
- 侧边栏增加 ECS 导航
- 详见：`docs/archives/plans/legacy-phase-1-ecs-mvp-plan.md` 第六章、`docs/archives/plans/legacy-phase-1-soul-ui-mvp-plan.md` 5.6 节

#### 4.1.2 Soul-Agent 开发（P0）

- 实现 CLI：login、logout、init、pull、push、sync、status、list、templates、create
- 实现 Core API 客户端（httpx、JWT/API Key）
- 实现 OpenClaw 适配器（SOUL.md、IDENTITY.md 等与 Core 灵魂模型互转）
- 实现壳文件服务（REST File API、沙箱 root_paths）
- 本地 SQLite 缓存与文件监听（watchfiles），支撑离线与同步
- 详见：`docs/archives/plans/legacy-phase-1-soul-agent-plan.md`

#### 4.1.3 端到端验证

- 在 UI 录入 ECS → SSH 测试连接 → 远程安装 soul-agent → 远程执行 init 注册为壳
- Soul-Agent 本机 init 注册为壳，UI 可见壳在线
- Soul-Agent 拉取灵魂并转为 OpenClaw 目录，修改后 push/sync 到 Core
- UI 壳文件管理器通过 Core 中继访问 Soul-Agent File API
- 灵魂详情页查看已占据的壳列表

#### 4.1.4 灵魂详情壳展示增强（P0）

- 灵魂详情页增加"已占据的壳"Tab/区域
- 通过 `GET /api/v1/possessions?soul_id=xxx` 获取绑定关系
- 展示每个壳的名称、来源（ECS/本地）、在线状态、Agent 类型、资源占用
- 支持跳转壳详情和解绑操作

### 4.2 后续完善（Core）

- 灵魂加密存储（AES-256，P1）
- 钉钉 OAuth 与通讯录同步（Phase 2）
- 壳心跳时上报 CPU/内存等（Core 已支持 heartbeat 接口，Agent 需定时上报）
- ECS 自动编排：集成阿里云 SDK，支持自动创建/销毁 ECS（Phase 2）
- 多云支持：腾讯云、AWS 等（Phase 2）

### 4.3 后续完善（UI）

- 灵魂编辑、模板创建/编辑、绑定管理、同步日志（P1 页面）
- 壳详情页健康历史、Dashboard 图表与"最近同步"等增强
- ECS WebSocket 实时终端（xterm.js，Phase 2）
- ECS 批量操作（批量测试连接、批量执行命令）
- ECS 操作审计日志查询页面

### 4.4 文档与工程

- 保持 `docs/archives/plans/legacy-phase-1-platform-mvp-plan.md`、`docs/archives/plans/legacy-phase-1-soul-ui-mvp-plan.md`、`docs/archives/plans/legacy-phase-1-ecs-mvp-plan.md` 与实现一致
- 补充 API 使用示例与 Soul-Agent 安装/配置说明（含 API Key 创建与 `soul-agent login`）
- 补充 ECS 管理操作手册（录入→测试→安装 Agent→注册为壳）

---

## 五、实现优先级排序

| 序号 | 任务 | 优先级 | 依赖 | 预估 |
|------|------|--------|------|------|
| 1 | Core: ECS CRUD API + 数据模型 | P0 | 无 | 2-3 天 |
| 2 | Core: SSH 凭证加密存储 | P0 | #1 | 1 天 |
| 3 | Core: SSH 连接测试 + 命令执行 | P0 | #1, #2 | 2 天 |
| 4 | Core: ECS 权限集成 | P0 | #1 | 0.5 天 |
| 5 | UI: ECS 列表/详情/创建页面 | P0 | #1 | 3-4 天 |
| 6 | UI: ECS 远程终端组件 | P0 | #3, #5 | 1-2 天 |
| 7 | UI: 灵魂详情壳绑定展示 | P0 | 无 | 1 天 |
| 8 | Soul-Agent: 配置与认证 | P0 | 无 | 2 天 |
| 9 | Soul-Agent: Core API 客户端 | P0 | #8 | 2 天 |
| 10 | Soul-Agent: OpenClaw 适配器 | P0 | #9 | 2 天 |
| 11 | Soul-Agent: pull/push/sync | P0 | #9, #10 | 3 天 |
| 12 | Soul-Agent: init + 壳文件服务 | P0 | #9 | 2-3 天 |
| 13 | 端到端验证 | P0 | #1-#12 | 2-3 天 |

---

## 六、文档索引

| 文档 | 说明 |
|------|------|
| `docs/archives/plans/legacy-phase-1-platform-mvp-plan.md` | Phase 1 架构、模块、API、数据模型（含 ECS）、同步、项目结构、8 周计划 |
| `docs/archives/plans/legacy-phase-1-soul-ui-mvp-plan.md` | Soul-UI 技术栈、页面行为、路由、与 Core 的对接（含 ECS 页面设计） |
| `docs/archives/plans/legacy-phase-1-ecs-mvp-plan.md` | ECS 资源管理完整设计：数据模型、API、SSH、UI、安全、实现计划 |
| `docs/archives/plans/legacy-phase-1-soul-agent-plan.md` | Soul-Agent 功能与设计、CLI、File API、适配器、与 ECS 的关系 |
| `docs/pmm/product-strategy-report-20260225.md` | 产品愿景、路线图、竞品与风险 |
| `docs/archives/summary/legacy-phase-1-summary-and-next-steps.md` | 本文：Core/UI 总结、ECS 管理规划、Soul-Agent 规划、下一步优先级 |

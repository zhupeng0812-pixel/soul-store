# Phase 1 MVP — Soul-UI 界面功能详细设计

**版本**: v0.1  
**依据**: [legacy-phase-1-platform-mvp-plan.md](./legacy-phase-1-platform-mvp-plan.md) 总体规划、soulstore-core 已实现 API  
**目标**: 为 soul-ui（Vue 3 Web 管理界面）提供分页面、分模块的详细需求、功能设计与技术选型/架构说明，便于直接进入开发与联调。

---

## 一、概述与定位

### 1.1 与 Phase 1 MVP 的关系

- Soul-UI 是 Phase 1 三大模块之一：**Soul-UI（Web）↔ SoulStore Core（API）↔ Soul-Agent（终端）**。
- 职责：**可视化灵魂/壳管理**，面向管理员与普通用户；Phase 1 以**只读 + 基础操作**为主，复杂交互（如实时对话、WebDAV 挂载）留待 Phase 2。
- 数据与权限：完全依赖 Core 的 REST API；认证采用 JWT（登录/刷新），前端不落库敏感信息；权限由 Core RBAC 控制，UI 根据 401/403 与用户信息做展示与引导。

### 1.2 设计原则

- **API 先行**：页面与交互以 soulstore-core 已实现的端点为准，本设计文档中会逐项对齐。
- **渐进增强**：优先列表/详情/创建/基础编辑，高级能力（批量操作、高级筛选）可后续迭代。
- **权限可见**：无权限时隐藏或禁用操作，必要时提示“需要 xxx 权限”。

---

## 二、技术选型与架构

### 2.1 技术栈（与 phase-1-mvp 一致）

| 项目 | 选型 | 说明 |
|------|------|------|
| 框架 | Vue 3 + TypeScript | 组合式 API、`<script setup>`，严格 TS |
| 构建 | Vite 5.x | 开发/生产构建，环境变量 `VITE_*` |
| 路由 | Vue Router 4 | 声明式路由、路由守卫做登录与权限校验 |
| 状态管理 | Pinia | 全局：auth、当前用户；模块：soul、template、shell 等可选用 |
| UI 库 | Naive UI | Vue 3 原生、主题可调、表格/表单/布局齐全 |
| 样式 | TailwindCSS 3.x | 工具类 + 与 Naive 共存（以 Naive 为主，Tailwind 补足） |
| HTTP | Axios 或 ofetch | 封装 BaseURL、Authorization、refresh 逻辑、统一错误处理 |
| 工具库 | VueUse | 如 `useAsyncState`、`useStorage`（可选） |
| Markdown 展示/编辑 | 可选：v-md-editor 或 marked + 简单 textarea | 灵魂/模板的 soul、identity 等为 Markdown 文本，详情需渲染、编辑可用简单 textarea 或轻量 MD 编辑器 |
| 图表（Dashboard） | ECharts + vue-echarts | 总览统计、壳状态等（可选 Phase 1 简化） |

### 2.2 项目结构（推荐）

```
soul-ui/
├── public/
├── src/
│   ├── api/                    # API 调用层
│   │   ├── client.ts           # Axios/ofetch 实例、拦截器、refresh
│   │   ├── auth.ts
│   │   ├── souls.ts
│   │   ├── templates.ts
│   │   ├── shells.ts
│   │   ├── shellFiles.ts
│   │   ├── ecs.ts
│   │   ├── users.ts
│   │   ├── orgs.ts
│   │   ├── roles.ts
│   │   ├── possessions.ts
│   │   ├── sync.ts
│   │   └── apikeys.ts
│   ├── components/
│   │   ├── layout/
│   │   │   ├── AppLayout.vue
│   │   │   ├── AppHeader.vue
│   │   │   ├── AppSidebar.vue
│   │   │   └── BreadcrumbNav.vue
│   │   ├── souls/
│   │   ├── templates/
│   │   ├── shells/
│   │   ├── dashboard/
│   │   └── common/             # 通用：权限包装、空状态、错误提示
│   ├── views/                  # 页面级视图（对应路由）
│   │   ├── auth/
│   │   │   └── LoginView.vue
│   │   ├── DashboardView.vue
│   │   ├── souls/
│   │   ├── templates/
│   │   ├── shells/
│   │   ├── settings/           # 用户/组织/角色/API Key
│   │   └── ProfileView.vue
│   ├── stores/
│   │   ├── auth.ts             # 登录态、用户信息、logout、refresh
│   │   ├── soul.ts             # 可选：列表缓存
│   │   ├── template.ts
│   │   └── shell.ts
│   ├── types/                  # 与 Core 响应对齐的 TS 类型
│   │   └── index.ts
│   ├── router/
│   │   └── index.ts
│   ├── utils/
│   │   ├── permission.ts       # 根据当前用户权限做 UI 显隐
│   │   └── format.ts           # 日期、文件大小等
│   ├── App.vue
│   └── main.ts
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.js
└── env.d.ts
```

### 2.3 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        Soul-UI (Browser)                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Views     │  │  Components │  │   Router    │              │
│  │  (Pages)    │  │  (Layout,   │  │  + Guards  │              │
│  │             │  │   Souls,    │  │             │              │
│  │             │  │   Shells…)  │  │             │              │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘              │
│         │                │                │                     │
│         └────────────────┼────────────────┘                     │
│                          ▼                                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Pinia     │  │  API Layer  │  │   Types     │              │
│  │  (auth,     │  │  (client +  │  │  (Core     │              │
│  │   optional  │  │   modules)  │  │   aligned)  │              │
│  │   caches)   │  │             │  │             │              │
│  └─────────────┘  └──────┬──────┘  └─────────────┘              │
└─────────────────────────┼──────────────────────────────────────┘
                          │ HTTPS / REST
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                   SoulStore Core (FastAPI)                       │
│  /api/v1/auth | souls | templates | shells | users | orgs | …   │
└─────────────────────────────────────────────────────────────────┘
```

### 2.4 环境与配置

- **开发**：`VITE_API_BASE_URL=http://127.0.0.1:8000`（或本机 Core 地址），代理可选。
- **生产**：构建时注入 `VITE_API_BASE_URL`，请求均发往该 BaseURL。
- **认证**：登录后存 `access_token`（建议内存 + 短期 sessionStorage），`refresh_token` 可存 localStorage；请求头 `Authorization: Bearer <access_token>`；401 时用 refresh 换新 token，失败则跳转登录页。

---

## 三、与 Core API 的对应关系（已实现）

以下为 soulstore-core 当前已提供的端点，Soul-UI 直接对接，无需再维护一份“理想 API”。

| 模块 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 认证 | POST | `/api/v1/auth/login` | 请求体 `{ username, password }`，返回 `TokenResponse` |
| 认证 | POST | `/api/v1/auth/refresh` | 请求体 `{ refresh_token }`，返回 `TokenResponse` |
| 认证 | POST | `/api/v1/auth/logout` | 登出（可选） |
| 认证 | GET | `/api/v1/auth/me` | 当前用户信息 `UserInfo`（id, username, display_name, type, org_id, role_ids） |
| 灵魂 | POST | `/api/v1/souls` | 创建，Body: SoulCreate |
| 灵魂 | GET | `/api/v1/souls` | 列表，query: limit, offset |
| 灵魂 | GET | `/api/v1/souls/:id` | 详情 SoulResponse |
| 灵魂 | PUT | `/api/v1/souls/:id` | 全量更新，query: change_summary |
| 灵魂 | PATCH | `/api/v1/souls/:id` | 部分更新，query: change_summary |
| 灵魂 | DELETE | `/api/v1/souls/:id` | 删除 |
| 灵魂 | POST | `/api/v1/souls/import` | 导入，Body: SoulImportRequest |
| 灵魂 | POST | `/api/v1/souls/:id/export` | 导出，返回灵魂 JSON |
| 灵魂 | POST | `/api/v1/souls/:id/save-as-template` | 保存为模板，Body 可选 name 等 |
| 灵魂 | GET | `/api/v1/souls/:id/versions` | 版本列表 |
| 灵魂 | GET | `/api/v1/souls/:id/versions/:version` | 指定版本详情 |
| 模板 | POST | `/api/v1/templates` | 创建 TemplateCreate |
| 模板 | GET | `/api/v1/templates` | 列表，query: category, is_builtin, limit, offset |
| 模板 | GET | `/api/v1/templates/builtin` | 内置模板列表 |
| 模板 | GET | `/api/v1/templates/:id` | 详情 TemplateResponse |
| 模板 | PUT / PATCH | `/api/v1/templates/:id` | 更新 |
| 模板 | DELETE | `/api/v1/templates/:id` | 删除（非内置） |
| 模板 | POST | `/api/v1/templates/:id/fork` | 派生新模板 |
| 壳 | POST | `/api/v1/shells` | 注册 ShellCreate |
| 壳 | GET | `/api/v1/shells` | 列表 |
| 壳 | GET | `/api/v1/shells/:id` | 详情 |
| 壳 | PUT | `/api/v1/shells/:id/heartbeat` | 心跳 ShellHeartbeatUpdate |
| 壳 | DELETE | `/api/v1/shells/:id` | 注销 |
| 壳文件 | GET | `/api/v1/shells/:id/files` | 列出根路径（返回 Agent 约定 JSON） |
| 壳文件 | GET | `/api/v1/shells/:id/files/:path` | 获取文件/目录，query: download, stat |
| 壳文件 | PUT | `/api/v1/shells/:id/files/:path` | 上传/覆盖 |
| 壳文件 | DELETE | `/api/v1/shells/:id/files/:path` | 删除 |
| ECS | POST | `/api/v1/ecs` | 创建（录入）ECS 实例 |
| ECS | GET | `/api/v1/ecs` | 列表，query: limit, offset, status, tag, search |
| ECS | GET | `/api/v1/ecs/:id` | 详情 EcsResponse |
| ECS | PUT | `/api/v1/ecs/:id` | 更新 ECS 信息 |
| ECS | DELETE | `/api/v1/ecs/:id` | 删除 ECS 记录 |
| ECS SSH | POST | `/api/v1/ecs/:id/ssh/test` | 测试 SSH 连接 |
| ECS SSH | POST | `/api/v1/ecs/:id/ssh/exec` | 远程 SSH 执行命令 SshExecRequest → SshExecResponse |
| 同步 | GET | `/api/v1/sync/status` | 同步状态 |
| 同步 | POST | `/api/v1/sync/pull` | 拉取 |
| 同步 | POST | `/api/v1/sync/push` | 推送 |
| 寄生 | POST | `/api/v1/possessions` | 绑定 soul_id + shell_id |
| 寄生 | GET | `/api/v1/possessions` | 绑定列表 |
| 寄生 | DELETE | `/api/v1/possessions/:id` | 解绑 |
| 用户 | POST | `/api/v1/users` | 创建 UserCreate |
| 用户 | GET | `/api/v1/users` | 列表，query: org_id, limit, offset |
| 用户 | GET | `/api/v1/users/:id` | 详情 |
| 用户 | PUT | `/api/v1/users/:id` | 更新 |
| 用户 | DELETE | `/api/v1/users/:id` | 删除 |
| 用户 | PUT | `/api/v1/users/:id/password` | 重置密码 UserPasswordUpdate |
| 用户 | PUT | `/api/v1/users/:id/roles` | 分配角色 UserRolesUpdate |
| 组织 | POST | `/api/v1/orgs` | 创建组织 |
| 组织 | GET | `/api/v1/orgs` | 列表 |
| 组织 | GET | `/api/v1/orgs/:id` | 详情 |
| 组织 | PUT | `/api/v1/orgs/:id` | 更新 |
| 组织 | POST | `/api/v1/orgs/:id/departments` | 创建部门 |
| 组织 | GET | `/api/v1/orgs/:id/departments` | 部门列表（树需前端根据 parent_id 组装） |
| 部门 | GET | `/api/v1/departments/:id` | 部门详情 |
| 部门 | PUT | `/api/v1/departments/:id` | 更新 |
| 部门 | DELETE | `/api/v1/departments/:id` | 删除 |
| 部门 | PUT | `/api/v1/departments/:id/members` | 设置成员 user_ids |
| 角色 | POST | `/api/v1/roles` | 创建角色 |
| 角色 | GET | `/api/v1/roles` | 列表 |
| 角色 | GET | `/api/v1/roles/:id` | 详情（含 permissions） |
| 角色 | PUT | `/api/v1/roles/:id` | 更新 |
| 角色 | DELETE | `/api/v1/roles/:id` | 删除（非内置） |
| API Key | POST | `/api/v1/apikeys` | 创建，返回 key 明文（仅一次） |
| API Key | GET | `/api/v1/apikeys` | 列表 |
| API Key | GET | `/api/v1/apikeys/:id` | 详情 |
| API Key | DELETE | `/api/v1/apikeys/:id` | 吊销 |

---

## 四、TypeScript 类型定义（与 Core Schema 对齐）

建议在 `src/types/index.ts` 中维护，与 Core 的 Pydantic 模型一一对应，便于请求/响应类型安全。

```ts
// 通用
import type { UUID } from './uuid' // 或 string

// ========== Auth ==========
export interface LoginRequest {
  username: string
  password: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface UserInfo {
  id: string
  username: string
  display_name: string
  email: string | null
  type: string
  org_id: string | null
  role_ids: string[]
}

// ========== Soul ==========
export interface SoulCreate {
  name: string
  template_id?: string | null
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
  memory?: string
}

export interface SoulUpdate {
  name?: string
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
  memory?: string
}

export interface SoulResponse {
  id: string
  name: string
  version: number
  template_id: string | null
  soul: string
  identity: string
  user: string
  agents: string
  bootstrap: string
  tools: string
  heartbeat: string
  memory: string
  owner_id: string
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface SoulListResponse {
  id: string
  name: string
  version: number
  template_id: string | null
  owner_id: string
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface SoulVersionResponse {
  id: string
  soul_id: string
  version: number
  soul: string
  identity: string
  user: string
  agents: string
  bootstrap: string
  tools: string
  heartbeat: string
  memory: string
  changed_by: string | null
  change_summary: string
  created_at: string
}

// SoulImportRequest 与 SoulCreate 结构一致

// ========== Template ==========
export interface TemplateCreate {
  name: string
  description?: string
  category?: string
  tags?: string[]
  icon?: string
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
}

export interface TemplateUpdate { /* 各字段可选 */ }
export interface TemplateResponse { /* 见 Core schema */ }
export interface TemplateListResponse { /* 见 Core schema */ }

// ========== Shell ==========
export interface ShellCreate {
  name: string
  agent_type?: string
  source?: string
  provision?: Record<string, unknown>
  endpoints?: Record<string, unknown>
  network?: Record<string, unknown>
  capabilities?: Record<string, unknown>
  hardware?: Record<string, unknown>
  org_id?: string | null
}

export interface ShellResponse {
  id: string
  name: string
  agent_type: string
  source: string
  provision: Record<string, unknown>
  endpoints: Record<string, unknown>
  network: Record<string, unknown>
  capabilities: Record<string, unknown>
  hardware: Record<string, unknown>
  health: Record<string, unknown>
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface ShellListResponse {
  id: string
  name: string
  agent_type: string
  health: Record<string, unknown>
  org_id: string | null
  created_at: string
  updated_at: string
}

// ========== ECS ==========
export interface EcsCreate {
  name: string
  description?: string
  provider: string
  region?: string
  instance_id?: string
  instance_type?: string
  image_id?: string
  network?: Record<string, unknown>
  hardware?: Record<string, unknown>
  ssh: {
    host: string
    port?: number
    username: string
    auth_type: 'password' | 'key'
    password?: string
    private_key?: string
    passphrase?: string
  }
  tags?: string[]
}

export interface EcsResponse {
  id: string
  name: string
  description: string | null
  provider: string
  region: string | null
  instance_id: string | null
  instance_type: string | null
  network: Record<string, unknown> | null
  hardware: Record<string, unknown> | null
  ssh: { host: string; port: number; username: string; auth_type: string }
  status: string
  shell_id: string | null
  org_id: string | null
  owner_id: string
  tags: string[]
  created_at: string
  updated_at: string
}

export interface EcsListResponse {
  id: string
  name: string
  provider: string
  region: string | null
  status: string
  shell_id: string | null
  tags: string[]
  network: { public_ip?: string } | null
  created_at: string
  updated_at: string
}

export interface SshTestResult {
  success: boolean
  message: string
  server_info?: { hostname: string; os: string; kernel: string; uptime: string }
}

export interface SshExecRequest {
  command: string
  timeout?: number
  working_directory?: string
}

export interface SshExecResponse {
  exit_code: number
  stdout: string
  stderr: string
  duration_ms: number
}

// ========== User / Org / Department / Role / Possession / ApiKey / Sync ==========
// 按 Core 的 UserResponse, OrgResponse, DepartmentResponse, RoleResponse,
// PossessionListResponse, ApiKeyCreateResponse, SyncStatusResponse 等补充完整
```

（实际开发时可将上述展开为完整字段，与 `app/schemas/*.py` 完全一致。）

---

## 五、分页面、分模块详细设计

### 5.1 认证与布局

#### 5.1.1 登录页（LoginView）— P0

- **路由**：`/login`，未登录访问任意需认证路由时重定向到此。
- **功能**：
  - 表单：用户名（或邮箱）、密码；提交调用 `POST /api/v1/auth/login`。
  - 成功：保存 token，获取 `GET /api/v1/auth/me` 写入 Pinia auth store，跳转到 `/` 或上次访问页。
  - 失败：展示后端返回的错误信息（如“用户名或密码错误”）。
  - 预留“钉钉扫码登录”入口（Phase 1 仅展示，点击可提示“即将开放”）。
- **无侧边栏/顶栏**，仅居中登录卡片。

#### 5.1.2 主布局（AppLayout）— P0

- **结构**：顶栏（Logo、主导航、当前用户下拉）+ 侧边栏（二级导航）+ 主内容区（`<router-view>`）。
- **顶栏**：
  - Logo 链接到 `/`。
  - 主导航：Dashboard、灵魂、模板、壳、设置（根据权限显隐）。
  - 右侧：当前用户 `display_name` 或 `username`，下拉：个人设置、API Key、退出登录。
- **侧边栏**：根据当前一级菜单展示二级项（如 灵魂 → 列表/创建灵魂，模板 → 列表/**创建模板**，壳 → 列表/文件管理，ECS → 列表/创建 ECS，设置 → 用户/组织/部门/角色/API Key）。
- **权限**：无 `soul:read` 可不显示“灵魂”；无 `template:read` 不显示“模板”；无 `shell:read` 不显示“壳”；无 `user:read` 或 `org:manage` 等不显示“设置”或对应子项。403 时可在内容区提示“无权限”。

---

### 5.2 Dashboard（总览）— P0

- **路由**：`/`。
- **数据**：
  - 灵魂数量：`GET /api/v1/souls?limit=1` 或单独统计接口（若 Core 无统计接口，可用列表 length 近似）。
  - 模板数量：`GET /api/v1/templates?limit=1` 或内置 `GET /api/v1/templates/builtin` + 自定义列表。
  - 壳数量/在线数：`GET /api/v1/shells`，前端根据 `health.status` 或约定字段统计 online。
  - 最近灵魂：`GET /api/v1/souls?limit=5`，按 `updated_at` 排序（若 API 支持 sort）。
- **布局**：
  - 上方 4 个统计卡片：灵魂数、模板数、壳数（在线/总数）、今日同步成功数（若有 sync 统计则用，否则可先占位）。
  - “最近灵魂”列表：名称、版本、更新时间，点击进灵魂详情。
  - 快捷操作：“创建灵魂”“从模板创建”入口。
  - 可选：壳状态简图（Shell Map），列出壳名称与在线状态（Phase 1 可简化为列表式）。
- **权限**：需 `soul:read` 或 `template:read` 或 `shell:read` 至少其一才显示完整 Dashboard，否则只显示有权限的卡片。

---

### 5.3 灵魂模块

#### 5.3.1 灵魂列表（SoulListView）— P0

- **路由**：`/souls`。
- **功能**：
  - 表格列：名称、版本号、来源模板（template_id 可解析为模板名或显示“无”）、创建时间、更新时间；操作列：查看、编辑、导出、删除（根据权限显隐）。
  - 搜索：名称模糊（若 Core 支持 query 参数则用，否则前端过滤）。
  - 分页：limit/offset，与 `GET /api/v1/souls` 对齐。
- **权限**：`soul:read` 可看列表与查看；`soul:export` 显示导出；`soul:update` 显示编辑；`soul:delete` 显示删除。

#### 5.3.2 灵魂详情（SoulDetailView）— P0

- **路由**：`/souls/:id`。
- **数据**：`GET /api/v1/souls/:id`，得到 SoulResponse（含各 Markdown 字段）。
- **布局**：
  - 顶部：名称、版本号、来源模板（链接到模板详情）、创建/更新时间。
  - Tab 或折叠面板：SOUL、IDENTITY、USER、AGENTS、BOOTSTRAP、TOOLS、HEARTBEAT、MEMORY。每项展示对应 Markdown 的渲染结果（只读）；Phase 1 可用简单 Markdown 渲染（如 marked），无编辑也可。
  - “版本历史”：调用 `GET /api/v1/souls/:id/versions`，列表展示 version、change_summary、created_at，点击可看 `GET /api/v1/souls/:id/versions/:version` 的详情（只读）。
  - 操作按钮：编辑（跳转或抽屉）、导出、保存为模板、删除（需权限，二次确认）。
- **权限**：`soul:read` 可查看；`soul:update` 显示编辑；`soul:export` 显示导出；`soul:delete` 显示删除；`template:create` 显示保存为模板。

#### 5.3.3 灵魂创建（SoulCreateView）— P0

- **路由**：`/souls/create`。
- **流程**：
  - 方式一：从模板创建。选择模板（列表来自 `GET /api/v1/templates` 或 `GET /api/v1/templates/builtin`），填写名称等必填项，可选覆盖部分字段（如 identity），提交 `POST /api/v1/souls`，body 中 `template_id` + 其他 SoulCreate 字段。
  - 方式二：空白创建。不选模板，`template_id` 为空，各 Markdown 字段可为空或默认占位。
  - 方式三：从文件导入。上传 JSON 文件（符合 SoulImportRequest），解析后调用 `POST /api/v1/souls/import`。
- **成功**：跳转灵魂详情页。
- **权限**：`soul:create`。

#### 5.3.4 灵魂编辑（SoulEditView 或抽屉/弹窗）— P1

- **路由**：`/souls/:id/edit` 或详情页内编辑。
- **数据**：先 `GET /api/v1/souls/:id`，表单绑定 SoulUpdate 字段（名称 + 各 Markdown 文本）。
- **提交**：`PATCH /api/v1/souls/:id`，可选 query `change_summary`。
- **版本**：保存后版本号递增，可在详情页刷新看到新版本。
- **权限**：`soul:update`。

---

### 5.4 模板模块

#### 5.4.1 模板列表（TemplateListView）— P0

- **路由**：`/templates`。
- **展示**：卡片式/表格。每卡：图标(icon)、名称、描述、分类、标签、使用次数(usage_count)、是否内置；操作：查看、使用（创建灵魂）、派生、编辑、删除（仅非内置且有权）。
- **顶部操作**：**「新增」按钮**（非「新增灵魂（选模板）」），点击打开**创建模板页面**（`/templates/create`）。
- **筛选**：分类(category)、是否仅内置(is_builtin)，对应 `GET /api/v1/templates` 的 query。
- **数据**：`GET /api/v1/templates`、`GET /api/v1/templates/builtin`（内置单独展示或合并展示）。
- **权限**：`template:read`；`template:update`/`template:delete` 控制编辑/删除；`soul:create` 控制“使用（创建灵魂）”。

#### 5.4.2 模板详情（TemplateDetailView）— P0

- **路由**：`/templates/:id`。
- **数据**：`GET /api/v1/templates/:id`，得到 TemplateResponse（含 soul、identity 等完整内容）。
- **布局**：同灵魂详情，Tab 展示各 Markdown 字段只读渲染；显示 usage_count、author、created_at/updated_at。
- **操作**：从该模板创建灵魂、**派生**、**编辑**、删除（非内置）。**「编辑」按钮**位于「派生」右侧，单击后页面进入**编辑模式**（同页切换为可编辑表单）；编辑完成后可选择**保存**或**取消**（取消恢复只读）。
- **权限**：`template:read`；`template:update`/`template:delete`、`template:create`（派生）、`soul:create`（创建灵魂）。

#### 5.4.3 创建模板页（TemplateCreateView）— P0

- **路由**：`/templates/create`。
- **入口**：模板列表页顶部「新增」按钮、**左侧菜单栏「创建模板」**。
- **布局**：与模板详情页类似，但为**编辑模式**（表单可编辑）。包含：名称、描述、分类、图标等基础字段，以及 SOUL、IDENTITY、USER、AGENTS、BOOTSTRAP、TOOLS、HEARTBEAT 等 Markdown 编辑区（Tab 或折叠）。
- **从灵魂作为基础**：可从**当前灵魂列表**筛选并**选择一条灵魂**作为新模板的基础内容；选择后拉取该灵魂详情，将各 Markdown 字段预填到表单，用户可再编辑后提交。
- **提交**：`POST /api/v1/templates`（TemplateCreate），成功后跳转模板详情。
- **权限**：`template:create`。

#### 5.4.4 模板编辑（详情内编辑 / TemplateFormView）— P1

- **路由**：模板详情页内编辑（无独立 `/templates/:id/edit` 亦可），或 `/templates/:id/edit`。
- **编辑**：在模板详情页点击「编辑」进入编辑模式，先 GET 详情，表单绑定后 `PATCH /api/v1/templates/:id`；编辑完成后可选**保存**或**取消**。
- **从灵魂保存为模板**：在灵魂详情点“保存为模板”，调用 `POST /api/v1/souls/:id/save-as-template`，可选填新模板名称等，成功后跳转模板详情。
- **权限**：`template:update`。

---

### 5.5 壳模块

#### 5.5.1 壳列表（ShellListView）— P0

- **路由**：`/shells`。
- **数据**：`GET /api/v1/shells`。
- **表格列**：名称、agent_type、健康状态(health.status)、网络信息(network 摘要)、创建时间；操作：查看、心跳（调试用）、文件管理、注销。
- **权限**：`shell:read`；`shell:delete` 显示注销；`shell:files` 显示文件管理。

#### 5.5.2 壳详情（ShellDetailView）— P1

- **路由**：`/shells/:id`。
- **数据**：`GET /api/v1/shells/:id`。
- **展示**：基本信息（name、agent_type、source）、endpoints、network、capabilities、hardware、health（last_heartbeat、cpu_usage_pct 等）。若 Core 有 soul_bindings 或通过 possessions 反查，可展示“已绑定灵魂”列表。
- **操作**：文件管理、心跳（PUT heartbeat）、注销。
- **权限**：`shell:read`、`shell:files`、`shell:delete`。

#### 5.5.3 壳文件管理器（ShellFilesView）— P0

- **路由**：`/shells/:id/files` 或 `/shells/:id/files/:path*`。
- **数据**：
  - 根目录：`GET /api/v1/shells/:id/files`，得到 Agent 返回的路径列表（如 `{ paths: ["/path/a", "/path/b"] }`）。
  - 进入某路径：`GET /api/v1/shells/:id/files/{path}`，若返回为目录则展示子项列表，若为文件则根据 Content-Type 预览（文本）或提供下载。
- **交互**：
  - 树形或面包屑 + 列表展示当前目录内容；点击目录进入子路径，点击文件预览或下载。
  - 上传：当前路径下选择文件，`PUT /api/v1/shells/:id/files/{path}`，body 为文件内容。
  - 删除：`DELETE /api/v1/shells/:id/files/{path}`，确认后刷新列表。
- **下载**：链接带 `?download=true` 或前端用 blob 保存为下载。
- **权限**：`shell:files`。

---

### 5.6 ECS 资源池模块

#### 5.6.1 ECS 列表（EcsListView）— P0

- **路由**：`/ecs`。
- **数据**：`GET /api/v1/ecs`，支持 status、tag、search 筛选。
- **表格列**：名称、云服务商、地域、公网 IP、实例状态（running/stopped/unknown）、壳注册状态（已注册→绿色/未注册→灰色，已注册时可点击跳转壳详情）、创建时间；操作：查看、终端（远程命令）、删除。
- **顶部**：搜索框、状态下拉、标签下拉、「+ 创建 ECS」按钮。
- **权限**：`ecs:read` 可看列表；`ecs:create` 显示创建按钮；`ecs:delete` 显示删除。

#### 5.6.2 ECS 详情（EcsDetailView）— P0

- **路由**：`/ecs/:id`。
- **数据**：`GET /api/v1/ecs/:id`。
- **布局**：
  - **基本信息区**：名称、描述、云服务商、地域、实例 ID、规格、镜像。
  - **网络信息区**：公网 IP、内网 IP、VPC/VSwitch/安全组。
  - **硬件信息区**：CPU、内存、磁盘、操作系统、架构。
  - **SSH 连接区**：地址、端口、用户名、认证方式（不显示密码/密钥），「测试连接」按钮调用 `POST /ecs/:id/ssh/test`。
  - **壳注册状态区**：
    - 已注册：显示关联壳名称、Agent 类型、最后心跳、在线状态，提供「查看壳详情」链接。
    - 未注册：显示「一键初始化为壳」按钮（多步向导：测试连接→安装 Agent→注册壳）。
  - **远程终端区**：命令输入框 + 输出显示区，调用 `POST /ecs/:id/ssh/exec`，展示 stdout/stderr（stderr 红色）、exit_code、执行耗时。支持命令历史。
  - **标签区**：展示标签列表。
- **操作按钮**：编辑、测试连接、删除。
- **权限**：`ecs:read` 可查看；`ecs:update` 显示编辑；`ecs:exec` 显示终端区和一键初始化；`ecs:delete` 显示删除。

#### 5.6.3 ECS 创建（EcsCreateView）— P0

- **路由**：`/ecs/create`。
- **表单**（分步或单页）：
  1. **基本信息**：名称（必填）、描述、云服务商（下拉，默认阿里云）、地域、实例 ID、规格、镜像。
  2. **网络与硬件**：公网 IP、内网 IP、VPC 等可选字段；CPU、内存、磁盘、操作系统。
  3. **SSH 配置**：SSH 地址（必填，默认填充公网 IP）、端口（默认 22）、用户名（必填）、认证方式（密码/密钥）、密码或私钥内容。可选「立即测试连接」。
  4. **标签**：Tag 输入框。
- **提交**：`POST /api/v1/ecs`，成功后跳转 ECS 详情页。
- **权限**：`ecs:create`。

#### 5.6.4 ECS 编辑 — P0

- 在 ECS 详情页内编辑或 `/ecs/:id/edit`。
- 先 GET 详情，表单绑定后 `PUT /api/v1/ecs/:id`。更新 SSH 密码/私钥时需重新输入。
- **权限**：`ecs:update`。

---

### 5.7 绑定管理（寄生）— P1

- **路由**：`/possessions` 或集成在灵魂详情/壳详情中。
- **列表**：`GET /api/v1/possessions`，展示 soul_id、shell_id（可解析为灵魂名、壳名）。
- **创建**：表单选择灵魂 + 壳，`POST /api/v1/possessions`，body `{ soul_id, shell_id }`。
- **删除**：`DELETE /api/v1/possessions/:id`。
- **权限**：与 phase-1-mvp 中 `shell:bind` 对应。

---

### 5.7 同步（Sync）— P1

- **入口**：Dashboard 或独立“同步”页。
- **状态**：`GET /api/v1/sync/status`，展示 SyncStatusResponse（若为 Agent 侧设计，UI 可能只做只读展示或占位）。
- **Pull/Push**：可提供按钮调用 `POST /api/v1/sync/pull`、`POST /api/v1/sync/push`（通常由 Soul-Agent 使用，UI 可选实现）。

---

### 5.8 用户与组织（设置）

#### 5.8.1 用户列表（UserListView）— P0

- **路由**：`/settings/users`。
- **数据**：`GET /api/v1/users`，支持 org_id 筛选。
- **表格**：用户名、显示名、类型、状态、组织、创建时间；操作：编辑、重置密码、分配角色、禁用/删除。
- **创建**：表单 UserCreate，`POST /api/v1/users`。
- **权限**：`user:read`、`user:create`、`user:update`、`user:delete`。

#### 5.8.2 组织与部门（OrgSettingsView）— P0

- **路由**：`/settings/orgs`、`/settings/orgs/:id`、部门树在同一页或子路由。
- **组织**：`GET /api/v1/orgs` 列表，点进详情 `GET /api/v1/orgs/:id`，编辑 `PUT /api/v1/orgs/:id`；创建 `POST /api/v1/orgs`。
- **部门**：`GET /api/v1/orgs/:id/departments` 获取列表，前端按 parent_id 建树；创建子部门 `POST /api/v1/orgs/:id/departments`；编辑 `PUT /api/v1/departments/:id`；删除 `DELETE /api/v1/departments/:id`；成员 `PUT /api/v1/departments/:id/members`，body `{ user_ids }`。
- **权限**：`org:manage`。

#### 5.8.3 角色权限（RoleListView）— P0

- **路由**：`/settings/roles`。
- **列表**：`GET /api/v1/roles`，展示名称、display_name、是否内置。
- **详情**：`GET /api/v1/roles/:id`，展示权限列表（permissions 数组）；内置角色仅查看，自定义角色可编辑 `PUT /api/v1/roles/:id`、删除 `DELETE /api/v1/roles/:id`。
- **创建**：`POST /api/v1/roles`，表单 RoleCreate（name、display_name、description、permissions 多选）。
- **权限**：`role:manage`。

#### 5.8.4 API Key 管理 — P0

- **路由**：`/settings/apikeys` 或个人设置下。
- **列表**：`GET /api/v1/apikeys`；创建 `POST /api/v1/apikeys`，创建成功时后端返回明文 key，前端需一次性展示并提示用户保存；吊销 `DELETE /api/v1/apikeys/:id`。
- **权限**：与 Core 约定一致（如仅本人可管理自己的 API Key）。

---

### 5.9 个人设置（ProfileView）— P1

- **路由**：`/profile`。
- **内容**：展示当前用户信息（来自 auth store / `GET /api/v1/auth/me`）；修改密码（若 Core 提供用户自身改密接口则用）；API Key 入口同上。
- **权限**：登录即可。

---

## 六、路由与权限守卫

### 6.1 路由表（建议）

```text
/                     → DashboardView
/login                → LoginView（公开）

/souls                → SoulListView
/souls/create         → SoulCreateView
/souls/:id            → SoulDetailView
/souls/:id/edit       → SoulEditView（P1）

/templates            → TemplateListView
/templates/builtin    → 可合并到 TemplateListView 或单独
/templates/create     → TemplateCreateView（创建模板，P0）
/templates/:id        → TemplateDetailView（含详情内编辑模式）
/templates/:id/edit   → 可选独立路由或详情内编辑

/shells               → ShellListView
/shells/:id           → ShellDetailView（P1）
/shells/:id/files     → ShellFilesView
/shells/:id/files/*   → ShellFilesView（同一组件，path 用 params）

/ecs                  → EcsListView（ECS 资源池，P0）
/ecs/create           → EcsCreateView（P0）
/ecs/:id              → EcsDetailView（含远程终端，P0）
/ecs/:id/edit         → EcsEditView 或详情内编辑（P0）

/possessions          → 绑定管理（P1）

/settings/users       → UserListView
/settings/orgs        → OrgSettingsView
/settings/roles       → RoleListView
/settings/apikeys     → ApiKey 管理

/profile              → ProfileView（P1）
```

### 6.2 路由守卫

- **全局前置守卫**：
  - 若未登录（无 token 或 refresh 失败）且目标不是 `/login`，重定向到 `/login`，并保存 `redirect` query 便于登录后回跳。
  - 若已登录且访问 `/login`，重定向到 `/`。
- **权限**：可根据 `auth.me.role_ids` 或后端返回的 permissions 列表，在守卫或组件内判断；无权限时重定向到 `/` 或在页面内显示“无权限”提示，不请求敏感接口。

---

## 七、错误与加载态

- **HTTP**：4xx/5xx 统一在 API client 拦截器中处理：401 尝试 refresh，失败跳转登录；403 提示无权限；其他可 toast 或页面内 error 区域展示 message。
- **加载**：列表、详情、表单提交时使用 Naive 的 loading 或骨架屏，避免长时间白屏。
- **空状态**：列表无数据时友好文案与“创建”引导。

---

## 八、Phase 1 不实现（与 phase-1-mvp 一致）

- 钉钉 OAuth 登录（仅入口占位）
- WebSocket 实时对话
- WebDAV 壳文件挂载
- 桌面端/移动端
- 监控告警、云资源编排

---

## 九、交付物与验收参考

- **交付**：soul-ui 源码（Vite + Vue 3 + TS）、可运行 `npm run dev` 与 `npm run build`，环境变量文档。
- **验收**：与 [legacy-phase-1-platform-mvp-plan.md 第八章 MVP 验收标准](./legacy-phase-1-platform-mvp-plan.md#八mvp-验收标准) 对应：模板列表与创建灵魂、灵魂详情与编辑、壳列表与在线状态、壳文件浏览/上传/删除、用户登录与权限、用户/组织/角色管理、API Key 管理等场景均通过 Soul-UI 可完成操作。

---

## 十、与 Core 数据模型字段对照（前端展示用）

便于 UI 展示与表单绑定时对齐字段名与含义。

### 10.1 灵魂（Soul）

| 字段 | 类型 | 说明 | UI 建议 |
|------|------|------|---------|
| id | UUID | 主键 | 路由、接口传参 |
| name | string | 灵魂名称 | 列表/详情标题、表单必填 |
| version | int | 当前版本号 | 详情展示、版本历史 |
| template_id | UUID \| null | 来源模板 | 详情展示、创建时选择 |
| soul | string | SOUL.md 内容 | Markdown 展示/编辑 |
| identity | string | IDENTITY.md | 同上 |
| user | string | USER.md | 同上 |
| agents | string | AGENTS.md | 同上 |
| bootstrap | string | BOOTSTRAP.md | 同上 |
| tools | string | TOOLS.md | 同上 |
| heartbeat | string | HEARTBEAT.md | 同上 |
| memory | string | MEMORY.md | 同上（仅灵魂有，模板无） |
| owner_id, org_id | UUID | 归属 | 列表筛选、权限用 |
| created_at, updated_at | datetime | 时间 | 列表列、详情 |

### 10.2 模板（Template）

| 字段 | 类型 | 说明 | UI 建议 |
|------|------|------|---------|
| id, name, description | - | 基础信息 | 卡片/详情 |
| category | string | 分类 | 筛选、标签 |
| tags | string[] | 标签 | 标签组展示 |
| icon | string | emoji/图标 | 卡片图标 |
| is_builtin | bool | 是否内置 | 内置不可删、区分展示 |
| usage_count | int | 使用次数 | 卡片展示 |
| soul, identity, user, agents, bootstrap, tools, heartbeat | string | 同灵魂（无 memory） | 详情 Tab 展示 |

### 10.3 壳（Shell）

| 字段 | 类型 | 说明 | UI 建议 |
|------|------|------|---------|
| id, name, agent_type | - | 基础 | 列表/详情 |
| health | dict | 健康状态 | 常用：status(online/offline)、last_heartbeat、cpu_usage_pct、memory_usage_pct 等，按 Core/Agent 约定解析 |
| endpoints | dict | api、ws、file_service 等 | 详情、文件管理请求 BaseURL |
| network | dict | public_ip、lan_ip、type | 详情展示 |
| capabilities | dict | 能力清单 | 详情展示 |
| hardware | dict | os、arch、cpu、memory_gb 等 | 详情展示 |

### 10.4 ECS 实例

| 字段 | 类型 | 说明 | UI 建议 |
|------|------|------|---------|
| id, name, description | - | 基础信息 | 列表/详情标题、表单 |
| provider | string | 云服务商（aliyun 等） | 列表列、详情展示 |
| region | string | 地域 | 列表列、详情 |
| instance_id | string | 云平台实例 ID | 详情展示 |
| instance_type | string | 实例规格 | 详情展示 |
| network | dict | public_ip、private_ip、vpc 等 | 列表取 public_ip，详情完整展示 |
| hardware | dict | cpu、memory_gb、disk_gb、os、arch | 详情展示 |
| ssh | dict | host、port、username、auth_type（不含密码） | 详情展示，不显示密码/密钥 |
| status | string | running/stopped/unknown | 列表状态列 |
| shell_id | UUID \| null | 关联壳 ID，非空表示已注册 | 列表「壳状态」列，详情壳关联区 |
| tags | string[] | 标签 | 列表筛选、详情标签展示 |

---

本文档与 legacy-phase-1-platform-mvp-plan.md、legacy-phase-1-ecs-mvp-plan.md、soulstore-core 实际 API 保持同步；若 Core 后续增删改端点，本设计需同步更新。

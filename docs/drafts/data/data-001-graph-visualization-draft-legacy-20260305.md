# PRD: 数据关系图形化展示

> 状态: Draft | 日期: 2026-03-05

## 1. 背景与目标

随着 SoulStore 数据量增长，实体间关系日趋复杂。需要在前端提供**交互式关系图**，让用户直观理解：

1. **核心业务链路**: User → Soul → Shell → OpenclawInstance → EcsInstance
2. **组织架构**: Organization → Department(树形) → User

### 核心价值
- 降低理解成本：新成员快速掌握系统拓扑
- 提升运维效率：一图看清实例归属、灵魂绑定、ECS 关联
- 辅助排障：通过关系图快速定位孤立资源或配置缺失

---

## 2. 现有数据模型梳理

### 2.1 模块一：核心业务链路

```
┌──────────┐     owns      ┌──────────┐    possesses    ┌──────────┐
│   User   │──────────────▶│   Soul   │◀──────────────▶│  Shell   │
│          │               │          │   (possessions) │          │
│ users    │               │ souls    │                 │ shells   │
└──────────┘               └──────────┘                 └──────────┘
     │                          │                            │  ▲
     │ owns                     │ soul_id (1:N)              │  │ id (JTI)
     ▼                          ▼                            │  │
┌──────────┐              shells.soul_id                     │  │
│   ECS    │◀────────────── shells.ecs_id ───────────────────┘  │
│          │                                                    │
│ ecs_     │               ┌────────────────────┐               │
│instances │               │ OpenClawInstance   │───────────────┘
└──────────┘               │ openclaw_instances │
     │                     └────────────────────┘
     │ 1:1
     ▼
┌──────────────────┐
│ EcsSshCredential │
│ ecs_ssh_creds    │
└──────────────────┘
```

#### 关键关系

| 关系 | 类型 | 外键 | 说明 |
|------|------|------|------|
| User → Soul | 1:N | `souls.owner_id` → `users.id` | 用户拥有多个灵魂 |
| Soul ↔ Shell | M:N | `possessions(soul_id, shell_id)` | 灵魂可附身多个壳，壳可承载多个灵魂 |
| Soul → Shell (直连) | 1:N | `shells.soul_id` → `souls.id` | 壳的主灵魂（快捷引用） |
| Shell → ECS | N:1 | `shells.ecs_id` → `ecs_instances.id` | 壳运行在 ECS 上 |
| Shell → OpenClaw | 1:1 | Joined Table Inheritance (共享 PK) | OpenClaw 是 Shell 的子类 |
| ECS → SshCredential | 1:1 | `ecs_ssh_credentials.ecs_id` | SSH 凭证 |
| User → ECS | 1:N | `ecs_instances.owner_id` → `users.id` | 用户拥有 ECS |

#### 扩展实体（围绕 Shell 的关联）

| 关系 | 类型 | 说明 |
|------|------|------|
| Shell ↔ Model | M:N | 通过 `instance_models` 关联表 |
| Shell ↔ Skill | M:N | 通过 `instance_skills` 关联表 |
| Shell → ChatSession | 1:N | 会话归属 |
| Shell → DeployLog | 1:N | 部署日志 |
| Shell → TokenUsage | 1:N | 用量统计 |
| Soul → SoulVersion | 1:N | 灵魂版本历史 |
| Soul → SoulSyncEvent | 1:N | 同步事件 |

### 2.2 模块二：组织架构

```
┌──────────────┐
│ Organization │
│ organizations│
└──────┬───────┘
       │ 1:N (org_id)
       ▼
┌──────────────┐        self-referential
│  Department  │◀───────── parent_id
│  departments │
└──────┬───────┘
       │ JSON (department_ids)
       ▼
┌──────────────┐
│    User      │
│    users     │
└──────────────┘
```

#### 关键关系

| 关系 | 类型 | 外键 | 说明 |
|------|------|------|------|
| Org → Department | 1:N | `departments.org_id` | 组织下的部门 |
| Department → Department | 1:N | `departments.parent_id` (自引用) | 部门层级树 |
| Org → User | 1:N | `users.org_id` | 用户归属组织 |
| User → Department | M:N | `users.department_ids` (JSON 数组) | 用户可属于多个部门（反范式） |
| Department → User (leader) | N:1 | `departments.leader_user_id` | 部门负责人 |
| Org → Role | 1:N | `roles.org_id` | 组织自定义角色 |
| User → Role | M:N | `users.role_ids` (JSON 数组) | 用户角色（反范式） |

#### 注意
- `department_ids` 和 `role_ids` 使用 JSON 数组存储（非关联表），图形化渲染时需通过 JSON 解析映射。

---

## 3. 功能需求

### 3.1 模块一：核心业务关系图

**入口**: 左侧菜单「数据总览 / 关系图」

#### 3.1.1 全局拓扑视图
- 展示 User → Soul → Shell → ECS 的完整链路
- 节点按实体类型着色（User=蓝、Soul=紫、Shell=绿、ECS=橙）
- 边线展示关系类型（1:N 实线箭头、M:N 虚线双箭头、继承=粗实线）
- 支持缩放、拖拽、框选
- 点击节点弹出详情面板（名称、状态、关键属性）

#### 3.1.2 聚焦模式
- 从任意节点出发，展示其 N 度关联（默认 2 度）
- 用例: 选中某 Soul → 展示其所有 Shell → 每个 Shell 关联的 ECS
- 在详情页侧边栏中提供「查看关系图」快捷入口

#### 3.1.3 状态标注
- 节点图标反映实体状态（Shell deploy_status、ECS status、Soul agent status）
- 异常节点高亮（红色边框 / 闪烁）
- 孤立资源标记（无灵魂的壳、无壳的 ECS）

### 3.2 模块二：组织架构图

**入口**: 「组织管理 / 架构图」

#### 3.2.1 部门树
- 树形/脑图布局展示部门层级
- 根节点为 Organization
- 每个 Department 节点显示名称、负责人头像、人员数
- 支持展开/折叠子部门

#### 3.2.2 人员分布
- 点击部门 → 展开该部门下的用户节点
- 用户节点显示头像、姓名、角色标签
- 跨部门用户用虚线连接到多个部门节点

#### 3.2.3 角色视图（可选）
- 切换为角色维度，展示 Role → Users 的映射关系

---

## 4. 技术方案

### 4.1 技术选型对比

| 方案 | 库 | 优势 | 劣势 | 推荐场景 |
|------|------|------|------|---------|
| A | **Vue Flow** (@vue-flow/core) | Vue 3 原生、高度可定制、自定义节点/边组件、内置 minimap/controls | 非专业图分析工具 | 自定义交互需求高 |
| B | **G6** (@antv/g6) | AntV 生态、丰富布局算法、树图/力导向/Dagre、大数据量优化 | 非 Vue 原生需封装、API 较重 | 复杂布局 + 大数据量 |
| C | **ECharts Graph** | 项目已有 ECharts 依赖（如有）、零额外依赖 | 交互能力弱、自定义节点有限 | 简单展示 |
| D | **D3.js** | 最底层灵活 | 开发成本高 | 不推荐 |

### 4.2 推荐方案：Vue Flow（方案 A）

**理由**:
1. Vue 3 原生集成，与项目技术栈（Vue 3 + Naive UI）天然契合
2. 自定义节点支持 Vue 组件 → 可嵌入 Naive UI 的 NTag、NAvatar 等组件
3. 内置 MiniMap、Controls、Background 插件
4. 支持 Dagre/ELK 布局算法（通过 @vue-flow/layout 插件）
5. TypeScript 原生支持
6. 社区活跃，npm 周下载量 80k+

**降级策略**: 若后续遇到超大规模数据（>5000 节点）性能瓶颈，模块一可切换到 G6。

### 4.3 依赖安装

```bash
cd soul-ui
pnpm add @vue-flow/core @vue-flow/background @vue-flow/controls @vue-flow/minimap
pnpm add @vue-flow/layout  # Dagre 布局
pnpm add @dagrejs/dagre     # 布局算法引擎
```

### 4.4 后端 API 设计

#### 4.4.1 核心关系图数据

```
GET /api/v1/graph/topology?org_id={org_id}&depth=2&center_type=soul&center_id={id}
```

**Response**:
```json
{
  "nodes": [
    {
      "id": "user-{uuid}",
      "type": "user",
      "label": "Admin",
      "data": { "status": "active", "avatar": "..." }
    },
    {
      "id": "soul-{uuid}",
      "type": "soul",
      "label": "小助手",
      "data": { "version": 3, "visibility": "public" }
    },
    {
      "id": "shell-{uuid}",
      "type": "shell",
      "label": "prod-shell-01",
      "data": { "shell_type": "openclaw", "deploy_status": "running" }
    },
    {
      "id": "ecs-{uuid}",
      "type": "ecs",
      "label": "cn-shanghai-01",
      "data": { "status": "running", "ssh_host": "1.2.3.4" }
    }
  ],
  "edges": [
    { "id": "e1", "source": "user-xxx", "target": "soul-xxx", "type": "owns" },
    { "id": "e2", "source": "soul-xxx", "target": "shell-xxx", "type": "possesses" },
    { "id": "e3", "source": "shell-xxx", "target": "ecs-xxx", "type": "runs_on" }
  ]
}
```

#### 4.4.2 组织架构数据

```
GET /api/v1/graph/org-tree?org_id={org_id}&include_users=true
```

**Response**:
```json
{
  "nodes": [
    {
      "id": "org-{uuid}",
      "type": "organization",
      "label": "SoulStore Inc.",
      "data": { "plan": "enterprise" }
    },
    {
      "id": "dept-{uuid}",
      "type": "department",
      "label": "研发部",
      "data": { "leader": "张三", "member_count": 12 }
    },
    {
      "id": "user-{uuid}",
      "type": "user",
      "label": "张三",
      "data": { "avatar": "...", "roles": ["admin"] }
    }
  ],
  "edges": [
    { "id": "e1", "source": "org-xxx", "target": "dept-xxx", "type": "contains" },
    { "id": "e2", "source": "dept-xxx", "target": "dept-yyy", "type": "parent" },
    { "id": "e3", "source": "dept-xxx", "target": "user-xxx", "type": "member" }
  ]
}
```

### 4.5 前端组件架构

```
soul-ui/src/views/graph/
├── GraphTopologyView.vue        # 核心业务关系图页面
├── OrgTreeView.vue              # 组织架构图页面
├── components/
│   ├── nodes/
│   │   ├── UserNode.vue         # 用户节点（头像+名称）
│   │   ├── SoulNode.vue         # 灵魂节点（图标+名称+版本）
│   │   ├── ShellNode.vue        # 壳节点（状态指示灯）
│   │   ├── EcsNode.vue          # ECS 节点（IP+状态）
│   │   ├── OrgNode.vue          # 组织节点
│   │   └── DeptNode.vue         # 部门节点（人数 badge）
│   ├── edges/
│   │   ├── OwnsEdge.vue         # 拥有关系（实线箭头）
│   │   └── PossessesEdge.vue    # 附身关系（虚线双箭头）
│   ├── GraphFilterPanel.vue     # 筛选面板（按类型/状态过滤）
│   └── NodeDetailDrawer.vue     # 节点详情抽屉
├── composables/
│   ├── useTopologyGraph.ts      # 拓扑图数据获取 + 布局计算
│   └── useOrgTree.ts            # 组织树数据获取 + 布局
└── utils/
    └── layout.ts                # Dagre 布局封装
```

### 4.6 路由规划

```ts
// soul-ui/src/router/index.ts
{
  path: '/graph',
  name: 'Graph',
  children: [
    { path: 'topology', name: 'GraphTopology', component: GraphTopologyView },
    { path: 'org-tree',  name: 'OrgTree',      component: OrgTreeView },
  ]
}
```

---

## 5. 实施计划

### Phase 1: 基础框架（2-3d）
- [ ] 安装 Vue Flow 依赖
- [ ] 创建 `graph/` 目录结构
- [ ] 实现 Dagre 布局工具函数
- [ ] 后端 `GET /api/v1/graph/topology` 接口（全局拓扑）
- [ ] 前端 GraphTopologyView 基础渲染

### Phase 2: 自定义节点与交互（2-3d）
- [ ] 实现 5 种自定义节点组件（User/Soul/Shell/ECS/OpenClaw）
- [ ] 节点状态着色与异常高亮
- [ ] 点击节点 → 详情抽屉
- [ ] 筛选面板（按类型/状态过滤节点）
- [ ] 聚焦模式（从任意节点展开 N 度关联）

### Phase 3: 组织架构图（1-2d）
- [ ] 后端 `GET /api/v1/graph/org-tree` 接口
- [ ] OrgTreeView 树形布局
- [ ] Department/User/Org 自定义节点
- [ ] 展开/折叠部门 + 用户展开

### Phase 4: 优化与完善（1-2d）
- [ ] MiniMap + Controls 插件
- [ ] 节点右键菜单（跳转详情页、快速操作）
- [ ] 响应式适配
- [ ] 空状态与加载态
- [ ] 性能优化（懒加载远端节点、虚拟渲染）

---

## 6. 交互设计要点

### 6.1 节点样式规范

| 类型 | 颜色 | 图标 | 尺寸 |
|------|------|------|------|
| User | `#4098FC` (蓝) | 头像/人形 | 48x48 |
| Soul | `#9B59B6` (紫) | 灵魂图标 | 56x56 |
| Shell | `#2ECC71` (绿) | 终端图标 | 56x56 |
| OpenClaw | `#27AE60` (深绿) | 爪子图标 | 56x56 |
| ECS | `#E67E22` (橙) | 服务器图标 | 48x48 |
| Organization | `#34495E` (深灰) | 建筑图标 | 64x64 |
| Department | `#1ABC9C` (青) | 组织图标 | 48x48 |

### 6.2 边线样式

| 关系类型 | 线型 | 颜色 | 箭头 |
|----------|------|------|------|
| owns (拥有) | 实线 | `#8C8C8C` | 单向 → |
| possesses (附身) | 虚线 | `#9B59B6` | 双向 ↔ |
| runs_on (运行于) | 实线 | `#E67E22` | 单向 → |
| inherits (继承) | 粗实线 | `#2ECC71` | 单向 △ |
| contains (包含) | 实线 | `#34495E` | 单向 → |
| member (成员) | 点线 | `#4098FC` | 单向 → |

### 6.3 交互行为

- **Hover 节点**: 高亮相关边 + tooltip 显示摘要
- **单击节点**: 打开右侧详情抽屉
- **双击节点**: 聚焦到该节点（以其为中心展开关联）
- **右键节点**: 上下文菜单（跳转详情页、展开关联、隐藏节点）
- **滚轮**: 缩放画布
- **拖拽空白区域**: 平移画布
- **拖拽节点**: 调整节点位置（自动保存布局可选）

---

## 7. 设计决策

| # | 问题 | 决策 | 理由 |
|---|------|------|------|
| 1 | **数据量边界** | 前端默认展示 ≤100 节点，超出时提示使用筛选/聚焦模式 | 当前阶段单组织不太可能超 200 Shell，过早做虚拟滚动/聚合是过度工程。筛选面板 + 聚焦模式已能覆盖大数据场景 |
| 2 | **实时性** | 手动刷新，不做 WebSocket | 关系图是分析工具而非监控面板，用户按需查看即可。右上角加一个刷新按钮 |
| 3 | **布局持久化** | 不保存，每次打开重新 Dagre 自动布局 | Dagre 算法对相同数据产出稳定布局，省掉一张 layout 表和一套 CRUD API |
| 4 | **权限** | 按 `org_id` 过滤，不做节点级细粒度权限 | 后端 API 查询时自动取当前用户 org_id 作为 WHERE 条件，同组织内数据互相可见，符合现有权限模型 |
| 5 | **导出** | 第一期不做，Phase 4 预留 | Vue Flow 支持 `toObject()` + html-to-image 可导出 PNG，但非核心需求，后续按用户反馈决定是否加入 |

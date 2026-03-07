# Phase 10：数据可视化

> 目标：为 SoulStore 提供交互式关系图，让用户直观理解核心业务链路（User → Soul → Shell → ECS）和组织架构（Organization → Department → User），降低运维理解成本，辅助快速定位资源归属与配置关系。

---

## 背景

随着 SoulStore 数据量增长，实体间关系日趋复杂，纯列表页面难以直观呈现实体间的拓扑关系。本阶段引入 **Vue Flow** 关系图组件，实现两个独立的可视化模块：

1. **核心业务关系图**：展示 User → Soul → Shell → ECS 完整链路
2. **组织架构图**：展示 Organization → Department → User 树形层级

技术选型选用 **Vue Flow**（`@vue-flow/core`），原因如下：
- Vue 3 原生集成，与项目技术栈（Vue 3 + Naive UI）天然契合
- 自定义节点支持 Vue 组件，可嵌入 Naive UI 的 NTag 等
- 内置 MiniMap、Controls、Background 插件
- 通过 `@dagrejs/dagre` 提供层次化自动布局
- TypeScript 原生支持

---

## 数据模型

本阶段无新增数据库表，复用现有模型数据，后端通过 `graph_service.py` 实时组装图数据。

### Schema 设计（`app/schemas/graph.py`）

| 类 | 字段 | 说明 |
|----|------|------|
| `GraphNode` | `id: str` | 节点唯一标识，格式 `{type}-{uuid}` |
| | `type: str` | 节点类型：`user / soul / shell / openclaw / ecs / organization / department` |
| | `label: str` | 显示名称 |
| | `data: dict` | 实体关键属性（状态、版本等） |
| `GraphEdge` | `id: str` | 边唯一标识 |
| | `source: str` | 起始节点 ID |
| | `target: str` | 目标节点 ID |
| | `type: str` | 关系类型：`owns / bound / possesses / runs_on / contains / member` |
| `GraphResponse` | `nodes: list[GraphNode]` | 节点列表 |
| | `edges: list[GraphEdge]` | 边列表 |

---

## API 设计

### G1. 核心业务关系图

```
GET /api/v1/graph/topology
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `center_type` | `string?` | 聚焦中心类型：`soul` 或 `shell` |
| `center_id` | `UUID?` | 聚焦中心实体 ID |

**全局拓扑模式**（不传 center 参数）：
- 查询当前用户 `org_id` 下的所有 Soul，并向上找 User、向下找 Shell
- Shell 进一步关联 ECS；OpenClaw 实例的节点 type 升级为 `openclaw`
- 通过 `possessions` 关联表补充 M:N 灵魂附身关系

**聚焦模式**（传入 center 参数）：
- `center_type=soul`：以灵魂为中心，展示其 Owner User + 所有 Shell（含 direct_shell_id 和 possessions 两条路径）+ 每个 Shell 的 ECS
- `center_type=shell`：以壳为中心，展示其绑定 Soul → Owner User + 所属 ECS

双击画布中任意节点即进入聚焦模式，自动以该节点为中心重新加载数据。

### G2. 组织架构图

```
GET /api/v1/graph/org-tree?include_users=true
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `include_users` | `bool` | 是否展开用户节点，默认 `true` |

- 根节点为 Organization
- 部门节点携带 `member_count`（活跃用户数）、`leader`（负责人姓名）
- 用户通过 `department_ids`（JSON 数组）关联到多个部门，跨部门用户产生多条 `member` 边
- 无部门归属的用户直接连接到 Organization 节点

**权限**：两个接口均需登录，后端自动按 `current_user.org_id` 过滤数据，无法访问其他组织数据。

---

## 前端组件架构

```
soul-ui/src/views/graph/
├── GraphTopologyView.vue        # 核心业务关系图页面
├── OrgTreeView.vue              # 组织架构图页面
├── useGraphLayout.ts            # Dagre 布局封装
└── components/
    └── nodes/
        ├── UserNode.vue         # 用户节点（头像+名称，蓝色 #4098FC）
        ├── SoulNode.vue         # 灵魂节点（图标+名称+版本，紫色 #9B59B6）
        ├── ShellNode.vue        # 壳节点（状态指示灯，绿色 #2ECC71）
        ├── OpenclawNode.vue     # OpenClaw 节点（继承自 Shell，深绿）
        ├── EcsNode.vue          # ECS 节点（IP+状态，橙色 #E67E22）
        ├── OrgNode.vue          # 组织节点（深灰 #34495E）
        └── DeptNode.vue         # 部门节点（人数 badge，青色 #1ABC9C）
```

### `useGraphLayout.ts` — Dagre 布局封装

对外暴露 `applyDagreLayout(nodes, edges, options)` 函数：
- 默认 `direction: 'TB'`（从上到下），`nodeWidth: 180`，`nodeHeight: 60`
- `ranksep / nodesep` 可配置，组织架构图使用 `ranksep: 100, nodesep: 30` 以给部门-人员留出更多空间
- 返回已计算好 `position` 的节点列表，供 VueFlow 直接渲染

### 边线样式规范

| 关系类型 | 线型 | 颜色 |
|----------|------|------|
| `owns` (拥有) | 实线 | `#4098FC` |
| `possesses` (附身) | 虚线 + 动画 | `#9B59B6` |
| `bound` (直接绑定) | 实线 | `#8C8C8C` |
| `runs_on` (运行于) | 实线 | `#E67E22` |
| `contains` (包含) | 实线 | `#34495E` |
| `member` (成员) | 虚线 | `#4098FC` |

### 交互行为

- **单击节点**：右侧弹出详情抽屉（NDrawer），展示节点所有属性
- **双击节点**（拓扑图）：以该节点为中心，进入聚焦模式重新加载关联数据
- **类型筛选下拉**（拓扑图）：选择节点类型后，隐藏其他类型节点及相关边
- **显示人员开关**（组织架构图）：切换是否展开 User 节点
- **刷新按钮**：手动重新拉取数据（不做 WebSocket 实时推送，关系图为按需分析场景）
- **重置按钮**（拓扑图）：清除筛选条件并恢复全局视图
- **缩放/拖拽**：内置 VueFlow Controls + MiniMap 支持

---

## 路由配置

```ts
// soul-ui/src/router/index.ts
{ path: 'graph/topology', name: 'GraphTopology', component: GraphTopologyView, meta: { title: '关系图' } }
{ path: 'graph/org-tree',  name: 'OrgTree',      component: OrgTreeView,      meta: { title: '组织架构图' } }
```

---

## 实现任务清单

### 后端

| 编号 | 任务 | 优先级 |
|------|------|--------|
| B1 | `app/schemas/graph.py`：GraphNode / GraphEdge / GraphResponse Pydantic 模型 | P0 |
| B2 | `app/services/graph_service.py`：`get_topology()` 全局拓扑 + 聚焦模式 | P0 |
| B3 | `app/services/graph_service.py`：`get_org_tree()` 组织架构树 | P0 |
| B4 | `app/api/graph.py`：`GET /graph/topology` + `GET /graph/org-tree` 端点 | P0 |
| B5 | `app/api/router.py`：注册 graph router | P0 |
| B6 | `tests/test_graph.py`：接口结构 + 鉴权 + 边界场景测试 | P1 |

### 前端

| 编号 | 任务 | 优先级 |
|------|------|--------|
| F1 | 安装依赖：`@vue-flow/core` / `background` / `controls` / `minimap` + `@dagrejs/dagre` | P0 |
| F2 | `useGraphLayout.ts`：Dagre 布局工具函数封装 | P0 |
| F3 | 5 种自定义节点组件（User / Soul / Shell / OpenClaw / ECS） | P0 |
| F4 | `GraphTopologyView.vue`：全局拓扑 + 聚焦模式 + 类型筛选 + 详情抽屉 | P0 |
| F5 | 2 种组织节点组件（Org / Dept） | P0 |
| F6 | `OrgTreeView.vue`：组织架构树 + 显示人员开关 + 详情抽屉 | P0 |
| F7 | `src/api/graph.ts`：`getTopology()` / `getOrgTree()` API 客户端 | P0 |
| F8 | `src/types/index.ts`：GraphNode / GraphEdge / GraphResponse TypeScript 类型 | P0 |
| F9 | `src/router/index.ts`：注册两条图页面路由 | P0 |

---

## 实现总结（Phase 10 完成状态）

> 最后更新：2026-03-06

### 已完成任务

#### 后端（soulstore-core）

| 任务 | 状态 | 实现文件 |
|------|------|----------|
| B1 Pydantic Schema | ✅ 完成 | `app/schemas/graph.py`（GraphNode / GraphEdge / GraphResponse） |
| B2 拓扑图服务 | ✅ 完成 | `app/services/graph_service.py`<br>全局拓扑：Soul → User / Shell / ECS，possessions M:N 关系<br>聚焦模式：`center_type=soul/shell` 展开 N 度关联 |
| B3 组织架构服务 | ✅ 完成 | `app/services/graph_service.py`<br>Org → Department（含自引用层级）→ User（department_ids JSON 解析） |
| B4 API 端点 | ✅ 完成 | `app/api/graph.py`<br>`GET /api/v1/graph/topology`（含 center_type/center_id 可选参数）<br>`GET /api/v1/graph/org-tree`（含 include_users 参数） |
| B5 Router 注册 | ✅ 完成 | `app/api/router.py` 引入 graph router |
| B6 单元测试 | ✅ 完成 | `tests/test_graph.py`，**8 用例全部通过** |

#### 前端（soul-ui）

| 任务 | 状态 | 实现文件 |
|------|------|----------|
| F1 依赖安装 | ✅ 完成 | `@vue-flow/core` / `@vue-flow/background` / `@vue-flow/controls` / `@vue-flow/minimap`<br>`@dagrejs/dagre` |
| F2 布局工具 | ✅ 完成 | `src/views/graph/useGraphLayout.ts`<br>封装 `applyDagreLayout()`，支持 TB/LR 方向及 ranksep/nodesep 配置 |
| F3 业务节点组件 | ✅ 完成 | `UserNode.vue` / `SoulNode.vue` / `ShellNode.vue` / `OpenclawNode.vue` / `EcsNode.vue` |
| F4 关系图页面 | ✅ 完成 | `src/views/graph/GraphTopologyView.vue`<br>全局拓扑 + 双击聚焦模式 + 类型筛选下拉 + 右侧详情抽屉 + MiniMap/Controls |
| F5 组织节点组件 | ✅ 完成 | `OrgNode.vue` / `DeptNode.vue`（含成员数 badge） |
| F6 组织架构图页面 | ✅ 完成 | `src/views/graph/OrgTreeView.vue`<br>树形布局 + 显示人员开关 + 右侧详情抽屉 + MiniMap/Controls |
| F7 API 客户端 | ✅ 完成 | `src/api/graph.ts`（`getTopology()` / `getOrgTree()`） |
| F8 TypeScript 类型 | ✅ 完成 | `src/types/index.ts`（GraphNode / GraphEdge / GraphResponse） |
| F9 路由注册 | ✅ 完成 | `src/router/index.ts`（`/graph/topology`、`/graph/org-tree`） |

### 偏差 / 未完成项

| 编号 | 描述 | 影响 |
|------|------|------|
| D1 | 未实现右键上下文菜单（跳转详情页、展开关联、隐藏节点） | 低影响，双击聚焦和单击抽屉已覆盖主要交互需求 |
| D2 | 未实现节点位置持久化 | 每次打开自动 Dagre 重新布局，相同数据产出稳定结果，无需持久化 |
| D3 | 未实现导出（PNG/SVG） | Vue Flow 支持 `toObject()` + html-to-image，按需后续加入 |
| D4 | 组织架构图未实现展开/折叠部门 | 当前一次性展示全部层级，对于层级较深的组织可通过 `include_users=false` 参数隐藏用户节点简化视图 |

---

## 涉及文件变更

### 后端 (soulstore-core)

| 文件 | 变更 |
|------|------|
| `app/schemas/graph.py` | **新建** — GraphNode / GraphEdge / GraphResponse |
| `app/services/graph_service.py` | **新建** — `get_topology()` + `_focused_topology()` + `get_org_tree()` |
| `app/api/graph.py` | **新建** — `/graph/topology` + `/graph/org-tree` 端点 |
| `app/api/router.py` | 注册 graph router |
| `tests/test_graph.py` | **新建** — 8 个测试用例 |

### 前端 (soul-ui)

| 文件 | 变更 |
|------|------|
| `src/views/graph/GraphTopologyView.vue` | **新建** — 核心业务关系图页面 |
| `src/views/graph/OrgTreeView.vue` | **新建** — 组织架构图页面 |
| `src/views/graph/useGraphLayout.ts` | **新建** — Dagre 布局工具函数 |
| `src/views/graph/components/nodes/UserNode.vue` | **新建** |
| `src/views/graph/components/nodes/SoulNode.vue` | **新建** |
| `src/views/graph/components/nodes/ShellNode.vue` | **新建** |
| `src/views/graph/components/nodes/OpenclawNode.vue` | **新建** |
| `src/views/graph/components/nodes/EcsNode.vue` | **新建** |
| `src/views/graph/components/nodes/OrgNode.vue` | **新建** |
| `src/views/graph/components/nodes/DeptNode.vue` | **新建** |
| `src/api/graph.ts` | **新建** — `getTopology()` / `getOrgTree()` |
| `src/types/index.ts` | 新增 GraphNode / GraphEdge / GraphResponse 类型 |
| `src/router/index.ts` | 新增 `/graph/topology`、`/graph/org-tree` 路由 |

---

## 测试结果

- [x] **后端测试**：`tests/test_graph.py` **8 passed**（接口结构校验 + 边界场景 + 鉴权测试）
- [x] **前端 TypeScript 类型检查**：通过（无类型错误）

---

## 后续建议

1. **右键上下文菜单** — 在节点右键菜单中提供「跳转详情页」「展开 N 度关联」「隐藏此节点」操作
2. **部门展开/折叠** — 组织架构图支持点击部门节点展开/折叠子部门，改善大型组织的浏览体验
3. **孤立资源标记** — 对无灵魂绑定的 Shell、无 Shell 的 ECS 加红色边框高亮，辅助排障
4. **导出** — 通过 Vue Flow `toObject()` + `html-to-image` 支持导出为 PNG
5. **从实体详情页快捷入口** — 在 Shell/Soul 详情页侧边栏增加「查看关系图」按钮，自动以该实体为中心打开聚焦视图
6. **性能优化** — 当节点数超过 100 时提示使用筛选/聚焦模式；超大规模场景（>5000 节点）可评估切换到 G6

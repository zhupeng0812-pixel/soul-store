# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260314-001
- 任务标题：OpenClaw Cron 面板全链路实现
- 负责人：Codex
- 创建日期：2026-03-14

## 2. 背景与目标
### 2.1 背景
- 业务背景：OpenClaw 已支持通过原生 cron 能力创建定时任务，但 Soul Desktop 当前缺少统一的可视化管理入口，用户无法集中查看任务状态、最近运行结果和来源会话。
- 技术背景：现有桌面端已具备远程实例、技能、文件和聊天的云端桥接能力；soulstore-core 也已有 OpenClaw bridge 通道，但没有面向 cron 的聚合 API 和 GUI 页面。

### 2.2 目标
- 目标1：在 soulstore-core 增加 OpenClaw cron 只读/管理 API，统一转发 `cron.list / cron.status / cron.update / cron.run / cron.remove / cron.runs`。
- 目标2：在 Soul Desktop 增加独立 `Cron` 面板，支持查看任务、查看运行记录、编辑、启停、删除、立即运行和来源会话跳转。
- 目标3：补充最小可行测试和 specflow 文档，保证实现可追踪、可验证。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- soulstore-core 新增 OpenClaw cron schema、bridge relay API、路由接入和接口测试。
- Soul Desktop 新增 cron IPC/bridge 能力、路由、侧边栏入口和 `DesktopCronView` 页面。
- 支持任务列表、运行记录、详情编辑、立即运行、启停、删除、来源会话跳转。
- 补齐本任务的 spec / plan / progress / acceptance 文档。

### 3.2 非目标（Out of Scope）
- 不改造聊天侧创建 cron 的入口，不在本次实现新的创建向导。
- 不增加数据库 Schema 变更，不引入新的持久化模型。
- 不做多实例聚合 cron 总览，不做团队权限、告警或审计中心。
- 不清理用户当前工作区中与本任务无关的未提交改动。

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 禁止数据库 Schema 变更：是
- 其他约束：
  - 必须兼容 OpenClaw bridge 返回字段的不稳定形态，后端需要做归一化处理。
  - 不能覆盖用户已存在的桌面端脏工作区文件，尤其是 `DesktopHomeView.vue`、`DesktopWorkspaceView.vue` 等本任务边界外文件。
  - 仅在已有导航结构内增加 `Cron` 入口，不调整现有页面结构。

## 5. 影响面分析
- 前端模块：`soul-desktop/src/router/index.ts`、`DesktopSidebar.vue`、`DesktopIcon.vue`、`desktop.ts`、`types.ts`、Electron preload/main/cloud-manager，以及新增 `DesktopCronView.vue`。
- 后端模块：`soulstore-core/app/api/router.py`、新增 `app/api/openclaw_cron.py`、新增 `app/schemas/openclaw_cron.py`、新增 `tests/test_openclaw_cron_api.py`。
- 接口契约：新增 `/api/v1/openclaw/{instance_id}/cron/*` REST 接口，并在 Electron bridge 层增加对应方法。
- 配置与部署：无新增配置项，无依赖升级；桌面端构建需沿用 Windows Node 24 环境。

## 6. 验收标准（Definition of Done）
- [x] soulstore-core 提供可用的 cron 列表、详情、更新、立即运行、删除和运行记录 API。
- [x] Soul Desktop 提供 `Cron` 面板，可管理远程 OpenClaw cron 任务并查看运行记录。
- [x] 页面支持来源会话跳转，且错误状态、bridge 离线状态可见。
- [x] 至少完成后端语法校验、Electron 主进程脚本语法校验和桌面端生产构建验证。

## 7. 风险与缓解
- 风险：OpenClaw bridge 返回字段存在多种命名风格，部分实例可能只返回 `paused` 而不返回 `enabled`。
- 缓解：后端统一做字段归一化，并补充 `paused=false` 解析场景测试。
- 风险：当前环境缺少可直接运行的 Python pytest 执行器。
- 缓解：至少保证 `py_compile` 通过，并将未执行的测试限制明确记录在验收文档中。

## 8. 里程碑
- M1：完成 soulstore-core cron API relay 和数据归一化。
- M2：完成 Soul Desktop cron 页面、导航和桥接接口。
- M3：完成验证、文档和验收收口。

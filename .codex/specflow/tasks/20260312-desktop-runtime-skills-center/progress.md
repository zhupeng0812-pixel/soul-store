# 进度记录（Progress）

## 1. 看板
- TODO：无
- DOING：无
- DONE：Step 1, Step 2, Step 3, Step 4, Step 5
- BLOCKED：无

## 2. 执行日志

### Step 1
- 开始时间：2026-03-12
- 改动前说明：
  - 冻结技能中心新口径：`/app/skills` 为主数据源，`installed` 只代表当前 agent 已标记启用的 skill。
  - 平台安装记录只作为补充信息参与合并，不再单独决定 installed 状态。
  - 平台有记录但 `/app/skills` 缺目录时，统一定义为异常，具体信息为“失配”。
- 改动后结果：
  - 已创建 specflow 任务并写入 `spec.md / plan.md / progress.md / acceptance.md`。
  - 已固定 `slug` 为运行时目录和平台记录的合并主键。

### Step 2
- 开始时间：2026-03-12
- 改动前说明：
  - 现有 desktop 只能分别读取平台技能记录和 `/app/skills` 目录，缺少“当前 agent 启用状态 + 平台记录”的统一接口。
- 改动后结果：
  - Core 新增 `/api/v1/openclaw/{instance_id}/runtime-skills`，统一返回：
    - `/app/skills` 目录项
    - 当前 agent 启用状态
    - 平台安装记录补充信息
    - mismatch 异常列表
  - Desktop bridge 增加 `listRuntimeSkills` 调用链，覆盖：
    - `electron/cloud-manager.mjs`
    - `electron/preload.mjs`
    - `electron/main.mjs`
    - `src/desktop/api/desktop.ts`
    - `src/desktop/types.ts`

### Step 3
- 开始时间：2026-03-12
- 改动前说明：
  - 旧逻辑会把目录发现结果自动补录成平台安装记录，和这次的新定义冲突。
- 改动后结果：
  - 合并层改成以 runtime 为真相源，按 `slug` 合并运行时目录、agent 启用状态和平台记录。
  - `mismatch` 在后端直接识别并返回，不再依赖前端推断。
  - 移除了“目录发现后自动补录平台安装记录”的页面语义。

### Step 4
- 开始时间：2026-03-12
- 改动前说明：
  - 旧页面的 `Installed` 是“平台安装记录 + 目录发现 + 自动补录”的混合视图，语义不稳定。
- 改动后结果：
  - `DesktopSkillsView.vue` 已切换为基于 `listRuntimeSkills` 渲染。
  - `Catalog` 展示 `/app/skills` 下的全部技能。
  - `Installed` 只展示当前 agent 已标记启用的技能。
  - `/app/skills` 中未启用的技能统一展示为未安装。
  - 平台有记录但目录不存在的项单独展示为异常，具体信息为“失配”。
  - 缺少平台记录的目录项保留展示，但不开放启用、配置、移除动作。

### Step 5
- 开始时间：2026-03-12
- 改动前说明：
  - 需要确认 core 与 desktop 的改动都能通过编译和测试。
- 改动后结果：
  - 已执行 `npm run build`（`soul-desktop`），通过。
  - 已执行 `python -m py_compile app/api/openclaw_files.py app/schemas/openclaw_runtime.py tests/test_openclaw_runtime_skills.py`，通过。
  - 已执行 `pytest tests/test_openclaw_runtime_skills.py -q`，通过，结果为 `5 passed`。
  - 未执行桌面端交互式 smoke / 人工 UI 验证。

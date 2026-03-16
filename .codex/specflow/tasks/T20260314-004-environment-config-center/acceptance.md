# 验收记录（acceptance）

## 1. 验收结论
- 状态：passed
- 结论：环境配置中心已完成增量实现，Core 与 Desktop 主链路可用，技能中心已接入依赖预检和修复入口。

## 2. 验收项
- [x] Core 新增环境 overview / recipe / diagnose / task 接口
- [x] 安装动作全部走白名单 recipe，不开放任意 sudo 命令
- [x] Desktop 设置页新增环境配置主入口
- [x] 技能中心安装前会先做依赖诊断，并提供跳转修复入口
- [x] 关键验证命令已执行并记录结果

## 3. 验证摘要
- `uv run python -m py_compile soulstore-core/app/api/shells.py soulstore-core/app/schemas/shell.py soulstore-core/app/services/openclaw_environment_service.py soulstore-core/tests/test_openclaw_environment_api.py`
  - 结果：通过
- `cd soulstore-core && uv run python -m pytest tests/test_openclaw_environment_api.py -q -s`
  - 结果：`5 passed`
- `node --check soul-desktop/electron/main.mjs`
  - 结果：通过
- `node --check soul-desktop/electron/preload.mjs`
  - 结果：通过
- `node --check soul-desktop/electron/cloud-manager.mjs`
  - 结果：通过
- `cd soul-desktop && npx vue-tsc -b --pretty false`
  - 结果：通过
- `cd soul-desktop && npm run build`
  - 结果：通过
- `cd soul-desktop && npm test`
  - 结果：`80 passed, 2 failed`
  - 说明：失败项仍是 `tests/remote-chat-export.test.mjs` 的既有文案断言，与本次环境配置中心改动无关。

## 4. 产出物
- `soulstore-core/app/services/openclaw_environment_service.py`
- `soulstore-core/tests/test_openclaw_environment_api.py`
- `soul-desktop/src/desktop/components/DesktopEnvironmentConfigPanel.vue`
- `docs/tests/desktop/desktop-006-openclaw-environment-configuration-center-acceptance-log-20260314.md`

## 5. 已知限制
- 环境任务首版保存在进程内存，不做 DB 持久化。
- 白名单 recipe 目前只支持 apt 系容器。
- 安装结果作用于当前运行容器，实例重建后可能失效；界面已显示 `runtime_only` / `requires_rebuild` 提示。

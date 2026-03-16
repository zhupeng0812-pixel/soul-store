# 执行计划（plan）

## 1. 总体执行顺序
1. 先打通 soulstore-core 到 OpenClaw bridge 的 cron API relay，并补齐归一化 schema 和测试。
2. 再接入 Soul Desktop 的 Electron bridge、桌面端 API、路由导航和 `DesktopCronView` 页面。
3. 最后做语法/构建验证，补齐 specflow 文档和验收记录。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 新增 soulstore-core cron relay API | `soulstore-core/app/api/openclaw_cron.py` `soulstore-core/app/schemas/openclaw_cron.py` `soulstore-core/app/api/router.py` `soulstore-core/tests/test_openclaw_cron_api.py` | 后端可返回任务列表/详情/运行记录，并支持更新、运行、删除 | `python3 -m py_compile app/api/openclaw_cron.py app/schemas/openclaw_cron.py tests/test_openclaw_cron_api.py` | 删除新增 cron 文件并移除 router 接入 |
| 2 | 新增桌面端 Cron 面板和桥接能力 | `soul-desktop/electron/*.mjs` `soul-desktop/src/desktop/api/desktop.ts` `soul-desktop/src/desktop/types.ts` `soul-desktop/src/router/index.ts` `soul-desktop/src/desktop/components/DesktopSidebar.vue` `soul-desktop/src/desktop/components/DesktopIcon.vue` `soul-desktop/src/desktop/views/DesktopCronView.vue` | 桌面端可展示 cron 页面并执行管理动作 | `node --check soul-desktop/electron/cloud-manager.mjs && node --check soul-desktop/electron/main.mjs && node --check soul-desktop/electron/preload.mjs` | 移除新增 IPC/route/nav/view，并回退 cron bridge 方法 |
| 3 | 验证与文档收尾 | `.codex/specflow/tasks/T20260314-001-openclaw-cron/*.md` `.codex/specflow/index.md` | 文档完整、验证结果可追踪、验收结论明确 | `cmd.exe /c "cd /d D:\code\soul-store\soul-desktop && npm run build"` | 不影响业务代码，仅回退文档变更 |

## 3. 质量门禁
- [x] 类型检查通过
- [ ] Lint 通过
- [x] Build 通过
- [ ] 核心测试通过
- [ ] 手工 smoke test 完成

## 4. 阶段性检查点
- 检查点A：后端 API 能覆盖 `list/status/update/run/remove/runs` 六类场景。
- 检查点B：桌面端路由、导航、页面和 Electron bridge 完整连通。
- 检查点C：Windows 侧 `npm run build` 通过，specflow 文档补齐，风险和限制有明确记录。

# 执行计划（plan）

## 1. 总体执行顺序
1. 先完成 `soulstore-core` `/channels` 契约调整和 `manual` 模式 fail-fast。
2. 再补齐 Desktop bridge、DTO 映射和 Web 外链 helper。
3. 最后接入渲染层渠道配置 tab，补测试并完成验收收口。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 后端 channels 契约与 manual guard | `soulstore-core/app/schemas/shell.py` `soulstore-core/app/api/shells.py` `soulstore-core/tests/*` | GET/PUT `/channels` 返回 `config_mode`，manual 模式返回 `409` 且无副作用 | `cd soulstore-core && uv run pytest tests/test_openclaw_deploy_baseline.py -q` | 回退 schema 和 API 逻辑，删除新增测试 |
| 2 | Desktop bridge 与 DTO 映射 | `soul-desktop/src/desktop/types.ts` `soul-desktop/src/desktop/api/desktop.ts` `soul-desktop/electron/*.mjs` `soul-desktop/src/shared/cloud-config.mjs` | Desktop 可读写渠道配置，409 detail 正确透传，Web URL helper 可用 | `cd soul-desktop && node --test tests/remote-channel-settings.test.mjs` | 回退新增 bridge 方法与 helper |
| 3 | 渲染层渠道配置 UI 接入 | `soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue` `soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue` | 编辑弹窗有 `渠道配置` tab，generated/manual 两种态完整可用 | `cd soul-desktop && npm test -- remote-channel-settings.test.mjs` | 回退新增 panel 和 modal 接入 |
| 4 | 验证与文档收尾 | `.codex/specflow/tasks/T20260314-003-desktop-openclaw-channels/*.md` 相关测试文件 | 验证结果清晰、验收结论可追踪 | `cd soul-desktop && npm run build` | 仅回退文档，不影响业务代码 |

## 3. 质量门禁
- [ ] 后端关键测试通过
- [ ] Desktop 相关测试通过
- [ ] Electron 脚本语法通过
- [ ] Desktop build 通过
- [ ] 手工 smoke test 完成

## 4. 阶段性检查点
- 检查点A：后端已统一暴露 `config_mode`，且 `manual` 模式写接口 fail-fast。
- 检查点B：Desktop bridge 完整连通，字段映射稳定。
- 检查点C：UI 可区分 `generated/manual`，raw 配置逃生口可达。
- 检查点D：测试、构建和验收文档收口。

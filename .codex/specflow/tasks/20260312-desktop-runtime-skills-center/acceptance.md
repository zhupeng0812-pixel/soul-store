# 验收报告（Acceptance）

## 1. 验收概览
- 任务 ID：`20260312-desktop-runtime-skills-center`
- 验收日期：2026-03-12
- 验收人：Codex

## 2. 功能验收
- [x] 运行时技能列表以 `/app/skills` 为主数据源
- [x] `Installed` 仅代表当前 agent 已标记启用的 skill
- [x] 未启用的 `/app/skills` skill 展示为未安装
- [x] 平台记录缺目录时展示为异常，具体信息为“失配”

## 3. 技术验收
- [x] Core 新接口与 schema 生效
- [x] Desktop bridge 新接口可调用
- [x] `DesktopSkillsView.vue` 已移除自动补录语义

## 4. 测试与回归
- [x] `soulstore-core` 相关测试通过
- [x] `soul-desktop` 构建通过
- [ ] 交互 smoke 验证未执行

## 5. 验证记录
- `D:\code\soul-store\.tmp-uv-soulstore-core\Scripts\python.exe -m py_compile app\api\openclaw_files.py app\schemas\openclaw_runtime.py tests\test_openclaw_runtime_skills.py`
- `D:\code\soul-store\.tmp-uv-soulstore-core\Scripts\pytest.exe tests\test_openclaw_runtime_skills.py -q`
- `npm run build`（工作目录：`D:\code\soul-store\soul-desktop`）
- 未执行桌面端交互式 smoke 或人工 UI 验证

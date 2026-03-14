# 验收报告（Acceptance）

## 1. 验收概览
- 任务 ID：`20260311-desktop-dingtalk-sso`
- 验收日期：2026-03-11
- 验收人：Codex

## 2. 功能验收
- [x] `soulstore-core` 已提供 desktop 钉钉登录事务接口：`start / status / complete / exchange`
- [x] `soul-ui` 可作为 desktop 固定回调桥页，只回填登录事务，不在浏览器侧落 JWT
- [x] `soul-desktop` 已改为 `start -> poll -> exchange` 登录链路
- [x] `soul-desktop` 保留旧 query callback 兜底兼容，避免旧开发流立即失效

## 3. 技术验收
- [x] 代码结构保持在既定边界内，没有做无关重构
- [x] 未升级依赖、未改目录结构
- [x] 新增数据库迁移 `023_dingtalk_desktop_logins.py`
- [x] desktop 登录事务具备过期、配置快照校验和一次性消费约束

## 4. 测试与回归
- [x] `soul-desktop`：`npm run build`
- [x] `soul-desktop`：`npm test`
- [x] `soul-ui`：`npm run build`
- [x] `soulstore-core`：`uv run --isolated --with-editable . alembic upgrade head`
- [x] `soulstore-core`：`uv run --isolated --with-editable . pytest tests/test_dingtalk_desktop_login.py -q`
- [ ] `soul-ui`：`npm test`
  说明：现有基线失败，`src/views/public/__tests__/IntroduceView.spec.ts` 因 `file:///favicon.svg` 报错，与本次钉钉登录改动无关。
- [ ] 手工扫码 smoke test
  说明：代码链路已完成，仍建议在重启后的 Electron 主进程里实际扫一次二维码确认最终体验。

## 5. 风险与遗留
- 风险：
  - 所有部署环境都需要先应用 `023` 迁移，否则 desktop 登录事务表不存在。
  - Electron 主进程代码已变化，开发中的旧桌面窗口必须重启，不能只依赖 renderer 热更新。
- 遗留项：
  - `soul-ui` 现有 `IntroduceView` 测试基线未修，本任务未处理。
  - 尚未做真实钉钉扫码的人工端到端验收。
- 后续计划：
  - 重启 desktop dev 主进程。
  - 以真实钉钉账号执行一次 `desktop start -> web complete -> desktop exchange` smoke test。

## 6. 结论
- 结论：通过
- 备注：
  - 代码、构建与核心回归已满足本任务目标。
  - 剩余仅有一个现有的 `soul-ui` 测试基线问题和一个建议执行的人工扫码 smoke test，不构成本次改动的功能阻塞。

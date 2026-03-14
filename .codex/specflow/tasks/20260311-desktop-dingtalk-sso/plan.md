# 执行计划（Plan）
## 1. 总体执行顺序
1. 先补 `soulstore-core` 的 desktop 钉钉登录事务能力，稳定后端契约。
2. 再补 `soul-ui` 的 desktop 回调桥接页/登录页分流，确保固定回调地址可落地。
3. 最后接 `soul-desktop` 的 start -> poll -> exchange，并做三端联调验证。

## 2. Step 清单

| Step | 目标 | 修改范围 | DoD | 验证命令 | 回滚方案 |
| --- | --- | --- | --- | --- | --- |
| 1 | 初始化 specflow 并冻结任务边界 | `.codex/specflow/**` | spec/plan/progress/acceptance 建立完成 | 无 | 删除 `.codex/specflow` 新增文件 |
| 2 | 实现 core desktop 钉钉登录事务 API | `soulstore-core/app/**`, `soulstore-core/tests/**` | 提供 start/status/complete/exchange，兼容旧 `/auth/dingtalk` | `pytest` 相关测试 | 回退新增 API、model、service |
| 3 | 实现 soul-ui desktop 回调桥接 | `soul-ui/src/**` | web 登录不回归，desktop 回调桥接可完成授权 | `npm test`, `npm run build` | 回退新增桥接页与分流逻辑 |
| 4 | 实现 soul-desktop 新登录流并联调 | `soul-desktop/src/**`, `soul-desktop/electron/**`, `soul-desktop/tests/**` | desktop 使用 start/poll/exchange 登录成功 | `npm test`, `npm run build` | 回退 desktop 新接口调用 |

## 3. 质量门禁
- [ ] 类型检查通过
- [ ] Lint 如项目已有则通过
- [ ] Build 通过
- [ ] 核心测试通过
- [ ] 手工 smoke test 完成

## 4. 阶段性检查点
- 检查点A：desktop 登录事务的状态流清晰且一次性消费
- 检查点B：web 桥接页不落 JWT
- 检查点C：desktop 登录页不再依赖本地 callback 路由

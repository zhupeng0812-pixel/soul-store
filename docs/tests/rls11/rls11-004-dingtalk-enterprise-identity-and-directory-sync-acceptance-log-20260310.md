---
id: rls11-004-test
title: Rls11-004 DingTalk Enterprise Identity And Directory Sync Acceptance Log
type: test
status: completed
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md
  - docs/summary/rls11-004-dingtalk-enterprise-identity-and-directory-sync-summary-20260310.md
---

# rls11-004 当前仓库验收记录

## 验收范围

本次验收覆盖：

1. 组织级钉钉配置读写、校验与公开登录配置查询
2. 组织级登录策略：`synced_only / auto_create_within_org`
3. 手动全量通讯录同步：部门树、用户、失效标记、同步任务记录
4. Web 登录页组织选择 + 钉钉扫码入口
5. Web 组织设置页钉钉配置、同步确认、进度展示和同步记录界面

本次未覆盖：

1. 钉钉增量回调、事件订阅
2. 真实通讯录全量拉取联调
3. 审计日志中心化归档

## 验证环境

1. 数据库：本地 PostgreSQL
2. 前端：`soul-ui`
3. 后端：`soulstore-core`
4. 测试日期：2026-03-10

## 自动化验证

1. `cd soulstore-core && uv run alembic upgrade head`：通过
2. `cd soulstore-core && uv run python -m py_compile app/api/auth.py app/api/orgs.py app/schemas/auth.py app/schemas/dingtalk.py app/services/auth_service.py app/services/dingtalk_service.py app/services/dingtalk_sync_service.py app/services/org_dingtalk_service.py app/services/user_service.py`：通过
3. `cd soulstore-core && uv run pytest tests/test_dingtalk_org_integration.py -q`：`5 passed`
4. `cd soulstore-core && uv run pytest tests/test_dingtalk.py tests/test_api.py -q -k 'dingtalk or sync_dingtalk'`：`19 passed, 22 deselected`
5. `cd soul-ui && npm run build`：通过

## 真实外部探测

使用用户提供的测试钉钉应用，对应用 access token 获取链路做了一次真实探测：

1. 目标组织：`国仪量子技术（合肥）股份有限公司`
2. 验证动作：调用应用 token 接口，仅验证“是否能拿到 access token”
3. 结果：成功返回 `accessToken`
4. 返回过期时间：`7200` 秒

说明：

1. 本次只验证了应用凭据可用和接口路径正确
2. 未在仓库内落盘测试密钥
3. 未执行真实通讯录全量同步，避免在未知企业数据范围内写入本地测试库

## 验收中确认并修正的问题

1. 登录页组织选择默认首项时，TypeScript 对首元素判空不充分，已修正
2. Alembic 元数据未补齐新模型导入，已修正
3. 同步服务里存在无用 import，已清理
4. 钉钉根部门直属员工在无子部门场景下会被漏同步，现已补根部门用户扫描逻辑并增加回归测试
5. 新增登录页和组织设置页做了样式微调，保证组织级钉钉配置和扫码入口更易理解
6. 同步通讯录原先是阻塞请求，前端只能看到一条 toast；现已改成任务化执行，并补了同步前确认、阶段进度、时间线和失败详情展示

## 结论

1. `rls11-004` 已在当前仓库内形成“组织级配置 + 手动同步 + 员工扫码登录”的主线闭环
2. 组织配置已从全局环境变量模式提升为数据库组织级配置模式
3. 当前版本已满足继续进入真实组织联调和服务器部署验证的前提

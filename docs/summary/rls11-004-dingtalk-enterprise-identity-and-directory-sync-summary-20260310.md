---
id: rls11-004
title: Rls11-004 DingTalk Enterprise Identity And Directory Sync Summary
type: summary
status: completed
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md
  - docs/tests/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-acceptance-log-20260310.md
---

# rls11-004 当前仓库实施总结

## 结果定位

本次开发把钉钉主题从“全局 env 驱动的扫码登录”收口成了“组织级配置 + 手动通讯录同步 + 组织维度登录”的完整主线。

本次交付结果：

1. 每个组织可以单独维护自己的钉钉 `AppKey / AppSecret / Redirect URI / 登录策略`
2. 组织管理员可以手动触发通讯录全量同步
3. 员工可以在登录页先选择组织，再走对应组织的钉钉扫码登录
4. 系统兼容现有 `organizations / departments / users` 模型，不另起一套身份体系
5. 根部门直属成员不会因为“没有子部门”而被漏掉

## 已完成项

### 1. 数据模型与迁移

已新增：

1. `org_dingtalk_configs`
2. `dingtalk_sync_jobs`
3. `users / departments / organizations` 上的钉钉映射表达式索引

### 2. Core 服务与 API

已新增或改造：

1. 组织级钉钉配置服务：加密存储 `AppSecret`
2. 组织级登录配置解析：数据库配置优先，环境变量仅保留开发兼容
3. 组织级手动同步服务：部门树、人员、失效标记、同步任务摘要
4. 公开登录入口：
   - `GET /api/v1/auth/dingtalk/login-options`
   - `GET /api/v1/auth/dingtalk/config?org_id=...`
5. 组织设置接口：
   - `GET/PUT /api/v1/orgs/{org_id}/dingtalk/config`
   - `POST /api/v1/orgs/{org_id}/dingtalk/config/verify`
   - `POST /api/v1/orgs/{org_id}/dingtalk/sync`
   - `GET /api/v1/orgs/{org_id}/dingtalk/sync-jobs`

### 3. 用户归属与登录策略

已落地：

1. `synced_only`
2. `auto_create_within_org`
3. `pending_sync`
4. `removed`
5. 跨组织 `unionId` 冲突阻断

### 4. Web 界面

已完成：

1. 登录页新增“选择组织后扫码”的入口
2. 组织设置页新增钉钉配置区、配置校验、同步按钮、同步前确认、同步记录和任务详情面板
3. 同步通讯录改成后台任务执行，前端可见阶段、进度、时间线、样本变更和失败明细
4. 对新增界面做了轻量样式整理，强化状态展示、接入顺序提示和页面可读性

## 本次确认的真实外部结果

使用提供的测试钉钉应用，已验证应用 token 获取成功，说明当前 `dingtalk_service` 的应用 token 路径与参数模式可用。该验证只确认了应用凭据有效和基础 OpenAPI 可访问，不代表通讯录权限已完整开通。

## 当前边界

本次没有继续往下做的部分：

1. 钉钉通讯录真实数据联调
2. 增量同步或事件回调
3. 集中式审计日志
4. 组织专属登录域名 / slug 入口
5. 更细粒度的部门成员差异对账报告

## 下一步建议

1. 先在测试环境创建一个真实组织配置，完成一次真实通讯录全量同步
2. 再验证离职员工、未同步新员工、跨组织冲突这三类边界行为
3. 之后补审计日志和周期性同步任务
4. 最后再考虑钉钉回调、增量同步和组织专属登录入口

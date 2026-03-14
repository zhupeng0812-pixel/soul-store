---
id: sec-006
title: User Resource Overview Plan
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-006-user-resource-overview-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
---

# 用户资源概览与详情查看实施计划

> 目标：让管理员在用户管理页内完成“查看用户 -> 看资源清单 -> 看资源详情”的闭环。

## 1. 需求结论

本次实施包含三个交付点：

1. 新增用户资源概览聚合接口
2. 用户管理页增加“详情”入口与资源概览弹窗
3. 资源行增加详情按钮，并通过右侧 Drawer 展示资源详情

## 2. 后端改造

### 2.1 用户资源概览接口

新增用户维度的资源聚合查询能力，按如下分组返回：

1. `souls`
2. `shells`
3. `openclaw_instances`
4. `templates`
5. `skills`

实现策略：

1. 先校验用户是否在当前管理员可见范围内
2. 再按资源 owner / author 字段聚合查询
3. 每组只返回概览型字段，不在聚合接口内塞入全部详情正文

### 2.2 权限

沿用用户管理页已有的 `user:read` 权限。

约束：

1. 普通管理员按当前组织收口
2. 超级管理员可跨组织

## 3. 前端改造

### 3.1 用户列表

在 `/settings/users` 操作列新增“详情”按钮。

### 3.2 用户资源概览弹窗

弹窗内容包含：

1. 用户基础信息
2. 资源数量统计
3. 各资源分组清单

### 3.3 资源详情 Drawer

点击资源行“详情”后：

1. 按资源类型调用现有详情接口
2. 右侧 Drawer 展示结构化信息
3. 对敏感字段做脱敏

## 4. 实施顺序

1. 文档：补 `sec-006` 需求与计划
2. 后端：补 schema、service、API
3. 前端：补类型和接口
4. 前端：实现用户资源概览弹窗与资源详情 Drawer
5. 验证：后端语法校验、前端构建

## 5. 验收口径

1. 用户表中可直接打开资源详情
2. 资源清单至少覆盖 souls、shells、openclaw、templates、skills
3. 资源详情通过右侧 Drawer 打开
4. 前端不会明文展示 token / secret / password / api_key 等敏感值

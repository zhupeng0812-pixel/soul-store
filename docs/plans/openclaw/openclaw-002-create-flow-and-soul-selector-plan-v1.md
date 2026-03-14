---
id: openclaw-002
title: OpenClaw Create Flow And Soul Selector Plan
type: plan
status: draft
track: openclaw
owner: damon
created: 2026-03-09
updated: 2026-03-09
related_docs:
  - docs/requirements/sec/sec-005-openclaw-create-flow-and-soul-selector-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
---

# OpenClaw 创建流程与灵魂选择器实施计划

> 目标：提升 OpenClaw 创建页在大规模灵魂数据场景下的选择效率，并补齐从灵魂列表直接发起部署的闭环。

## 1. 需求结论

本次实施包含三个闭环：

1. 灵魂查询接口增强，支持远程搜索与部门筛选
2. OpenClaw 创建页改为纵向单页 + 可折叠大步骤
3. 灵魂列表页增加“部署 Shell”入口，跳转时自动预填灵魂

## 2. 后端改造

### 2.1 Soul 列表接口增强

在现有 `/api/v1/souls` 基础上补充查询能力：

1. `search`
2. `department_id`
3. `limit`
4. `offset`

返回结构补充：

1. `owner_display_name`
2. `owner_username`
3. `owner_department_ids`
4. `owner_department_names`

实现策略：

1. 继续遵守 `owner_scope` 和 `org_scope`
2. 通过 `Soul -> User` 关联拿到 owner 信息
3. 部门名称通过 `department_ids` 二次映射

## 3. 前端改造

### 3.1 灵魂远程选择器

新增独立组件，用于 OpenClaw 创建页选择灵魂。

组件能力：

1. 输入关键字后远程搜索
2. 支持部门过滤
3. 使用列表或表格展示灵魂、所属用户、部门和更新时间
4. 选中后回填到创建表单

### 3.2 创建页布局

把当前三步切换布局改为：

1. 基本信息
2. 模型配置
3. 确认创建

三块均为纵向排列的可折叠区块，默认全部展开。

### 3.3 灵魂列表页入口

在每个灵魂的操作列增加“部署 Shell”。

首版交互：

1. 点击后弹出 Shell 类型选择
2. 当前只提供 `OpenClaw`
3. 确认后跳转到 `/openclaw/create?soul_id=...`

## 4. 实施顺序

1. 文档：补 `sec-005` 与本计划
2. 后端：增强 soul 列表查询与返回结构
3. 前端：实现灵魂远程选择器
4. 前端：重构 OpenClaw 创建页布局
5. 前端：灵魂列表页增加部署入口
6. 验证：后端静态检查、前端构建

## 5. 验收口径

1. OpenClaw 创建页不再全量拉取全部灵魂
2. 灵魂选择器结果中能看到用户和部门信息
3. 创建页三大块可同时浏览并单独折叠
4. 灵魂列表页可跳转到带预填灵魂的 OpenClaw 创建页

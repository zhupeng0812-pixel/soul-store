---
id: sec-002
title: Access Control Matrix And API Checklist
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md
  - docs/requirements/rls11/rls11-001-release-1-1-requirement.md
---

# 权限矩阵与接口清单

> 版本定位：`Release 1.0.x`
> 文档角色：`sec-001` 的实施级补充文档
> 目标：在 `Release 1.1` 引入实例共享前，先冻结 `1.0` 的用户类型、资源边界与 API 访问口径

## 1. 用户主体

当前仅允许三类主体：

| 主体 | 说明 | 默认范围 |
| --- | --- | --- |
| `superadmin` | 平台管理员 | 全平台 |
| `admin` | 组织管理员 | 当前组织 |
| `normal` | 普通成员 | 本人资源 |

补充规则：

1. `users.type` 只允许 `superadmin / admin / normal`
2. `API Key` 不是新主体，只是所属用户的受限代理
3. `admin` 与 `normal` 的默认角色模板分别为 `org_admin` 与 `member`

## 2. 角色模板

### 2.1 `org_admin`

默认给 `admin` 用户。

能力范围：

- 用户管理：`user:*`
- 角色管理：`role:*`
- 资源管理：`soul:*`、`template:*`
- 实例与部署：`shell:*`
- ECS：`ecs:*`
- 模型配置：`model:read`、`model:write`
- 监控治理：`monitor:read`、`audit:read`、`quota:*`、`alert:read`

### 2.2 `member`

默认给 `normal` 用户。

能力范围：

- 个人内容：`soul:*`
- 个人模板：`template:*`
- 个人实例元数据：`shell:read`、`shell:create`、`shell:update`、`shell:delete`
- 模型目录只读：`model:read`

不包含：

- `shell:deploy`、`shell:stop`、`shell:restart`、`shell:logs`
- 任何 `ecs:*`
- 任何 `user:*` / `role:*`
- 任何 `monitor:*`

## 3. 资源边界矩阵

| 资源域 | superadmin | admin | normal |
| --- | --- | --- | --- |
| 用户 / 角色 / 组织 / 部门 | 全平台 | 本组织 | 无后台访问 |
| Soul | 全平台 | 本组织 | 仅本人 |
| Template | 全平台 | 本组织 + 公共模板 | 本人 + 公共模板 |
| Shell / OpenClaw | 全平台 | 本组织 | 仅本人 |
| ChatSession / ChatMessage | 全平台 | 本组织 | 仅本人 |
| ECS | 全平台 | 本组织 | 无访问 |
| ModelProvider / Model | 全平台 | 本组织 | 仅启用且在范围内的目录只读 |
| System Prompt Template | 全平台 | 本组织维护，本组织 + 公共可读 | 本组织 + 公共只读 |
| Graph / Monitoring / Token Usage | 全平台 | 本组织后台访问 | 无后台访问 |

## 4. API 分类清单

### 4.1 自助接口

这些接口面向所有登录用户，但必须继续执行 owner / org scope：

- `/api/v1/auth/me`
- `/api/v1/users/me`
- `/api/v1/apikeys`
- `/api/v1/souls`
- `/api/v1/templates`
- `/api/v1/shells`
- `/api/v1/shells/openclaw/*`
- `/api/v1/chat/*`
- `/api/v1/playground/*`

规则：

1. `normal` 只能命中本人资源
2. `admin` 可以命中本组织资源
3. 所有创建链路由后端自动写入归属字段

### 4.2 后台管理接口

这些接口在 `1.0` 中必须按管理员口径处理：

- `/api/v1/users`
- `/api/v1/roles`
- `/api/v1/orgs` 的写接口
- `/api/v1/departments` 的写接口
- `/api/v1/ecs`
- `/api/v1/model-providers`
- `/api/v1/models` 的写接口
- `/api/v1/graph/*`
- `/api/v1/token-usage/*`
- `/api/v1/model-providers/*/probe`
- `/api/v1/system-prompt-templates` 的写接口

规则：

1. 后端必须真实拒绝，不能只靠前端隐藏菜单
2. `admin` 不可跨组织
3. `API Key` 命中后台接口时，仍需满足 Key 权限子集

### 4.3 公共只读目录

以下能力可以给登录用户，但只允许只读且仅限启用数据：

- `GET /api/v1/model-providers`
- `GET /api/v1/model-providers/{id}`
- `GET /api/v1/model-providers/{id}/models`
- `GET /api/v1/models`
- `GET /api/v1/models/{id}`
- `GET /api/v1/system-prompt-templates`

规则：

1. 对 `normal` 强制只返回启用数据
2. 对 `normal` 严禁暴露未启用、未发布或跨组织配置
3. 这些接口是 `OpenClaw` 创建、实例模型配置、`Playground` 等前台能力的目录依赖，不应简单改成“全部 admin only”

## 5. `1.1` 前的冻结约束

在实例共享、钉钉登录和更细粒度协作权限上线前，必须遵守以下约束：

1. `owner scope` 仍是个人资源的最终访问边界
2. 不允许通过“共享列表”“协作者列表”“viewer/editor”字段绕开 `1.0` owner 模型
3. 如果 `1.1` 引入实例共享，必须新增资源级授权模型，不能污染 `admin / normal` 的组织角色语义
4. `graph`、`monitoring`、`token usage` 继续视为后台能力，不提前向普通用户开放

## 6. 开发检查单

开发前检查：

1. 新资源是否有 `org_id` 和稳定归属字段
2. 新接口是否明确属于“自助接口”“后台接口”还是“公共只读目录”
3. 普通用户是否可能通过 ID 直查命中他人资源

开发后检查：

1. 列表、详情、更新、删除是否使用同一套 scope
2. 前端路由、菜单、按钮显隐是否与后端口径一致
3. 自动化测试是否覆盖 `401 / 403 / 404`

## 7. 与 `1.1` 的关系

这份文档是 `Release 1.1` 的上游边界说明。

只有在本清单保持稳定的前提下，`1.1` 才能继续引入：

- 实例共享
- 协作角色
- 企业身份接入
- 更细粒度的资源授权

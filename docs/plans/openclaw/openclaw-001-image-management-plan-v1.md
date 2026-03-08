---
id: openclaw-001
title: OpenClaw Image Management Plan
type: plan
status: draft
track: openclaw
owner: damon
created: 2026-03-08
updated: 2026-03-08
related_docs:
  - docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/archives/plans/legacy-phase-2-openclaw-bridge-plan.md
---

# OpenClaw 镜像管理与实例选择实施计划

> 目标：让 `OpenClaw` 实例创建时可选择镜像，并提供一套管理员可维护的镜像管理能力，覆盖上传、地址引用、CRUD、部署使用和安全收口。

## 1. 需求结论

本次需求包含四个闭环：

1. `OpenClaw` 实例创建时可选择镜像
2. 后台新增 `OpenClaw` 镜像管理模块
3. 镜像支持两类资产来源：
   - 直接镜像引用
   - 归档文件来源（上传到 Core 或登记远端归档地址）
4. 部署时真正使用被选中的镜像，而不是仍然固定写死官方 latest

## 2. 数据设计

新增 `openclaw_images` 表，建议字段如下：

| 字段 | 说明 |
| --- | --- |
| `id` | 主键 |
| `org_id` | 组织范围，`null` 表示平台内置 |
| `name` | 镜像名称，组织内唯一 |
| `source_type` | `registry / uploaded_archive / remote_archive` |
| `image_ref` | 部署时实际使用的 Docker 镜像引用 |
| `archive_url` | 远端归档地址，仅 `remote_archive` 使用 |
| `original_file_name` | 上传原始文件名，仅上传场景使用 |
| `stored_path` | Core 受控存储相对路径，仅上传场景使用 |
| `file_size_bytes` | 文件大小 |
| `file_sha256` | 文件摘要 |
| `note` | 备注 |
| `uploaded_by` | 上传或维护人 |
| `is_builtin` | 是否内置 |
| `enabled` | 是否可选 |
| `created_at / updated_at` | 时间戳 |

同时在 `openclaw_instances` 增加：

| 字段 | 说明 |
| --- | --- |
| `image_id` | 关联 `openclaw_images.id` |

## 3. API 规划

### 镜像管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/openclaw-images` | 列表；普通用户只看启用镜像 |
| `GET` | `/api/v1/openclaw-images/{id}` | 详情 |
| `POST` | `/api/v1/openclaw-images` | 创建；管理员，支持 multipart 上传 |
| `PUT` | `/api/v1/openclaw-images/{id}` | 更新；管理员，支持替换文件 |
| `DELETE` | `/api/v1/openclaw-images/{id}` | 删除；管理员 |

### 实例接口补充

现有接口补充 `image_id` 与镜像摘要信息：

1. `POST /api/v1/shells/openclaw`
2. `PUT /api/v1/shells/openclaw/{id}`
3. `PATCH /api/v1/shells/openclaw/{id}`
4. `GET /api/v1/shells/openclaw/{id}`
5. `GET /api/v1/shells/openclaw/list`

## 4. 部署链路改造

### 4.1 `registry`

1. compose 中 `image:` 直接使用 `image_ref`
2. 适用于官方 latest 和其他公开/私有仓库镜像引用

### 4.2 `uploaded_archive`

1. Core 保存上传归档
2. 部署前将归档传到目标 ECS 的临时路径
3. 在 ECS 执行 `docker load -i`
4. compose 继续使用该记录的 `image_ref`

### 4.3 `remote_archive`

1. 部署前在 ECS 执行受控下载
2. 下载完成后执行 `docker load -i`
3. compose 使用记录中的 `image_ref`

## 5. 前端改造

### 5.1 `OpenClaw` 创建页

新增“镜像选择”区域：

1. 默认选中官方 `official-latest`
2. 展示来源类型、镜像引用、备注
3. 仅展示当前用户可用镜像

### 5.2 `OpenClaw` 详情页

1. 概览区展示当前镜像
2. 支持修改镜像并提示重新部署

### 5.3 设置页

新增 `OpenClaw 镜像管理` 页面：

1. 列表
2. 创建
3. 编辑
4. 删除
5. 上传归档
6. 启停可用状态

## 6. 安全与约束

1. 以 `sec-003` 为准
2. 管理写接口统一走管理员守卫
3. 上传文件必须落到受控目录
4. 不允许删除内置镜像
5. 不允许删除正在被实例引用的镜像
6. `image_ref`、URL、文件名、shell 参数全部服务端校验

## 7. 实施顺序

1. 文档：补 `sec-003` 和本计划
2. 数据层：模型、schema、service、迁移
3. 后端 API：镜像 CRUD 与实例字段接入
4. 部署层：镜像分发与 compose 替换
5. 前端：设置页、创建页、详情页、列表页
6. 验证：迁移、后端测试、前端构建

## 8. 验收口径

以下场景必须通过：

1. 新环境启动后可直接看到内置官方 latest 镜像
2. 管理员可创建三类镜像记录
3. 普通用户在创建实例时可选择镜像
4. 实例详情能正确展示当前镜像
5. 使用上传归档镜像时，部署前会把归档传到 ECS 并 `docker load`
6. 删除正在使用的镜像时被正确拒绝

## 9. 待办

当前功能开发已完成，但测试工作延期到后续补齐，本次提交先记录待办，不阻塞实现落地。

1. 补后端服务层测试：镜像 CRUD、默认镜像注入、删除保护、实例镜像选择校验
2. 补部署链路集成验证：上传归档传输到 ECS、远端归档下载、`docker load` 失败分支
3. 补前端联调验证：镜像管理页 CRUD、创建实例镜像选择、详情页更换镜像与重新部署提示
4. 清理前端存量 TypeScript 构建错误后，再执行一次完整 `npm run build` 验收

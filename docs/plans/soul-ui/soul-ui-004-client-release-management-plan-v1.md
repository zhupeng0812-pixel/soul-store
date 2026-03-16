---
id: soul-ui-004
title: Soul UI Client Release Management Plan
type: plan
status: draft
track: soul-ui
owner: damon
created: 2026-03-15
updated: 2026-03-15
related_docs:
  - docs/requirements/soul-ui/soul-ui-004-client-release-management-requirement.md
  - docs/requirements/soul-ui/soul-ui-002-introduce-landing-page-requirement.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/plans/openclaw/openclaw-001-image-management-plan-v1.md
  - soul-ui/src/views/public/IntroduceView.vue
  - soul-ui/src/api/openclawImages.ts
  - soulstore-core/app/services/skill_storage_service.py
  - soulstore-core/app/services/openclaw_image_service.py
---

# Soul UI 客户端发布文件管理实施计划

> 目标：在 `soul-ui` 中交付一套可落地的客户端发布管理能力，覆盖发布版本、发布资产、公开下载链接和 `Introduce` 页面联动。

## 1. 需求结论

本次实施不把范围扩成“完整自动打包平台”，而是先完成一条稳定的人工发布闭环：

1. 管理员在后台创建客户端发布版本。
2. 管理员上传安装包或登记外部下载链接。
3. 服务端保存版本与资产元数据，并生成统一下载链接。
4. 已发布版本自动进入公开下载目录。
5. `Introduce` 页面从公开目录读取当前推荐下载入口。
6. `soulstore-core` 对客户端暴露统一的版本检查接口，为后续升级提示预留接入点。

首版优先解决“上传、管理、发布、下载”的平台能力缺口，自动打包流水线作为后续阶段接入。

## 2. 当前现状与目标差异

### 2.1 当前现状

1. `Introduce` 页已有下载卡片，但链接来自 `VITE_INTRODUCE_*` 静态配置。
2. `soul-ui` 没有客户端发布后台入口。
3. `soulstore-core` 没有客户端发布模型、接口和下载目录。
4. 已有可复用模式包括：
   - `OpenClaw` 镜像上传管理
   - Skills artifact 存储与下载

### 2.2 目标状态

1. 后台有“客户端发布管理”页面。
2. 平台有清晰的数据模型：发布版本 + 发布资产。
3. 平台能对外提供稳定的公开下载目录接口。
4. `Introduce` 页面优先显示后台已发布版本，而不是静态环境变量。
5. 支持历史版本查询、默认下载位切换和基本回滚。
6. 客户端后续可以直接复用平台接口完成启动时版本检查。

## 3. 实施范围

### 3.1 本轮包含

1. 客户端发布版本与发布资产数据模型。
2. 本地存储 / OSS 兼容的发布资产存储服务。
3. 管理端 CRUD、上传、发布、归档接口。
4. 公开下载目录接口与公开下载链接。
5. `soul-ui` 后台发布管理页面。
6. `Introduce` 页 API 化下载数据接入。
7. 面向客户端的版本检查接口预留。
8. 基础测试与构建验证。

### 3.2 本轮不包含

1. 自动打包构建、自动签名、自动推送商店。
2. 桌面端自动更新协议的完整联调闭环。
3. 灰度发布、分阶段发布、按组织定向发布。
4. 复杂审计报表和运营分析面板。
5. 客户端内的升级弹窗、自动下载和自动安装。

## 4. 数据设计

建议新增两张核心表：

### 4.1 `client_releases`

| 字段 | 说明 |
| --- | --- |
| `id` | 主键 |
| `product` | `desktop / mobile` |
| `version` | 版本号 |
| `build_number` | 构建号 / 版本序号，供客户端比较 |
| `channel` | `stable / beta / internal` |
| `status` | `draft / published / archived` |
| `title` | 版本标题 |
| `release_notes_markdown` | 版本说明 |
| `upgrade_notes_markdown` | 升级说明，供客户端提示使用 |
| `force_update` | 是否强制升级，首版先预留 |
| `published_at` | 发布时间 |
| `created_by / updated_by` | 创建人、更新人 |
| `created_at / updated_at` | 时间戳 |

约束：

1. `product + channel + version` 唯一。
2. 同一版本可关联多个资产。
3. `build_number` 建议在同一 `product + channel + platform scope` 下保持单调递增，避免客户端比较歧义。

### 4.2 `client_release_assets`

| 字段 | 说明 |
| --- | --- |
| `id` | 主键 |
| `release_id` | 关联发布版本 |
| `platform` | `windows / macos / android / ios` |
| `asset_role` | `installer / package / store_link / manifest / blockmap` |
| `delivery_type` | `uploaded_file / external_url` |
| `is_primary` | 是否为该平台主下载资产 |
| `is_public` | 是否可进入公开下载目录 |
| `label` | 展示名称 |
| `original_file_name` | 原始文件名 |
| `storage_backend` | `local / aliyun_oss / external` |
| `stored_path` | 本地相对路径 |
| `oss_bucket / oss_key` | OSS 元数据 |
| `external_url` | 外部链接 |
| `content_type` | 内容类型 |
| `file_size_bytes` | 文件大小 |
| `file_sha256` | 文件摘要 |
| `sort_order` | 排序 |
| `note` | 备注 |
| `created_at / updated_at` | 时间戳 |

### 4.3 默认下载位规则

不额外新增“latest 指针表”，首版优先用查询规则生成默认下载位：

1. 在 `published` 版本中，按 `product + platform + channel` 选最新发布时间。
2. 仅取 `is_public=true and is_primary=true` 的主下载资产。
3. 若没有命中资产，则该平台返回 `coming_soon`。

后续若查询压力或业务复杂度增加，再评估抽 `client_release_channels` 或物化表。

### 4.4 版本检查比较规则

为避免客户端各自实现版本比较，首版由服务端统一比较。

建议规则：

1. 优先比较 `build_number`。
2. 若 `build_number` 缺失，则回退到规范化的 `version` 比较。
3. 返回结果中显式给出 `has_update`，客户端不需要自己再推导。

## 5. API 规划

### 5.1 管理端接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/client-releases` | 列表，支持产品线 / 渠道 / 状态筛选 |
| `POST` | `/api/v1/client-releases` | 创建发布版本 |
| `GET` | `/api/v1/client-releases/{id}` | 版本详情 |
| `PUT` | `/api/v1/client-releases/{id}` | 更新版本信息 |
| `DELETE` | `/api/v1/client-releases/{id}` | 删除草稿版本 |
| `POST` | `/api/v1/client-releases/{id}/assets` | 新增资产，支持 multipart 上传 |
| `PUT` | `/api/v1/client-release-assets/{id}` | 更新资产元数据或替换文件 |
| `DELETE` | `/api/v1/client-release-assets/{id}` | 删除资产 |
| `POST` | `/api/v1/client-releases/{id}/publish` | 发布 |
| `POST` | `/api/v1/client-releases/{id}/unpublish` | 取消发布，退回草稿 |
| `POST` | `/api/v1/client-releases/{id}/archive` | 归档 |

### 5.2 公开接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/public/client-downloads/catalog` | 公开下载目录，供 `Introduce` 页面使用 |
| `GET` | `/api/v1/public/client-downloads/latest` | 按产品线 / 平台 / 渠道解析当前默认下载位 |
| `GET` | `/api/v1/public/client-release-assets/{id}/download` | 下载或跳转到外部链接 |
| `GET` | `/api/v1/public/client-updates/check` | 客户端版本检查，返回是否有更新及下载信息 |

### 5.3 公开目录返回建议

建议统一返回按产品线分组的聚合结构，例如：

```json
{
  "desktop": {
    "windows": {
      "status": "ready",
      "version": "1.0.2",
      "channel": "stable",
      "label": "Windows",
      "download_url": "/api/v1/public/client-release-assets/xxx/download",
      "note": "正式可用"
    },
    "macos": {
      "status": "beta",
      "version": "1.0.2-beta.1",
      "channel": "beta",
      "label": "macOS",
      "download_url": "/api/v1/public/client-release-assets/yyy/download",
      "note": "内测中"
    }
  },
  "mobile": {
    "ios": {
      "status": "coming_soon",
      "version": null,
      "download_url": null
    },
    "android": {
      "status": "ready",
      "version": "0.3.0",
      "download_url": "/api/v1/public/client-release-assets/zzz/download"
    }
  }
}
```

这样可以直接映射到当前 `IntroduceView` 的下载卡片模型。

### 5.4 版本检查接口返回建议

建议接口形态如下：

`GET /api/v1/public/client-updates/check?product=desktop&platform=windows&channel=stable&current_version=1.0.1&current_build_number=101`

建议返回：

```json
{
  "product": "desktop",
  "platform": "windows",
  "channel": "stable",
  "current_version": "1.0.1",
  "current_build_number": 101,
  "has_update": true,
  "latest_version": "1.0.2",
  "latest_build_number": 102,
  "published_at": "2026-03-15T10:00:00Z",
  "force_update": false,
  "upgrade_notes": "修复登录回调问题，优化文件上传稳定性。",
  "download_url": "/api/v1/public/client-release-assets/xxx/download",
  "download_page_url": "/introduce#download"
}
```

这样后续桌面端和移动端只需上传自身当前版本，即可直接复用同一结果。

## 6. 后端实现方案

### 6.1 新增模块

建议在 `soulstore-core` 新增以下文件：

1. `app/models/client_release.py`
2. `app/models/client_release_asset.py`
3. `app/schemas/client_release.py`
4. `app/services/client_release_service.py`
5. `app/services/client_release_storage_service.py`
6. `app/api/client_releases.py`
7. `app/api/public_client_updates.py` 或合并到 `client_releases.py` 的 public 路由段

同时补充：

1. `app/api/router.py` 路由注册
2. Alembic migration
3. 测试文件

### 6.2 存储方案

首版沿用现有“本地目录 + OSS 可选”的模式。

实现建议：

1. 参考 `skill_storage_service.py` 抽象出客户端发布资产存储服务。
2. 本地存储路径建议使用：
   - `client-releases/{product}/{version}/{platform}/{filename}`
3. OSS 场景使用独立 key 前缀，避免与 Skills artifact 混用。
4. 下载时：
   - `local` 走后端受控下载流
   - `aliyun_oss` 走短时签名 URL 或后端 302 重定向
   - `external` 直接 302 跳转外部 URL

### 6.3 输入校验

建议在服务层集中校验以下规则：

1. 版本号不能为空，长度受控。
2. `build_number` 必须为正整数或明确为空，不允许脏值。
3. 文件名必须经过净化处理。
4. 平台和资产角色要匹配允许的文件后缀。
5. `external_url` 只允许 `http/https`。
6. 同一版本下，同一平台最多一个 `is_primary=true` 资产。
7. 资产删除时，如果仍作为公开目录的默认下载位，需要先提示并要求管理员先归档或发布新版本。

### 6.4 发布逻辑

发布接口建议执行以下检查：

1. 当前版本状态必须是 `draft` 或已有 `published` 但允许重新发布。
2. 至少存在一个可公开资产。
3. 主下载资产必须满足 `is_primary=true and is_public=true`，且至少有一个合法下载地址。
4. 若同平台同渠道已有已发布版本，新版本发布后自动顶替默认下载位。
5. 发布动作写入 `published_at`。
6. 版本检查接口只读取已发布版本，不读取草稿版本。

## 7. 前端实现方案

### 7.1 后台页面

建议新增管理员页面：

1. 路由：`/settings/client-releases`
2. 菜单：先挂在现有“组织管理 / 设置域”下，避免额外重构信息架构
3. 页面名称：`客户端发布`

建议新增文件：

1. `soul-ui/src/views/settings/ClientReleaseListView.vue`
2. `soul-ui/src/api/clientReleases.ts`
3. `soul-ui/src/types/index.ts` 补充相关类型

页面首版模块建议如下：

1. 顶部筛选区：产品线、平台、渠道、状态
2. 主表格：版本号、构建号、产品线、渠道、状态、平台覆盖、发布时间
3. 创建 / 编辑弹窗
4. 资产管理区：上传文件、登记外部链接、设置主下载位、删除资产
5. 发布 / 归档操作
6. 公开下载链接复制
7. 升级说明、强制升级预留字段维护

### 7.2 `Introduce` 页面改造

建议新增一个公开下载 API 调用模块，例如：

1. `soul-ui/src/api/publicDownloads.ts`

`IntroduceView.vue` 的行为调整为：

1. 进入页面后请求公开目录接口。
2. 若请求成功，用 API 数据覆盖当前下载卡片。
3. 若请求失败，回退到 `src/config/introduce.ts` 的静态配置，避免线上空白。
4. CTA 埋点继续沿用当前 `download_click` 事件结构，只是把版本号和渠道补上。

### 7.3 交互细节

首版不需要拆成复杂多页流程，但至少应做到：

1. 上传文件前可明确看到支持的平台和文件类型说明。
2. 资产已上传后能看到文件大小、摘要、主下载位状态和下载 / 复制链接。
3. 版本表单中可维护版本号、构建号、升级说明和强制升级预留字段。
4. 发布操作带确认提示。
5. 发布成功后当前页自动刷新，看到最新状态。

## 8. 配置与环境变量

建议在 `soulstore-core` 增加独立配置，而不是复用 Skills 配置名。

建议项：

1. `client_release_storage_backend`
2. `client_release_storage_dir`
3. `client_release_max_upload_bytes`
4. `client_release_download_presign_ttl_seconds`
5. `client_release_oss_enabled`
6. `client_release_oss_bucket_release`
7. `client_release_oss_region`

这样可以避免客户端发布资产与 Skills artifact、OpenClaw 镜像共用同一存储前缀和生命周期策略。

## 9. 实施顺序

### Phase A：文档与模型冻结

1. 补 requirement 和本实施计划。
2. 冻结对象模型、状态流和平台枚举。
3. 冻结版本检查接口字段，避免后续客户端接入时再次改协议。

### Phase B：后端数据与存储

1. 新增模型、schema 和 migration。
2. 实现客户端发布资产存储服务。
3. 完成 CRUD、上传、发布、公开目录接口。
4. 完成版本检查接口与服务端比较逻辑。

### Phase C：前端后台页面

1. 新增发布管理路由和菜单。
2. 完成列表、筛选、创建、编辑、资产上传和发布操作。
3. 补充类型定义和 API client。
4. 在表单中补齐构建号、升级说明和强制升级预留字段。

### Phase D：公开下载与落地页联动

1. 新增公开下载目录接口调用。
2. 改造 `Introduce` 页面读取真实发布数据。
3. 保留静态配置 fallback。
4. 预留客户端侧未来使用的版本检查 API 文档和返回结构。

### Phase E：验证与回归

1. 后端单元测试与接口测试。
2. 前端构建验证。
3. 手动验证后台发布、公开下载、落地页展示、版本检查和回滚场景。

## 10. 测试与验收建议

至少覆盖以下场景：

1. 创建桌面端稳定版并上传 `Windows / macOS` 包。
2. 创建移动端版本并上传 Android 包、登记 iOS 外部链接。
3. 发布后公开目录返回正确的状态、版本号和下载链接。
4. `Introduce` 页面在 API 成功时正确渲染真实数据。
5. `Introduce` 页面在 API 失败时仍能回退到静态配置。
6. 非管理员访问管理写接口被拒绝。
7. 删除或归档当前默认版本后的目录切换逻辑正确。
8. 本地存储和 OSS 下载路径都能正常工作。
9. 版本检查接口在传入旧版本时返回 `has_update=true`，在传入最新版本时返回 `has_update=false`。

## 11. 风险与应对

### 11.1 主要风险

1. 若模型只按“每个平台一个文件”设计，后续桌面端自动更新辅助文件会被迫重构。
2. 若继续让 `Introduce` 直接依赖环境变量，后台发布能力建成后仍无法真正收口。
3. 若把客户端资产存储和 Skills artifact 混用同一路径，后续生命周期管理会混乱。
4. 若不保留 fallback，公开目录接口上线初期可能直接影响落地页下载体验。
5. 若没有统一的版本比较规则，桌面端和移动端后续可能对同一版本得出不同更新结论。

### 11.2 应对策略

1. 首版就引入“发布版本 + 多资产”模型。
2. `Introduce` 页采用“API 优先，静态配置兜底”。
3. 使用独立存储前缀和独立配置。
4. 发布逻辑以人工确认和简单状态流为主，避免一开始就引入过度自动化。
5. 版本比较放在服务端，客户端只消费 `has_update` 和最新版本信息。

## 12. 后续阶段预留

本次落地后，可在下一阶段继续扩展：

1. 接入 `soul-desktop`、`soul-mobile` 的 CI 打包产物自动上传。
2. 生成桌面端自动更新 feed。
3. 增加渠道级下载页和版本历史公开页。
4. 增加商店链接、二维码和下载统计。

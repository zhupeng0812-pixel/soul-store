---
id: desktop-005
title: Soul Desktop OpenClaw Channel Config And Manual Mode Guard Design V1
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-requirement.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/sec/sec-004-openclaw-runtime-config-and-channel-management-requirement.md
  - docs/issues/iss-007-openclaw-manual-config-env-loss-20260313.md
  - soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue
  - soul-desktop/electron/cloud-manager.mjs
  - soulstore-core/app/api/shells.py
  - soulstore-core/app/schemas/shell.py
---

# Soul Desktop OpenClaw 渠道配置与 Manual 模式防误导详细设计

> 文档角色：把 `desktop-005` 需求收敛为一份可直接指导实现的详细设计。
> 适用范围：`soul-desktop` renderer / preload / main、`soulstore-core` OpenClaw channels API、Desktop 到 Web 的 raw 配置逃生链路。
> 设计原则：实例级归属、模式语义单一、错误显式可见、P0 先最小闭环。

## 1. 一句话结论

P0 采用以下固定方案：

1. 在 Desktop 现有“远程实例编辑弹窗”中新增“渠道配置”tab，不新增独立路由。
2. Desktop 通过 `cloud` bridge 新增 `getRemoteChannelSettings()` / `updateRemoteChannelSettings()` 两个实例级方法。
3. 后端 `GET /channels` 返回 `config_mode`，前端据此决定编辑态。
4. 后端 `PUT /channels` 在 `manual` 模式下直接返回 `409`，禁止“保存成功但不生效”。
5. Desktop 首版仅对齐当前 Web 简化表单，高级场景通过 Web `openclaw/:id?tab=openclaw-json` 外链逃生。

## 2. 输入与边界

本设计直接承接以下输入：

1. `desktop-005-openclaw-channel-config-and-manual-mode-guard-requirement.md`
2. 现有 Web 渠道配置表单与 `openclaw.json` 编辑器
3. 现有 Desktop 远程工作区编辑弹窗与 cloud bridge 架构
4. 现有后端 OpenClaw `channels` 接口与 `generated / manual` 模式实现

本设计明确不做：

1. Desktop 原生 `openclaw.json` 编辑器
2. OpenClaw 官方 full schema 的全量表单映射
3. `manual` 模式下把表单字段自动 merge 进用户手写 JSON
4. 将渠道配置沉到 `DesktopSettings` 或本地状态文件

## 3. 当前基线

### 3.1 Web 与后端已有能力

当前仓库已经存在一条完整的 Web 管理链路：

1. Web 端有 `OpenClawChannelConfigPanel.vue`，覆盖飞书、Discord、钉钉三类简化字段。
2. 后端存在 `GET /api/v1/shells/openclaw/{id}/channels` 与 `PUT /api/v1/shells/openclaw/{id}/channels`。
3. `PUT /channels` 保存后会触发远端 `openclaw.json` 同步，并尝试对运行中实例自动生效。
4. `openclaw.json` 编辑器已经支持 `generated / manual` 切换。

### 3.2 Desktop 当前缺口

Desktop 目前只覆盖：

1. 远程实例列表与编辑
2. 模型绑定
3. 文件、聊天、技能、Cron

未覆盖：

1. 实例级渠道配置 bridge
2. `config_mode` 可见性
3. raw 配置逃生口

### 3.3 当前风险来源

后端当前模式语义是：

1. `generated`：最终生效配置取 `generated_config`
2. `manual`：最终生效配置取 `manual_config`

因此如果 Desktop 在 `manual` 模式下继续允许写结构化 `channels` 表单，会出现：

1. 表单可保存
2. 但最终部署仍以 `manual_config` 为准
3. 用户被误导为“已生效”

## 4. 设计目标

P0 设计必须同时满足四件事：

1. Desktop 中可管理远程实例渠道配置。
2. 用户能一眼看见当前实例是否处于 `generated` 或 `manual`。
3. `manual` 模式下不存在“假成功”。
4. 高级渠道场景存在明确逃生口。

## 5. 方案选型

### 5.1 UI 落点选型

最终选型：复用现有 `DesktopRemoteWorkspaceEditModal.vue`，在弹窗内加入第二个 tab。

不选独立路由的原因：

1. P0 只新增一个实例级配置能力，没有必要再扩路由层和页面骨架。
2. 现有 `编辑` 操作已天然绑定远程实例上下文，信息架构最稳。
3. 新页面会引入更多导航、返回和状态同步成本，不利于最小闭环。

tab 结构冻结为：

1. `基础配置`
2. `渠道配置`

### 5.2 raw 配置逃生口选型

最终选型：P0 通过 Web 外链跳转到 OpenClaw 详情页，不在 Desktop 内嵌 raw JSON 编辑器。

外链目标：

1. `.../openclaw/:id?tab=channels`
2. `.../openclaw/:id?tab=openclaw-json`

选择原因：

1. Web 已有成熟的渠道面板和 `openclaw.json` 编辑器。
2. Desktop P0 的重点是 bridge 和 `manual` 风险收敛，不是再复制一份 JSON 工作台。
3. 外链已经能满足需求中的“至少一个逃生口”约束。

### 5.3 `manual` 风险收敛选型

最终选型：后端 fail-fast，前端禁用态配合。

不选“自动 merge 到 manual_config”的原因：

1. 用户手写 JSON 可能包含表单不支持的高级字段。
2. 自动 merge 的覆盖规则不透明，容易破坏手工配置。
3. 这会把模式语义从“单一生效源”重新变成“双写融合”，复杂度不可控。

## 6. 总体架构

```mermaid
flowchart LR
  A["Desktop Remote Workspace Card"] --> B["DesktopRemoteWorkspaceEditModal"]
  B --> C["DesktopRemoteChannelConfigPanel"]
  C --> D["desktopApi.cloud.get/updateRemoteChannelSettings"]
  D --> E["preload ipc bridge"]
  E --> F["electron main ipcMain"]
  F --> G["cloud-manager fetchJson"]
  G --> H["soulstore-core /channels API"]
  H --> I["OpenClaw instance config + remote sync"]
  C --> J["Web Console External Link"]
```

说明：

1. 渠道配置仍然是实例级数据，Desktop 只是 bridge 与展示层。
2. Desktop 不保存真实配置快照到本地 state。
3. raw 配置逃生口不经过 Desktop cloud bridge，直接打开 Web 控制台。

## 7. 详细设计

### 7.1 Renderer 结构

#### 7.1.1 组件拆分

P0 组件结构如下：

1. 保留 `DesktopRemoteWorkspaceEditModal.vue` 作为弹窗壳。
2. 新增 `DesktopRemoteChannelConfigPanel.vue` 负责渠道配置加载、保存、模式提示和外链动作。
3. 现有基础配置表单保留在 modal 内，不强制拆子组件。

原因：

1. 渠道配置面板天然独立，可直接复用 Web 表单逻辑。
2. 基础配置与渠道配置的加载依赖不同，拆成独立 child 更容易做懒加载。
3. 不引入多余中间层。

#### 7.1.2 弹窗交互

弹窗交互固定如下：

1. 用户点击远程工作区卡片上的“编辑”。
2. 弹窗打开，默认落在 `基础配置` tab。
3. 切换到 `渠道配置` tab 时再触发渠道配置加载。
4. `基础配置` 与 `渠道配置` 的保存动作相互独立，不共用一个提交按钮。

弹窗标题保持不变：

1. 标题仍为“修改远程实例配置”
2. 通过 tab 表示该弹窗下有多个配置分区

#### 7.1.3 渠道配置面板行为

`DesktopRemoteChannelConfigPanel.vue` 必须具备以下状态：

1. `loading`
2. `saving`
3. `configMode`
4. `form`
5. `syncResult`
6. `loadError`

加载成功后界面固定分为三块：

1. 模式状态条
2. 渠道表单区
3. 底部动作区

### 7.2 UI 详细行为

#### 7.2.1 `generated` 模式

当 `configMode === 'generated'` 时：

1. 顶部显示 info/success 状态条：
   - 当前实例使用平台生成配置
   - 结构化渠道表单会进入最终生效配置
2. 表单可编辑
3. 保存按钮可用
4. 底部保留“在 Web 中打开渠道配置”和“在 Web 中打开 openclaw.json”两个动作

#### 7.2.2 `manual` 模式

当 `configMode === 'manual'` 时：

1. 顶部显示 warning 状态条：
   - 当前实例由手工 `openclaw.json` 接管
   - 结构化渠道配置不会修改最终生效配置
2. 所有输入控件进入禁用态
3. 保存按钮禁用
4. 动作区提供两个按钮：
   - `打开 Web openclaw.json`
   - `打开 Web 渠道配置`

其中 `打开 Web 渠道配置` 的价值是让用户看到 Web 端同样的禁用提示，不让 Desktop 和 Web 表现分裂。

#### 7.2.3 高级字段提示

无论当前模式是什么，面板顶部都保留一条常驻说明：

1. 当前表单仅覆盖常用字段
2. 多账号、细粒度路由和高级插件参数请转到 `openclaw.json`

#### 7.2.4 同步反馈

保存成功后使用现有 Web 语义，展示三层状态：

1. 已保存到平台
2. 是否已同步远端 `openclaw.json`
3. 是否已自动生效到运行中实例

Desktop 文案必须区分：

1. “远端同步失败”
2. “远端已同步，但自动应用失败”
3. “远端已同步，实例当前未运行，下次启动生效”

### 7.3 外链设计

#### 7.3.1 URL 规则

Desktop raw 配置逃生口统一跳转到 Web 控制台：

1. 渠道配置页：`{serverUrl}/openclaw/{instanceId}?tab=channels`
2. raw JSON 页：`{serverUrl}/openclaw/{instanceId}?tab=openclaw-json`

由于 Web 路由已经支持 `route.query.tab`，该跳转是稳定可用的。

#### 7.3.2 URL 构造位置

新增共享工具函数，放在 `soul-desktop/src/shared/cloud-config.mjs`：

1. `normalizeDesktopCloudServerUrl(serverUrl)`
2. `buildDesktopConsoleOpenClawUrl(serverUrl, instanceId, tab)`

原因：

1. renderer 需要稳定构造 Web URL
2. 该逻辑不应复制一份 `cloud-manager` 内部私有的 `normalizeServerUrl`
3. 共享 helper 便于后续更多 Desktop -> Web 深链复用

### 7.4 Renderer 类型设计

新增以下 Desktop 类型，统一放入 `soul-desktop/src/desktop/types.ts`：

```ts
export type DesktopOpenClawConfigMode = 'generated' | 'manual'

export interface DesktopOpenClawFeishuChannelConfig {
  enabled: boolean
  appId: string
  appSecret: string
  botName: string | null
  domain: string | null
  connectionMode: 'websocket' | 'webhook'
  verificationToken: string | null
  encryptKey: string | null
  dmPolicy: 'pairing' | 'allowlist' | 'open' | 'disabled'
  allowFrom: string[]
  groupPolicy: 'open' | 'allowlist' | 'disabled'
  groupAllowFrom: string[]
}

export interface DesktopOpenClawDiscordChannelConfig {
  enabled: boolean
  token: string
  dmPolicy: 'open' | 'allowlist' | 'disabled'
  allowFrom: string[]
  groupMode: 'open' | 'disabled'
  requireMention: boolean
}

export interface DesktopOpenClawDingtalkChannelConfig {
  enabled: boolean
  clientId: string
  clientSecret: string
  sessionTimeoutMs: number
}

export interface DesktopOpenClawChannelSettings {
  feishu: DesktopOpenClawFeishuChannelConfig
  discord: DesktopOpenClawDiscordChannelConfig
  dingtalk: DesktopOpenClawDingtalkChannelConfig
}

export interface DesktopOpenClawChannelSettingsResponse
  extends DesktopOpenClawChannelSettings {
  configMode: DesktopOpenClawConfigMode
  remoteSynced: boolean
  remoteSyncError: string | null
  remotePath: string | null
  runtimeApplied: boolean
  runtimeApplyAction: string | null
  runtimeApplyError: string | null
}
```

设计约束：

1. renderer 统一使用 camelCase。
2. `cloud-manager` 负责 snake_case -> camelCase 的边界转换。
3. 提交时再由 `cloud-manager` 映射回后端所需 snake_case。

### 7.5 Desktop Bridge 设计

#### 7.5.1 `types.ts`

在 `DesktopBridge['cloud']` 中新增：

1. `getRemoteChannelSettings(instanceId: string)`
2. `updateRemoteChannelSettings(instanceId: string, payload: DesktopOpenClawChannelSettings)`

#### 7.5.2 `src/desktop/api/desktop.ts`

在 `desktopApi.cloud` 中新增对应包装方法：

1. `getRemoteChannelSettings`
2. `updateRemoteChannelSettings`

要求：

1. 更新成功后不触发 `emitWorkspacesUpdated()`，因为渠道配置不改变工作区列表结构。
2. 该 API 只返回实例配置结果，不承担工作区缓存刷新职责。

#### 7.5.3 `electron/preload.mjs`

新增两个 IPC 暴露：

1. `desktop:cloud:get-channel-settings`
2. `desktop:cloud:update-channel-settings`

#### 7.5.4 `electron/main.mjs`

新增两个 `ipcMain.handle(...)`：

1. `desktop:cloud:get-channel-settings`
2. `desktop:cloud:update-channel-settings`

#### 7.5.5 `electron/cloud-manager.mjs`

新增两个主进程方法：

1. `getRemoteChannelSettings(instanceId)`
2. `updateRemoteChannelSettings(instanceId, payload)`

实现要求：

1. 走现有 `fetchJson()` 与 `authorizedFetch()`。
2. 请求路径使用 `/api/v1/shells/openclaw/${instanceId}/channels`。
3. 读接口做响应规范化。
4. 写接口把 camelCase payload 转回后端 snake_case。
5. 对 409 不做特殊吞错，保留后端 detail 透传给 renderer。

### 7.6 后端接口设计

#### 7.6.1 Schema 变更

在 `soulstore-core/app/schemas/shell.py` 中扩展 `OpenClawChannelSettingsResponse`：

1. 新增 `config_mode: Literal["generated", "manual"] = "generated"`

#### 7.6.2 `GET /channels`

`GET /api/v1/shells/openclaw/{id}/channels` 响应新增：

1. `config_mode`

返回逻辑：

1. `config_mode = config_svc.get_config_mode(instance)`
2. 其余字段保持不变

#### 7.6.3 `PUT /channels`

写接口逻辑调整为：

1. 先读取实例 `config_mode`
2. 若为 `manual`，立即返回 `409`
3. 若为 `generated`，继续现有保存、同步、自动应用链路

错误文案冻结为一条用户可读消息：

`当前实例处于 manual 模式，结构化渠道配置不会修改最终生效配置。请改用 openclaw.json，或先切回 generated 模式后再保存。`

#### 7.6.4 成功返回

`PUT /channels` 成功返回也补齐 `config_mode`，保持 GET/PUT 返回结构一致。

### 7.7 错误处理设计

#### 7.7.1 后端到 Desktop 的错误传播

Desktop 主进程当前 `mapHttpError()` 对 `409` 不做特殊映射，默认会直接返回后端 detail。

因此本次设计不新增 409 的主进程特殊码表，只要求：

1. 后端给出用户可读 detail
2. renderer 直接展示 message.error(detail)

这样可以避免 Desktop 与 Web 各自维护不同的 `manual` 提示文案。

#### 7.7.2 前端兜底

前端仍需保留两层兜底：

1. 已知 `configMode === manual` 时直接禁用保存
2. 若并发窗口导致模式在后台切换，收到 409 后继续弹出后端原文

### 7.8 数据映射设计

后端与 renderer 字段映射如下：

| 后端字段 | Desktop 字段 |
| --- | --- |
| `config_mode` | `configMode` |
| `app_id` | `appId` |
| `app_secret` | `appSecret` |
| `bot_name` | `botName` |
| `connection_mode` | `connectionMode` |
| `verification_token` | `verificationToken` |
| `encrypt_key` | `encryptKey` |
| `dm_policy` | `dmPolicy` |
| `allow_from` | `allowFrom` |
| `group_policy` | `groupPolicy` |
| `group_allow_from` | `groupAllowFrom` |
| `require_mention` | `requireMention` |
| `client_id` | `clientId` |
| `client_secret` | `clientSecret` |
| `session_timeout_ms` | `sessionTimeoutMs` |
| `remote_synced` | `remoteSynced` |
| `remote_sync_error` | `remoteSyncError` |
| `remote_path` | `remotePath` |
| `runtime_applied` | `runtimeApplied` |
| `runtime_apply_action` | `runtimeApplyAction` |
| `runtime_apply_error` | `runtimeApplyError` |

## 8. 关键流程

### 8.1 读取流程

```mermaid
sequenceDiagram
  participant U as User
  participant D as Desktop Renderer
  participant M as Desktop Main
  participant C as soulstore-core

  U->>D: 打开远程实例编辑弹窗
  U->>D: 切到“渠道配置”
  D->>M: getRemoteChannelSettings(instanceId)
  M->>C: GET /openclaw/{id}/channels
  C-->>M: channels + config_mode + sync fields
  M-->>D: normalized response
  D-->>U: 渲染表单或 manual 禁用态
```

### 8.2 保存流程

```mermaid
sequenceDiagram
  participant U as User
  participant D as Desktop Renderer
  participant M as Desktop Main
  participant C as soulstore-core

  U->>D: 点击保存
  alt "configMode = manual"
    D-->>U: 本地禁用提示
  else "configMode = generated"
    D->>M: updateRemoteChannelSettings(instanceId, payload)
    M->>C: PUT /openclaw/{id}/channels
    alt "backend detects manual"
      C-->>M: 409 detail
      M-->>D: Error(detail)
      D-->>U: 展示错误并引导去 raw 配置
    else "saved"
      C-->>M: response with sync/runtime status
      M-->>D: normalized response
      D-->>U: 展示同步与生效反馈
    end
  end
```

## 9. 文件改动清单

P0 预计改动文件如下。

### 9.1 Backend

1. `soulstore-core/app/schemas/shell.py`
2. `soulstore-core/app/api/shells.py`
3. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
4. 可选新增更聚焦的 API 测试文件

### 9.2 Desktop

1. `soul-desktop/src/desktop/types.ts`
2. `soul-desktop/src/desktop/api/desktop.ts`
3. `soul-desktop/electron/preload.mjs`
4. `soul-desktop/electron/main.mjs`
5. `soul-desktop/electron/cloud-manager.mjs`
6. `soul-desktop/src/shared/cloud-config.mjs`
7. `soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue`
8. `soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue`
9. `soul-desktop/tests/remote-channel-settings.test.mjs`
10. 视需要补充 source-level 测试

## 10. 测试设计

### 10.1 Backend 测试

新增或补齐以下场景：

1. `GET /channels` 返回 `config_mode=generated`
2. `GET /channels` 返回 `config_mode=manual`
3. `PUT /channels` 在 `manual` 模式下返回 `409`
4. `PUT /channels` 在 `manual` 模式下不调用远端同步和自动应用
5. `PUT /channels` 在 `generated` 模式下保持现有成功链路不回归

### 10.2 Desktop 测试

优先采用当前 `node:test` 风格，拆成两类：

1. 纯映射与 URL 工具测试
   - snake_case / camelCase 映射
   - Web 控制台 URL 构造
2. source-level 或轻量行为测试
   - `DesktopRemoteWorkspaceEditModal.vue` 含渠道配置 tab
   - `DesktopRemoteChannelConfigPanel.vue` 对 `manual` 模式禁用保存

如果需要更稳的行为测试，可在后续引入组件级测试，但不作为 P0 阻塞条件。

## 11. 替代方案与放弃原因

### 11.1 新增独立 Desktop 路由页

放弃原因：

1. 范围过大
2. 与现有“编辑远程实例”入口重复
3. 首版没有必要引入新的导航复杂度

### 11.2 `manual` 模式继续允许保存，但仅提示“不生效”

放弃原因：

1. 仍然会产生误导
2. 用户会把“可点保存”理解为“平台接受了这次修改”
3. 与需求里的 fail-fast 原则冲突

### 11.3 自动 merge 到手工 JSON

放弃原因：

1. 会破坏用户手写高级配置
2. merge 规则难以解释和验收
3. 会让 `manual` 模式失去“单一生效源”语义

## 12. 风险与后续演进

### 12.1 P0 风险

1. Desktop 只做简化表单，仍无法覆盖官方 full schema。
2. Web 外链依赖用户当前登录态；若 Web 登录态丢失，需要重新登录。
3. 由于 P0 不做 raw JSON 内嵌编辑，Desktop 对高级用户仍然不是完全闭环。

### 12.2 P1 演进方向

1. 在 Desktop 内提供原生 `openclaw.json` 编辑器。
2. 给渠道表单与 raw JSON 做差异视图。
3. 扩展 OpenClaw 官方 schema 的更多字段支持。
4. 给 Web/Desktop 统一增加“当前模式来源”和“生效源”说明组件。

## 13. 实施顺序

按以下顺序实施，不建议并行打散：

1. 后端 schema 与 `manual` 模式 409 保护
2. Desktop bridge 与类型层
3. `DesktopRemoteChannelConfigPanel.vue`
4. `DesktopRemoteWorkspaceEditModal.vue` tab 化接入
5. Web 外链 helper
6. 测试补齐

原因：

1. 如果后端不先 fail-fast，前端越快接入，误导越快上线。
2. bridge 和类型层稳定后，UI 开发不会反复返工接口形状。
3. 外链 helper 最后做即可，不阻塞主闭环。

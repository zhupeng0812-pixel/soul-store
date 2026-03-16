---
id: desktop-005
title: Soul Desktop OpenClaw Channel Config And Manual Mode Guard Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-requirement.md
  - docs/plans/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-design-v1.md
  - docs/requirements/sec/sec-004-openclaw-runtime-config-and-channel-management-requirement.md
  - docs/issues/iss-007-openclaw-manual-config-env-loss-20260313.md
---

# Soul Desktop OpenClaw 渠道配置与 Manual 模式防误导开发计划

> 使用 `$codex-spec-zh` 的 spec-plan 思路收口本任务。
> 目标：按 `desktop-005` 设计文档，把远程实例渠道配置接入 Desktop，并用后端 `409 + 前端禁用态` 消除 `manual` 模式误导。
> 实施原则：先修语义，再接桥接，最后补 UI，不跨阶段并行散做。

## 1. 计划结论

本计划按四个阶段执行：

1. `Phase A：后端契约与 manual guard`
2. `Phase B：Desktop bridge 与数据映射`
3. `Phase C：Renderer 渠道配置 UI 接入`
4. `Phase D：测试、文档和验收收口`

执行顺序固定为 `A -> B -> C -> D`。

原因：

1. 如果 `manual` 模式语义不先收敛，Desktop UI 接入越快，误导越快扩散。
2. bridge 与类型层必须先稳定，避免 UI 开发中反复改接口形状。
3. 测试与验收要建立在最终交互和错误语义已冻结的前提下。

## 2. 当前现状与目标差异

### 2.1 当前现状

1. Web 已有 OpenClaw 渠道配置面板和 `openclaw.json` 编辑器。
2. 后端已有 `/channels` 读写接口，但响应中没有 `config_mode`。
3. 后端当前不会在 `manual` 模式下拒绝结构化渠道表单写入。
4. Desktop 还没有任何实例级渠道配置 bridge。
5. Desktop 远程实例编辑弹窗只支持基础配置，不支持渠道配置。

### 2.2 目标状态

1. Desktop 远程实例编辑弹窗新增 `渠道配置` tab。
2. Desktop 可读取渠道配置和 `config_mode`。
3. `generated` 模式下渠道表单可编辑且可保存。
4. `manual` 模式下渠道表单禁用，后端返回 `409` 防止误导。
5. Desktop 提供去 Web 的 `channels` / `openclaw.json` 外链逃生口。
6. 保存反馈能区分“已同步远端”“自动生效失败”“实例未运行”等状态。

## 3. 本轮实施范围

### 3.1 本轮包含

1. 后端 `/channels` 响应补 `config_mode`
2. 后端 `manual` 模式下 `PUT /channels` 返回 `409`
3. Desktop `cloud` bridge 新增渠道配置读写能力
4. Desktop 类型层新增 channel DTO
5. Desktop 远程实例编辑弹窗新增 `渠道配置` tab
6. 新增 `DesktopRemoteChannelConfigPanel.vue`
7. 新增 Web 控制台深链 helper
8. 补后端与 Desktop 测试

### 3.2 本轮不包含

1. Desktop 原生 `openclaw.json` 编辑器
2. OpenClaw 官方 full schema 的更多高级字段映射
3. 将结构化表单自动 merge 到 `manual_config`
4. 渠道配置历史版本、diff、回滚

## 4. 阶段拆解

## 4.1 Phase A：后端契约与 manual guard

### 4.1.1 目标

先把模式语义收敛成单一事实来源：

1. 前端能通过 `GET /channels` 一次性知道当前 `config_mode`
2. `manual` 模式下结构化渠道写入会被显式拒绝

### 4.1.2 改动文件

1. `soulstore-core/app/schemas/shell.py`
2. `soulstore-core/app/api/shells.py`
3. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
4. 如需要，新增更聚焦的 API 测试文件

### 4.1.3 实施任务

#### A1. 扩展响应 schema

在 `OpenClawChannelSettingsResponse` 中新增：

1. `config_mode: Literal["generated", "manual"]`

要求：

1. GET / PUT 两个接口都返回该字段
2. 默认值与现有服务端模式判断一致

#### A2. 调整 `GET /channels`

实现点：

1. 在 `get_openclaw_channel_settings()` 中读取 `config_svc.get_config_mode(instance)`
2. 把 `config_mode` 合并到返回体

#### A3. 调整 `PUT /channels`

实现点：

1. 在 `update_openclaw_channel_settings()` 最前面读取实例 `config_mode`
2. 若当前为 `manual`，直接返回 `409`
3. 错误文案固定为设计文档中的用户可读消息
4. 若为 `generated`，继续现有保存、远端同步、自动应用链路

#### A4. 阻断副作用

必须确认在 `manual` 模式返回 `409` 时：

1. 不执行 `oc_svc.update_channel_settings(...)`
2. 不执行 `resolve_effective_openclaw_config(...)`
3. 不执行远端同步
4. 不执行运行时自动应用

### 4.1.4 验证

至少补齐以下测试：

1. `GET /channels` 返回 `config_mode=generated`
2. `GET /channels` 返回 `config_mode=manual`
3. `PUT /channels` 在 `manual` 模式下返回 `409`
4. `PUT /channels` 在 `manual` 模式下不触发远端同步
5. `PUT /channels` 在 `generated` 模式下保持现有成功路径

### 4.1.5 完成标准

1. 后端已能稳定返回 `config_mode`
2. `manual` 模式不会再出现“保存成功但不生效”的接口语义

## 4.2 Phase B：Desktop bridge 与数据映射

### 4.2.1 目标

把实例级渠道配置正式接入 Desktop bridge，形成稳定的数据通路。

### 4.2.2 改动文件

1. `soul-desktop/src/desktop/types.ts`
2. `soul-desktop/src/desktop/api/desktop.ts`
3. `soul-desktop/electron/preload.mjs`
4. `soul-desktop/electron/main.mjs`
5. `soul-desktop/electron/cloud-manager.mjs`
6. `soul-desktop/src/shared/cloud-config.mjs`

### 4.2.3 实施任务

#### B1. 扩展 Desktop 类型

在 `types.ts` 中新增：

1. `DesktopOpenClawConfigMode`
2. `DesktopOpenClawFeishuChannelConfig`
3. `DesktopOpenClawDiscordChannelConfig`
4. `DesktopOpenClawDingtalkChannelConfig`
5. `DesktopOpenClawChannelSettings`
6. `DesktopOpenClawChannelSettingsResponse`

要求：

1. renderer 统一使用 camelCase
2. 保持字段范围与现有 Web 表单一致

#### B2. 扩展 renderer API

在 `desktopApi.cloud` 中新增：

1. `getRemoteChannelSettings(instanceId)`
2. `updateRemoteChannelSettings(instanceId, payload)`

要求：

1. 不触发 `emitWorkspacesUpdated()`
2. 保持实例级语义，不混入全局设置逻辑

#### B3. 扩展 preload 与 ipcMain

新增 IPC channel：

1. `desktop:cloud:get-channel-settings`
2. `desktop:cloud:update-channel-settings`

要求：

1. 命名遵循现有 `desktop:cloud:*` 约定
2. 参数保持简单，不在 preload 层做业务逻辑

#### B4. 扩展 cloud-manager

新增主进程方法：

1. `getRemoteChannelSettings(instanceId)`
2. `updateRemoteChannelSettings(instanceId, payload)`

实现内容：

1. 调用 `/api/v1/shells/openclaw/{id}/channels`
2. 读接口做 snake_case -> camelCase 映射
3. 写接口做 camelCase -> snake_case 映射
4. 透传 409 detail，不新增特殊吞错逻辑

#### B5. 抽共享 URL helper

在 `src/shared/cloud-config.mjs` 中新增：

1. `normalizeDesktopCloudServerUrl(serverUrl)`
2. `buildDesktopConsoleOpenClawUrl(serverUrl, instanceId, tab)`

用途：

1. 给 Desktop 渠道面板生成跳转 Web 控制台的 URL
2. 避免在多个 renderer 组件里自行拼接路径

### 4.2.4 验证

至少补齐以下测试：

1. channel response 映射正确
2. channel update payload 反向映射正确
3. Web 控制台 URL 构造正确
4. 409 错误会按 detail 原样透传

### 4.2.5 完成标准

1. Desktop bridge 已能稳定读写实例级渠道配置
2. renderer 不再需要知道后端 snake_case 细节

## 4.3 Phase C：Renderer 渠道配置 UI 接入

### 4.3.1 目标

把桥接能力接到现有远程实例编辑弹窗中，形成用户可操作界面。

### 4.3.2 改动文件

1. `soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue`
2. `soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue`

### 4.3.3 实施任务

#### C1. 弹窗 tab 化

在 `DesktopRemoteWorkspaceEditModal.vue` 中：

1. 保留现有基础配置表单
2. 增加第二个 tab：`渠道配置`
3. 默认仍落在基础配置 tab

要求：

1. 不破坏现有模型绑定和灵魂绑定保存逻辑
2. 切到渠道 tab 时再加载渠道数据

#### C2. 新增 `DesktopRemoteChannelConfigPanel.vue`

组件职责：

1. 加载渠道配置
2. 渲染模式状态条
3. 渲染简化渠道表单
4. 处理保存
5. 展示同步与运行时应用反馈
6. 处理去 Web 的外链动作

组件状态至少包括：

1. `loading`
2. `saving`
3. `loadError`
4. `configMode`
5. `form`
6. `syncResult`

#### C3. `generated` 模式行为

要求：

1. 表单可编辑
2. 保存按钮可点击
3. 保存成功后展示同步 / 自动应用状态
4. 顶部保留“常用字段覆盖说明”

#### C4. `manual` 模式行为

要求：

1. 顶部显示 warning 状态条
2. 输入控件禁用
3. 保存按钮禁用
4. 提供两个动作：
   - 打开 Web 渠道配置
   - 打开 Web openclaw.json

#### C5. 409 兜底处理

即使组件已经因 `configMode=manual` 禁用保存，也要保留兜底：

1. 若后端返回 409，继续 `message.error(detail)`
2. 同时刷新当前 channel settings，避免 UI 状态过期

#### C6. 表单字段范围

首版固定对齐当前 Web：

1. 飞书：`enabled/appId/appSecret/botName/domain/connectionMode/verificationToken/encryptKey/dmPolicy/allowFrom/groupPolicy/groupAllowFrom`
2. Discord：`enabled/token/dmPolicy/allowFrom/groupMode/requireMention`
3. 钉钉：`enabled/clientId/clientSecret/sessionTimeoutMs`

### 4.3.4 验证

需要至少确认以下交互：

1. 从远程工作区卡片点击“编辑”，可看到渠道配置 tab
2. `generated` 模式下可保存并显示成功反馈
3. `manual` 模式下表单禁用
4. `manual` 模式下可打开 Web raw 配置页
5. 高级字段提示始终存在

### 4.3.5 完成标准

1. Desktop 用户已能在远程实例上下文中找到渠道配置入口
2. UI 语义和后端模式语义一致

## 4.4 Phase D：测试、文档与验收收口

### 4.4.1 目标

把实现从“能跑”收口到“可验证、可维护、可交付”。

### 4.4.2 改动文件

1. `soul-desktop/tests/remote-channel-settings.test.mjs`
2. 如需要，补充 source-level 测试
3. 视实现情况更新相关 README 或需求/设计文档的 cross-link

### 4.4.3 实施任务

#### D1. Desktop 测试补齐

建议新增测试覆盖：

1. channel DTO 映射
2. payload 反向映射
3. Web 控制台 URL 构造
4. source-level 检查弹窗已接入渠道 tab
5. source-level 检查 `manual` 模式下保存按钮禁用逻辑存在

#### D2. 后端测试回归

运行 OpenClaw 相关测试，确认：

1. 旧 generated 模式行为无回归
2. `manual` 模式 409 保护按预期生效

#### D3. 手动验收

建议至少跑以下链路：

1. 远程实例为 `generated` 模式
   - 打开 Desktop 编辑弹窗
   - 修改渠道配置
   - 保存
   - 确认同步 / 自动应用提示
2. 远程实例为 `manual` 模式
   - 打开 Desktop 编辑弹窗
   - 进入渠道配置 tab
   - 确认表单禁用
   - 点击 Web raw 配置外链
3. 并发边界
   - 打开 Desktop 渠道配置面板
   - 在 Web 切换实例为 `manual`
   - 回到 Desktop 执行保存
   - 确认收到 409 detail

### 4.4.4 完成标准

1. 自动化测试补齐并通过
2. 手动验收链路可重复
3. 文档与实现不再冲突

## 5. 实施顺序与依赖关系

### 5.1 固定执行顺序

1. Phase A
2. Phase B
3. Phase C
4. Phase D

### 5.2 依赖关系

1. Phase C 依赖 Phase B 的 bridge 能力
2. Phase B 依赖 Phase A 冻结后的后端响应 shape
3. Phase D 依赖前三阶段全部完成

## 6. 验证命令建议

### 6.1 Backend

建议命令：

```bash
cd soulstore-core
uv run pytest tests/test_openclaw_deploy_baseline.py -q
```

如果新增了更聚焦的 API 测试，再补：

```bash
cd soulstore-core
uv run pytest tests/<new_test_file>.py -q
```

### 6.2 Desktop

建议命令：

```bash
cd soul-desktop
npm test -- remote-channel-settings.test.mjs
```

以及回归现有测试：

```bash
cd soul-desktop
npm test -- remote-workspace.test.mjs state-model.test.mjs
```

如果项目脚本不支持按文件过滤，则按现有测试入口执行可运行的最小集合。

## 7. 风险与处理策略

### 7.1 主要风险

1. Web 和 Desktop 如果各自维护不同的 `manual` 提示文案，长期会漂移。
2. Desktop 首版只覆盖简化表单，用户可能误以为 full schema 都已支持。
3. Web 外链依赖服务端地址和登录态，若未登录会跳到登录页。
4. source-level 测试对模板结构较敏感，后续重构时需要同步维护。

### 7.2 对应策略

1. `manual` 模式核心错误文案以后端 detail 为准。
2. 渠道面板常驻显示“仅覆盖常用字段”的提示。
3. 外链 helper 统一走共享 URL 构造函数。
4. source-level 测试只校验关键接入点，不做过度脆弱的 DOM 细节断言。

## 8. 最小可交付版本

本任务的最小可交付版本是：

1. 后端 `/channels` 返回 `config_mode`
2. 后端在 `manual` 模式下对 `PUT /channels` 返回 `409`
3. Desktop 编辑弹窗有 `渠道配置` tab
4. `generated` 模式下可正常保存渠道配置
5. `manual` 模式下表单禁用并可跳转到 Web raw 配置页

只有五项都完成，才算本轮闭环。

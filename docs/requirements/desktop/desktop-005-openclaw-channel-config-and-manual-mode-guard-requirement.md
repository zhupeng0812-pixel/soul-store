---
id: desktop-005
title: Soul Desktop OpenClaw Channel Config And Manual Mode Guard Requirement
type: requirement
status: draft
track: desktop
owner: damon
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/sec/sec-004-openclaw-runtime-config-and-channel-management-requirement.md
  - docs/requirements/sec/sec-013-openclaw-config-hardening-requirement.md
  - docs/issues/iss-007-openclaw-manual-config-env-loss-20260313.md
  - docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md
---

# Soul Desktop OpenClaw 渠道配置与 Manual 模式防误导需求

> 版本定位：`Soul Desktop 1.0.x`
> 文档角色：约束 Desktop 中远程 OpenClaw 实例的渠道配置接入方式，以及 `manual` 模式下的风险收敛策略
> 适用范围：`soul-desktop`、`soulstore-core`、Desktop Cloud Bridge、OpenClaw 远程实例配置链路

## 背景

当前仓库中，OpenClaw 渠道配置能力已经在 Web 管理台落地，支持：

1. 通过结构化表单维护 `feishu`、`discord`、`dingtalk-connector`
2. 通过 `openclaw.json` 编辑器切换 `generated / manual` 两种配置模式
3. 配置保存后同步远端 `openclaw.json`，并在运行中实例上尝试自动生效

但 `Soul Desktop` 当前尚未接入这条能力链路。Desktop 用户虽然已经可以在远程工作区中查看文件、聊天、管理技能和 Cron，但还不能直接对远程实例的渠道接入做配置。

如果直接把 Web 的结构化渠道表单搬到 Desktop，而不处理 `manual` 模式的语义差异，会引入明显的误导风险：

1. 用户在 Desktop 中修改“渠道配置”
2. 平台接口返回“保存成功”
3. 但实例若处于 `manual` 模式，最终生效的仍然是手工 `openclaw.json`
4. 用户会误以为渠道配置已经进入部署结果，实际运行配置没有变化

因此 Desktop 接入渠道配置时，不能只做 UI 补齐，还必须同时收敛 `manual` 模式下的行为边界。

## 问题定义

当前能力链路存在以下结构性问题：

1. Desktop 中没有实例级渠道配置入口
2. `channels` 配置是实例维度能力，但 Desktop 当前只有远程工作区编辑入口，没有渠道配置桥接
3. `manual` 模式下结构化表单与最终生效配置脱钩，容易产生“保存成功但未生效”的错觉
4. OpenClaw 官方 `channels` schema 已明显大于当前平台简化表单，单靠表单无法覆盖全部高级场景

## 目标

本需求必须保证以下目标：

1. 在 Desktop 中提供远程 OpenClaw 实例的渠道配置入口
2. 明确渠道配置是“实例级能力”，而不是 Desktop 全局设置
3. 在 `manual` 模式下禁止结构化渠道表单误改生效配置
4. 为高级渠道字段保留原始 `openclaw.json` 逃生口
5. 与当前 Web / 后端能力保持一致，避免 Desktop 形成第二套配置语义

## 非目标

本需求不覆盖以下内容：

1. 重做 OpenClaw 官方完整 `channels` schema 的全量表单映射
2. 渠道侧企业审批、机器人权限申请、组织合规流程
3. 多版本配置历史、回滚、审批流
4. Desktop 全局设置页的模型或账号体系调整
5. 将 `manual` 模式下的表单自动 merge 回用户手写 JSON

## 核心产品决策

### D1. 渠道配置属于远程实例，不属于 Desktop 全局设置

Desktop 中的渠道配置必须挂在“远程工作区对应的 OpenClaw 实例”上，而不是挂在 `DesktopSettings`。

原因：

1. 渠道接入参数本质上属于远程实例运行时
2. 不同实例的渠道配置天然不同
3. Desktop 本地设置不应缓存或主导实例级生产配置

### D2. `manual` 模式下，结构化渠道表单必须 fail-fast

当实例处于 `manual` 模式时：

1. Desktop 不得继续把渠道表单视为可生效入口
2. 后端必须拒绝 `PUT /channels`
3. 前端必须显式提示当前实例正由手工 `openclaw.json` 接管

该策略是本需求的强制要求，不允许仅靠前端提示而放任后端继续“保存成功”。

### D3. Desktop 首版只对齐当前平台简化表单，不承诺覆盖官方 full schema

Desktop 首版渠道配置应与当前 Web DTO 保持一致，覆盖以下简化结构：

1. `feishu`
2. `discord`
3. `dingtalk`

说明：

1. 当前平台表单只覆盖高频字段
2. OpenClaw 官方 `channels` schema 的多账号、细粒度路由、高级策略不进入本次 Desktop 表单范围
3. 这类高级场景必须通过 `openclaw.json` 入口处理

### D4. 必须给高级配置保留逃生口

Desktop 即使首版只做结构化表单，也必须至少提供以下两种能力之一：

1. 原生 `openclaw.json` 查看/编辑入口
2. 明确、稳定、可达的外部管理入口跳转

如果没有任何逃生口，Desktop 会把用户锁死在功能不完整的表单里，无法处理 OpenClaw 官方 schema 中的高级渠道场景。

## 范围

### P0：本次必须落地

1. Desktop 增加远程实例渠道配置入口
2. Desktop Cloud Bridge 增加 `getRemoteChannelSettings(instanceId)` 与 `updateRemoteChannelSettings(instanceId, payload)` 两个实例级方法
3. 后端 `GET /channels` 响应补充 `config_mode`
4. 后端 `PUT /channels` 在 `manual` 模式下返回显式错误，拒绝保存
5. Desktop 在 `manual` 模式下禁用渠道表单，并提供明确引导
6. Desktop 渠道表单与当前 Web 表单字段保持一致
7. Desktop 显示远端同步 / 自动生效状态反馈
8. 增加对应测试，覆盖桥接、模式判断和错误提示

### P1：建议尽快补齐

1. Desktop 原生 `openclaw.json` 编辑器
2. Desktop 中展示“平台生成预览 / 当前生效配置 / 手工配置”三视图
3. 渠道表单与 raw JSON 之间的差异提示
4. 更细粒度的官方 schema 支持，例如多账号和高级 routing

## 用户与场景

本需求优先服务以下场景：

1. Desktop 用户在远程工作区中直接接入飞书、Discord 或钉钉机器人
2. 运维或高级用户需要判断当前实例是否处于 `generated` 或 `manual` 模式
3. 用户在 Desktop 中发现表单无法表达高级规则时，需要快速切换到 raw 配置路径

## 功能要求

### F1. Desktop 渠道配置入口

Desktop 必须在“远程工作区 / 远程实例管理”上下文中提供渠道配置入口。

约束：

1. 入口必须绑定实例 ID
2. 入口文案必须让用户理解这是“远程实例渠道配置”
3. 不得放入 Desktop 全局设置页

推荐落点：

1. 远程实例编辑弹窗内新增“渠道配置”分区
2. 或远程工作区详情中新增独立“渠道配置”页/面板

### F2. Desktop Cloud Bridge 能力补齐

Desktop 侧必须打通以下调用链路：

1. renderer `desktopApi.cloud.*`
2. `preload`
3. `ipcMain`
4. `cloud-manager`
5. 服务端 HTTP API

最低要求：

1. 支持读取实例渠道配置
2. 支持更新实例渠道配置
3. 错误信息可被 Desktop 直接显示，不丢失关键模式语义

### F3. 配置模式可见性

Desktop 读取渠道配置时，必须同时拿到实例当前配置模式。

前端最低展示要求：

1. 当前为 `generated` 或 `manual`
2. `manual` 模式的影响说明
3. 当前模式下结构化表单是否可编辑

### F4. `manual` 模式 fail-fast

当实例处于 `manual` 模式时：

1. 后端 `PUT /channels` 必须返回失败
2. 推荐状态码为 `409 Conflict`
3. 错误文案必须明确说明：
   - 当前实例由手工 `openclaw.json` 接管
   - 结构化渠道配置不会进入最终生效配置
   - 请改用 `openclaw.json` 或切回 `generated`

前端配套要求：

1. 表单进入禁用态
2. 保存按钮禁用或直接弹出明确错误
3. 需要提供“去处理 raw 配置”的下一步动作

### F5. 结构化渠道表单范围

Desktop 首版与 Web 对齐，至少覆盖以下字段。

#### 飞书

1. `enabled`
2. `app_id`
3. `app_secret`
4. `bot_name`
5. `domain`
6. `connection_mode`
7. `verification_token`
8. `encrypt_key`
9. `dm_policy`
10. `allow_from`
11. `group_policy`
12. `group_allow_from`

#### Discord

1. `enabled`
2. `token`
3. `dm_policy`
4. `allow_from`
5. `group_mode`
6. `require_mention`

#### 钉钉

1. `enabled`
2. `client_id`
3. `client_secret`
4. `session_timeout_ms`

说明：

1. 该表单范围只代表平台当前简化模型
2. 不代表 OpenClaw 官方 `channels` full schema
3. 多账号、按 `accountId / guild / route` 的高级场景不在首版表单范围

### F6. 高级配置逃生口

Desktop 在以下场景必须引导用户切到 raw 配置路径：

1. 实例处于 `manual` 模式
2. 用户需要多账号能力
3. 用户需要 finer-grained route 或 guild/channel 规则
4. 用户需要官方文档里存在、但平台表单尚未支持的字段

最低要求：

1. 给出明确文案，不让用户误以为“表单没显示就是不支持”
2. 给出可执行动作，而不是只写说明文字

### F7. 同步与生效反馈

Desktop 保存成功后，必须展示以下状态：

1. 是否已同步远端 `openclaw.json`
2. 是否已对运行中实例自动生效
3. 若失败，失败发生在“远端同步”还是“运行时应用”

Desktop 不得把“数据库已保存”表述成“实例已生效”。

## 后端要求

### B1. `GET /channels` 补充模式信息

`GET /api/v1/shells/openclaw/{id}/channels` 返回体必须补充：

1. `config_mode`
2. 值域为 `generated | manual`

目的：

1. 避免 Desktop 为了判断模式再额外请求一次 `openclaw-config`
2. 保持渠道面板单次请求即可构建完整状态

### B2. `PUT /channels` 在 `manual` 模式下拒绝写入

后端强制要求：

1. 若实例当前为 `manual` 模式，则不得继续接受结构化渠道表单写入
2. 不得返回“保存成功但不生效”的半有效状态
3. 不得仅把表单状态保存为候选配置而不告知用户

### B3. 错误文案要求

后端返回的错误消息必须满足：

1. 用户可读
2. 明确指出当前是 `manual` 模式
3. 明确指出结构化渠道配置不会修改最终生效配置

## Desktop UI 要求

### U1. 模式状态条

渠道配置面板顶部必须存在显式状态条：

1. `generated` 模式显示“当前结构化表单会进入最终生效配置”
2. `manual` 模式显示“当前最终配置由手工 JSON 接管”

### U2. `manual` 模式禁用态

当 `config_mode === manual` 时，Desktop 至少要满足：

1. 输入框不可编辑或保存动作不可触发
2. 保存按钮不可点击，或点击后只展示强提示
3. 状态条附带下一步动作

### U3. 高级字段提示

在 `generated` 模式下，也应提供一条长期说明：

1. 当前表单仅覆盖常用字段
2. 更细粒度配置请转到 `openclaw.json`

## 技术约束

1. Desktop 不得把渠道配置写入本地 `DesktopSettings`
2. Desktop 不得在本地 state 中缓存为“真实生效配置来源”
3. 结构化表单字段定义需与现有 Web / 后端 DTO 对齐
4. 新增 bridge 方法命名必须保持实例级语义，避免误导成全局设置能力

## 测试要求

### T1. 后端

必须新增或补齐以下测试：

1. `GET /channels` 返回 `config_mode`
2. `manual` 模式下 `PUT /channels` 返回 `409`
3. `manual` 模式下 `PUT /channels` 不触发远端同步
4. `generated` 模式下 `PUT /channels` 仍保持现有成功链路

### T2. Desktop

必须新增或补齐以下测试：

1. 渠道配置入口仅出现在远程实例上下文
2. `generated` 模式下表单可编辑
3. `manual` 模式下表单禁用
4. `manual` 模式下错误提示准确展示
5. 同步 / 自动生效状态文案能正确渲染

## 验收标准

1. Desktop 中存在远程实例级渠道配置入口
2. Desktop 不把渠道配置放入全局设置
3. Desktop 能读取并显示实例 `config_mode`
4. `generated` 模式下结构化渠道配置可正常保存
5. `manual` 模式下结构化渠道配置被后端拒绝，前端不再误报成功
6. Desktop 对高级渠道字段提供明确逃生口
7. 用户可以区分“已保存”“已同步远端”“已自动生效”三种状态
8. Desktop 首版表单字段与当前 Web 实现保持一致

## 建议增强项

1. Desktop 原生 `openclaw.json` 编辑器
2. `generated / effective / manual` 三视图预览
3. 配置差异对比
4. 与 OpenClaw 官方 schema 的 gap 提示
5. 更细粒度的渠道 schema 分层表单

## 实施建议

建议按以下顺序落地：

1. 先修后端 `manual` 模式 fail-fast，收敛错误语义
2. 再补 Desktop Cloud Bridge 与类型层
3. 再移植当前 Web 的简化渠道表单
4. 最后补 raw 配置逃生口和高级能力

原因：

1. 如果不先修 `manual` 模式语义，Desktop 接入越快，误导越大
2. 先对齐现有 Web 表单，能够快速形成 Desktop 可用版本
3. raw 配置入口和 full schema 支持适合在下一阶段增量补齐

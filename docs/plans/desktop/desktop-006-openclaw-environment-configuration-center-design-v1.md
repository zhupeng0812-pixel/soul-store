---
id: desktop-006
title: Soul Desktop OpenClaw Environment Configuration Center Design V1
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/helps/openclaw-custom-runtime-image-guide-20260312.md
  - docs/plans/openclaw/openclaw-001-image-management-plan-v1.md
  - soul-desktop/src/desktop/views/DesktopSettingsView.vue
  - soul-desktop/src/desktop/views/DesktopSkillsView.vue
  - soulstore-core/app/api/shells.py
---

# Soul Desktop OpenClaw 环境配置中心详细设计

> 文档角色：把 `desktop-006` 需求收敛为一份可指导前后端增量实现的详细设计。
> 设计原则：只做增量、不破坏现有 Core 功能、优先闭环 skill 依赖修复、禁止 agent 直接获得 sudo。

## 1. 一句话结论

P0 采用以下固定方案：

1. 在 Desktop 设置页新增 `环境配置` 入口，作为主视图。
2. 在技能中心接入依赖预检，缺依赖时跳转或触发环境修复。
3. Core 通过新增环境概览、依赖诊断、安装任务接口提供能力，不改变现有技能安装接口语义。
4. 所有环境安装都通过白名单 recipe 和受控任务执行，不开放任意 root 命令。
5. Linux Docker 环境不以 `brew` 为主路径，`brew` 仅作为兼容型安装线索，由平台映射到受控 recipe。

## 2. 输入与边界

本设计直接承接以下输入：

1. `desktop-006-openclaw-environment-configuration-center-requirement.md`
2. 当前 Desktop 设置页和技能中心的现有结构
3. 当前 OpenClaw skill 依赖元数据和实例技能安装链路
4. Core 已具备的实例管理、部署、远程执行和日志能力

本设计明确不做：

1. 不改变现有 `install skill` 成功与失败的接口定义；
2. 不开放任意 shell / sudo；
3. 不实现完整镜像市场；
4. 不在首版中实现多实例批量环境编排。

## 3. 当前基线

### 3.1 当前用户行为

当前用户在 Desktop 中安装 skill 有两条主路径：

1. 在聊天中让 OpenClaw 执行安装；
2. 在技能中心主动安装。

这两条路径在缺依赖时都可能失败，但失败后的产品表现不统一，且缺少平台级修复入口。

### 3.2 当前架构缺口

当前系统已有以下基础能力，但尚未形成环境修复闭环：

1. Desktop 已有设置页、技能中心和实例详情；
2. Core 已有实例级 API、部署能力和对 OpenClaw 实例的远程管理能力；
3. OpenClaw skill 已有 `requires.bins`、`requires.env`、`install` 等依赖语义；
4. 但当前没有统一的实例环境总览、依赖诊断与受控安装任务模型。

### 3.3 风险来源

当前风险来自三个方向：

1. agent 在无 sudo 容器里尝试自救，失败文案对用户没有操作价值；
2. 用户不知道缺的是环境还是 skill 本身问题；
3. 就算手工热装成功，也没有稳定的持久化和追踪语义。

## 4. 设计目标

P0 设计必须同时满足以下目标：

1. 用户能在设置页统一查看当前实例环境状态；
2. 用户能在技能安装前被明确告知缺少哪些依赖；
3. 用户能发起受控环境安装任务并看到日志；
4. 整个流程不改变现有 Core 的主链路语义；
5. 后续可扩展到聊天和镜像配置，而不推翻首版模型。

## 5. 方案选型

### 5.1 主入口选型

最终选型：在 `DesktopSettingsView` 中增加 `环境配置` 分区或子页，作为主入口。

不把首版主入口放在技能中心的原因：

1. 技能中心更适合做“缺依赖提示”和跳转，不适合承载完整安装任务台；
2. 环境配置是实例级能力，不是单一 skill 子属性；
3. 设置页更适合承载“环境总览 + 诊断 + 任务日志”的管理型界面。

### 5.2 Core 增量方案选型

最终选型：新增环境专用 API，而不是直接改写现有 `install skill` 接口。

原因：

1. 用户明确要求不改动 Core 原有功能；
2. 新接口更容易灰度和回滚；
3. 环境能力以后还会被聊天、技能中心、实例诊断等多个入口复用。

### 5.3 安装执行模型选型

最终选型：白名单 recipe + 安装任务。

不选“用户自定义命令”的原因：

1. 风险不可控；
2. 无法做权限边界；
3. 无法提供稳定的日志结构与结果分类。

不选“直接给 agent sudo”的原因：

1. 安全面过大；
2. 无法约束安装边界；
3. 难以和实例环境治理、镜像治理保持一致。

## 6. 总体架构

```mermaid
flowchart LR
  A["Desktop Settings / Skills Center"] --> B["renderer environment module"]
  B --> C["desktopApi.cloud environment bridge"]
  C --> D["Electron preload / ipcMain"]
  D --> E["cloud-manager environment client"]
  E --> F["soulstore-core environment API"]
  F --> G["environment diagnosis service"]
  F --> H["environment recipe service"]
  F --> I["environment task service"]
  I --> J["privileged execution path"]
  H --> K["recipe catalog"]
  G --> L["skill metadata / instance probe"]
```

架构原则：

1. Desktop 不直接进行环境探测和安装；
2. Core 负责诊断、编排和任务执行；
3. 实际安装动作通过 Core 受控执行；
4. 安装结果通过任务模型回传给 Desktop。

## 7. 数据模型

### 7.1 Environment Overview

首版概览对象建议包含：

1. `instanceId`
2. `instanceName`
3. `runtimeType`
4. `supportsManagedInstall`
5. `capabilities`
6. `lastEnvironmentChangeAt`
7. `notes`

其中 `capabilities` 是能力列表，不是包管理器列表。每项至少包含：

1. `key`
2. `label`
3. `installed`
4. `version`
5. `source`
6. `health`

### 7.2 Diagnosis Result

依赖诊断结果建议包含：

1. `scope`：`instance` 或 `skill`
2. `instanceId`
3. `skillId` 或 `skillKey`
4. `missingCapabilities`
5. `unsupportedRequirements`
6. `recommendedRecipes`
7. `needsRestart`

### 7.3 Environment Recipe

受控安装 recipe 是首版核心模型，建议字段：

1. `recipeKey`
2. `label`
3. `description`
4. `capabilitiesProvided`
5. `platforms`
6. `requiresPrivilegedExecution`
7. `estimatedImpact`
8. `postAction`

示例 recipe：

1. `install-python-runtime`
2. `install-node-and-pnpm`
3. `install-uv`
4. `install-go-toolchain`
5. `install-browser-deps`
6. `install-common-cli-pack`

### 7.4 Environment Task

安装任务至少包含：

1. `taskId`
2. `instanceId`
3. `recipeKey`
4. `status`
5. `triggerSource`
6. `createdAt`
7. `startedAt`
8. `finishedAt`
9. `logs`
10. `error`
11. `needsRestart`

## 8. Core 接口设计

首版采用新增接口，不修改现有技能安装接口。

建议新增以下实例级接口：

### 8.1 获取环境概览

`GET /api/v1/shells/openclaw/{id}/environment/overview`

返回：

1. 当前实例基础信息；
2. 已安装能力和版本；
3. 是否支持平台受控安装。

### 8.2 获取可用 recipe

`GET /api/v1/shells/openclaw/{id}/environment/recipes`

返回：

1. 当前实例支持的受控安装 recipe；
2. 每个 recipe 可提供的能力；
3. 是否需要重启或重建实例。

### 8.3 实例环境诊断

`POST /api/v1/shells/openclaw/{id}/environment/diagnose`

请求：

1. 可为空，表示实例全量诊断；
2. 可传 `skillKey` 或 `skillId`，表示针对某个 skill 进行诊断。

返回：

1. 缺失能力；
2. 不支持项；
3. 推荐 recipe。

### 8.4 发起安装任务

`POST /api/v1/shells/openclaw/{id}/environment/tasks`

请求：

1. `recipeKey`
2. `triggerSource`
3. 可选 `skillKey`

返回：

1. 新建任务信息；
2. 初始状态；
3. 是否需轮询刷新。

### 8.5 查询任务列表

`GET /api/v1/shells/openclaw/{id}/environment/tasks`

返回最近环境任务列表，用于设置页任务区展示。

### 8.6 查询任务详情

`GET /api/v1/shells/openclaw/{id}/environment/tasks/{taskId}`

返回单任务日志和结果，用于查看失败原因。

## 9. Core 内部实现边界

首版推荐新增三层服务，不侵入现有服务语义：

### 9.1 environment_probe_service

职责：

1. 读取实例当前环境；
2. 检测常见能力与版本；
3. 输出统一 capability 列表。

### 9.2 environment_recipe_service

职责：

1. 维护 recipe 白名单；
2. 负责把 `brew` 或 skill `install` 线索映射到平台受控动作；
3. 决定哪些环境支持该 recipe。

### 9.3 environment_task_service

职责：

1. 受理安装请求；
2. 通过现有 Core 可控执行面运行安装；
3. 写入任务状态与日志；
4. 返回给 Desktop 查询。

## 10. Desktop 设计

### 10.1 设置页信息架构

`环境配置` 视图建议拆成四块：

1. `环境概览`
2. `缺失依赖`
3. `推荐安装`
4. `安装任务`

#### 10.1.1 环境概览

展示：

1. 当前实例名称；
2. 运行类型；
3. 是否支持平台安装；
4. 已安装能力列表。

#### 10.1.2 缺失依赖

展示：

1. 当前缺失能力；
2. 哪些 skill 受到影响；
3. 是否有推荐修复 recipe。

#### 10.1.3 推荐安装

展示：

1. 可安装 recipe 列表；
2. 提供哪些能力；
3. 是否需要重启或重建实例；
4. 发起安装按钮。

#### 10.1.4 安装任务

展示：

1. 最近任务列表；
2. 当前执行中任务；
3. 任务日志入口。

### 10.2 技能中心联动

技能中心首版只新增两个动作：

1. 安装前诊断；
2. 缺依赖时展示修复入口。

具体行为：

1. 用户点击安装 skill；
2. Desktop 先调用 `environment/diagnose`；
3. 若无缺失项，继续原有安装流程；
4. 若有缺失项，弹出“缺少运行环境”对话框；
5. 用户选择去设置页修复，或直接发起推荐 recipe。

这样能保证现有技能安装主链路不被重写。

### 10.3 聊天链路联动

聊天链路建议分阶段处理：

#### P0

1. 先不要求 OpenClaw 返回新的协议；
2. Desktop 只在已知错误模式下给出“去环境配置”入口。

#### P1

1. 再把聊天里的缺依赖结果升级成结构化提示；
2. 支持从聊天里直接触发环境修复任务。

## 11. 状态与交互

### 11.1 关键状态

环境配置页需要明确区分：

1. `instance health`
2. `capability installed state`
3. `diagnosis result`
4. `task execution state`

不能把“实例运行正常”和“某个 skill 缺依赖”混成一个状态。

### 11.2 交互约束

1. 安装动作必须二次确认，确认内容包含 recipe、影响范围、是否需重启。
2. 若当前实例不支持受控安装，必须明确提示，不展示无效按钮。
3. 若某个 requirement 无法映射到平台 recipe，必须展示“不支持当前环境”，而不是误导为可修复。

## 12. 安全约束

首版必须满足：

1. 仅允许执行白名单 recipe；
2. recipe 参数不可由用户自由拼接 shell；
3. 所有安装日志都要可审计；
4. 任务执行身份和作用域必须可追踪；
5. Desktop 不缓存敏感安装凭据。

## 13. 持久化策略

首版允许分两种结果类型：

1. `runtime-applied`
2. `requires-rebuild`

若当前实现只能影响运行中实例，Desktop 必须明确告诉用户“实例重建后可能失效”。后续再与环境模板、镜像治理联动，补齐更强持久化。

## 14. 分阶段实施建议

### Phase A：Core 环境概览与任务模型

1. 新增 overview / recipe / task 接口；
2. 接入首批受控 recipe；
3. 验证安装日志和任务状态。

### Phase B：Desktop 设置页

1. 新增环境配置主页面；
2. 展示概览、推荐安装和任务列表；
3. 支持任务日志查看。

### Phase C：技能中心预检

1. 安装 skill 前先诊断；
2. 缺依赖时显示修复入口；
3. 修复后回到原安装流程。

### Phase D：聊天联动

1. 识别已知缺依赖错误；
2. 提供环境配置入口；
3. 后续接结构化动作。

## 15. 测试建议

至少需要覆盖以下验证：

1. Core capability probe 的单元测试；
2. recipe 白名单与映射逻辑测试；
3. 安装任务状态流转测试；
4. Desktop 设置页展示与任务轮询测试；
5. 技能中心缺依赖预检和跳转测试。

## 16. 设计结论

首版不去解决“所有环境问题”，而是固定解决一个最常见闭环：

1. 用户安装 skill；
2. 平台先发现缺依赖；
3. 用户在 Desktop 里发起受控环境修复；
4. Core 以增量接口执行白名单安装；
5. 用户看到任务结果并重新完成 skill 安装。

这条链路一旦稳定，后续再向聊天、环境模板和镜像治理扩展，成本最低。

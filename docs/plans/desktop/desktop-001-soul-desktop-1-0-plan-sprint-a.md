---
id: desktop-001
title: Soul Desktop 1.0 Sprint A Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/desktop/desktop-001-analysis-by-opus4.6.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 Sprint A 计划

> 迭代定位：`Sprint A / Alpha Foundation`
> 目标：建立桌面端最小应用壳和本地工作区闭环

## Sprint 目标

Sprint A 必须解决“桌面客户端能不能作为一个稳定工作台启动和保存工作”的问题，而不是先做云端集成。

本 sprint 完成后，用户应至少能够：

1. 启动桌面应用
2. 创建或打开一个工作区
3. 浏览和预览常见文件
4. 保存结果回工作区
5. 在设置中完成本地偏好与账号壳配置
6. 异常退出后恢复最近工作

## 范围边界

### 纳入范围

1. D10-01 工作区与文件管理的本地部分
2. D10-07 账号与设置的本地壳
3. D10-10 打包、恢复、基础交付
4. D10-02 的会话容器壳，不进入智能体执行

### 不纳入范围

1. 本地模型调用
2. 远程实例接入
3. 技能中心正式能力
4. 远程聊天
5. 交接包导出

## 需求拆解

### A-01 应用壳与导航

功能要求：

1. 桌面端提供首页、工作区、技能、设置四大一级区域
2. 首页展示最近工作区、最近打开时间和恢复入口
3. 工作区页面固定为三栏结构：
   - 左侧：工作区与文件树
   - 中间：文件预览或结果编辑区
   - 右侧：会话占位与任务面板占位
4. 设置页至少包括：通用、工作区、账号、安全四类

交互要求：

1. 首次启动默认进入 onboarding，引导创建或打开第一个工作区
2. 未配置账号时，不阻塞本地临时工作区入口
3. 应用主导航不出现后台管理型术语

### A-02 工作区模型

功能要求：

1. 工作区对象至少包含：
   - `workspace_id`
   - `name`
   - `workspace_type`
   - `shell_binding_type`
   - `local_root_path`
   - `remote_instance_id`
   - `remote_root_path`
   - `server_origin`
   - `account_id`
   - `material_root`
   - `output_root`
   - `favorite`
   - `last_opened_at`
   - `created_at`
   - `updated_at`
2. 支持“打开本地目录作为工作区”
3. 支持“最近工作区”列表，并按本地临时 / 本地 Shell / 远程 Shell 分组
4. 支持“资料区 / 输出区”本地映射配置

关键实现方案：

1. 工作区元数据保存在客户端本地存储，不依赖云端
2. `workspace_id` 由客户端生成并稳定持久化
3. 输出区默认使用工作区内固定子目录，如 `outputs/`
4. Sprint A 必须先建立统一工作区对象模型，为后续本地 Shell 和远程 Shell 工作区复用
5. 即使 Sprint A 尚未正式接入远程工作区，远程字段也必须预埋，不允许后续再改主对象结构

### A-03 文件树与预览

功能要求：

1. 支持文件树懒加载
2. 支持文件新建、重命名、删除、移动到回收区
3. 支持文本、Markdown、PDF、图片、CSV、JSON 的基础预览
4. 不支持内置预览的文件类型，可调用系统默认程序打开

交互要求：

1. 删除优先做“软删除到工作区回收区”，不做永久删除弹窗轰炸
2. 打开文件时，右侧会话面板保留当前上下文，不强制切走
3. 预览与编辑态要有明显区分

### A-04 设置与安全存储

功能要求：

1. 本地保存最近工作区、界面偏好、默认工作区行为
2. 为后续登录保留 token 安全存储接口
3. 支持导出诊断信息入口

关键实现方案：

1. 敏感信息不进入普通 JSON 配置文件
2. 使用系统密钥链或等效安全存储保存 token、密钥、接口地址
3. 诊断导出默认脱敏

### A-05 打包与恢复

功能要求：

1. 支持 `macOS / Windows` 打包
2. 支持版本号展示
3. 支持最近工作恢复
4. 支持崩溃后重新打开并提示恢复上次工作区

## 客户端内协议

Sprint A 重点定义 `Renderer <-> Main` IPC。

| IPC 名称 | 请求内容 | 返回内容 | 用途 |
| --- | --- | --- | --- |
| `workspace.open-directory` | 无或默认路径 | `local_root_path` | 打开系统目录选择器 |
| `workspace.create` | 工作区基本信息 | 完整工作区对象 | 创建工作区元数据 |
| `workspace.list-recent` | 无 | 工作区列表 | 首页最近工作 |
| `workspace.update-meta` | `workspace_id + patch` | 更新后对象 | 固定、改名、路径设置 |
| `file.list` | `workspace_id + relative_path` | 文件节点列表 | 文件树懒加载 |
| `file.read` | `workspace_id + relative_path` | 文件内容或二进制引用 | 文件预览 |
| `file.write` | `workspace_id + relative_path + content` | 写入结果 | 文本保存 |
| `file.rename` | 源路径与目标路径 | 新节点信息 | 改名或移动 |
| `settings.get` | key 或 scope | 配置对象 | 设置页初始化 |
| `settings.set` | key-value | 保存结果 | 更新本地设置 |
| `secure-store.set/get/delete` | 密钥名与值 | 成功或读取结果 | 后续账号凭据存储 |
| `app.diagnostics.export` | 导出参数 | 文件路径 | 诊断打包 |

## 前后端协议

Sprint A 对 `soulstore-core` 只做弱依赖预埋，不要求正式接入业务 API。允许做以下最小联调：

1. `POST /auth/login`
2. `POST /auth/refresh`
3. `GET /auth/me`

说明：

1. Sprint A 的账号页只做“可登录、可退出、可显示当前用户”能力
2. 云端状态不阻塞本地临时工作区和本地 Shell 工作区使用

## 关键交互流

### 首次启动

1. 启动应用
2. 进入 onboarding
3. 选择“新建临时工作区”“新建本地 Shell 工作区”或“稍后打开远程 Shell 工作区”
4. 创建工作区
5. 落到工作区页面

### 打开文件

1. 用户点击文件
2. 文件树高亮选中
3. 中间区显示预览
4. 右侧保留会话壳与任务壳

### 崩溃恢复

1. 客户端重启
2. 检测到上次异常退出
3. 展示最近工作恢复提示
4. 用户可选择恢复或忽略

## 关键实现方案

1. 先做“工作区适配层”，把本地路径访问都抽象成统一接口，为 Sprint C 的远程工作区适配留口
2. 先做“预览注册中心”，不同文件类型注册自己的预览器，避免后续页面硬编码
3. 会话与任务面板先做空状态和上下文挂载，不提前耦合本地 Runtime
4. 打包、版本展示、诊断导出在 Sprint A 就预埋，避免最后一轮再补系统工程

## Exit Criteria

Sprint A 结束时必须满足：

1. `macOS / Windows` 可安装启动
2. 用户可打开本地目录并创建工作区
3. 常见文件可浏览、预览、保存
4. 最近工作与恢复能力可用
5. 账号设置壳和安全存储能力已预埋

## 上游依赖与风险

1. 若桌面壳技术路线未冻结，Sprint A 产物会被反复重写
2. 若文件预览能力设计过重，会拖慢整个 1.0 节奏
3. 若工作区模型没有统一抽象，Sprint C 接远程工作区时会再次重构

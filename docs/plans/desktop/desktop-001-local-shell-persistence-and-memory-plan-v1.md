---
id: desktop-001
title: Soul Desktop Local Shell Persistence And Memory Plan
type: plan
status: draft
track: desktop
owner: damon
created: 2026-03-07
updated: 2026-03-07
related_docs:
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-interaction-plan-v1.md
  - docs/plans/desktop/desktop-001-soul-desktop-technical-feasibility-plan-v1.md
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
module: workbench-and-workspace
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 本地 Shell 持久化与记忆模型

> 文档角色：收口本地 Shell 工作区的持久化、记忆、克隆与降级规则
> 适用范围：`Sprint B` 开始的本地 Shell 工作区实现

## 1. 结论先行

`1.0.0` 的本地 Shell 不是云端实例的镜像，也不是一个新的工作区类型分支，而是：

1. 在本地工作区上附加一个长期身份
2. 让该工作区具备稳定名称、记忆和持续配置
3. 仍然以本地目录为主数据源
4. 不进入云端注册、心跳、组织授权和远程生命周期

## 2. 冻结规则

当前先冻结以下规则：

1. 本地临时工作区升级为本地 Shell 工作区时，`workspace_id` 不变
2. 本地 Shell 工作区克隆为临时工作区时，生成新的 `workspace_id`，并移除 Shell 绑定
3. 本地 Shell 工作区降级为临时工作区时，不删除用户文件，只移除 Shell 身份和持久记忆入口
4. 本地 Shell 的敏感凭据不写入工作区目录，只进入系统安全存储
5. 本地 Shell 不在 `1.0.0` 注册为云端 `Shell`

## 3. 对象关系

| 对象 | 说明 | 持久化位置 |
| --- | --- | --- |
| `Workspace` | 工作区主对象 | 客户端元数据存储 |
| `LocalShellBinding` | 本地 Shell 身份绑定 | 客户端元数据存储 + 工作区隐藏目录 |
| `Session` | 会话与上下文 | 客户端元数据存储 |
| `Run` | 单次 ask / plan / agent 执行 | 客户端元数据存储 |
| `Memory Assets` | `SOUL / MEMORY / TOOLS` 等长期记忆文件 | 工作区隐藏目录 |

## 4. 持久化分层

### 4.1 客户端元数据层

建议放在客户端应用数据目录下，保存：

1. 工作区清单
2. 本地 Shell 绑定关系
3. 会话索引和运行索引
4. 最近打开时间、固定状态、恢复信息

### 4.2 工作区隐藏目录

建议在本地 Shell 工作区根目录下维护一个隐藏目录，例如 `.soul/`，用于保存可解释、可迁移的 Shell 资产：

1. `SOUL.md`
2. `MEMORY.md`
3. `TOOLS.md`
4. `shell.json`

约束：

1. 这些文件属于工作区的一部分，但默认不在普通用户视图中高频暴露
2. 允许在高级设置中查看和导出
3. 不保存 token、API key、refresh token 等敏感凭据

### 4.3 安全存储层

必须进入系统安全存储的内容：

1. 云端 token
2. OpenAI 兼容接口密钥
3. 其他 provider secrets
4. 未来可能存在的本地扩展工具凭据

## 5. 记忆模型

`1.0.0` 的本地 Shell 记忆只做三层：

### 5.1 身份记忆

用于说明“这个 Shell 是谁”：

1. Shell 名称
2. 角色描述
3. 默认语气与边界
4. 工作偏好

建议载体：`SOUL.md`

### 5.2 工作记忆

用于说明“它长期记住什么”：

1. 长期背景信息
2. 常用资料索引
3. 常用输出偏好
4. 用户长期工作约束

建议载体：`MEMORY.md`

### 5.3 工具记忆

用于说明“它默认可以调用什么”：

1. 内建文件工具列表
2. 被允许的系统桥接能力
3. 暂未开放的本地 MCP / 扩展工具说明

建议载体：`TOOLS.md`

## 6. 升级、克隆与降级

### 6.1 临时工作区升级为本地 Shell

必须满足：

1. 保留原有 `workspace_id`
2. 保留原有文件、会话和结果
3. 新增本地 Shell 绑定与记忆文件
4. 初始化 `SOUL.md / MEMORY.md / TOOLS.md`

### 6.2 本地 Shell 克隆为临时工作区

必须满足：

1. 新建 `workspace_id`
2. 复制工作区文件
3. 默认不复制 Shell 身份绑定
4. 默认不复制长期记忆文件到新工作区

可选增强：

1. 允许用户选择“连同记忆模板一起克隆”，但要显式提示

### 6.3 本地 Shell 降级为临时工作区

必须满足：

1. 保留用户业务文件
2. 移除本地 Shell 绑定
3. 将记忆文件归档或隐藏，不直接物理删除
4. 保留历史会话索引，但标记为“来源于历史本地 Shell”

## 7. 与 UI 和协议的关系

实现时需保持以下一致性：

1. UI 上“注册为本地 Shell”是工作区升级，不是新建第二个工作区
2. UI 上“克隆为临时工作区”必须生成新对象
3. `Renderer <-> Local Runtime` 协议里，传入的是 `workspace_id` 与 `shell_binding_type`，不是临时拼接的目录信息
4. 任务执行读取记忆时，优先读工作区绑定的 Shell 资产，而不是读全局匿名配置

## 8. 1.0 不做的事

以下能力不进入 `1.0.0`：

1. 本地 Shell 注册到云端
2. 多个工作区共享同一个本地 Shell 身份
3. 本地 Shell 的组织级共享
4. 本地 MCP 的长期权限画像
5. 复杂多层记忆体系

## 9. 开发落地建议

建议实现顺序：

1. 先固化 `Workspace` 和 `LocalShellBinding` 对象
2. 再实现升级与克隆流程
3. 再接入 `SOUL.md / MEMORY.md / TOOLS.md` 的读写
4. 最后再让 Runtime 消费这些记忆文件

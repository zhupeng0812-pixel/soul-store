# Phase 1 MVP 开发规划

**版本**: v0.1
**时间**: 2026-03 ~ 2026-05（8周）
**目标**: 完成最小可用产品，跑通灵魂管理、同步、可视化的核心链路

---

## 一、架构总览

采用经典的 CS（Client-Server）架构，Phase 1 聚焦三个核心模块：

```
┌─────────────────────────────────────────────────────┐
│                   Soul-UI (Web)                     │
│              可视化灵魂/壳管理界面                      │
│           Vue 3 + TypeScript + TailwindCSS            │
└──────────────────────┬──────────────────────────────┘
                       │ REST API
                       ▼
┌─────────────────────────────────────────────────────┐
│                SoulStore Core (Server)               │
│         灵魂管理 · 模板中心 · 壳注册 · 同步协议          │
│           Python + PostgreSQL + SQLite                │
│                                                     │
│  ┌───────────┐ ┌──────────┐ ┌─────────┐ ┌───────┐ │
│  │ Soul CRUD │ │ Template │ │Shell Reg│ │ Sync  │ │
│  └───────────┘ └──────────┘ └─────────┘ └───────┘ │
└──────────────────────┬──────────────────────────────┘
                       │ REST API
                       ▼
┌─────────────────────────────────────────────────────┐
│              Soul-Agent (Client)                     │
│          运行在终端设备上的轻量代理                      │
│                                                     │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐ │
│  │ 灵魂拉取  │ │ 灵魂同步  │ │ 文件服务  │ │ 适配层 │ │
│  └──────────┘ └──────────┘ └──────────┘ └───────┘ │
│                               │              │      │
│            REST File API ◄────┘    ┌─────────┼────┐ │
│            (壳文件远程访问)          ▼         ▼    ▼ │
│                              OpenClaw  Nanobot  其他 │
└─────────────────────────────────────────────────────┘

       ▲                                    ▲
       │ REST File API (直连/Core 中继)      │
       │                                    │
┌──────┴────────────────────────────────────┴─────┐
│          未来客户端（桌面端 / 移动端）              │
│                                                  │
│  灵魂管理 ──▶ Core REST API（已有）               │
│  壳文件管理 ──▶ Soul-Agent File API（经 Core 中继）│
└──────────────────────────────────────────────────┘
```

---

## 二、模块定义

### 2.1 SoulStore Core（API Server）

> 核心职责：灵魂的创建、存储、版本管理和同步调度。是整个系统的中枢。

#### 技术栈

| 项目 | 选型 | 理由 |
|------|------|------|
| 语言 | Python 3.12+ | 生态丰富、AI 领域主流、开发效率高 |
| Web 框架 | FastAPI | 异步高性能、自动 OpenAPI 文档、类型提示友好 |
| ORM | SQLAlchemy 2.0 + Alembic | 成熟稳定、支持异步、迁移管理完善 |
| 主数据库 | PostgreSQL 15+ | JSONB 支持灵魂数据、WAL 支撑同步 |
| 缓存/离线 | SQLite | 嵌入式、轻量、agent 本地缓存 |
| API 协议 | REST（Phase 1） | 简单直接，降低 MVP 复杂度 |
| 认证 | JWT + API Key | JWT 用于用户登录态，API Key 用于 Agent 接入；预留钉钉 OAuth 扩展 |
| 包管理 | uv / Poetry | 依赖管理和虚拟环境 |

#### 核心功能

| 功能 | 优先级 | 说明 |
|------|--------|------|
| 灵魂 CRUD | P0 | 创建、读取、更新、删除灵魂 |
| 灵魂模板中心 | P0 | 模板 CRUD、从模板创建灵魂、内置预设模板 |
| 灵魂导入/导出 | P0 | JSON 格式导入导出，兼容 OpenClaw/Nanobot 灵魂文件 |
| 灵魂版本管理 | P0 | 每次变更递增版本号，支持历史版本查询 |
| 灵魂加密存储 | P1 | AES-256 加密灵魂敏感字段（memory、personality） |
| 壳注册 | P0 | Agent 上报设备信息，注册为可用壳 |
| 壳状态心跳 | P1 | Agent 定期上报健康状态（CPU/内存/在线） |
| ECS 资源池 | P0 | ECS 清单管理（CRUD）、SSH 连接测试、远程命令执行 |
| ECS→壳注册 | P0 | 通过远程 SSH 在 ECS 上执行 soul-agent init 注册为壳 |
| 基础同步 API | P0 | 基于版本号的增量同步接口（pull/push） |
| 用户与组织管理 | P0 | 多用户、组织架构（公司/部门）、兼容钉钉通讯录结构 |
| 角色权限控制 | P0 | RBAC 权限体系，内置管理员/普通用户，支持自定义角色 |
| 认证体系 | P0 | 账号密码 + JWT 登录；API Key 用于 Agent 接入；预留钉钉 OAuth |

#### API 设计（核心端点）

```
# 灵魂管理
POST   /api/v1/souls              # 创建灵魂（可传 template_id 从模板创建）
GET    /api/v1/souls              # 列出所有灵魂
GET    /api/v1/souls/:id          # 获取灵魂详情
PUT    /api/v1/souls/:id          # 更新灵魂
DELETE /api/v1/souls/:id          # 删除灵魂
GET    /api/v1/souls/:id/versions # 获取版本历史
POST   /api/v1/souls/:id/export   # 导出灵魂
POST   /api/v1/souls/import       # 导入灵魂

# 灵魂模板中心
POST   /api/v1/templates          # 创建模板
GET    /api/v1/templates          # 列出所有模板（支持分类筛选）
GET    /api/v1/templates/:id      # 获取模板详情
PUT    /api/v1/templates/:id      # 更新模板
DELETE /api/v1/templates/:id      # 删除模板
POST   /api/v1/templates/:id/fork # 基于现有模板派生新模板
POST   /api/v1/souls/:id/save-as-template  # 将已有灵魂保存为模板

# 壳管理
POST   /api/v1/shells             # 注册壳
GET    /api/v1/shells             # 列出所有壳
GET    /api/v1/shells/:id         # 获取壳详情
PUT    /api/v1/shells/:id/heartbeat # 心跳上报
DELETE /api/v1/shells/:id         # 注销壳

# 壳文件中继（Core 代理转发到 Soul-Agent File API）
GET    /api/v1/shells/:id/files          # 列出壳上的授权根目录
GET    /api/v1/shells/:id/files/*path    # 浏览目录 / 读取文件
PUT    /api/v1/shells/:id/files/*path    # 上传文件
DELETE /api/v1/shells/:id/files/*path    # 删除文件

# ECS 资源池（壳的子模块）
POST   /api/v1/ecs                       # 创建（录入）ECS 实例
GET    /api/v1/ecs                       # 列出 ECS 实例
GET    /api/v1/ecs/:id                  # 获取 ECS 详情
PUT    /api/v1/ecs/:id                  # 更新 ECS 信息
DELETE /api/v1/ecs/:id                  # 删除 ECS 记录
POST   /api/v1/ecs/:id/ssh/test         # 测试 SSH 连接
POST   /api/v1/ecs/:id/ssh/exec         # 远程 SSH 执行命令

# 同步
POST   /api/v1/sync/pull          # 拉取远程变更（基于版本号）
POST   /api/v1/sync/push          # 推送本地变更
GET    /api/v1/sync/status        # 同步状态查询

# 寄生（灵魂绑定壳）
POST   /api/v1/possessions        # 将灵魂绑定到壳
DELETE /api/v1/possessions/:id    # 解除绑定
GET    /api/v1/possessions        # 列出当前绑定关系

# 认证
POST   /api/v1/auth/login         # 账号密码登录，返回 JWT
POST   /api/v1/auth/refresh       # 刷新 token
POST   /api/v1/auth/logout        # 登出（吊销 token）
GET    /api/v1/auth/me            # 获取当前用户信息（含角色、权限、所属部门）
POST   /api/v1/auth/dingtalk      # 钉钉 OAuth 回调登录（Phase 2 预留）

# 用户管理
POST   /api/v1/users              # 创建用户（管理员）
GET    /api/v1/users              # 列出用户（支持部门筛选）
GET    /api/v1/users/:id          # 获取用户详情
PUT    /api/v1/users/:id          # 更新用户信息
DELETE /api/v1/users/:id          # 删除/禁用用户
PUT    /api/v1/users/:id/password # 重置密码
PUT    /api/v1/users/:id/roles    # 分配角色

# 组织架构
POST   /api/v1/orgs               # 创建组织（公司/团队）
GET    /api/v1/orgs               # 列出组织
GET    /api/v1/orgs/:id           # 获取组织详情
PUT    /api/v1/orgs/:id           # 更新组织信息
POST   /api/v1/orgs/:id/departments       # 创建部门
GET    /api/v1/orgs/:id/departments       # 获取部门树
PUT    /api/v1/departments/:id            # 更新部门
DELETE /api/v1/departments/:id            # 删除部门
PUT    /api/v1/departments/:id/members    # 设置部门成员
POST   /api/v1/orgs/:id/sync-dingtalk    # 从钉钉同步通讯录（Phase 2 预留）

# 角色与权限
POST   /api/v1/roles              # 创建自定义角色
GET    /api/v1/roles              # 列出所有角色（含内置）
GET    /api/v1/roles/:id          # 获取角色详情（含权限列表）
PUT    /api/v1/roles/:id          # 更新角色权限
DELETE /api/v1/roles/:id          # 删除自定义角色

# API Key 管理（Agent 接入用）
POST   /api/v1/apikeys            # 创建 API Key
GET    /api/v1/apikeys            # 列出当前用户的 API Key
DELETE /api/v1/apikeys/:id        # 吊销 API Key
```

#### 数据模型（Phase 1 精简版）

```json
// User（用户）
{
  "id": "user_uuid",
  "username": "damon",
  "display_name": "Damon",
  "email": "damon@example.com",
  "phone": "13800138000",
  "password_hash": "bcrypt:$2b$12$...",
  "avatar": "https://...",
  "type": "normal",
  "status": "active",
  "org_id": "org_uuid",
  "department_ids": ["dept_uuid_1"],
  "role_ids": ["role_uuid_admin"],
  "external_ids": {
    "dingtalk_user_id": "dingtalk_xxx"
  },
  "last_login_at": "2026-03-01T00:00:00Z",
  "created_at": "2026-03-01T00:00:00Z"
}

// Organization（组织）
{
  "id": "org_uuid",
  "name": "SoulStore Team",
  "logo": "https://...",
  "owner_id": "user_uuid",
  "plan": "professional",
  "settings": {
    "default_role_id": "role_uuid_member",
    "allow_self_registration": false
  },
  "external_ids": {
    "dingtalk_corp_id": "ding_xxx"
  },
  "created_at": "2026-03-01T00:00:00Z"
}

// Department（部门 — 树形结构，兼容钉钉通讯录）
{
  "id": "dept_uuid",
  "org_id": "org_uuid",
  "name": "技术部",
  "parent_id": null,
  "sort_order": 1,
  "leader_user_id": "user_uuid",
  "member_user_ids": ["user_uuid_1", "user_uuid_2"],
  "external_ids": {
    "dingtalk_dept_id": 12345
  },
  "created_at": "2026-03-01T00:00:00Z"
}

// Role（角色）
{
  "id": "role_uuid",
  "org_id": "org_uuid",
  "name": "admin",
  "display_name": "管理员",
  "description": "拥有全部权限的管理员角色",
  "is_builtin": true,
  "permissions": [
    "soul:create", "soul:read", "soul:update", "soul:delete",
    "template:create", "template:read", "template:update", "template:delete",
    "shell:register", "shell:read", "shell:delete", "shell:files",
    "user:create", "user:read", "user:update", "user:delete",
    "org:manage", "role:manage"
  ],
  "created_at": "2026-03-01T00:00:00Z"
}

// SoulTemplate（灵魂模板）
// 模板的每个灵魂定义字段都是 Markdown 富文本，对应 Agent 的一个 .md 文件
{
  "id": "tmpl_uuid",
  "name": "通用编程助手",
  "description": "擅长多语言编程、代码审查和架构设计的 AI 助手模板",
  "category": "development",
  "tags": ["coding", "review", "architecture"],
  "icon": "🧑‍💻",
  "is_builtin": false,

  // ---- 灵魂定义（每个字段 = 一个 Markdown 文件内容）----
  "soul": "# SOUL.md - Who You Are\n\n## Core Truths\n...",
  "identity": "# IDENTITY.md\n\n- **Name:** 编程助手\n- **Creature:** AI coding assistant\n- **Vibe:** 专业、严谨\n- **Emoji:** 🧑‍💻\n...",
  "user": "",
  "agents": "# AGENTS.md - Your Workspace\n\n## Every Session\n...",
  "bootstrap": "# BOOTSTRAP.md - Hello, World\n\n...",
  "tools": "# TOOLS.md - Local Notes\n\n...",
  "heartbeat": "",

  "usage_count": 42,
  "author_id": "user_uuid",
  "org_id": "org_uuid",
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}

// Soul（灵魂）
// 灵魂 = 模板实例化后的活跃实体，每个字段同样对应一个 Markdown 文件
// 灵魂创建时从模板复制各字段内容，之后独立演化
{
  "id": "soul_uuid",
  "name": "evo",
  "version": 1,
  "template_id": "tmpl_uuid",

  // ---- 灵魂定义（Markdown 富文本）----
  "soul": "# SOUL.md - Who You Are\n\nBe genuinely helpful...",
  "identity": "# IDENTITY.md\n\n- **Name:** evo\n- **Creature:** AI assistant\n- **Vibe:** 专业、直接\n- **Emoji:** 🌀\n...",
  "user": "# USER.md - About Your Human\n\n- **Name:** Damon\n...",
  "agents": "# AGENTS.md - Your Workspace\n\n...",
  "bootstrap": "",
  "tools": "# TOOLS.md\n\n...",
  "heartbeat": "# HEARTBEAT.md\n\n- [ ] 检查邮件\n...",
  "memory": "# MEMORY.md\n\n## Long-term Memory\n\n...",

  // ---- 元信息 ----
  "sync_info": {
    "version": 1,
    "last_sync": "2026-03-01T00:00:00Z",
    "checksum": "sha256:..."
  },
  "owner_id": "user_uuid",
  "org_id": "org_uuid",
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}

// Shell（壳）
{
  "id": "shell_uuid",
  "name": "Mac Mini Workstation",
  "agent_type": "openclaw",

  // ---- 来源与生命周期 ----
  "source": "manual",
  "provision": {
    "provider": "aliyun",
    "region": "cn-hangzhou",
    "instance_id": "i-bp1a2b3c4d5e6f",
    "instance_type": "ecs.g7.large",
    "image_id": "ubuntu_22_04_x64_20G_alibase_20260101.vhd",
    "security_group_id": "sg-xxx",
    "vpc_id": "vpc-xxx",
    "vswitch_id": "vsw-xxx",
    "status": "running",
    "pay_type": "PostPaid",
    "created_by_core": false,
    "auto_release": false,
    "monthly_cost_estimate": null,
    "raw_metadata": {}
  },

  // ---- 通信端点 ----
  "endpoints": {
    "api": "http://192.168.1.100:8080",
    "ws": "ws://192.168.1.100:8080/ws",
    "file_service": "http://192.168.1.100:8081"
  },
  "network": {
    "type": "cloud",
    "public_ip": "47.96.xx.xx",
    "lan_ip": "192.168.1.100",
    "relay_through_core": false
  },

  // ---- 能力清单 ----
  "capabilities": {
    "chat": {
      "enabled": true,
      "protocols": ["websocket", "rest"],
      "streaming": true
    },
    "file_management": {
      "enabled": true,
      "root_paths": ["/home/user/.openclaw", "/home/user/workspace"],
      "max_upload_mb": 50
    },
    "filesystem": true,
    "network": true,
    "docker": true,
    "gpu": false,
    "camera": false,
    "gpio": false,
    "tts": false,
    "shell_exec": true
  },

  // ---- 硬件信息 ----
  "hardware": {
    "os": "linux",
    "arch": "x86_64",
    "cpu": "Intel Xeon (2 vCPU)",
    "memory_gb": 8,
    "disk_gb": 100,
    "gpu": null
  },

  // ---- 运行状态 ----
  "health": {
    "status": "online",
    "last_heartbeat": "2026-03-01T00:00:00Z",
    "cpu_usage_pct": 15,
    "memory_usage_pct": 45,
    "disk_usage_pct": 38
  },
  "soul_bindings": ["soul_uuid_1"],
  "org_id": "org_uuid",
  "created_at": "2026-03-01T00:00:00Z"
}

// EcsInstance（ECS 云实例 — 壳的资源池）
// ECS 是 Shell 的子模块，一个 ECS 可注册为一个 Shell
{
  "id": "ecs_uuid",
  "name": "开发机-杭州",
  "description": "用于日常开发的 ECS 实例",
  "provider": "aliyun",
  "region": "cn-hangzhou",
  "instance_id": "i-bp1a2b3c4d5e6f",
  "instance_type": "ecs.g7.large",
  "image_id": "ubuntu_22_04_x64",
  "network": {
    "public_ip": "47.96.xx.xx",
    "private_ip": "172.16.0.100",
    "vpc_id": "vpc-xxx",
    "vswitch_id": "vsw-xxx",
    "security_group_id": "sg-xxx"
  },
  "hardware": {
    "cpu": "2 vCPU",
    "memory_gb": 8,
    "disk_gb": 100,
    "os": "Ubuntu 22.04 LTS",
    "arch": "x86_64"
  },
  "ssh": {
    "host": "47.96.xx.xx",
    "port": 22,
    "username": "root",
    "auth_type": "password"
  },
  "status": "running",
  "shell_id": "shell_uuid",
  "org_id": "org_uuid",
  "owner_id": "user_uuid",
  "tags": ["dev", "hangzhou"],
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}
```

---

### 2.2 Soul-Agent（终端客户端）

> 核心职责：运行在用户终端设备上，拉取灵魂信息并同步到本地 Agent（OpenClaw/Nanobot 等），是 SoulStore 与实际 AI Agent 之间的桥梁。

#### 技术栈

| 项目 | 选型 | 理由 |
|------|------|------|
| 语言 | Python 3.12+ | 与 Core 统一技术栈，AI 生态无缝集成 |
| CLI 框架 | Typer + Rich | 类型安全的 CLI 框架、美观的终端输出 |
| HTTP 客户端 | httpx | 异步支持、现代 API |
| 本地存储 | SQLite（aiosqlite） | 离线缓存灵魂数据 |
| 文件监听 | watchfiles | 高效的文件系统变更检测 |
| 配置格式 | YAML/TOML | Agent 配置文件 |
| 分发 | PyPI + Docker 镜像 | pip install 安装，或容器部署 |

#### 核心功能

| 功能 | 优先级 | 说明 |
|------|--------|------|
| 登录/登出 | P0 | login 交互式认证并缓存 token；logout 清除本地凭证 |
| 设备注册 | P0 | 启动时自动向 Core 注册为壳，上报硬件信息和能力 |
| 灵魂拉取 | P0 | 从 Core 拉取绑定的灵魂数据到本地 |
| 灵魂同步 | P0 | 检测本地灵魂文件变更，推送到 Core；拉取远程变更 |
| Agent 适配器 | P0 | 将灵魂数据转换为具体 Agent 的配置格式 |
| 壳文件服务 | P0 | 暴露 REST File API，支持远程浏览、读取、上传、删除壳上的文件 |
| 心跳上报 | P1 | 定期上报设备健康状态 |
| 离线模式 | P1 | 网络断开时使用本地缓存，恢复后自动同步 |
| CLI 命令 | P0 | 提供 `soul-agent` CLI 用于管理和调试 |

#### Agent 适配层设计

Soul-Agent 的关键创新点：通过适配器模式，将统一的灵魂数据格式转换为不同终端 Agent 理解的格式。

```
灵魂数据 (SoulStore JSON)
        │
        ▼
┌───────────────────┐
│  Adapter Interface │
│                   │
│  Transform(soul)  │──▶ Agent 特定格式的文件
│  Detect(path)     │──▶ 检测本地变更
│  Watch(path)      │──▶ 监听文件系统变更
└───────────────────┘
        │
   ┌────┼────────────┐
   ▼    ▼            ▼
OpenClaw  Nanobot   Generic
Adapter   Adapter   Adapter
   │       │          │
   ▼       ▼          ▼
.openclaw/        .nanobot/      .soul/
├─ SOUL.md        ├─ agent.yaml  ├─ soul.json
├─ IDENTITY.md    ├─ memory/     ├─ memory/
├─ USER.md        ├─ tools/      ├─ skills/
├─ AGENTS.md      └─ ...
├─ BOOTSTRAP.md
├─ HEARTBEAT.md
├─ TOOLS.md
└─ skills/
```

**适配器接口定义**:

```python
from abc import ABC, abstractmethod
from pathlib import Path

class AgentAdapter(ABC):
    @abstractmethod
    def name(self) -> str:
        """返回适配器名称"""

    @abstractmethod
    def detect(self, base_path: Path) -> bool:
        """检测指定路径是否为该类型 Agent"""

    @abstractmethod
    def export_soul(self, soul: Soul, target_path: Path) -> None:
        """将 SoulStore 灵魂数据导出为 Agent 本地文件"""

    @abstractmethod
    def import_soul(self, source_path: Path) -> Soul:
        """从 Agent 本地文件导入为 SoulStore 灵魂数据"""

    @abstractmethod
    def watch_paths(self, base_path: Path) -> list[Path]:
        """返回需要监听变更的文件路径"""

    @abstractmethod
    def diff(self, soul: Soul, base_path: Path) -> SoulDiff:
        """比较本地文件与灵魂数据的差异"""
```

#### 壳文件服务设计

Soul-Agent 在壳上启动一个轻量 HTTP 文件服务，供远程客户端（Web UI / 桌面端 / 移动端）管理 Agent 在壳终端上产生的文件。

**访问链路**：

```
客户端（Web/桌面/移动）
    │
    ├─ 直连模式：客户端与壳在同一局域网，直接访问 Soul-Agent File API
    │   GET http://192.168.1.100:8081/files/...
    │
    └─ 中继模式：客户端无法直连壳（NAT/公网），通过 Core 代理转发
        GET /api/v1/shells/:id/files/...  →  Core 转发  →  Soul-Agent File API
```

**Soul-Agent File API 端点**（运行在壳本地）：

```
GET    /files                     # 列出已授权的根目录
GET    /files/*path               # 浏览目录 / 读取文件内容
GET    /files/*path?download=true # 下载文件（二进制流）
PUT    /files/*path               # 上传/覆盖文件
POST   /files/*path               # 创建目录
DELETE /files/*path               # 删除文件或目录
GET    /files/*path?stat=true     # 获取文件元信息（大小、修改时间、权限）
```

**安全机制**：
- 所有请求需携带有效 token（与 Core 认证体系一致）
- 沙箱限制：仅允许访问注册时声明的 `root_paths`，禁止路径遍历
- 文件大小限制：Phase 1 单文件上传限制 50MB
- 操作审计：文件访问日志记录到本地

**协议演进规划**：

| 阶段 | 协议 | 能力 | 适用场景 |
|------|------|------|---------|
| Phase 1 | REST File API | 浏览、读写、上传、删除 | Web UI / 所有客户端 |
| Phase 2 | WebDAV | 挂载为本地磁盘 | 桌面端（Finder/Explorer 原生挂载） |
| Phase 2+ | SFTP | SSH 隧道文件传输 | 高级用户 / 大文件 / 脚本自动化 |

#### CLI 命令

```bash
# 认证
soul-agent login --server https://soulstore.example.com   # 登录（交互式输入凭证，token 存储到本地）
soul-agent logout                                          # 登出（清除本地 token）

# 初始化并注册当前设备为壳
soul-agent init                                            # 初始化设备（需先登录）

# 模板操作
soul-agent templates                        # 列出可用模板
soul-agent create --template <tmpl-id>      # 从模板创建灵魂（交互式填写名称等）
soul-agent create --blank                   # 空白创建灵魂

# 拉取灵魂到本地
soul-agent pull <soul-id> --adapter openclaw --path ~/.openclaw/

# 推送本地变更到 Core
soul-agent push --path ~/.openclaw/

# 同步（双向）
soul-agent sync --watch   # 持续监听模式
soul-agent sync --once    # 单次同步

# 状态查看
soul-agent status         # 查看本地灵魂和同步状态

# 列出可用灵魂
soul-agent list           # 从 Core 查询绑定的灵魂列表
```

---

### 2.3 Soul-UI（Web 管理界面）

> 核心职责：提供可视化的灵魂和壳管理界面，面向管理员和用户。Phase 1 以只读+基础操作为主。

#### 技术栈

| 项目 | 选型 | 理由 |
|------|------|------|
| 框架 | Vue 3 + TypeScript | 组合式 API、轻量高效、中文社区活跃 |
| UI 库 | TailwindCSS + Naive UI | 现代美观、Vue 3 原生支持、组件丰富 |
| 状态管理 | Pinia | Vue 3 官方推荐、类型安全、轻量 |
| 路由 | Vue Router 4 | Vue 3 官方路由方案 |
| 请求层 | Axios + VueUse | 成熟的 HTTP 客户端 + 组合式工具集 |
| 构建 | Vite | 极速构建、Vue 团队出品 |
| 图表 | ECharts（vue-echarts） | 功能强大、中文友好 |

#### 核心页面

| 页面 | 优先级 | 功能说明 |
|------|--------|---------|
| Dashboard | P0 | 总览：灵魂数量、模板数、壳在线数、最近同步、系统状态 |
| 灵魂列表 | P0 | 表格展示所有灵魂，支持搜索、筛选、排序 |
| 灵魂详情 | P0 | 查看灵魂的完整信息：身份、记忆、技能、版本历史、来源模板 |
| 灵魂创建 | P0 | 选择模板 → 填写名称等个性化信息 → 创建灵魂；也支持空白创建和文件导入 |
| 灵魂编辑 | P1 | 在线编辑灵魂信息 |
| 模板列表 | P0 | 卡片式展示所有模板，按分类/标签筛选，显示使用次数 |
| 模板详情 | P0 | 查看模板完整定义、预览效果、使用统计 |
| 模板创建/编辑 | P1 | 表单创建自定义模板，或从已有灵魂保存为模板 |
| 壳列表 | P0 | 展示所有注册壳，在线/离线状态、硬件信息 |
| 壳详情 | P1 | 查看壳的详细信息：能力、绑定的灵魂、健康历史 |
| 壳文件管理器 | P0 | 远程浏览壳上的文件目录树、查看/编辑文件内容、上传/下载文件 |
| ECS 列表 | P0 | ECS 清单管理，展示壳注册状态，SSH 连接测试 |
| ECS 详情 | P0 | ECS 详情、壳关联状态、远程命令执行终端 |
| ECS 创建 | P0 | 录入 ECS 实例信息（SSH 配置、网络、硬件） |
| 绑定管理 | P1 | 管理灵魂与壳的绑定关系（寄生） |
| 同步日志 | P1 | 查看同步历史和状态 |
| 用户管理 | P0 | 用户列表、创建/编辑用户、分配角色、禁用/删除 |
| 组织与部门 | P0 | 组织设置、部门树管理（增删改、拖拽调整层级） |
| 角色权限 | P0 | 内置角色查看、自定义角色创建/编辑、权限勾选矩阵 |
| 登录页 | P0 | 账号密码登录、预留钉钉扫码登录入口 |
| 个人设置 | P1 | 修改密码、个人信息、API Key 管理 |

#### 页面设计草案

```
┌──────────────────────────────────────────────────────────┐
│  🌀 SoulStore     Souls  Templates  Shells  Settings     │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  Dashboard                                               │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │  Souls   │ │Templates │ │  Shells  │ │  Syncs   │  │
│  │    3     │ │    8     │ │   5 / 7  │ │  12 ok   │  │
│  │  active  │ │ available│ │  online  │ │  today   │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │
│                                                          │
│  Recent Souls                                            │
│  ┌──────────────────────────────────────────────────┐   │
│  │ 🌀 evo      v42  online  Mac Mini  2m ago        │   │
│  │ 🤖 helper   v12  syncing Raspi-4   5m ago        │   │
│  │ 🎯 coder    v8   offline Docker    1h ago        │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│  [+ 创建灵魂]                                            │
│  ┌──────────────────────────────────────────────────┐   │
│  │  从模板创建：                                      │   │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐   │   │
│  │  │🧑‍💻 编程 │ │📝 写作 │ │🔬 研究 │ │📊 数据 │   │   │
│  │  │ 助手   │ │ 助手   │ │ 助手   │ │ 分析师 │   │   │
│  │  └────────┘ └────────┘ └────────┘ └────────┘   │   │
│  │  [空白创建]  [从文件导入]                          │   │
│  └──────────────────────────────────────────────────┘   │
│                                                          │
│  Shell Map                                               │
│  ┌──────────────────────────────────────────────────┐   │
│  │  [Mac Mini ●]  [Raspi-4 ●]  [Docker ○]          │   │
│  │  CPU: 15%       CPU: 45%     offline             │   │
│  └──────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

---

## 三、灵魂文件兼容性

Phase 1 的核心理念：**不重复造轮子，兼容现有 Agent 生态**。

各类 Agent 的灵魂文件结构：

**OpenClaw 完整文件结构**：

```
.openclaw/
├── AGENTS.md          # Agent 协作定义（多 Agent 场景下的角色分工）
├── BOOTSTRAP.md       # 启动引导指令（Agent 初始化时执行的流程）
├── HEARTBEAT.md       # 心跳任务定义（周期性自动执行的任务）
├── IDENTITY.md        # 身份定义（名称、角色、性格特征）
├── README.md          # 项目说明
├── SOUL.md            # 灵魂核心定义（系统提示词、行为准则）
├── TOOLS.md           # 工具/能力声明（可调用的工具和使用方式）
├── USER.md            # 用户画像（用户偏好、交互风格）
└── skills/            # 技能目录
    └── README.md
```

**文件与 SoulStore 数据模型映射**：

| OpenClaw 文件 | SoulStore 字段 | 说明 |
|---------------|---------------|------|
| `SOUL.md` | `soul` | 灵魂核心定义、行为准则、边界 |
| `IDENTITY.md` | `identity` | 名称、生物类型、性格、标志 emoji |
| `USER.md` | `user` | 用户画像、偏好、上下文 |
| `AGENTS.md` | `agents` | 工作区规范、会话流程、安全规则 |
| `BOOTSTRAP.md` | `bootstrap` | 首次启动引导流程（完成后清空） |
| `HEARTBEAT.md` | `heartbeat` | 周期性心跳任务清单 |
| `TOOLS.md` | `tools` | 本地工具配置、环境特定信息 |
| `MEMORY.md` | `memory` | 长期记忆（仅 Soul 有，模板无） |
| `skills/` | 独立 skills 表 | 具体技能实现（Phase 2 扩展） |

每个 SoulStore 字段直接存储对应 Markdown 文件的完整内容。适配器做的事情就是：**文件 ↔ 字段的一一映射读写**，无需格式转换。

**其他 Agent 文件结构**：

| Agent | 灵魂定义 | 记忆文件 | 技能定义 |
|-------|---------|---------|---------|
| Nanobot | `agent.yaml` | `memory/` | `tools/` |
| 通用 | `soul.json` | `memory.json` | `skills.json` |

SoulStore Core 内部统一使用 JSON 数据模型，通过 Soul-Agent 的适配层完成格式转换。导入导出流程：

```
导入: SOUL.md → soul 字段, IDENTITY.md → identity 字段, ... ──(API)──▶ Core 存储
导出: Core 存储 ──(API)──▶ soul 字段 → SOUL.md, identity 字段 → IDENTITY.md, ...
同步: 双向增量，基于版本号 + 各字段 checksum 判断变更方向
本质: Markdown 文件 ↔ 数据库字段的一一映射，无格式转换开销
```

---

## 四、用户与权限体系

### 4.1 组织架构模型

支持常见的企业组织架构，数据结构兼容钉钉通讯录，便于后续一键同步。

```
组织（Organization）
├── 技术部（Department）
│   ├── 后端组
│   │   ├── 张三（User, 角色: soul-admin）
│   │   └── 李四（User, 角色: soul-operator）
│   └── 前端组
│       └── 王五（User, 角色: soul-viewer）
├── 产品部
│   └── 赵六（User, 角色: soul-operator）
└── 管理层
    └── Damon（User, 角色: org-admin）
```

**组织层级**：
- **组织（Org）**：最顶层，对应一个公司/团队，拥有独立的数据隔离空间
- **部门（Department）**：树形结构，支持无限层级嵌套，兼容钉钉部门 ID 映射
- **用户（User）**：属于一个组织，可归属多个部门，拥有一个或多个角色

### 4.2 用户类型

| 类型 | 标识 | 说明 |
|------|------|------|
| **超级管理员** | `superadmin` | 系统内置，不可删除。拥有所有权限，管理所有组织 |
| **管理员** | `admin` | 组织级管理员，管理组织内用户、角色、部门 |
| **普通用户** | `normal` | 默认类型，权限由分配的角色决定 |
| **API 接入** | `service` | 服务账号，仅通过 API Key 接入（供 CI/CD、外部系统对接） |

### 4.3 内置角色与权限

采用 RBAC（基于角色的访问控制）模型：`用户 → 角色 → 权限`。

#### 权限定义

权限采用 `资源:操作` 格式，粒度清晰，便于扩展：

| 权限 | 说明 |
|------|------|
| `soul:create` | 创建灵魂 |
| `soul:read` | 查看灵魂（列表和详情） |
| `soul:update` | 编辑灵魂 |
| `soul:delete` | 删除灵魂 |
| `soul:sync` | 同步灵魂到壳 |
| `soul:export` | 导出灵魂 |
| `soul:import` | 导入灵魂 |
| `template:create` | 创建模板 |
| `template:read` | 查看模板 |
| `template:update` | 编辑模板 |
| `template:delete` | 删除模板 |
| `shell:register` | 注册壳 |
| `shell:read` | 查看壳信息 |
| `shell:delete` | 注销壳 |
| `shell:files` | 访问壳上的文件 |
| `shell:bind` | 将灵魂绑定/解绑壳 |
| `ecs:create` | 创建（录入）ECS 实例 |
| `ecs:read` | 查看 ECS 列表和详情 |
| `ecs:update` | 更新 ECS 信息 |
| `ecs:delete` | 删除 ECS 记录 |
| `ecs:exec` | 远程 SSH 执行命令（高权限） |
| `user:read` | 查看用户列表 |
| `user:create` | 创建用户 |
| `user:update` | 编辑用户 |
| `user:delete` | 删除/禁用用户 |
| `role:manage` | 管理角色和权限分配 |
| `org:manage` | 管理组织设置和部门结构 |
| `apikey:manage` | 管理 API Key |

#### 内置角色

| 角色 | 标识 | 权限范围 | 典型岗位 |
|------|------|---------|---------|
| **组织管理员** | `org-admin` | 全部权限 | CTO、技术负责人、IT 管理员 |
| **灵魂管理员** | `soul-admin` | soul:*、template:*、shell:*、user:read | 架构师、AI 平台负责人、高级开发 |
| **灵魂操作员** | `soul-operator` | soul:create/read/update/sync、template:read、shell:read/files/bind | 开发工程师、运维工程师 |
| **灵魂观察者** | `soul-viewer` | soul:read、template:read、shell:read | 产品经理、测试工程师、实习生 |
| **壳管理员** | `shell-admin` | shell:*、soul:read | 运维工程师、基础设施管理员 |
| **API 接入** | `api-service` | 按 API Key 创建时配置 | CI/CD 流水线、外部系统 |

管理员可创建**自定义角色**，从权限列表中自由组合。

### 4.4 数据隔离与可见性

```
┌─────────────────────────────────────────┐
│            系统层（superadmin）            │
│  可查看和管理所有组织                       │
├─────────────────────────────────────────┤
│  组织 A（数据完全隔离）  │  组织 B          │
│  ┌─────────────────┐   │  ┌───────────┐ │
│  │ 灵魂只属于组织 A │   │  │ 灵魂属于 B │ │
│  │ 壳只属于组织 A   │   │  │ 壳属于 B   │ │
│  │ 模板：           │   │  │            │ │
│  │  - 组织私有模板  │   │  │            │ │
│  │  - 系统公共模板  │   │  │            │ │
│  └─────────────────┘   │  └───────────┘ │
└─────────────────────────────────────────┘
```

- **组织间完全隔离**：不同组织的灵魂、壳、用户数据互不可见
- **部门内数据共享**：同一部门成员可见该部门管理的灵魂和壳
- **公共模板**：系统内置模板所有组织可见；组织可创建私有模板仅组织内可见
- **灵魂归属**：每个灵魂有 `owner_id`（创建者）和 `org_id`（所属组织）

### 4.5 认证方式

| 方式 | Phase | 适用场景 | 说明 |
|------|-------|---------|------|
| **账号密码 + JWT** | Phase 1 | Web UI、CLI 登录 | 用户名/邮箱 + 密码登录，返回 JWT access_token + refresh_token |
| **API Key** | Phase 1 | Soul-Agent 接入、API 调用 | 长期有效密钥，绑定角色权限，支持吊销 |
| **钉钉 OAuth 2.0** | Phase 2 | Web UI 扫码登录 | 钉钉授权登录，自动关联/创建用户 |
| **钉钉通讯录同步** | Phase 2 | 组织架构管理 | 从钉钉拉取部门和成员，双向同步变更 |

**Phase 1 认证流程**：

```
用户登录（Web UI / CLI）:
  POST /api/v1/auth/login { username, password }
  → 返回 { access_token (30min), refresh_token (7d) }
  → 后续请求携带 Authorization: Bearer <access_token>

Agent 接入:
  携带 X-API-Key: <api_key>
  → 服务端校验 Key 有效性和权限范围
```

### 4.6 钉钉集成设计（Phase 2 预留）

Phase 1 数据结构已完全兼容钉钉通讯录，Phase 2 对接只需实现 API 调用层。

**兼容点**：
- `Department.external_ids.dingtalk_dept_id` — 映射钉钉部门 ID
- `User.external_ids.dingtalk_user_id` — 映射钉钉用户 ID
- `Organization.external_ids.dingtalk_corp_id` — 映射钉钉企业 ID
- 部门树形结构与钉钉通讯录结构完全一致

**Phase 2 实现规划**：
- 钉钉扫码登录（OAuth 2.0 授权码模式）
- 钉钉通讯录全量/增量同步
- 钉钉事件回调（人员变动自动同步）
- 钉钉工作通知推送（灵魂状态变更通知）

---

## 五、同步协议（Phase 1 简化版）

Phase 1 采用**基于版本号的简单同步**，不实现完整 WAL 和三向合并。

### 同步流程

```
Soul-Agent                     SoulStore Core
    │                               │
    │  1. GET /sync/status           │
    │  { local_version: 40 }         │
    │──────────────────────────────▶│
    │                               │
    │  2. Response                   │
    │  { remote_version: 42,         │
    │    has_update: true }          │
    │◀──────────────────────────────│
    │                               │
    │  3. POST /sync/pull            │
    │  { from_version: 40 }          │
    │──────────────────────────────▶│
    │                               │
    │  4. Response: 增量变更          │
    │  { changes: [...],             │
    │    new_version: 42 }           │
    │◀──────────────────────────────│
    │                               │
    │  5. 应用变更到本地              │
    │                               │
    │  6. POST /sync/push            │
    │  { base_version: 42,           │
    │    changes: [...] }            │
    │──────────────────────────────▶│
    │                               │
    │  7. Response                   │
    │  { new_version: 43,            │
    │    status: "ok" }              │
    │◀──────────────────────────────│
```

### 冲突处理（Phase 1 策略）

- **时间戳优先**：同一字段冲突时，以最后修改时间为准
- **字段级合并**：不同字段的变更可以自动合并
- **冲突记录**：无法自动处理的冲突写入 `conflicts.log`，等待人工解决
- 暂不实现三向合并（Phase 2）

---

## 六、项目结构

```
soul-store/
├── docs/                          # 项目文档
│   ├── pmm/product-strategy-report-20260225.md
│   └── archives/plans/legacy-phase-1-platform-mvp-plan.md
│
├── soulstore-core/                # API Server（Python / FastAPI）
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                # FastAPI 入口
│   │   ├── config.py              # 配置管理
│   │   ├── api/                   # 路由和处理器
│   │   │   ├── __init__.py
│   │   │   ├── router.py
│   │   │   ├── auth_routes.py         # 登录/登出/token
│   │   │   ├── user_routes.py         # 用户管理
│   │   │   ├── org_routes.py          # 组织与部门管理
│   │   │   ├── role_routes.py         # 角色与权限管理
│   │   │   ├── soul_routes.py
│   │   │   ├── template_routes.py
│   │   │   ├── shell_routes.py
│   │   │   ├── file_proxy_routes.py   # 壳文件中继代理
│   │   │   ├── ecs_routes.py          # ECS 资源池 CRUD + SSH 执行
│   │   │   └── sync_routes.py
│   │   ├── models/                # 数据模型（SQLAlchemy）
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── organization.py
│   │   │   ├── department.py
│   │   │   ├── role.py
│   │   │   ├── soul.py
│   │   │   ├── template.py
│   │   │   ├── shell.py
│   │   │   ├── ecs.py                 # EcsInstance, EcsSshCredential
│   │   │   └── possession.py
│   │   ├── schemas/               # Pydantic 请求/响应模型
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── user.py
│   │   │   ├── org.py
│   │   │   ├── role.py
│   │   │   ├── soul.py
│   │   │   ├── template.py
│   │   │   ├── shell.py
│   │   │   └── ecs.py                # EcsCreate, EcsUpdate, EcsResponse, SshExec
│   │   ├── services/              # 业务逻辑层
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py
│   │   │   ├── user_service.py
│   │   │   ├── org_service.py
│   │   │   ├── role_service.py
│   │   │   ├── soul_service.py
│   │   │   ├── template_service.py
│   │   │   ├── shell_service.py
│   │   │   ├── ecs_service.py         # ECS CRUD 业务逻辑
│   │   │   ├── ssh_service.py         # SSH 连接测试与命令执行
│   │   │   └── sync_service.py
│   │   ├── db/                    # 数据库连接和迁移
│   │   │   ├── __init__.py
│   │   │   ├── database.py
│   │   │   └── migrations/        # Alembic 迁移
│   │   └── auth/                  # 认证与权限
│   │       ├── __init__.py
│   │       ├── jwt.py             # JWT 签发与验证
│   │       ├── apikey.py          # API Key 校验
│   │       ├── password.py        # 密码哈希（bcrypt）
│   │       ├── permissions.py     # 权限检查装饰器 / 依赖注入
│   │       └── deps.py            # FastAPI 认证依赖（get_current_user 等）
│   ├── seeds/                     # 内置预设模板数据
│   │   └── builtin_templates.json
│   ├── tests/                     # 测试
│   │   ├── test_soul_api.py
│   │   ├── test_template_api.py
│   │   └── test_shell_api.py
│   ├── pyproject.toml
│   └── alembic.ini
│
├── soul-agent/                    # 终端客户端（Python / Typer）
│   ├── soul_agent/
│   │   ├── __init__.py
│   │   ├── cli.py                 # Typer CLI 入口
│   │   ├── config.py              # 客户端配置
│   │   ├── auth/                  # 认证模块
│   │   │   ├── __init__.py
│   │   │   ├── login.py           # 登录逻辑（交互式凭证输入、token 获取）
│   │   │   └── token_store.py     # 本地 token 存储和刷新
│   │   ├── client/                # Core API 客户端
│   │   │   ├── __init__.py
│   │   │   └── api_client.py      # httpx 封装（自动附带 token）
│   │   ├── adapter/               # Agent 适配器
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # 抽象基类
│   │   │   ├── openclaw.py        # OpenClaw 适配
│   │   │   ├── nanobot.py         # Nanobot 适配
│   │   │   └── generic.py         # 通用适配
│   │   ├── cache/                 # 本地 SQLite 缓存
│   │   │   ├── __init__.py
│   │   │   └── local_cache.py
│   │   ├── sync/                  # 同步逻辑
│   │   │   ├── __init__.py
│   │   │   └── sync_engine.py
│   │   ├── fileserver/            # 壳文件服务
│   │   │   ├── __init__.py
│   │   │   ├── server.py          # uvicorn 轻量 HTTP 文件服务
│   │   │   ├── routes.py          # 文件操作路由
│   │   │   └── sandbox.py         # 路径沙箱和权限检查
│   │   └── watcher/               # 文件监听
│   │       ├── __init__.py
│   │       └── file_watcher.py    # watchfiles 封装
│   ├── tests/
│   │   ├── test_adapter.py
│   │   └── test_sync.py
│   └── pyproject.toml
│
├── soul-ui/                       # Web 管理界面（Vue 3）
│   ├── src/
│   │   ├── components/            # UI 组件
│   │   │   ├── layout/
│   │   │   │   ├── AppHeader.vue
│   │   │   │   ├── AppSidebar.vue
│   │   │   │   └── AppLayout.vue
│   │   │   ├── souls/
│   │   │   ├── templates/
│   │   │   ├── shells/
│   │   │   └── dashboard/
│   │   ├── views/                 # 页面视图
│   │   │   ├── DashboardView.vue
│   │   │   ├── SoulListView.vue
│   │   │   ├── SoulDetailView.vue
│   │   │   ├── SoulCreateView.vue
│   │   │   ├── TemplateListView.vue
│   │   │   ├── TemplateDetailView.vue
│   │   │   ├── TemplateEditView.vue
│   │   │   ├── ShellListView.vue
│   │   │   ├── ShellDetailView.vue
│   │   │   ├── ShellFilesView.vue
│   │   │   ├── LoginView.vue
│   │   │   ├── UserListView.vue
│   │   │   ├── OrgSettingsView.vue
│   │   │   ├── RoleListView.vue
│   │   │   └── ProfileView.vue
│   │   ├── stores/                # Pinia 状态管理
│   │   │   ├── auth.ts
│   │   │   ├── user.ts
│   │   │   ├── soul.ts
│   │   │   ├── template.ts
│   │   │   └── shell.ts
│   │   ├── api/                   # API 调用层
│   │   │   └── client.ts
│   │   ├── types/                 # TypeScript 类型
│   │   │   └── index.ts
│   │   ├── router/                # Vue Router
│   │   │   └── index.ts
│   │   ├── App.vue
│   │   └── main.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── tailwind.config.js
│
├── docker-compose.yml             # 本地开发环境
└── README.md
```

---

## 七、开发计划（8周）

### Week 1-2：基础搭建 + Core 核心

| 任务 | 产出 |
|------|------|
| 初始化 Python 项目（soulstore-core, soul-agent） | pyproject.toml, 项目骨架 |
| 初始化 Vue 3 项目（soul-ui） | package.json, Vite 配置 |
| PostgreSQL schema 设计和迁移 | SQL migration 文件 |
| 实现用户认证（JWT + API Key） | 登录/登出/token 刷新、API Key 管理 |
| 实现用户/组织/部门/角色 CRUD | 多用户管理、组织架构、RBAC 权限体系 |
| 内置角色和权限 seed 数据 | superadmin、org-admin、soul-admin 等内置角色 |
| 实现 Soul CRUD API | 灵魂的增删改查接口（含权限校验） |
| 实现模板中心 API | 模板 CRUD、从模板创建灵魂、灵魂保存为模板 |
| 内置预设模板 seed 数据 | 编程助手、写作助手、研究助手等预设模板 |
| 实现 Shell 注册 API | 壳的注册和查询接口 |
| docker-compose 开发环境 | 一键启动 Core + DB |

### Week 3-4：同步 + Agent

| 任务 | 产出 |
|------|------|
| 实现基于版本号的同步 API | pull/push/status 接口 |
| 实现 Soul-Agent 核心框架 | init/pull/push/sync 命令 |
| 实现 OpenClaw 适配器 | SOUL.md/IDENTITY.md/USER.md 等完整文件互转 |
| 实现通用适配器 | soul.json 格式支持 |
| 实现 Soul-Agent 壳文件服务 | REST File API + 沙箱权限 |
| 实现 Core 壳文件中继代理 | Core 代理转发文件请求到 Agent |
| 本地 SQLite 缓存层 | 离线缓存灵魂数据 |
| 文件系统监听 | 检测本地灵魂文件变更 |

### Week 5-6：UI + 集成

| 任务 | 产出 |
|------|------|
| 登录页 | 账号密码登录、预留钉钉入口 |
| 用户/组织/角色管理页面 | 用户列表、部门树、角色权限矩阵 |
| Dashboard 页面 | 总览面板（含模板统计卡片） |
| 灵魂列表/详情页面 | 灵魂管理 UI |
| 灵魂创建流程（选模板 → 个性化 → 创建） | 从模板创建灵魂的完整交互 |
| 模板列表/详情页面 | 模板卡片展示、分类筛选、详情预览 |
| 模板创建/编辑页面 | 自定义模板、从灵魂保存为模板 |
| 壳列表/详情页面 | 壳管理 UI |
| 壳文件管理器页面 | 目录树浏览、文件预览、上传下载 |
| 灵魂导入/导出功能 | UI + API 完整链路 |
| 绑定管理（寄生） | 灵魂绑定壳的操作 |
| API 对接调试 | 前后端联调 |

### Week 7-8：测试 + 优化

| 任务 | 产出 |
|------|------|
| 端到端测试 | 核心场景自动化测试 |
| 灵魂在2台设备间同步验证 | 手动迁移场景跑通 |
| 性能基准测试 | 同步延迟、API 响应时间 |
| Bug 修复和代码优化 | 稳定可用版本 |
| 编写使用文档和 README | 快速上手指南 |
| MVP v0.1 打包发布 | Docker 镜像 + PyPI 包 |

---

## 八、MVP 验收标准

Phase 1 完成时需要通过以下场景验证：

### 场景 1：模板管理和从模板创建灵魂
- [ ] 系统启动后自动加载内置预设模板（编程助手、写作助手等）
- [ ] 在 Soul-UI 模板列表页看到所有可用模板（卡片式展示）
- [ ] 通过 UI 创建自定义模板并保存
- [ ] 点击"创建灵魂"→ 选择一个模板 → 填写名称等个性化信息 → 成功创建灵魂
- [ ] 新创建的灵魂自动继承模板的 personality、skills、initial_memory
- [ ] 灵魂详情中显示其来源模板
- [ ] 将一个已有灵魂保存为新模板

### 场景 2：灵魂管理
- [ ] 通过 API 创建一个灵魂（包含 identity, memory, personality, skills）
- [ ] 在 Soul-UI 上查看灵魂详情
- [ ] 通过 UI 编辑灵魂信息并保存
- [ ] 灵魂版本号自动递增

### 场景 3：ECS 资源管理与壳注册
- [ ] 在 Soul-UI ECS 列表页手动录入一台阿里云 ECS 实例（含 SSH 配置）
- [ ] 测试 SSH 连接成功，返回服务器基本信息
- [ ] 通过远程命令执行安装 soul-agent 到 ECS 上
- [ ] 通过远程命令执行 `soul-agent login && soul-agent init` 将 ECS 注册为壳
- [ ] ECS 详情页显示已注册为壳，可跳转壳详情
- [ ] Soul-UI 壳列表看到 ECS 注册的壳在线
- [ ] Soul-Agent 在 Mac 上启动并自动注册为壳（非 ECS 方式）
- [ ] Soul-UI 上看到多个壳的在线状态

### 场景 4：壳文件远程管理
- [ ] Soul-Agent 启动后文件服务自动运行，注册 file_service 端点到 Core
- [ ] 在 Soul-UI 壳详情页打开文件管理器，看到壳上的授权目录树
- [ ] 远程浏览目录、查看文件内容（文本文件在线预览）
- [ ] 远程上传文件到壳的指定目录
- [ ] 远程删除壳上的文件
- [ ] 通过 Core 中继模式访问壳文件（模拟无法直连的场景）

### 场景 5：灵魂同步
- [ ] 在设备 A 上通过 Soul-Agent 拉取灵魂
- [ ] 灵魂数据自动转换为 OpenClaw 格式（SOUL.md, IDENTITY.md, USER.md 等）
- [ ] 修改 OpenClaw 的 SOUL.md 或 IDENTITY.md
- [ ] Soul-Agent 检测变更并同步到 Core
- [ ] 在设备 B 上通过 Soul-Agent 拉取到最新灵魂数据

### 场景 6：灵魂导入导出
- [ ] 从已有 OpenClaw 配置目录导入灵魂到 Core
- [ ] 将 Core 中的灵魂导出为 JSON 文件
- [ ] 将 JSON 文件导入到另一个 Core 实例

### 场景 7：用户注册与登录
- [ ] 系统首次启动自动创建超级管理员账号
- [ ] 超级管理员创建组织、添加部门结构
- [ ] 管理员创建普通用户并分配角色（如 soul-operator）
- [ ] 普通用户通过账号密码登录 Web UI，获取 JWT
- [ ] Soul-Agent 通过 `soul-agent login` 命令登录
- [ ] 登录页预留钉钉扫码登录按钮（Phase 1 展示但不可用）

### 场景 8：权限控制
- [ ] soul-viewer 角色用户只能查看灵魂列表和详情，无法编辑/删除
- [ ] soul-operator 角色用户可以创建灵魂、同步灵魂、访问壳文件
- [ ] soul-admin 角色用户可以管理灵魂、模板、壳，但不能管理用户
- [ ] org-admin 角色用户可以管理组织内所有资源和用户
- [ ] 不同组织的数据完全隔离，互不可见
- [ ] 自定义角色：创建一个角色仅授予 `soul:read` + `shell:files` 权限并验证

---

## 九、非目标（Phase 1 不做）

以下功能在 Phase 1 明确不实现，留给后续版本：

- ❌ 自动壳发现（mDNS + 注册中心） → Phase 2
- ❌ 实时热迁移（灵魂状态热迁移 < 1秒） → Phase 2
- ❌ 多活并行（一个灵魂同时控制多个壳） → Phase 2
- ❌ 三向合并冲突处理 → Phase 2
- ❌ gRPC 通信协议 → Phase 2
- ❌ 能力市场 → Phase 3
- ❌ 灵魂加密端到端 → Phase 2
- ❌ 钉钉 OAuth 扫码登录 → Phase 2
- ❌ 钉钉通讯录自动同步（部门/成员双向同步） → Phase 2
- ❌ 钉钉工作通知推送 → Phase 2+
- ❌ 监控告警（Prometheus） → Phase 3
- ❌ 云资源自动编排（Core 调用阿里云 SDK 自动创建/销毁 ECS） → Phase 2（Phase 1 仅支持手动录入 ECS + SSH 远程管理）
- ❌ WebSocket 实时对话（客户端通过 ws 直连壳上 Agent 对话） → Phase 2
- ❌ 桌面端客户端（Electron/Tauri，集成对话 + 文件管理） → Phase 2
- ❌ 移动端 App（iOS/Android） → Phase 2+
- ❌ WebDAV 壳文件挂载（桌面端挂载为本地磁盘） → Phase 2
- ❌ SFTP 壳文件访问（大文件传输/脚本自动化） → Phase 2+

---

## 十、风险与应对

| 风险 | 概率 | 应对策略 |
|------|------|---------|
| Agent 格式兼容复杂度超预期 | 中 | Phase 1 只做 OpenClaw + 通用适配，其他延后 |
| 同步冲突处理棘手 | 中 | Phase 1 采用简单的时间戳优先策略 |
| 前端开发拖慢进度 | 中 | UI 优先只读展示，复杂交互放 Phase 2 |
| 跨平台兼容性问题 | 低 | Python 天然跨平台，pip install 统一分发 |
| 权限体系过度设计 | 中 | Phase 1 只实现核心 RBAC，审计日志/字段级权限等高级功能延后 |
| 钉钉 API 变更 | 低 | 仅预留 external_ids 映射字段，不依赖钉钉 SDK |

---

## 十一、技术决策记录

### ADR-001: 后端和客户端使用 Python

**决策**: SoulStore Core 和 Soul-Agent 均使用 Python 开发
**理由**:
- AI 领域 Python 是主流语言，与 Agent 生态（OpenClaw、Nanobot 等）天然亲和
- FastAPI 提供异步高性能 + 自动 OpenAPI 文档，开发效率极高
- Typer（CLI）和 httpx（HTTP 客户端）等库成熟好用
- 团队熟悉度高，MVP 阶段优先开发效率
**权衡**: 相比 Go，Python 在部署分发上略重（需要 Python 环境），通过 Docker 镜像和 PyPI 缓解

### ADR-002: 前端使用 Vue 3

**决策**: Soul-UI 使用 Vue 3 + TypeScript
**理由**:
- 组合式 API（Composition API）代码组织清晰
- Naive UI 提供丰富的 Vue 3 原生组件
- Pinia 状态管理轻量直观
- Vite 由 Vue 团队出品，开发体验最优
- 中文社区活跃，文档友好

### ADR-003: Phase 1 使用 REST 而非 gRPC

**决策**: Phase 1 API 通信使用 REST/JSON
**理由**: 降低前端对接复杂度；便于调试和测试；MVP 阶段性能非瓶颈
**后续**: Phase 2 引入 gRPC 用于 Agent ↔ Core 的高频同步通信

### ADR-004: 适配器模式对接不同 Agent

**决策**: Soul-Agent 通过 Adapter 抽象基类适配不同终端 Agent
**理由**: Agent 生态碎片化，需要统一抽象层；便于社区贡献新适配器
**约束**: 每个适配器需要继承 `AgentAdapter` 基类并实现 6 个抽象方法

### ADR-005: 壳文件远程访问使用 REST + Core 中继

**决策**: Phase 1 Soul-Agent 暴露 REST File API，Core 提供中继代理
**理由**:
- REST 是最通用的协议，Web/桌面/移动端均可直接对接，无需额外客户端库
- Core 中继解决 NAT 穿透问题，客户端无需知道壳的内网地址
- 沙箱机制（root_paths 白名单 + 路径遍历防护）保障安全
- 实现成本低，复用 FastAPI 框架即可

**备选方案对比**:

| 协议 | 优势 | 劣势 | 结论 |
|------|------|------|------|
| REST File API | 通用、简单、所有客户端兼容 | 大文件传输效率一般 | Phase 1 采用 |
| WebDAV | 桌面端可挂载为本地磁盘 | 移动端支持弱、实现复杂度高 | Phase 2 叠加 |
| SFTP | 成熟安全、大文件友好 | 需 SSH 基础设施、移动端差 | Phase 2+ 可选 |
| WebSocket 流 | 实时、双向 | 文件操作语义不匹配 | 不采用 |

**后续**: Phase 2 叠加 WebDAV 支持桌面端挂载；Phase 2+ 考虑 SFTP 用于大文件和脚本自动化场景

### ADR-006: RBAC 权限模型与钉钉兼容设计

**决策**: Phase 1 实现完整的 RBAC 权限体系，组织架构数据结构兼容钉钉通讯录
**理由**:
- 企业用户需要多用户协作和权限隔离，这是 B 端产品的基础能力
- 钉钉在国内企业中渗透率高，兼容其通讯录结构可大幅降低 Phase 2 对接成本
- RBAC 模型成熟简洁，`资源:操作` 格式权限粒度适中
- 内置角色覆盖常见岗位需求，自定义角色满足灵活配置

**关键设计**:
- 组织间数据完全隔离（多租户）
- Department 树形结构 + `external_ids` 预留第三方 ID 映射
- 内置 6 个角色覆盖管理员 → 观察者的权限梯度
- Phase 1 账号密码 + JWT，Phase 2 叠加钉钉 OAuth 无需改动数据模型

### ADR-007: 单仓库多模块结构

**决策**: soulstore-core、soul-agent、soul-ui 放在同一个仓库
**理由**: Phase 1 团队小，统一管理更高效；共享类型定义和文档
**后续**: 如果团队扩大，可拆分为独立仓库

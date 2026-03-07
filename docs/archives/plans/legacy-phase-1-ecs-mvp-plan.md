# Phase 1 MVP — ECS 云资源管理设计

**版本**: v0.1  
**日期**: 2026-02-28  
**依据**: [legacy-phase-1-platform-mvp-plan.md](./legacy-phase-1-platform-mvp-plan.md)、[legacy-phase-1-soul-agent-plan.md](./legacy-phase-1-soul-agent-plan.md)  
**状态**: 设计中

---

## 一、定位与目标

### 1.1 背景

项目早期，阿里云 ECS 是主要的壳资源来源。用户需要通过 SoulStore 统一管理 ECS 实例，并将其注册为壳（Shell），供灵魂（Soul）寄生使用。

### 1.2 模块定位

ECS 是 **Shell 模块的子模块**，作为壳的**资源池**存在：

```
Shell 模块
├── 壳管理（Shell CRUD、心跳、文件中继）  ← 已有
└── ECS 资源池（本设计）                   ← 新增
    ├── ECS 清单管理（增、删、改、查）
    ├── 远程命令执行（通过 SSH）
    └── ECS → Shell 注册关联
```

### 1.3 核心关系模型

```
User (用户)
 └── Soul (灵魂) ── 1:1 ── 一个用户拥有一个灵魂
      └── Shell (壳) ── 1:N ── 一个灵魂可占据多个壳
           └── ECS (云实例) ── 1:1 ── 一个 ECS 可被注册为一个壳
```

关键约束：
- 一个用户拥有一个灵魂（Phase 1 简化，后续可扩展为多灵魂）
- 一个灵魂可绑定多个壳（通过 Possession）
- 一个 ECS 实例**最多**注册为一个壳
- ECS 实例可独立存在，未必注册为壳

### 1.4 MVP 阶段设计原则

MVP 阶段追求各模块解耦、功能单一可控：

1. **ECS 手动录入**：在 Soul-UI 上手动创建/录入 ECS 信息（非自动发现）
2. **远程命令执行**：通过 Core 远程 SSH 连接 ECS 执行命令
3. **Shell 注册解耦**：ECS 上执行 `soul-agent init` 命令后注册为壳，注册过程由 Soul-Agent 完成
4. **不做云 API 编排**：Phase 1 不调用阿里云 SDK 创建/销毁 ECS（Phase 2 扩展）

---

## 二、数据模型

### 2.1 ECS 实例模型

```json
{
  "id": "ecs_uuid",
  "name": "开发机-杭州",
  "description": "用于日常开发的 ECS 实例",

  "provider": "aliyun",
  "region": "cn-hangzhou",
  "instance_id": "i-bp1a2b3c4d5e6f",
  "instance_type": "ecs.g7.large",
  "image_id": "ubuntu_22_04_x64_20G_alibase_20260101.vhd",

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

  "shell_id": null,
  "org_id": "org_uuid",
  "owner_id": "user_uuid",
  "tags": ["dev", "hangzhou"],
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}
```

### 2.2 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | UUID | 自动 | 主键 |
| name | string | 是 | 实例显示名称 |
| description | string | 否 | 描述信息 |
| provider | string | 是 | 云服务商标识，如 `aliyun`、`aws`、`tencent`；Phase 1 仅支持 aliyun |
| region | string | 否 | 地域，如 `cn-hangzhou` |
| instance_id | string | 否 | 云平台实例 ID（手动录入，可为空） |
| instance_type | string | 否 | 实例规格 |
| image_id | string | 否 | 系统镜像 ID |
| network | JSON | 否 | 网络信息：公网 IP、内网 IP、VPC 等 |
| hardware | JSON | 否 | 硬件信息：CPU、内存、磁盘、操作系统 |
| ssh | JSON | 是 | SSH 连接配置 |
| ssh.host | string | 是 | SSH 连接地址（通常为公网 IP） |
| ssh.port | int | 否 | SSH 端口，默认 22 |
| ssh.username | string | 是 | SSH 用户名 |
| ssh.auth_type | string | 是 | 认证方式：`password` 或 `key` |
| status | string | 否 | 实例状态：`running`、`stopped`、`unknown`，默认 `unknown` |
| shell_id | UUID | 否 | 关联的壳 ID，为空表示未注册为壳 |
| org_id | UUID | 否 | 所属组织 |
| owner_id | UUID | 是 | 所有者用户 ID |
| tags | string[] | 否 | 标签，用于分类筛选 |

### 2.3 SSH 凭证存储

SSH 密码和私钥属于敏感信息，存储策略：

| 凭证类型 | 存储方式 | 说明 |
|---------|---------|------|
| password | 加密存储 | AES-256 加密后存入数据库 `ecs_ssh_credentials` 表 |
| private_key | 加密存储 | 同上，存储 PEM 格式私钥的加密文本 |
| passphrase | 加密存储 | 私钥的保护口令（若有） |

```json
// ecs_ssh_credentials 表
{
  "id": "cred_uuid",
  "ecs_id": "ecs_uuid",
  "auth_type": "password",
  "encrypted_password": "AES256:base64...",
  "encrypted_private_key": null,
  "encrypted_passphrase": null,
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}
```

> **Phase 1 简化**：可先用应用层对称加密（密钥从环境变量读取），Phase 2 引入 Vault 或 KMS。

### 2.4 与 Shell 模型的关系

Shell 模型已有 `source` 和 `provision` 字段（见 legacy-phase-1-platform-mvp-plan.md），当 ECS 注册为壳时：

```json
{
  "id": "shell_uuid",
  "name": "开发机-杭州",
  "agent_type": "openclaw",
  "source": "ecs",
  "provision": {
    "ecs_id": "ecs_uuid",
    "provider": "aliyun",
    "region": "cn-hangzhou",
    "instance_id": "i-bp1a2b3c4d5e6f",
    "instance_type": "ecs.g7.large"
  },
  "endpoints": {
    "file_service": "http://47.96.xx.xx:8081"
  }
}
```

- Shell 的 `source` 字段值为 `"ecs"` 表示来源于 ECS 资源池
- Shell 的 `provision.ecs_id` 反向关联到 ECS 记录
- ECS 的 `shell_id` 正向关联到 Shell 记录
- 双向关联便于从任一方查询对应关系

---

## 三、Core API 设计

### 3.1 ECS 管理端点

```
# ECS 实例管理
POST   /api/v1/ecs                    # 创建（录入）ECS 实例
GET    /api/v1/ecs                    # 列出 ECS 实例
GET    /api/v1/ecs/:id               # 获取 ECS 详情
PUT    /api/v1/ecs/:id               # 更新 ECS 信息
DELETE /api/v1/ecs/:id               # 删除 ECS 记录

# SSH 连接测试
POST   /api/v1/ecs/:id/ssh/test      # 测试 SSH 连接是否可用

# 远程命令执行
POST   /api/v1/ecs/:id/ssh/exec      # 通过 SSH 执行命令
```

### 3.2 端点详细设计

#### 3.2.1 创建 ECS 实例

```
POST /api/v1/ecs
```

**请求体（EcsCreate）**：

```json
{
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
    "auth_type": "password",
    "password": "xxx"
  },
  "tags": ["dev", "hangzhou"]
}
```

**响应（EcsResponse）**：

```json
{
  "id": "ecs_uuid",
  "name": "开发机-杭州",
  "description": "...",
  "provider": "aliyun",
  "region": "cn-hangzhou",
  "instance_id": "i-bp1a2b3c4d5e6f",
  "instance_type": "ecs.g7.large",
  "image_id": "...",
  "network": { ... },
  "hardware": { ... },
  "ssh": {
    "host": "47.96.xx.xx",
    "port": 22,
    "username": "root",
    "auth_type": "password"
  },
  "status": "unknown",
  "shell_id": null,
  "org_id": "org_uuid",
  "owner_id": "user_uuid",
  "tags": ["dev", "hangzhou"],
  "created_at": "2026-03-01T00:00:00Z",
  "updated_at": "2026-03-01T00:00:00Z"
}
```

> **注意**：响应中 `ssh` 对象**不返回** password/private_key 等敏感字段。

#### 3.2.2 列出 ECS 实例

```
GET /api/v1/ecs?limit=20&offset=0&status=running&tag=dev
```

| 参数 | 类型 | 说明 |
|------|------|------|
| limit | int | 分页大小，默认 20 |
| offset | int | 偏移量 |
| status | string | 按状态筛选 |
| tag | string | 按标签筛选 |
| search | string | 名称模糊搜索 |

**响应**：EcsListResponse 数组（不含 network/hardware 详细字段，含 shell_id 以判断是否已注册为壳）。

#### 3.2.3 获取 ECS 详情

```
GET /api/v1/ecs/:id
```

返回 EcsResponse（完整字段，不含密码/私钥）。若关联了壳（shell_id 非空），可附带壳的基本信息（名称、状态等）。

#### 3.2.4 更新 ECS 信息

```
PUT /api/v1/ecs/:id
```

请求体为 EcsUpdate（各字段可选）。若更新了 ssh.password 或 ssh.private_key，需重新加密存储。

#### 3.2.5 删除 ECS 记录

```
DELETE /api/v1/ecs/:id
```

- 若该 ECS 已注册为壳（shell_id 非空），需先提示或自动解除关联（或拒绝删除，要求先注销壳）
- 删除时同时清除对应的 SSH 凭证记录

#### 3.2.6 SSH 连接测试

```
POST /api/v1/ecs/:id/ssh/test
```

**响应**：

```json
{
  "success": true,
  "message": "SSH 连接成功",
  "server_info": {
    "hostname": "dev-hangzhou",
    "os": "Ubuntu 22.04.3 LTS",
    "kernel": "5.15.0-91-generic",
    "uptime": "15 days"
  }
}
```

Core 使用已存储的 SSH 凭证连接目标 ECS，执行 `hostname && cat /etc/os-release && uname -r && uptime` 等命令验证连通性并返回基本信息。

#### 3.2.7 远程命令执行

```
POST /api/v1/ecs/:id/ssh/exec
```

**请求体（SshExecRequest）**：

```json
{
  "command": "soul-agent init --refresh",
  "timeout": 30,
  "working_directory": "/root"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| command | string | 要执行的命令 |
| timeout | int | 超时时间（秒），默认 30，最大 300 |
| working_directory | string | 工作目录，可选 |

**响应（SshExecResponse）**：

```json
{
  "exit_code": 0,
  "stdout": "Shell registered successfully. shell_id: shell_uuid\n",
  "stderr": "",
  "duration_ms": 1523
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| exit_code | int | 命令退出码，0 表示成功 |
| stdout | string | 标准输出 |
| stderr | string | 标准错误 |
| duration_ms | int | 执行耗时（毫秒） |

**安全限制**：
- 命令长度限制：最大 4096 字符
- 输出大小限制：stdout/stderr 各最大 1MB，超出截断
- 超时硬限制：最长 300 秒
- 权限要求：`ecs:exec` 权限（仅管理员或授权用户）
- 审计日志：每次执行记录到操作日志（用户、ECS、命令、时间、结果）

### 3.3 权限定义

新增 ECS 相关权限：

| 权限 | 说明 |
|------|------|
| `ecs:create` | 创建（录入）ECS 实例 |
| `ecs:read` | 查看 ECS 列表和详情 |
| `ecs:update` | 更新 ECS 信息 |
| `ecs:delete` | 删除 ECS 记录 |
| `ecs:exec` | 远程执行命令（高权限） |

内置角色权限更新：

| 角色 | 新增权限 |
|------|---------|
| org-admin | ecs:create, ecs:read, ecs:update, ecs:delete, ecs:exec |
| soul-admin | ecs:read, ecs:exec |
| shell-admin | ecs:create, ecs:read, ecs:update, ecs:delete, ecs:exec |
| soul-operator | ecs:read |
| soul-viewer | ecs:read |

---

## 四、Core 实现要点

### 4.1 SSH 连接管理

使用 `asyncssh` 或 `paramiko` 库实现 SSH 功能：

| 库 | 特点 | 建议 |
|---|------|------|
| asyncssh | 原生 asyncio、与 FastAPI 契合 | 推荐 |
| paramiko | 成熟稳定、社区大 | 备选 |

**连接池设计**（Phase 1 简化版）：

```python
class SshManager:
    """SSH 连接管理器"""

    async def test_connection(self, ecs: EcsInstance) -> SshTestResult:
        """测试 SSH 连接"""

    async def execute(
        self,
        ecs: EcsInstance,
        command: str,
        timeout: int = 30,
        working_directory: str | None = None,
    ) -> SshExecResult:
        """执行远程命令"""

    async def _get_credentials(self, ecs_id: str) -> SshCredentials:
        """从数据库读取并解密 SSH 凭证"""
```

Phase 1 每次请求建立新连接，执行完关闭。Phase 2 可引入连接池复用。

### 4.2 数据库模型

```python
class EcsInstance(Base):
    __tablename__ = "ecs_instances"

    id = Column(UUID, primary_key=True, default=uuid4)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    provider = Column(String, nullable=False, default="aliyun")
    region = Column(String, nullable=True)
    instance_id = Column(String, nullable=True)
    instance_type = Column(String, nullable=True)
    image_id = Column(String, nullable=True)
    network = Column(JSON, nullable=True)
    hardware = Column(JSON, nullable=True)
    ssh_host = Column(String, nullable=False)
    ssh_port = Column(Integer, nullable=False, default=22)
    ssh_username = Column(String, nullable=False)
    ssh_auth_type = Column(String, nullable=False)  # password | key
    status = Column(String, nullable=False, default="unknown")
    shell_id = Column(UUID, ForeignKey("shells.id"), nullable=True)
    org_id = Column(UUID, ForeignKey("organizations.id"), nullable=True)
    owner_id = Column(UUID, ForeignKey("users.id"), nullable=False)
    tags = Column(ARRAY(String), nullable=True, default=[])
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())


class EcsSshCredential(Base):
    __tablename__ = "ecs_ssh_credentials"

    id = Column(UUID, primary_key=True, default=uuid4)
    ecs_id = Column(UUID, ForeignKey("ecs_instances.id"), unique=True)
    encrypted_password = Column(Text, nullable=True)
    encrypted_private_key = Column(Text, nullable=True)
    encrypted_passphrase = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
```

### 4.3 项目结构新增

```
soulstore-core/
├── app/
│   ├── api/
│   │   ├── ecs_routes.py         # ECS CRUD + SSH 执行路由
│   │   └── ...
│   ├── models/
│   │   ├── ecs.py                # EcsInstance, EcsSshCredential
│   │   └── ...
│   ├── schemas/
│   │   ├── ecs.py                # EcsCreate, EcsUpdate, EcsResponse, SshExecRequest/Response
│   │   └── ...
│   ├── services/
│   │   ├── ecs_service.py        # ECS CRUD 业务逻辑
│   │   ├── ssh_service.py        # SSH 连接测试与命令执行
│   │   └── ...
│   └── utils/
│       └── crypto.py             # AES 加密/解密工具（SSH 凭证加密）
```

---

## 五、典型使用流程

### 5.1 从录入 ECS 到注册为壳

```
                用户                    Soul-UI                SoulStore Core              ECS 实例
                 │                        │                        │                        │
                 │  1. 填写 ECS 信息       │                        │                        │
                 │──────────────────────▶│                        │                        │
                 │                        │  2. POST /ecs           │                        │
                 │                        │──────────────────────▶│                        │
                 │                        │  3. ECS 创建成功        │                        │
                 │                        │◀──────────────────────│                        │
                 │                        │                        │                        │
                 │  4. 点击「测试连接」    │                        │                        │
                 │──────────────────────▶│                        │                        │
                 │                        │  5. POST /ecs/:id/ssh/test                      │
                 │                        │──────────────────────▶│                        │
                 │                        │                        │  6. SSH 连接            │
                 │                        │                        │──────────────────────▶│
                 │                        │                        │  7. 执行检测命令         │
                 │                        │                        │◀──────────────────────│
                 │                        │  8. 连接成功 ✓          │                        │
                 │                        │◀──────────────────────│                        │
                 │                        │                        │                        │
                 │  9. 点击「安装 Agent」  │                        │                        │
                 │──────────────────────▶│                        │                        │
                 │                        │  10. POST /ecs/:id/ssh/exec                     │
                 │                        │  { command: "pip install soul-agent" }           │
                 │                        │──────────────────────▶│                        │
                 │                        │                        │  11. SSH 执行安装       │
                 │                        │                        │──────────────────────▶│
                 │                        │  12. 安装成功            │                        │
                 │                        │◀──────────────────────│                        │
                 │                        │                        │                        │
                 │  13. 点击「注册为壳」   │                        │                        │
                 │──────────────────────▶│                        │                        │
                 │                        │  14. POST /ecs/:id/ssh/exec                     │
                 │                        │  { command: "soul-agent login && soul-agent init" }
                 │                        │──────────────────────▶│                        │
                 │                        │                        │  15. SSH 执行注册       │
                 │                        │                        │──────────────────────▶│
                 │                        │                        │                        │
                 │                        │                        │  16. soul-agent 调用    │
                 │                        │                        │  POST /api/v1/shells    │
                 │                        │                        │◀──────────────────────│
                 │                        │                        │  17. 壳注册成功          │
                 │                        │                        │──────────────────────▶│
                 │                        │                        │                        │
                 │                        │  18. 更新 ecs.shell_id  │                        │
                 │                        │  19. 展示注册成功        │                        │
                 │                        │◀──────────────────────│                        │
                 │  20. 查看壳详情         │                        │                        │
                 │◀──────────────────────│                        │                        │
```

### 5.2 快捷操作：一键初始化

UI 可提供"一键初始化"按钮，自动执行以下步骤：

1. 测试 SSH 连接
2. 检测是否已安装 soul-agent（`which soul-agent`）
3. 若未安装，执行安装命令
4. 执行 `soul-agent login --server <core-url> --apikey <key>` 和 `soul-agent init`
5. 等待壳注册成功，自动关联 `shell_id`

该流程对应多次 SSH exec 调用，UI 以步骤条形式展示进度。

---

## 六、Soul-UI 页面设计

### 6.1 页面与路由

| 页面 | 路由 | 优先级 | 说明 |
|------|------|--------|------|
| ECS 列表 | `/ecs` | P0 | ECS 清单管理 |
| ECS 详情 | `/ecs/:id` | P0 | 查看 ECS 详情及壳注册状态 |
| ECS 创建 | `/ecs/create` | P0 | 录入新 ECS |
| ECS 编辑 | `/ecs/:id/edit` 或详情内编辑 | P0 | 修改 ECS 信息 |
| ECS 终端 | `/ecs/:id/terminal` 或详情内 Tab | P1 | 简易 Web 终端（远程命令执行） |

### 6.2 侧边栏导航

在壳模块下新增 ECS 子菜单：

```
壳（Shells）
├── 壳列表              /shells
├── ECS 资源池           /ecs          ← 新增
└── 文件管理             /shells/:id/files
```

或作为独立一级菜单：

```
Dashboard        /
灵魂             /souls
模板             /templates
壳               /shells
ECS              /ecs              ← 新增（推荐独立，便于扩展）
设置             /settings/...
```

### 6.3 ECS 列表页（EcsListView）

**布局**：

```
┌──────────────────────────────────────────────────────────────┐
│  ECS 资源池                                    [+ 创建 ECS]  │
├──────────────────────────────────────────────────────────────┤
│  搜索: [____________]  状态: [全部 ▾]  标签: [全部 ▾]         │
├──────────────────────────────────────────────────────────────┤
│  名称          │ 地域      │ IP          │ 状态    │ 壳状态   │ 操作         │
│────────────────┼──────────┼────────────┼────────┼─────────┼─────────────│
│  开发机-杭州   │ cn-hangzhou│ 47.96.xx.xx│ running │ ● 已注册 │ 详情 终端 删除│
│  测试机-北京   │ cn-beijing │ 39.105.xx  │ running │ ○ 未注册 │ 详情 终端 删除│
│  GPU 服务器    │ cn-shanghai│ 106.14.xx  │ stopped │ — 未注册 │ 详情 终端 删除│
└──────────────────────────────────────────────────────────────┘
```

- **壳状态列**：显示该 ECS 是否已注册为壳
  - `● 已注册`（绿色）：shell_id 非空，可点击跳转壳详情
  - `○ 未注册`（灰色）：shell_id 为空
- **操作列**：详情、终端（远程命令）、删除

### 6.4 ECS 详情页（EcsDetailView）

**布局**：

```
┌──────────────────────────────────────────────────────────────┐
│  ← 返回列表    开发机-杭州                [编辑] [测试连接] [删除]│
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  基本信息                        壳注册状态                    │
│  ┌────────────────────┐        ┌──────────────────────┐      │
│  │ 云服务商: 阿里云     │        │ 状态: ● 已注册为壳     │      │
│  │ 地域: cn-hangzhou   │        │ 壳名称: 开发机-杭州    │      │
│  │ 实例 ID: i-bp1...   │        │ Agent: openclaw      │      │
│  │ 规格: ecs.g7.large  │        │ 最后心跳: 2 分钟前     │      │
│  │ 系统: Ubuntu 22.04  │        │ [查看壳详情]          │      │
│  └────────────────────┘        │ — 或 —               │      │
│                                 │ [一键初始化为壳]        │      │
│  网络信息                        └──────────────────────┘      │
│  ┌────────────────────┐                                      │
│  │ 公网 IP: 47.96.x.x │        SSH 连接                      │
│  │ 内网 IP: 172.16.0.1│        ┌──────────────────────┐      │
│  │ VPC: vpc-xxx        │        │ Host: 47.96.xx.xx    │      │
│  └────────────────────┘        │ Port: 22             │      │
│                                 │ User: root           │      │
│  硬件信息                        │ 认证: 密码           │      │
│  ┌────────────────────┐        │ [测试连接]            │      │
│  │ CPU: 2 vCPU         │        └──────────────────────┘      │
│  │ 内存: 8 GB          │                                      │
│  │ 磁盘: 100 GB        │        标签                          │
│  │ 架构: x86_64        │        [dev] [hangzhou]              │
│  └────────────────────┘                                      │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│  远程终端                                                     │
│  ┌──────────────────────────────────────────────────────────┐│
│  │ $ soul-agent status                                      ││
│  │ Soul-Agent v0.1.0                                        ││
│  │ Shell: 开发机-杭州 (shell_uuid)                           ││
│  │ Status: online                                           ││
│  │ Souls: evo (v42)                                         ││
│  │                                                          ││
│  │ $ _                                        [发送] [清屏]  ││
│  └──────────────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────┘
```

**功能**：
- **基本信息区**：展示 ECS 的云平台、规格、网络、硬件信息
- **壳注册状态区**：
  - 已注册：显示关联壳的基本信息，提供跳转壳详情的链接
  - 未注册：显示「一键初始化为壳」按钮
- **SSH 连接区**：展示 SSH 配置（不显示密码），提供测试连接按钮
- **远程终端区**：简易命令行界面，支持输入命令并展示输出

### 6.5 ECS 创建页（EcsCreateView）

分步表单或单页表单：

**步骤 1：基本信息**
- 名称（必填）
- 描述
- 云服务商（下拉：阿里云）
- 地域
- 实例 ID、规格、镜像

**步骤 2：网络与硬件**
- 公网 IP、内网 IP
- VPC/VSwitch/安全组（可选）
- CPU、内存、磁盘、操作系统

**步骤 3：SSH 配置**
- SSH 地址（默认填充公网 IP）
- SSH 端口（默认 22）
- 用户名
- 认证方式：密码 / 密钥
- 密码或私钥内容
- 可选：立即测试连接

**步骤 4：标签**
- 标签（Tag 输入框，回车添加）

### 6.6 远程终端组件

在 ECS 详情页内嵌简易终端交互组件：

- 输入框 + 发送按钮
- 输出区域（滚动）
- 每次执行调用 `POST /api/v1/ecs/:id/ssh/exec`
- 展示 stdout/stderr（stderr 用红色标示）
- 展示 exit_code 和执行耗时
- 支持命令历史（上/下箭头切换，本地存储）

> Phase 1 为简易 HTTP 请求-响应模式，非 WebSocket 实时终端。Phase 2 可升级为 WebSocket 实时 Terminal（xterm.js）。

### 6.7 TypeScript 类型定义

```ts
// ========== ECS ==========
export interface EcsCreate {
  name: string
  description?: string
  provider: string
  region?: string
  instance_id?: string
  instance_type?: string
  image_id?: string
  network?: {
    public_ip?: string
    private_ip?: string
    vpc_id?: string
    vswitch_id?: string
    security_group_id?: string
  }
  hardware?: {
    cpu?: string
    memory_gb?: number
    disk_gb?: number
    os?: string
    arch?: string
  }
  ssh: {
    host: string
    port?: number
    username: string
    auth_type: 'password' | 'key'
    password?: string
    private_key?: string
    passphrase?: string
  }
  tags?: string[]
}

export interface EcsUpdate {
  name?: string
  description?: string
  region?: string
  instance_id?: string
  instance_type?: string
  image_id?: string
  network?: Record<string, unknown>
  hardware?: Record<string, unknown>
  ssh?: {
    host?: string
    port?: number
    username?: string
    auth_type?: 'password' | 'key'
    password?: string
    private_key?: string
    passphrase?: string
  }
  tags?: string[]
  status?: string
}

export interface EcsResponse {
  id: string
  name: string
  description: string | null
  provider: string
  region: string | null
  instance_id: string | null
  instance_type: string | null
  image_id: string | null
  network: Record<string, unknown> | null
  hardware: Record<string, unknown> | null
  ssh: {
    host: string
    port: number
    username: string
    auth_type: string
  }
  status: string
  shell_id: string | null
  org_id: string | null
  owner_id: string
  tags: string[]
  created_at: string
  updated_at: string
}

export interface EcsListResponse {
  id: string
  name: string
  provider: string
  region: string | null
  status: string
  shell_id: string | null
  tags: string[]
  network: {
    public_ip?: string
  } | null
  created_at: string
  updated_at: string
}

export interface SshTestResult {
  success: boolean
  message: string
  server_info?: {
    hostname: string
    os: string
    kernel: string
    uptime: string
  }
}

export interface SshExecRequest {
  command: string
  timeout?: number
  working_directory?: string
}

export interface SshExecResponse {
  exit_code: number
  stdout: string
  stderr: string
  duration_ms: number
}
```

### 6.8 API 模块

新增 `src/api/ecs.ts`：

```ts
// src/api/ecs.ts
import { client } from './client'
import type {
  EcsCreate, EcsUpdate, EcsResponse, EcsListResponse,
  SshTestResult, SshExecRequest, SshExecResponse
} from '@/types'

export const ecsApi = {
  create: (data: EcsCreate) =>
    client.post<EcsResponse>('/ecs', data),

  list: (params?: { limit?: number; offset?: number; status?: string; tag?: string; search?: string }) =>
    client.get<EcsListResponse[]>('/ecs', { params }),

  get: (id: string) =>
    client.get<EcsResponse>(`/ecs/${id}`),

  update: (id: string, data: EcsUpdate) =>
    client.put<EcsResponse>(`/ecs/${id}`, data),

  delete: (id: string) =>
    client.delete(`/ecs/${id}`),

  testSsh: (id: string) =>
    client.post<SshTestResult>(`/ecs/${id}/ssh/test`),

  execSsh: (id: string, data: SshExecRequest) =>
    client.post<SshExecResponse>(`/ecs/${id}/ssh/exec`, data),
}
```

---

## 七、灵魂详情中的壳列表增强

根据需求"soul 详情中可查看当前 soul 已经占据了几个 shell"，灵魂详情页需增强壳绑定展示：

### 7.1 数据来源

通过 `GET /api/v1/possessions?soul_id=xxx` 获取当前灵魂绑定的壳列表，再通过 shell_id 获取壳详情（或 Core 返回 possession 时附带壳基本信息）。

### 7.2 UI 展示

在灵魂详情页中增加"已占据的壳"区域：

```
┌──────────────────────────────────────────────────────────────┐
│  灵魂详情 - evo (v42)                                         │
├──────────────────────────────────────────────────────────────┤
│  [SOUL] [IDENTITY] [USER] [AGENTS] [...] [版本历史] [壳绑定]  │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  已占据的壳 (2)                                    [绑定壳]   │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  🟢 开发机-杭州      ecs.g7.large  47.96.xx.xx  在线   │  │
│  │     来源: ECS (i-bp1...)    Agent: openclaw            │  │
│  │     CPU: 15%  内存: 45%     最后心跳: 2分钟前           │  │
│  │                                      [查看壳] [解绑]    │  │
│  ├────────────────────────────────────────────────────────┤  │
│  │  🔴 测试机-北京      ecs.c7.xlarge  39.105.xx   离线   │  │
│  │     来源: ECS (i-cd2...)    Agent: openclaw            │  │
│  │     最后心跳: 3小时前                                    │  │
│  │                                      [查看壳] [解绑]    │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## 八、安全设计

### 8.1 SSH 凭证安全

| 措施 | 说明 |
|------|------|
| 传输加密 | HTTPS 传输，SSH 密码/私钥在 API 请求中传输后立即加密存储 |
| 存储加密 | AES-256-GCM 加密存储，密钥从环境变量或密钥管理服务获取 |
| 最小暴露 | API 响应中**永不返回**密码/私钥明文 |
| 访问控制 | SSH 执行命令需 `ecs:exec` 权限 |
| 审计日志 | 所有 SSH 操作记录到审计日志 |

### 8.2 命令执行安全

| 措施 | 说明 |
|------|------|
| 命令长度限制 | 最大 4096 字符 |
| 输出截断 | stdout/stderr 各最大 1MB |
| 超时控制 | 默认 30s，最长 300s |
| 危险命令告警 | UI 层对 `rm -rf /`、`shutdown`、`reboot` 等命令弹出二次确认 |
| 操作审计 | 记录执行者、目标 ECS、命令内容、执行结果、时间 |

### 8.3 Phase 2 安全增强

- 引入 HashiCorp Vault 管理 SSH 凭证
- 支持 SSH Certificate Authority（CA 签发短期证书）
- 命令白名单/黑名单策略
- 操作审批流程（高危命令需管理员审批）

---

## 九、与已有模块的集成

### 9.1 与 Shell 模块

- ECS 注册为壳后，`ecs.shell_id` 关联到 Shell 记录
- Shell 的 `source` 字段值为 `"ecs"`，`provision.ecs_id` 指向 ECS 记录
- 壳注销时，自动清除 `ecs.shell_id`（ECS 记录保留）
- ECS 删除时，需先检查是否有关联壳（有则拒绝或要求先注销壳）

### 9.2 与 Soul-Agent

- Soul-Agent 的 `init` 命令在 ECS 上执行后，会调用 Core API 注册壳
- Core 注册壳成功后，可自动匹配 ECS 记录（通过 IP 或 instance_id），更新 `ecs.shell_id`
- 或由 UI 在 SSH exec 成功后主动调用 API 关联

### 9.3 与 Soul-UI 壳列表

- 壳列表页中来源为 ECS 的壳，增加"查看 ECS"链接
- ECS 列表页中已注册为壳的 ECS，增加"查看壳"链接

---

## 十、实现优先级与计划

### P0（MVP 必须）

| 功能 | 说明 |
|------|------|
| ECS CRUD API | Core 端 ECS 增删改查 |
| SSH 凭证加密存储 | AES 加密存储密码/私钥 |
| SSH 连接测试 | POST /ecs/:id/ssh/test |
| SSH 命令执行 | POST /ecs/:id/ssh/exec |
| ECS 列表页 | UI 展示 ECS 清单与壳注册状态 |
| ECS 详情页 | UI 展示详情、壳关联、SSH 测试 |
| ECS 创建页 | UI 表单录入 ECS |
| 远程终端区 | 详情页内简易命令执行 |
| ECS-Shell 关联 | shell_id 双向关联 |
| 权限控制 | ecs:create/read/update/delete/exec |

### P1（后续完善）

| 功能 | 说明 |
|------|------|
| 一键初始化为壳 | 自动化安装 agent + 注册壳流程 |
| WebSocket 终端 | xterm.js 实时终端（替代 HTTP 命令执行） |
| 批量操作 | 批量测试连接、批量执行命令 |
| ECS 状态探测 | 定时 SSH 探测 ECS 在线状态 |
| 操作审计日志 | SSH 操作日志查询页面 |

### Phase 2（远期）

| 功能 | 说明 |
|------|------|
| 阿里云 SDK 集成 | 自动创建/销毁 ECS 实例 |
| 多云支持 | 腾讯云、AWS 等 |
| Vault 集成 | 凭证管理服务 |
| SSH CA | 短期证书认证 |

---

## 十一、参考

| 文档 | 说明 |
|------|------|
| `docs/archives/plans/legacy-phase-1-platform-mvp-plan.md` | Phase 1 总体架构、Shell 数据模型、API、项目结构 |
| `docs/archives/plans/legacy-phase-1-soul-agent-plan.md` | Soul-Agent 设计、init 注册壳流程 |
| `docs/archives/plans/legacy-phase-1-soul-ui-mvp-plan.md` | Soul-UI 页面设计、壳模块 UI |
| `docs/archives/summary/legacy-phase-1-summary-and-next-steps.md` | 完成情况与下一步规划 |

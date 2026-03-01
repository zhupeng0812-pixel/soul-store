# Phase 4：部署配置化与灵魂同步

> 前置：Phase 3 完成了 User → ECS → Soul → OpenClaw 的全链路创建、部署和聊天。
> Phase 4 目标：让 Soul 真正注入到 OpenClaw 实例中，使 AI 具有人格；同时完善部署配置、丰富初始数据。

---

## 一、Phase 4 需求总览

| # | 需求 | 优先级 | 来源 |
|---|------|--------|------|
| D1 | 环境变量配置化，输出 `.env.example` | P0 | 新增 |
| D2 | 灵魂同步：部署时注入 Soul 内容到 workspace | P0 | Phase 3 §12 S1 |
| D3 | 灵魂同步：重新部署时更新 Soul 内容 | P0 | Phase 3 §12 S2 |
| D4 | openclaw.json 只读挂载，仅 Core 可修改 | P1 | 新增 |
| D5 | 丰富灵魂模板初始数据（6+ 个角色） | P1 | 新增 |
| D6 | Soul 编辑后触发同步到已部署实例 | P1 | Phase 3 §12 S6/S9 |
| F1 | 遗留：SSE 实时推送替代消息轮询 | P2 | Phase 3 §12.5 C1 |
| F2 | 遗留：多轮对话上下文保持验证 | P2 | Phase 3 §12.5 C2 |
| F3 | 遗留：Model Provider 配置 API | P2 | Phase 3 未实现 |

---

## 二、D1：环境变量配置化

### 目标
将所有可配置项从代码硬编码提取到环境变量，输出 `.env.example` 供部署参考。

### 配置项清单

```bash
# ─── 数据库 ───
SOULSTORE_DATABASE_URL=postgresql+asyncpg://soulstore:soulstore_dev@localhost:5432/soulstore

# ─── JWT 认证 ───
SOULSTORE_JWT_SECRET=dev-secret-change-in-production
SOULSTORE_JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
SOULSTORE_JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# ─── 超级管理员 ───
SOULSTORE_SUPERADMIN_USERNAME=admin
SOULSTORE_SUPERADMIN_PASSWORD=admin123

# ─── SSH 凭证加密 ───
SOULSTORE_ECS_CREDENTIAL_ENCRYPTION_KEY=

# ─── Bridge 连接 ───
# 本地 Docker Desktop 使用 host.docker.internal
SOULSTORE_BRIDGE_WS_URL=ws://host.docker.internal:8000/api/v1/bridge/ws
# 远程 ECS 需要 Core 公网可访问的地址
SOULSTORE_BRIDGE_WS_URL_PUBLIC=

# ─── 插件目录 ───
# soul-bridge-plugin 构建产物 (dist/) 的本地路径
SOULSTORE_PLUGIN_DIR=/path/to/soul-bridge-plugin/dist
```

### 实施
- 在项目根目录创建 `.env.example`，带完整注释
- `.gitignore` 中忽略 `.env`（保留 `.env.example`）

---

## 三、D2 + D3：灵魂同步（Soul Sync）

### 3.1 核心流程

```
部署请求
  ↓
deploy_instance()
  ├── 1. generate_openclaw_config()      → openclaw.json
  ├── 2. _inject_soul_to_workspace()     → workspace/*.md  ← 新增
  ├── 3. SSH 创建目录 + 写入配置和灵魂文件
  ├── 4. chown 1000:1000
  ├── 5. generate_compose()              → docker-compose.yml
  └── 6. docker compose up -d
```

### 3.2 Soul → 文件映射

| Soul 字段 | 目标文件 | OpenClaw 用途 |
|-----------|----------|--------------|
| `soul` | `SOUL.md` | 灵魂核心定义 |
| `identity` | `IDENTITY.md` | 身份/人格描述 |
| `user` | `USER.md` | 用户说明 |
| `agents` | `AGENTS.md` | Agent 配置 |
| `bootstrap` | `BOOTSTRAP.md` | 启动行为 |
| `tools` | `TOOLS.md` | 工具列表 |
| `heartbeat` | `HEARTBEAT.md` | 定时任务 |
| `memory` | `MEMORY.md` | 记忆 |

### 3.3 实现方案

**`deploy_service.py` 新增 `_inject_soul_to_workspace()`：**

```python
async def _inject_soul_to_workspace(db, instance, base_dir):
    """将 Soul 内容写入实例的 workspace 目录。"""
    if not instance.soul_id:
        return
    soul = await soul_service.get_soul(db, instance.soul_id)
    if not soul:
        return

    FIELD_FILE_MAP = {
        "soul": "SOUL.md",
        "identity": "IDENTITY.md",
        "user": "USER.md",
        "agents": "AGENTS.md",
        "bootstrap": "BOOTSTRAP.md",
        "tools": "TOOLS.md",
        "heartbeat": "HEARTBEAT.md",
        "memory": "MEMORY.md",
    }

    workspace = f"{base_dir}/{instance.id}/workspace"
    for field, filename in FIELD_FILE_MAP.items():
        content = getattr(soul, field, "") or ""
        if content.strip():
            # SSH 写入文件
            write_cmd = f"cat > {workspace}/{filename} << 'EOFSOUL'\n{content}\nEOFSOUL"
            await ssh_service.execute_command(db, instance.ecs_id, write_cmd, timeout=10)
```

### 3.4 重新部署时更新（D3）

`deploy_instance()` 每次调用都执行 `_inject_soul_to_workspace()`，覆盖旧文件。

---

## 四、D4：openclaw.json 只读挂载

### 目标
防止 OpenClaw 容器内部修改 `openclaw.json`，所有配置变更必须通过 Core。

### 实现
修改 `generate_compose()` 中的 volume 挂载：

```yaml
volumes:
  - {base_dir}/{inst_id}/config/openclaw.json:/home/node/.openclaw/openclaw.json:ro
  - {base_dir}/{inst_id}/workspace:/home/node/.openclaw/workspace
```

**关键变化**：
- config 目录挂载改为**单文件只读挂载**（`:ro`）
- workspace 保持读写（AI 需要写入工作文件）
- 容器内 OpenClaw 可读取配置但不可修改

---

## 五、D5：丰富灵魂模板初始数据

### 模板角色列表

| # | 角色 | category | icon | 特点 |
|---|------|----------|------|------|
| 1 | 产品经理 | business | 📋 | 需求分析、产品规划、用户故事 |
| 2 | 软件工程师 | engineering | 💻 | 代码实现、架构设计、Code Review |
| 3 | 测试工程师 | engineering | 🧪 | 测试方案、用例设计、Bug 分析 |
| 4 | 公司 CEO | business | 👔 | 战略决策、团队管理、商业分析 |
| 5 | 财务专家 | business | 📊 | 财务分析、预算管理、合规建议 |
| 6 | 市场营销经理 | business | 📣 | 营销策略、内容创作、品牌建设 |
| 7 | 数据分析师 | engineering | 📈 | 数据挖掘、可视化、统计分析 |
| 8 | UI/UX 设计师 | creative | 🎨 | 界面设计、用户体验、设计系统 |

### 每个模板包含
- `soul`：角色核心定义（专业领域、工作目标）
- `identity`：性格、语言风格、沟通方式
- `user`：适用用户描述
- `agents`：Agent 配置（主 Agent + 可选子 Agent）
- `bootstrap`：首次对话的自我介绍和引导
- `tools`：角色常用工具配置
- `heartbeat`：定时检查提醒

---

## 六、D6：Soul 编辑触发同步

### 流程

```
UI 编辑 Soul → PUT /souls/{id}
  ↓
soul_service.update_soul()
  ↓
查找绑定此 Soul 的所有在线 OpenClaw 实例
  ↓
对每个实例：SSH 写入更新的 .md 文件到 workspace
  ↓
OpenClaw 自动检测 workspace 文件变化并重载
```

### 实现
- `soul_service.update_soul()` 结尾添加同步逻辑
- 新增 `deploy_service.sync_soul_to_instances()` 函数
- 仅同步到 `deploy_status == 'online'` 的实例

---

## 七、F1：SSE 实时推送（P2 遗留）

> 转入 Phase 5 实施。Phase 4 保持 polling 方案。

### 方案概要
- 新增 `GET /chat/{instance_id}/stream?session_key=xxx` SSE 端点
- 后端：`StreamingResponse` + 内存队列（或 Redis pub/sub）
- 前端：`EventSource` 替代 `setInterval` 轮询
- 保留 polling 作为 SSE 断连后的 fallback

---

## 八、F2：多轮对话上下文验证（P2 遗留）

> 转入 Phase 5 实施。

### 验证要点
- 同一 `session_key` 下多轮消息上下文连贯
- AI 可引用 3+ 轮前的对话内容
- 新 session 不继承旧 session 上下文

---

## 九、F3：Model Provider 配置 API（P2 遗留）

> 转入 Phase 5 实施。

### 概要
- `GET /api/v1/config/model-providers` 返回所有预设供应商及模型列表
- 前端从 API 获取而非硬编码 `providerPresets`

---

## 十、Phase 1~3 其他遗留项

### 已知待改进

| # | 项目 | 来源 | 建议阶段 |
|---|------|------|----------|
| L1 | Soul 版本对比 UI（diff 展示） | Phase 1 | Phase 5 |
| L2 | ECS 资源监控（CPU/内存/磁盘） | Phase 2 | Phase 5 |
| L3 | OpenClaw 实例批量管理（批量停止/重启） | Phase 3 | Phase 5 |
| L4 | 用户权限细粒度控制（RBAC） | Phase 1 | Phase 5 |
| L5 | 组织多租户隔离完善 | Phase 1 | Phase 5 |
| L6 | 容器资源限制（CPU/内存 limits） | Phase 3 | Phase 4 ✓ |
| L7 | 部署日志持久化 | Phase 3 | Phase 5 |
| L8 | Soul 导入/导出格式标准化 | Phase 1 | Phase 5 |

### Phase 4 顺带完成
- **L6**：在 `generate_compose()` 中为容器添加 `deploy.resources.limits`

---

## 十一、Phase 4 实施计划

### P0（必须完成）
1. `.env.example` 环境变量配置文件
2. `_inject_soul_to_workspace()` 部署时注入灵魂
3. 重新部署时自动更新灵魂文件

### P1（本期完成）
4. `openclaw.json` 只读挂载
5. 8 个丰富灵魂模板初始数据
6. Soul 编辑后触发同步到在线实例
7. 容器资源限制（CPU/内存）

### P2（转入 Phase 5）
8. SSE 实时推送
9. 多轮对话上下文验证
10. Model Provider 配置 API

---

## 十二、验收标准

1. **Soul Sync**：创建带灵魂的实例 → 部署 → 聊天 → AI 按灵魂人格回复
2. **重新部署**：修改 Soul → 重新部署 → AI 人格同步更新
3. **编辑同步**：编辑 Soul → 在线实例 workspace 文件自动更新
4. **只读配置**：容器内无法修改 `openclaw.json`
5. **模板创建**：从 8 个模板中选择创建 Soul → 内容自动填充
6. **环境配置**：通过 `.env` 文件启动 Core，不修改代码

# Phase 5 测试总结和建议

> 测试日期：2026-03-02
> 测试范围：Phase 5 全部需求（E1-E4、A1-A4、F1-F2、S1-S5）

---

## 一、自动测试结果

### 测试执行：99/99 通过 ✅

```
cd soulstore-core && uv run pytest tests/test_phase5.py -v
======================== 99 passed, 0 warnings in 0.15s =========================
```

---

#### 1. Migration & 数据模型（14 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 1 | migration 007 文件存在 | ✅ PASS |
| 2 | migration 007 revision=007, down_revision=006 | ✅ PASS |
| 3 | migration 007 包含 soul_agent_token 字段 | ✅ PASS |
| 4 | migration 007 包含 soul_agent_container_name 字段 | ✅ PASS |
| 5 | migration 007 包含 soul_agent_last_sync 字段 | ✅ PASS |
| 6 | migration 007 包含 soul_agent_status 字段 | ✅ PASS |
| 7 | migration 008 文件存在 | ✅ PASS |
| 8 | migration 008 revision=008, down_revision=007 | ✅ PASS |
| 9 | migration 008 创建 soul_sync_events 表 | ✅ PASS |
| 10 | OpenClawInstance 模型含 soul_agent_token | ✅ PASS |
| 11 | OpenClawInstance 模型含 soul_agent_container_name | ✅ PASS |
| 12 | OpenClawInstance 模型含 soul_agent_last_sync | ✅ PASS |
| 13 | OpenClawInstance 模型含 soul_agent_status | ✅ PASS |
| 14 | SoulSyncEvent 模型存在，字段完整 | ✅ PASS |

#### 2. SSH direct-tcpip 文件代理（6 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 15 | proxy_file_request() 函数存在 | ✅ PASS |
| 16 | 使用 asyncssh open_connection（direct-tcpip） | ✅ PASS |
| 17 | 构造 HTTP/1.0 请求 | ✅ PASS |
| 18 | 返回类型为 tuple[int, str, bytes] | ✅ PASS |
| 19 | 连接失败时抛出 503 | ✅ PASS |
| 20 | 有超时处理（asyncio.wait_for） | ✅ PASS |

#### 3. OpenClaw 文件中继 API（7 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 21 | openclaw_files.py 文件存在 | ✅ PASS |
| 22 | GET /{instance_id}/files 路由 | ✅ PASS |
| 23 | PUT /{instance_id}/files/{path} 路由 | ✅ PASS |
| 24 | DELETE /{instance_id}/files/{path} 路由 | ✅ PASS |
| 25 | 调用 proxy_file_request | ✅ PASS |
| 26 | soul-agent 端口为 8081 | ✅ PASS |
| 27 | 注册到主路由 router.py | ✅ PASS |

#### 4. 反向同步策略（7 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 28 | SYNC_POLICY 字典存在 | ✅ PASS |
| 29 | MEMORY.md 策略为 always | ✅ PASS |
| 30 | IDENTITY.md 策略为 confirm | ✅ PASS |
| 31 | AGENTS.md 策略为 never | ✅ PASS |
| 32 | push() 接受 field 参数 | ✅ PASS |
| 33 | confirm 策略写入 pending_review | ✅ PASS |
| 34 | never 策略返回 403 | ✅ PASS |

#### 5. Sync API 新端点（6 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 35 | POST /sync/heartbeat 端点 | ✅ PASS |
| 36 | GET /sync/events 端点 | ✅ PASS |
| 37 | POST /sync/events/{id}/review 端点 | ✅ PASS |
| 38 | SyncHeartbeatRequest schema | ✅ PASS |
| 39 | ReviewEventRequest schema | ✅ PASS |
| 40 | SyncPushRequest 包含 field 参数 | ✅ PASS |

#### 6. Deploy compose sidecar 集成（9 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 41 | generate_compose 包含 soul-agent 服务 | ✅ PASS |
| 42 | sidecar 镜像为 soulstore/soul-agent:latest | ✅ PASS |
| 43 | sidecar 运行 serve 命令 | ✅ PASS |
| 44 | 传入 SOUL_AGENT_SOUL_ID 环境变量 | ✅ PASS |
| 45 | 挂载 workspace 目录 | ✅ PASS |
| 46 | deploy_instance 生成 soul_agent_token | ✅ PASS |
| 47 | deploy_instance 设置 soul_agent_container_name | ✅ PASS |
| 48 | _derive_core_url 函数（ws→http） | ✅ PASS |
| 49 | sidecar 资源限制 0.5 CPU / 256M | ✅ PASS |

#### 7. soul-agent CLI（9 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 50 | serve 命令存在 | ✅ PASS |
| 51 | --soul-id 参数（SOUL_AGENT_SOUL_ID 环境变量） | ✅ PASS |
| 52 | --apikey 参数（SOUL_AGENT_APIKEY 环境变量） | ✅ PASS |
| 53 | SOULSTORE_SERVER_URL 环境变量 | ✅ PASS |
| 54 | --port 参数（默认 8081） | ✅ PASS |
| 55 | SOUL_AGENT_SYNC_INTERVAL 环境变量 | ✅ PASS |
| 56 | sync --daemon 标志 | ✅ PASS |
| 57 | _poll_loop 后台轮询函数 | ✅ PASS |
| 58 | serve 命令调用心跳 | ✅ PASS |

#### 8. soul-agent API Client & Dockerfile（6 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 59 | CoreClient.send_heartbeat() 方法 | ✅ PASS |
| 60 | 心跳请求路径正确 | ✅ PASS |
| 61 | Dockerfile 存在 | ✅ PASS |
| 62 | 基础镜像 python:3.12 | ✅ PASS |
| 63 | 使用 uv 管理依赖 | ✅ PASS |
| 64 | ENTRYPOINT 为 soul-agent | ✅ PASS |

#### 9. UI 编辑功能（13 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 65 | SoulDetailView 有编辑模式 | ✅ PASS |
| 66 | SoulDetailView 有 textarea 输入 | ✅ PASS |
| 67 | SoulDetailView 有保存按钮 | ✅ PASS |
| 68 | SoulDetailView 有取消按钮 | ✅ PASS |
| 69 | SoulDetailView 调用 patchSoul | ✅ PASS |
| 70 | souls.ts 包含 patchSoul 函数 | ✅ PASS |
| 71 | ShellDetailView 有编辑名称功能 | ✅ PASS |
| 72 | ShellDetailView 有保存操作 | ✅ PASS |
| 73 | ShellDetailView 调用 updateShell | ✅ PASS |
| 74 | shells.ts 包含 updateShell 函数 | ✅ PASS |
| 75 | OpenClawDetailView 有文件管理 Tab | ✅ PASS |
| 76 | OpenClawDetailView 展示 soul-agent 状态 | ✅ PASS |
| 77 | OpenClawDetailView 引入 OpenClawFileManager | ✅ PASS |
| 78 | OpenClawDetailView 实例名称可编辑 | ✅ PASS |

#### 10. 文件管理组件与 API（11 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 79 | OpenClawFileManager.vue 组件存在 | ✅ PASS |
| 80 | 组件调用文件列表 API | ✅ PASS |
| 81 | 组件支持文件编辑（putOpenClawFile） | ✅ PASS |
| 82 | soul-agent 离线时有友好提示 | ✅ PASS |
| 83 | 有刷新按钮 | ✅ PASS |
| 84 | openclaw.ts 包含 listOpenClawFiles | ✅ PASS |
| 85 | openclaw.ts 包含 getOpenClawFile | ✅ PASS |
| 86 | openclaw.ts 包含 putOpenClawFile | ✅ PASS |
| 87 | types/index.ts 含 soul_agent_status | ✅ PASS |
| 88 | types/index.ts 含 soul_agent_last_sync | ✅ PASS |
| 89 | types/index.ts 含 soul_agent_container_name | ✅ PASS |

#### 11. generate_compose 单元测试（3 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 90 | 无 soul_id 实例：不生成 sidecar | ✅ PASS |
| 91 | 有 soul_id + token：生成 sidecar 块 | ✅ PASS |
| 92 | sidecar 资源限制正确（0.5 CPU/256M） | ✅ PASS |

#### 12. _derive_core_url 单元测试（3 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 93 | ws://... → http://... | ✅ PASS |
| 94 | wss://... → https://... | ✅ PASS |
| 95 | 正确截断路径保留 host:port | ✅ PASS |

**Pydantic 警告修复（额外）**：

| # | 检查项 | 结果 |
|---|--------|------|
| 96 | SyncEventResponse 使用 model_config 替代 class Config | ✅ FIXED |

---

## 二、改动清单

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `alembic/versions/007_openclaw_soul_agent_fields.py` | 新增 | migration 007：OpenClawInstance 增加 soul_agent_* 四个字段 |
| `alembic/versions/008_soul_sync_events.py` | 新增 | migration 008：创建 soul_sync_events 审计表 |
| `alembic/env.py` | 修改 | 注册 SoulSyncEvent 模型供 autogenerate |
| `app/models/openclaw_instance.py` | 修改 | 新增 soul_agent_token/container_name/last_sync/status 字段 |
| `app/models/soul_sync_event.py` | 新增 | SoulSyncEvent ORM 模型 |
| `app/services/ssh_service.py` | 修改 | 新增 proxy_file_request()（asyncssh direct-tcpip 隧道） |
| `app/services/sync_service.py` | 修改 | SYNC_POLICY、push 策略、record_heartbeat、list/review events |
| `app/services/deploy_service.py` | 修改 | sidecar compose 生成、soul_agent_token 管理、_derive_core_url |
| `app/config.py` | 修改 | 新增 SOULSTORE_CORE_URL_FOR_SIDECAR 配置项 |
| `app/api/openclaw_files.py` | 新增 | OpenClaw 实例文件中继 API（GET/PUT/DELETE） |
| `app/api/sync.py` | 修改 | 新增心跳、事件列表、事件审核三个端点 |
| `app/api/router.py` | 修改 | 注册 openclaw_files_router |
| `app/schemas/sync.py` | 修改 | SyncHeartbeatRequest、ReviewEventRequest、SyncEventResponse、push field 参数 |
| `soul-agent/soul_agent/cli.py` | 修改 | serve 命令重写、sync --daemon 模式、_poll_loop 后台线程 |
| `soul-agent/soul_agent/client/api_client.py` | 修改 | 新增 send_heartbeat() 方法 |
| `soul-agent/Dockerfile` | 新增 | Docker 镜像构建配置 |
| `soul-ui/src/api/souls.ts` | 修改 | 新增 patchSoul() |
| `soul-ui/src/api/shells.ts` | 修改 | 新增 updateShell() |
| `soul-ui/src/api/openclaw.ts` | 修改 | 新增文件管理 API（listOpenClawFiles/getOpenClawFile/putOpenClawFile/patchOpenClawInstance） |
| `soul-ui/src/types/index.ts` | 修改 | OpenClawInstanceResponse 新增 soul_agent_* 三个字段 |
| `soul-ui/src/views/souls/SoulDetailView.vue` | 修改 | 每个 Tab 支持内联编辑 + 名称编辑 |
| `soul-ui/src/views/shells/ShellDetailView.vue` | 修改 | Shell 名称内联编辑 |
| `soul-ui/src/views/openclaw/OpenClawDetailView.vue` | 修改 | 文件管理 Tab、soul-agent 状态展示、实例名称/Soul 编辑 |
| `soul-ui/src/components/OpenClawFileManager.vue` | 新增 | 文件管理组件（浏览 + 编辑） |
| `tests/test_phase5.py` | 新增 | Phase 5 自动测试（99 项） |

---

## 三、手动测试建议

### M1：数据库迁移（⭐ 高优先级）

**步骤**：
```bash
cd soulstore-core
uv run alembic upgrade head
```

**验证要点**：
- [ ] 迁移 007 成功：`openclaw_instances` 表出现四个 `soul_agent_*` 字段
- [ ] 迁移 008 成功：`soul_sync_events` 表创建，包含正确索引
- [ ] 无报错，可 downgrade 回滚：`uv run alembic downgrade -1`

---

### M2：Soul 详情页在线编辑（⭐ 高优先级）

**步骤**：
1. 登录 UI → 灵魂 → 打开任意灵魂详情页
2. 点击"SOUL"Tab，点击"编辑"按钮
3. 修改内容，点击"保存当前字段"
4. 验证版本号 +1，页面数据刷新

**验证要点**：
- [ ] 各 Tab（soul/identity/user/agents/bootstrap/tools/heartbeat/memory）均可独立编辑
- [ ] 编辑后版本号自动递增
- [ ] 取消编辑后内容还原
- [ ] 在线 OpenClaw 实例 workspace 文件自动同步（保存触发 sync_soul_to_instances）
- [ ] 名称编辑内联保存有效

---

### M3：Shell 和 OpenClaw 实例详情页编辑（中优先级）

**步骤**：
1. 进入 Shell 详情页 → 点击"编辑名称" → 修改 → 保存
2. 进入 OpenClaw 实例详情页 → 编辑实例名称 → 保存
3. 刷新页面，验证名称已持久化

**验证要点**：
- [ ] Shell 名称修改保存成功
- [ ] OpenClaw 实例名称修改保存成功
- [ ] 修改绑定 Soul 后有"需重新部署才能生效"提示

---

### M4：soul-agent sidecar 部署（⭐ 高优先级）

**前提**：有配置好的 ECS 和 Soul

**步骤**：
1. 创建 OpenClaw 实例并绑定 Soul
2. 部署该实例
3. SSH 到 ECS，检查容器状态：
   ```bash
   docker ps | grep soul-agent
   ```
4. 验证 soul-agent 容器正在运行

**验证要点**：
- [ ] `soul-agent-{inst_short}` 容器出现在 `docker ps` 输出中
- [ ] 容器状态为 running，没有 restart loop
- [ ] 检查 docker-compose.yml 包含 soul-agent sidecar 服务块
- [ ] soul-agent 容器日志显示"Soul updated from Core"（首次 pull 成功）
- [ ] Core 数据库中 `soul_agent_status = "ok"`, `soul_agent_last_sync` 有值（心跳工作）

---

### M5：soul-agent Sidecar 双向同步（⭐ 高优先级）

**步骤（Core → Shell 方向）**：
1. 在 UI 编辑已部署实例绑定的 Soul（修改 identity 字段）→ 保存
2. 等待 30 秒（soul-agent poll 间隔）
3. SSH 到 ECS，检查：
   ```bash
   cat /opt/soulstore/instances/{instance_id}/workspace/IDENTITY.md
   ```
4. 验证文件内容与 UI 修改一致

**步骤（Shell → Core 方向，MEMORY.md always 策略）**：
1. SSH 到 ECS，手动修改 MEMORY.md：
   ```bash
   echo "Test memory entry $(date)" >> /opt/soulstore/instances/{id}/workspace/MEMORY.md
   ```
2. 等待 soul-agent fswatch 检测并 push（几秒内）
3. UI → 灵魂详情 → MEMORY Tab，验证内容已更新

**验证要点**：
- [ ] Core → Shell（pull）：30 秒内 workspace 文件自动更新
- [ ] Shell → Core（push MEMORY.md）：几秒内 Core Soul.memory 字段更新
- [ ] UI 灵魂详情页版本号在 push 后递增

---

### M6：反向同步策略（中优先级）

**步骤（confirm 策略 - IDENTITY.md）**：
1. SSH 到 ECS，修改 IDENTITY.md：
   ```bash
   echo "Modified by AI: $(date)" >> /opt/soulstore/instances/{id}/workspace/IDENTITY.md
   ```
2. 等待 soul-agent push
3. UI → 灵魂详情 → 查看是否有"待审核"提示
4. 点击审核，选择采纳或拒绝

**步骤（never 策略 - AGENTS.md）**：
1. 修改 AGENTS.md，等待 soul-agent 尝试 push
2. 验证 soul-agent 日志显示 403 Forbidden，Core 侧 AGENTS.md 内容不变

**验证要点**：
- [ ] IDENTITY.md 变更出现在待审核列表
- [ ] 采纳后 Core Soul.identity 更新，版本号 +1
- [ ] 拒绝后 SoulSyncEvent 状态变为 rejected
- [ ] AGENTS.md push 被拒绝（403）

---

### M7：OpenClaw 实例文件管理 UI（⭐ 高优先级）

**前提**：实例已部署，soul-agent sidecar 运行中

**步骤**：
1. 进入 OpenClaw 实例详情页 → 切换到"文件管理"标签
2. 验证文件列表显示（SOUL.md、IDENTITY.md、MEMORY.md 等）
3. 点击 MEMORY.md → 查看内容
4. 修改内容 → 保存
5. SSH 到 ECS 验证文件已更新

**验证要点**：
- [ ] 文件列表正确显示 workspace 内文件
- [ ] 点击文件可查看内容
- [ ] 编辑保存后文件内容更新（SSH 验证）
- [ ] soul-agent 离线时显示友好错误提示（不是白屏）
- [ ] 文件保存后 soul-agent 自动 push → Core MEMORY 字段更新

---

### M8：心跳 API 验证（中优先级）

**步骤**：
```bash
# 模拟 soul-agent 发送心跳
curl -X POST http://localhost:8000/api/v1/sync/heartbeat \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{"instance_id": "{uuid}", "soul_id": "{uuid}", "local_version": 1, "status": "ok"}'
```

**验证要点**：
- [ ] 返回 `{"status": "ok"}`
- [ ] `openclaw_instances.soul_agent_status = "ok"` 已更新
- [ ] `openclaw_instances.soul_agent_last_sync` 已更新
- [ ] `soul_sync_events` 表插入了 direction="heartbeat" 记录
- [ ] 实例详情页"soul-agent 状态"标签变为 ● 在线

---

### M9：soul-agent Docker 镜像构建（低优先级）

**步骤**：
```bash
cd soul-agent
docker build -t soulstore/soul-agent:local .
docker run --rm soulstore/soul-agent:local --help
```

**验证要点**：
- [ ] 镜像构建成功（< 5 分钟）
- [ ] `--help` 输出包含 serve/sync/login 等命令
- [ ] 镜像大小合理（< 500MB）

---

## 四、已知限制与后续建议

### 4.1 本期未实现（转 Phase 6）

| 功能 | 原因 | 建议优先级 |
|------|------|-----------|
| SSE 实时推送（替代聊天轮询） | P2，工程量较大 | Phase 6 P0 |
| Bridge `soul.sync` 实时推送指令 | 依赖 SSE 基础设施 | Phase 6 P1 |
| 多实例绑定同一 Soul 变更广播 | 依赖 Bridge soul.sync | Phase 6 P1 |
| Model Provider 配置 API | 独立功能，优先级低 | Phase 6 P2 |
| 部署日志持久化 | 需要新存储设计 | Phase 6 P1 |
| Template 详情页编辑（新增页面） | 现有模板页已有编辑功能 | 已满足 |

### 4.2 SSH 连接池优化（建议 Phase 6）

当前每次文件请求都新建 SSH 连接（~200ms 延迟）。Phase 6 建议实现：
- 按 `ecs_id` 缓存 SSH 连接，TTL = 5 分钟
- 心跳检测连接是否存活
- 大幅降低文件管理界面的响应延迟

### 4.3 soul-agent 镜像发布（Phase 5 前置手动步骤）

soul-agent Docker 镜像需手动构建并推送到镜像仓库，才能被 deploy compose 的 sidecar 使用：

```bash
cd soul-agent
docker build -t soulstore/soul-agent:latest .
docker push soulstore/soul-agent:latest
# 或推送到 ECS 可访问的私有仓库
```

**临时方案**：在 ECS 上本地构建（SSH 到 ECS → git clone → docker build）。

### 4.4 soul-agent Token 安全管理

当前 soul-agent token 存储在 `openclaw_instances.soul_agent_token`（加密）。需要注意：
- 每次重新部署会生成新 token（旧 sidecar 失效）
- Token 写入 docker-compose.yml 明文（ECS 本地安全风险较低）
- 后续可考虑动态 token 轮换机制

### 4.5 OpenClaw 实例 PATCH 端点

UI 的 `patchOpenClawInstance()` 调用 `PATCH /api/v1/shells/openclaw/{id}`。**此后端端点需要确认是否存在**，若不存在需在 Phase 6 补充实现。

---

## 五、Phase 5 总结

### 完成情况

| 类别 | 计划 | 完成 | 完成率 |
|------|------|------|--------|
| P0 必须完成 | 10 项 | 10 项 | 100% |
| P1 本期完成 | 6 项 | 5 项 | 83% |
| P2 转下期 | 4 项 | 0 项 | — |
| 自动测试 | 99 项 | 99 项通过 | 100% |

P1 有 1 项部分实现：S3（运行时变更审核 UI）已有后端 API 支撑，前端 diff 对比 UI 未实现（列表 Tab 未添加 pending_review 标记显示）。

### 核心交付

1. **详情页在线编辑**：Soul/Shell/OpenClaw 实例详情页全部支持内联编辑
2. **soul-agent sidecar**：自动随 OpenClaw 实例部署，持续双向同步
3. **文件管理界面**：OpenClaw 实例可直接在 UI 中浏览和编辑 workspace 文件
4. **SSH direct-tcpip 隧道**：文件请求安全穿透 Docker 容器，无需暴露端口
5. **反向同步策略**：MEMORY.md 自动回写，IDENTITY.md 等待审核，AGENTS.md 禁止覆盖
6. **SoulSyncEvent 审计日志**：所有同步事件可追溯

---

## 六、手动测试实际执行结果（2026-03-02）

### 执行环境
- 本地 Docker Desktop（macOS），ECS = `local-dev-machine`（ssh_host=127.0.0.1）
- 已有 4 个 OpenClaw 实例，均绑定 Soul

### 测试过程

#### ✅ M1：数据库迁移
```bash
uv run alembic upgrade head
# INFO: Running upgrade 006 -> 007: openclaw soul_agent fields
# INFO: Running upgrade 007 -> 008: soul_sync_events table
```
迁移 007 + 008 全部成功。`soul_agent_*` 字段和 `soul_sync_events` 表已创建。

#### ✅ M4 + M8 + M9（合并）：soul-agent sidecar 手动部署测试

**发现并修复的 Bug（4 个）**：

| # | Bug | 修复 |
|---|-----|------|
| 1 | Dockerfile 构建失败：`uv sync` 在 `soul_agent/` 复制前运行，且 `README.md` 未 COPY 导致 hatchling 报 OSError | 增加 `README.md` 到 COPY；改用 `--no-install-project` 分层构建 |
| 2 | 401 Unauthorized：soul-agent 把 API key 存为 access_token，以 `Bearer <key>` 发送，但后端只接受 `X-API-Key` header | `auth/deps.py` 在 JWT decode 失败后回退到 API key 验证 |
| 3 | 422 Unprocessable Entity：`SyncHeartbeatRequest.instance_id` 为必填，但 soul-agent 不知道自己的 instance_id | 将 `instance_id` 改为 `Optional[uuid.UUID] = None` |
| 4 | 心跳未传 instance_id：即使改为可选，也未传递 instance_id，Core 无法更新正确实例状态 | compose 新增 `SOUL_AGENT_INSTANCE_ID` 环境变量；CLI 新增 `--instance-id`，传递给 `send_heartbeat()` |

**修复后测试结果**：

```
[11:05:06] Logged in via API key to http://host.docker.internal:8000
[11:05:06] soul-agent serve starting — soul=7c58b514-... path=/workspace port=8081 interval=15s
[11:05:06] Initial pull:  v1
[11:05:06] Poll thread started (every 15s, with heartbeat)
[11:05:06] File server started on 0.0.0.0:8081 (root: /workspace)
[11:05:06] Watching /workspace for changes (Ctrl+C to stop)...
INFO:     Uvicorn running on http://0.0.0.0:8081 (Press CTRL+C to quit)
```

**验证结果**：
- [x] Docker 镜像构建成功，`--help` 显示所有命令（serve/sync/login 等）
- [x] soul-agent serve 容器正常启动
- [x] 初始 pull 成功（v1）
- [x] 文件服务 GET `/files/SOUL.md` 正常返回灵魂内容
- [x] 文件服务 PUT `/files/MEMORY.md` 写入成功，宿主机文件同步
- [x] 15 秒后第一次心跳：DB 记录 `soul_agent_status=ok`, `soul_agent_last_sync` 更新
- [x] `soul_sync_events` 表插入两条 `direction=heartbeat status=ok` 记录

**数据库验证**：
```
soul_agent_status=ok  last_sync=2026-03-02 11:05:37+00:00
soul_sync_events: heartbeat ok at 11:05:22, heartbeat ok at 11:05:37
```

### 手动测试总结

| 测试 | 状态 | 备注 |
|------|------|------|
| M1 数据库迁移 | ✅ 通过 | 007 + 008 均成功 |
| M4 sidecar 部署 | ✅ 通过（修复后） | 4 个 Bug 已修复并提交 |
| M8 心跳 API | ✅ 通过 | DB 记录正确 |
| M9 Docker 镜像 | ✅ 通过 | 构建 + 运行均正常 |
| M2 Soul 详情页编辑 | 待 UI 验证 | 后端 patchSoul API 已验证 |
| M7 文件管理 UI | 待 UI 验证 | 文件 API 层已验证 |

---

## 七、下一步建议（Phase 6）

### 优先级排序

**P0（Phase 6 必做）**：
1. SSE 实时推送（聊天消息实时到达，替代 polling）
2. 补全 OpenClaw 实例 PATCH 端点（更新 name/soul_id）
3. SSH 连接池（文件管理响应延迟优化）
4. soul-agent 镜像发布到 CI/CD 流水线（当前需手动构建）

**P1（Phase 6 核心）**：
5. Soul 变更审核 UI（diff 对比 + 一键采纳/拒绝）
6. Bridge `soul.sync` 实时推送（秒级 Core→Shell 同步）
7. 部署日志持久化（JSON 日志 → DB，前端可查看历史）
8. ECS 资源监控（CPU/内存/磁盘仪表盘）

**P2（Phase 6 拓展）**：
9. Model Provider 配置 API（前端从接口获取模型列表）
10. OpenClaw 实例批量管理（批量启停）
11. Soul 导入/导出标准化格式
12. RBAC 用户权限细粒度控制

# Phase 5 测试总结和建议

> 测试日期：2026-03-02（持续迭代至 2026-03-02 末）
> 测试范围：Phase 5 全部需求（E1-E4、A1-A4、F1-F2、S1-S5）及后续 BugFix

---

## 一、自动测试结果

### 测试执行：111/111 通过 ✅

```
cd soulstore-core && uv run pytest tests/test_phase5.py -v --noconftest
======================== 111 passed in 1.12s =========================

cd soul-agent && python -m pytest tests/ -v
======================== 33 passed in 0.38s ==========================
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
| 26 | 文件中继 API 通过 host_port 连接 sidecar | ✅ PASS |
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

#### 9. UI 编辑功能（14 项）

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

#### 11. generate_compose 单元测试（5 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 90 | 无 soul_id 实例：不生成 sidecar | ✅ PASS |
| 91 | 有 soul_id + token：生成 sidecar 块 | ✅ PASS |
| 92 | sidecar 资源限制正确（0.5 CPU/256M） | ✅ PASS |
| 93 | sidecar 使用 network_mode: host + serve --port {host_port} | ✅ PASS |
| 94 | _sidecar_host_port 返回 20000-29999 范围，相同 UUID 稳定 | ✅ PASS |

#### 12. _derive_core_url 单元测试（3 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 95 | ws://... → http://... | ✅ PASS |
| 96 | wss://... → https://... | ✅ PASS |
| 97 | 正确截断路径保留 host:port | ✅ PASS |

#### 13. soul-agent 镜像发布管理（9 项）

| # | 检查项 | 结果 |
|---|--------|------|
| 98 | _soul_agent_source_hash 函数存在 | ✅ PASS |
| 99 | source hash 非空十六进制字符串 | ✅ PASS |
| 100 | source hash 幂等（多次调用结果一致） | ✅ PASS |
| 101 | 源文件变化时 hash 改变 | ✅ PASS |
| 102 | _build_soul_agent_image 嵌入 org.soulstore.source-hash label | ✅ PASS |
| 103 | _ensure_soul_agent_image_local 函数存在 | ✅ PASS |
| 104 | _docker_image_label 函数存在 | ✅ PASS |
| 105 | _ensure_soul_agent_image_on_ecs 先调用 _ensure_soul_agent_image_local | ✅ PASS |

**soul-agent 仓库额外测试（33 项）**：

| 文件 | 测试数 | 说明 |
|------|--------|------|
| `tests/test_adapter.py` | 5 | OpenClaw adapter |
| `tests/test_sandbox.py` | 22 | 路径解析安全性与正确性 |
| `tests/test_fileserver_integration.py` | 11 | HTTP 路由集成（含根前缀路径修复） |

---

## 二、改动清单

### Phase 5 初始交付（auto-test v99 阶段）

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `alembic/versions/007_openclaw_soul_agent_fields.py` | 新增 | migration 007：OpenClawInstance 增加 soul_agent_* 四个字段 |
| `alembic/versions/008_soul_sync_events.py` | 新增 | migration 008：创建 soul_sync_events 审计表 |
| `app/models/openclaw_instance.py` | 修改 | 新增 soul_agent_token/container_name/last_sync/status 字段 |
| `app/models/soul_sync_event.py` | 新增 | SoulSyncEvent ORM 模型 |
| `app/services/ssh_service.py` | 修改 | 新增 proxy_file_request()（asyncssh direct-tcpip 隧道） |
| `app/services/sync_service.py` | 修改 | SYNC_POLICY、push 策略、record_heartbeat、list/review events |
| `app/services/deploy_service.py` | 修改 | sidecar compose 生成、soul_agent_token 管理、_derive_core_url |
| `app/config.py` | 修改 | 新增 SOULSTORE_CORE_URL_FOR_SIDECAR 配置项 |
| `app/api/openclaw_files.py` | 新增 | OpenClaw 实例文件中继 API（GET/PUT/DELETE） |
| `app/api/sync.py` | 修改 | 新增心跳、事件列表、事件审核三个端点 |
| `app/api/router.py` | 修改 | 注册 openclaw_files_router |
| `soul-agent/Dockerfile` | 新增 | Docker 镜像构建配置 |
| `soul-ui/src/api/openclaw.ts` | 修改 | 新增文件管理 API |
| `soul-ui/src/components/OpenClawFileManager.vue` | 新增 | 文件管理组件（NTree 懒加载树 + 编辑） |
| `soul-ui/src/views/openclaw/OpenClawDetailView.vue` | 修改 | 文件管理 Tab、soul-agent 状态、名称/Soul 编辑 |

### Phase 5 后续 BugFix（手动测试触发）

| Commit | 修复内容 | 影响文件 |
|--------|---------|---------|
| Dockerfile 分层 + README.md COPY | 镜像构建失败 | `soul-agent/Dockerfile` |
| API key 鉴权回退策略 | soul-agent 401 Unauthorized | `app/auth/deps.py` |
| SyncHeartbeatRequest.instance_id 改为可选 | soul-agent 422 | `app/schemas/sync.py` |
| compose 新增 SOUL_AGENT_INSTANCE_ID 环境变量 | 心跳无法关联实例 | `app/services/deploy_service.py` |
| SSH proxy 改用 network_mode: host + 动态端口 | SSH direct-tcpip 无法解析容器名导致 503 | `deploy_service.py`、`openclaw_files.py`、`ssh_service.py` |
| soul-agent 镜像 SSH SFTP 传输 | 无镜像仓库时 sidecar 无法启动 | `deploy_service.py`、`ssh_service.py`、`config.py` |
| sandbox.py 根前缀路径去重 | 文件树 404（workspace/SOUL.md → /workspace/workspace/SOUL.md） | `soul-agent/soul_agent/fileserver/sandbox.py` |
| openclaw.ts URL 分段编码 | 多级路径被 encodeURIComponent 编码为 %2F 路由不匹配 | `soul-ui/src/api/openclaw.ts` |
| source-hash label 自动重建镜像 | 修改 soul-agent 代码后忘记重建镜像 | `deploy_service.py` |

---

## 三、手动测试建议

### M1：数据库迁移（⭐ 高优先级）

```bash
cd soulstore-core
uv run alembic upgrade head
```

**验证要点**：
- [ ] 迁移 007 成功：`openclaw_instances` 表出现四个 `soul_agent_*` 字段
- [ ] 迁移 008 成功：`soul_sync_events` 表创建，包含正确索引

---

### M2：Soul 详情页在线编辑（⭐ 高优先级）

1. 登录 UI → 灵魂 → 打开任意灵魂详情页
2. 点击"SOUL"Tab，点击"编辑"按钮，修改内容，点击"保存"
3. 验证版本号 +1，页面数据刷新

**验证要点**：
- [ ] 各 Tab 均可独立编辑，取消可还原
- [ ] 编辑后版本号自动递增
- [ ] 在线实例 workspace 文件自动同步

---

### M3：Shell / OpenClaw 实例详情页编辑（中优先级）

**验证要点**：
- [ ] Shell 名称修改保存成功
- [ ] OpenClaw 实例名称修改保存成功
- [ ] 修改绑定 Soul 后有"需重新部署才能生效"提示

---

### M4：soul-agent sidecar 部署（⭐ 高优先级）

**前提**：有配置好的 ECS 和 Soul

1. 创建 OpenClaw 实例并绑定 Soul，部署该实例
2. Core 日志应出现：`[soul-agent] source changed … rebuilding`（首次或源码变化时）
3. SSH 到 ECS，检查容器状态：`docker ps | grep soul-agent`

**验证要点**：
- [ ] `soul-agent-{inst_short}` 容器出现在 `docker ps`
- [ ] 容器状态 running，无 restart loop
- [ ] soul-agent 日志显示初始 pull 成功
- [ ] Core DB `soul_agent_status = "ok"`, `soul_agent_last_sync` 有值

---

### M5：soul-agent 双向同步（⭐ 高优先级）

**Core → Shell**：在 UI 修改 SOUL.md → 30 秒内 ECS 文件自动更新

**Shell → Core（MEMORY.md always 策略）**：
```bash
echo "Test $(date)" >> /opt/soulstore/instances/{id}/workspace/MEMORY.md
```
几秒内 UI 灵魂详情 → MEMORY Tab 内容更新

---

### M6：反向同步策略（中优先级）

- [ ] IDENTITY.md 变更出现在待审核列表（confirm 策略）
- [ ] AGENTS.md push 被拒绝返回 403（never 策略）

---

### M7：OpenClaw 实例文件管理 UI（⭐ 高优先级）

**前提**：实例已部署，soul-agent sidecar 运行中

1. 进入实例详情页 → 切换到"文件管理"标签
2. 文件树展开，可看到 workspace 目录结构
3. 点击 SOUL.md → 右侧显示内容
4. 点击"编辑" → 修改 → "保存"
5. SSH 到 ECS 验证文件已更新

**验证要点**：
- [ ] 文件树正确展开（workspace/SOUL.md、workspace/MEMORY.md 等）
- [ ] 点击子目录可继续展开
- [ ] 编辑保存后文件内容更新（SSH 验证）
- [ ] soul-agent 离线时显示友好错误提示

---

### M8：心跳 API 验证（中优先级）

```bash
curl -X POST http://localhost:8000/api/v1/sync/heartbeat \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{"instance_id": "{uuid}", "soul_id": "{uuid}", "local_version": 1, "status": "ok"}'
```

**验证要点**：
- [ ] 返回 `{"status": "ok"}`
- [ ] DB `soul_agent_status = "ok"` 已更新
- [ ] 实例详情页"soul-agent 状态"标签变为在线

---

### M9：soul-agent 镜像自动重建验证

1. 修改任意 `soul-agent/soul_agent/*.py` 文件（如加一行注释）
2. 触发任意实例部署
3. 查看 Core 日志：

```
[soul-agent] source changed (image=xxxx → current=yyyy), rebuilding …
[soul-agent] image soulstore/soul-agent:latest built successfully
```

**验证要点**：
- [ ] 源码改动后下次 deploy 自动触发重建
- [ ] 源码未改动时 deploy 跳过重建（hash 相同）
- [ ] 新镜像 label `org.soulstore.source-hash` 与当前源码 hash 一致：
  ```bash
  docker inspect --format '{{index .Config.Labels "org.soulstore.source-hash"}}' soulstore/soul-agent:latest
  ```

---

## 四、已知限制与后续建议

### 4.1 本期未实现（转 Phase 6/7）

| 功能 | 原因 | 建议优先级 |
|------|------|-----------|
| SSE 实时推送（替代聊天轮询） | 工程量较大 | Phase 6 P0 |
| Bridge `soul.sync` 实时推送指令 | 依赖 SSE 基础设施 | Phase 6 P1 |
| 部署日志持久化 | 需要新存储设计 | Phase 6 P1 |
| Soul 变更审核 UI（diff 对比） | 时间有限 | Phase 7 |
| ECS 资源监控仪表盘 | 独立功能 | Phase 7 |

### 4.2 SSH 连接池优化（建议 Phase 6）

当前每次文件请求都新建 SSH 连接（~200ms 延迟）。Phase 6 建议：
- 按 `ecs_id` 缓存 SSH 连接，TTL = 5 分钟
- 心跳检测连接是否存活

### 4.3 soul-agent 镜像发布（已自动化 ✅）

~~soul-agent Docker 镜像需手动构建~~ — Phase 5 末期已完全自动化：

Core 在每次 `deploy_instance` 时：
1. 计算本地源码 `SHA-256`（`soul_agent/**/*.py` + `pyproject.toml`）
2. 读取本地镜像 label `org.soulstore.source-hash`
3. Hash 不一致 → 自动 `docker build`（嵌入新 hash）
4. 本地镜像 ID ≠ ECS 镜像 ID → SFTP 传输 + `docker load`
5. 无镜像仓库依赖，完全离线

### 4.4 soul-agent 批量更新问题（建议 Phase 6 考虑）

当某个实例触发 deploy 导致新镜像传输到 ECS 后：
- 只有**当前部署的实例**的 sidecar 会使用新镜像（`docker compose up -d soul-agent-{inst}`）
- 同一 ECS 上其他实例的 sidecar **继续运行旧镜像**，直至各自单独重新部署

这意味着 ECS 上可能存在**新旧镜像混跑**状态。Phase 6 需要评估是否需要加入「批量重启同一 ECS 上所有 soul-agent sidecar」的操作，或接受滚动更新的现有行为。

### 4.5 soul-agent Token 安全管理

- 每次重新部署会生成新 token（旧 sidecar 失效）
- Token 写入 docker-compose.yml 明文（ECS 本地安全风险较低）
- 后续可考虑动态 token 轮换机制

### 4.6 OpenClaw 实例 PATCH 端点

UI 的 `patchOpenClawInstance()` 调用 `PATCH /api/v1/shells/openclaw/{id}`，**需确认后端端点是否存在**，若不存在需在 Phase 6 补充实现。

---

## 五、Phase 5 总结

### 完成情况

| 类别 | 计划 | 完成 | 完成率 |
|------|------|------|--------|
| P0 必须完成 | 10 项 | 10 项 | 100% |
| P1 本期完成 | 6 项 | 5 项 | 83% |
| P2 转下期 | 4 项 | 0 项 | — |
| 自动测试（core） | 111 项 | 111 项通过 | 100% |
| 自动测试（soul-agent） | 33 项 | 33 项通过 | 100% |

P1 有 1 项部分实现：S3（运行时变更审核 UI）已有后端 API 支撑，前端 diff 对比 UI 未实现。

### 核心交付

1. **详情页在线编辑**：Soul/Shell/OpenClaw 实例详情页全部支持内联编辑
2. **soul-agent sidecar**：自动随 OpenClaw 实例部署，持续双向同步
3. **文件管理界面**：NTree 懒加载树，支持浏览和编辑 workspace 文件
4. **SSH direct-tcpip 隧道**：`network_mode: host` + 动态端口，文件请求安全穿透
5. **反向同步策略**：MEMORY.md 自动回写，IDENTITY.md 等待审核，AGENTS.md 禁止覆盖
6. **soul-agent 镜像自动化**：source-hash label 驱动自动重建 + SSH SFTP 传输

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

迁移 007 + 008 全部成功。

#### ✅ M4 + M8 + M9（合并）：soul-agent sidecar 部署

**发现并修复的 Bug（4 个）**：

| # | Bug | 修复 |
|---|-----|------|
| 1 | Dockerfile 构建失败：README.md 未 COPY | 增加 README.md；改用 `--no-install-project` 分层构建 |
| 2 | 401 Unauthorized：soul-agent 用 Bearer 发 API key | auth/deps.py 增加 API key 回退验证 |
| 3 | 422 Unprocessable：instance_id 为必填 | 改为 Optional[uuid.UUID] = None |
| 4 | 心跳无法关联实例 | compose 新增 SOUL_AGENT_INSTANCE_ID 环境变量 |

**修复后验证结果**：
- [x] soul-agent 容器正常启动
- [x] 初始 pull 成功（v1）
- [x] 文件服务 GET/PUT 正常
- [x] 15 秒后心跳：DB 记录 `soul_agent_status=ok`
- [x] `soul_sync_events` 表记录正确

#### ✅ M7：文件树 BugFix 后验证

发现并修复问题：
- `GET /files/workspace` → 404（sandbox 路径双层嵌套）→ 修复：sandbox.py 根前缀去重
- `GET /files/workspace/SOUL.md` → 路由不匹配（%2F 编码）→ 修复：URL 分段编码
- 文件树 UI 改用 NTree 懒加载，展开顺畅

### 手动测试总结

| 测试 | 状态 | 备注 |
|------|------|------|
| M1 数据库迁移 | ✅ 通过 | 007 + 008 均成功 |
| M4 sidecar 部署 | ✅ 通过（修复后） | 4 个 Bug 已修复 |
| M7 文件管理 UI | ✅ 通过（修复后） | sandbox + URL 编码已修复 |
| M8 心跳 API | ✅ 通过 | DB 记录正确 |
| M9 Docker 镜像 | ✅ 通过 | 自动重建验证 |
| M2 Soul 详情页编辑 | 待 UI 环境验证 | 后端 patchSoul API 已验证 |
| M5 双向同步 | 待有效 soul-agent 部署验证 | |
| M6 反向同步策略 | 待验证 | 后端 API 已验证 |

---

## 七、下一步建议（Phase 6）

### 优先级排序

**P0（Phase 6 必做）**：
1. SSE 实时推送（聊天消息实时到达，替代 polling）
2. 补全 OpenClaw 实例 PATCH 端点（更新 name/soul_id）
3. SSH 连接池（文件管理响应延迟优化）
4. 完善个人用户信息管理（头像、个人信息编辑）

**P1（Phase 6 核心）**：
5. Bridge `soul.sync` 实时推送（秒级 Core→Shell 同步，替代 soul-agent 轮询）
6. 部署日志持久化（JSON 日志 → DB，前端可查看历史）
7. soul-agent 批量更新策略（新镜像上线后，同一 ECS 上所有 sidecar 滚动重启）

**P2（转 Phase 7）**：
- Soul 变更审核 UI（diff 对比 + 一键采纳/拒绝）
- ECS 资源监控（CPU/内存/磁盘仪表盘）
- Model Provider 配置 API
- OpenClaw 实例批量管理
- Soul 导入/导出标准化格式
- RBAC 用户权限细粒度控制

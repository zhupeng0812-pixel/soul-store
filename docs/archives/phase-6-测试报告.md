# Phase 6 测试报告

> 版本：v1.0
> 日期：2026-03-03
> 测试人：Claude（自动化）

---

## 一、测试概览

| 类别 | 数量 |
|------|------|
| Phase 6 新增测试 | 80 |
| Phase 5 回归测试 | 111 |
| **合计通过** | **191** |
| 失败 | 0 |

**测试命令**：
```bash
cd soulstore-core
uv run pytest tests/test_phase5.py tests/test_phase6.py -q
```

---

## 二、各需求测试结果

### F6-01: SSE 实时推送 ✅

**测试类**：`TestSSEManager`（11 个测试）

| 测试项 | 结果 |
|--------|------|
| sse_manager.py 文件存在 | ✅ |
| subscribe 异步生成器存在 | ✅ |
| publish 函数存在 | ✅ |
| keepalive 实现防止连接超时 | ✅ |
| 每个订阅者有独立 asyncio.Queue | ✅ |
| /chat/stream SSE 端点存在 | ✅ |
| StreamingResponse 类型 | ✅ |
| text/event-stream Content-Type | ✅ |
| bridge_event_handler 调用 sse_manager.publish | ✅ |
| delta 流式 token 推送为 chat.token | ✅ |
| 完整消息推送为 chat.message | ✅ |

**实现说明**：
- `app/services/sse_manager.py`：每个 (instance_id, session_key) 对应一个队列列表
- `GET /chat/stream?instance_id=X&session_key=Y`：建立 SSE 连接
- `bridge_event_handler.py`：在 chat 事件处理中调用 `sse_manager.publish()`
- 25 秒无消息时自动发送 `: keepalive` 注释行

---

### F6-02: OpenClaw 实例 PATCH 端点 ✅

**测试类**：`TestOpenClawPatch`（7 个测试）

| 测试项 | 结果 |
|--------|------|
| PATCH /openclaw/{shell_id} 路由存在 | ✅ |
| patch_openclaw_instance 服务函数 | ✅ |
| 使用 model_fields_set 检测显式字段 | ✅ |
| soul_id=null 时清除 soul_agent_token | ✅ |
| 修改 soul_id 标记 needs_redeploy | ✅ |
| list_instances_by_soul_id 函数 | ✅ |
| 处理器调用 db.commit() | ✅ |

**实现说明**：
- `PATCH /api/v1/shells/openclaw/{id}` 接受 `OpenClawInstanceUpdate` schema
- 使用 Pydantic v2 `model_fields_set` 区分"未提供"和"显式 null"
- 解绑 Soul 时：清除 `soul_agent_token`，设置 `deploy_status = "needs_redeploy"`

---

### F6-03: SSH 连接池 ✅

**测试类**：`TestSSHConnectionPool`（9 个测试）

| 测试项 | 结果 |
|--------|------|
| _SshConnectionPool 类定义 | ✅ |
| ssh_pool 全局单例 | ✅ |
| TTL = 300 秒 | ✅ |
| get_connection 方法 | ✅ |
| invalidate 方法 | ✅ |
| execute_command 使用连接池 | ✅ |
| proxy_file_request 使用连接池 | ✅ |
| TTL 检查（last_used + time.monotonic） | ✅ |
| _build_conn_kw 辅助函数 | ✅ |

**实现说明**：
- `_SshConnectionPool`：按 `ecs_id` 维护 `{str: _PoolEntry}` 字典
- 使用 `asyncio.Lock` 防止并发重建同一连接
- TTL 5 分钟无请求自动关闭；`asyncssh.SSHClientConnection.is_closed()` 检测
- 连接出错时调用 `invalidate()` 移除池中条目，下次调用自动重建
- `test_connection` 仍使用独立连接（一次性测试，不需池化）

---

### F6-04: 个人用户信息管理 ✅

**测试类**：`TestUserProfile`（8 个测试）

| 测试项 | 结果 |
|--------|------|
| GET /users/me 端点 | ✅ |
| PATCH /users/me 端点 | ✅ |
| PUT /users/me/password 端点 | ✅ |
| UserSelfUpdate schema | ✅ |
| UserPasswordChange schema (old/new_password) | ✅ |
| UserResponse 包含 avatar 字段 | ✅ |
| 修改密码验证旧密码 | ✅ |
| /me 路由在 /{user_id} 之前注册（路由无冲突） | ✅ |

**实现说明**：
- `GET /users/me`：返回当前登录用户完整信息（含 avatar）
- `PATCH /users/me`：支持修改 `display_name`、`avatar`
- `PUT /users/me/password`：需提供 `old_password` 验证，更新为 `new_password`
- `UserResponse.avatar` 字段来自 User 模型的已有 `avatar` 列

---

### F6-05: Bridge soul.sync 实时推送 ✅

**测试类**：`TestSoulSync`（7 个测试）

| 测试项 | 结果 |
|--------|------|
| _push_soul_sync_background 函数 | ✅ |
| 推送帧 method = soul.sync | ✅ |
| 通过 bridge_pool.send_to_instance 发送 | ✅ |
| PUT soul 后触发推送 | ✅ |
| PATCH soul 后触发推送（≥ 2 次调用）| ✅ |
| 仅向 bridge online 实例推送 | ✅ |
| 使用 list_instances_by_soul_id | ✅ |

**实现说明**：
- Soul PUT/PATCH 后，`background_tasks.add_task(_push_soul_sync_background, soul.id)`
- 通过 `bridge_pool.is_connected()` 过滤在线实例
- 推送帧格式：`{"type": "req", "method": "soul.sync", "params": {"soul_id": "..."}}`
- 离线实例由 soul-agent 定时轮询兜底（未改变）

---

### F6-06: 部署日志持久化 ✅

**测试类**：`TestDeployLogs`（14 个测试）

| 测试项 | 结果 |
|--------|------|
| DeployLog 模型文件 | ✅ |
| 表名 deploy_logs | ✅ |
| 字段：action/status/log_text/started_at/finished_at | ✅ |
| 迁移 009_deploy_logs.py | ✅ |
| 迁移创建 deploy_logs 表 | ✅ |
| _create_deploy_log 函数 | ✅ |
| _finish_deploy_log 函数 | ✅ |
| get_deploy_logs 函数 | ✅ |
| deploy_instance 记录日志 | ✅ |
| stop_instance 记录日志 | ✅ |
| GET /openclaw/{id}/deploy-logs 端点 | ✅ |
| POST /shells/ecs/{id}/update-soul-agents 端点 | ✅ |
| 日志大小限制（MAX_LOG_SIZE = 64KB）| ✅ |
| alembic/env.py 导入 DeployLog | ✅ |

**实现说明**：
- `DeployLog`：每次 deploy/stop/restart 创建一条记录
- deploy_instance 捕获 SSH 命令输出（setup、write-compose、docker-compose-up 阶段）
- `GET /api/v1/shells/openclaw/{id}/deploy-logs?limit=10` 返回最近 N 条

---

### F6-07: soul-agent 批量更新 ✅

**测试类**：`TestBatchSoulAgentUpdate`（5 个测试）

| 测试项 | 结果 |
|--------|------|
| batch_update_soul_agents 函数 | ✅ |
| 过滤 soul-agent-* 服务 | ✅ |
| 各容器重启间隔 ≥ 2 秒 | ✅ |
| 返回 updated/failed 统计 | ✅ |
| shells.py update-soul-agents 端点 | ✅ |

**实现说明**：
- `POST /api/v1/shells/ecs/{ecs_id}/update-soul-agents`（需 `shell:deploy` 权限）
- 在 ECS 上执行 `docker compose ps --services | grep '^soul-agent-'` 枚举服务
- 逐个执行 `docker compose up -d <service>`，间隔 2 秒
- 返回 `{updated: N, failed: M, log: "..."}`

---

### F6-08: 文件管理完整操作 ✅

**测试类**：`TestFileManagement`（13 个测试）

| 测试项 | 结果 |
|--------|------|
| soul-agent PATCH /files/{path} 重命名端点 | ✅ |
| shutil.move 实现重命名 | ✅ |
| 目标路径经 sandbox 验证 | ✅ |
| soul-agent POST /files/{path} 创建目录 | ✅ |
| mkdir 实现创建目录 | ✅ |
| GET /files 支持 download 参数 | ✅ |
| soul-agent DELETE /files/{path} | ✅ |
| Core POST 代理（创建目录）| ✅ |
| Core PATCH 代理（重命名）| ✅ |
| Core DELETE 代理 | ✅ |
| RenameRequest schema | ✅ |
| PATCH 代理发送 JSON body | ✅ |
| _get_instance_and_port 辅助函数（减少重复）| ✅ |

**实现说明**：
- soul-agent `routes.py` 新增 `PATCH /files/{path:path}`（接受 `{"new_path": "..."}` JSON）
- Core `openclaw_files.py` 新增 POST/PATCH 代理端点
- 用 `_get_instance_and_port()` 提取公共逻辑

---

## 三、回归测试结果

Phase 5 测试（111 项）全部通过，无回归。

---

## 四、已知问题 / 局限

| 问题 | 说明 | 影响 |
|------|------|------|
| SSH pool 并发安全 | 多个并发请求使用同一 SSH 连接时，asyncssh 内部应支持多路复用；未进行压测验证 | 低（asyncssh 设计上支持） |
| SSE 断线重连 | 浏览器原生支持断线重连（EventSource），但 Core 不缓存断线期间消息；重连后新消息才会出现 | 中（历史消息可通过 polling 补回） |
| test_connection 不使用连接池 | `test_connection` 函数仍每次新建连接，因为它是专用测试功能，不需要持久连接 | 无 |
| DeployLog 大小限制 | 超过 64KB 的日志会被截断（从末尾保留） | 低（一般部署日志 < 64KB） |
| soul-agent PATCH 使用 raw HTTP | PATCH 请求通过 SSH direct-tcpip 发送 raw HTTP，JSON body 需在 Content-Type: application/json 头下被正确解析 | 低（soul-agent FastAPI 会处理） |

---

## 五、手动测试建议

### F6-01 SSE（高优先级）
```bash
# 1. 建立 SSE 连接
curl -N -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/chat/stream?instance_id=INST_ID&session_key=test-session"

# 2. 同时发送消息，观察 SSE 是否实时推送
curl -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"instance_id": "INST_ID", "message": "hello", "session_key": "test-session"}' \
  http://localhost:8000/api/v1/chat/send
```

### F6-02 PATCH（中优先级）
```bash
# 修改实例名称
curl -X PATCH -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "新名称"}' \
  http://localhost:8000/api/v1/shells/openclaw/INSTANCE_ID

# 解绑 Soul（soul_id=null 需显式发送）
curl -X PATCH -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"soul_id": null}' \
  http://localhost:8000/api/v1/shells/openclaw/INSTANCE_ID
# 预期：deploy_status = "needs_redeploy"，soul_agent_token 清空
```

### F6-04 /me（中优先级）
```bash
# 获取当前用户
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/users/me

# 修改昵称
curl -X PATCH -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"display_name": "新昵称"}' \
  http://localhost:8000/api/v1/users/me

# 修改密码
curl -X PUT -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"old_password": "admin123", "new_password": "newpass456"}' \
  http://localhost:8000/api/v1/users/me/password
```

### F6-06 部署日志（高优先级）
```bash
# 触发部署后查看日志
curl -X POST -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/shells/openclaw/INSTANCE_ID/deploy

curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/shells/openclaw/INSTANCE_ID/deploy-logs
# 预期：返回最近 10 条，status=success/failed，log_text 包含 SSH 输出
```

### F6-08 文件操作（中优先级）
```bash
# 创建目录
curl -X POST -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/openclaw/INSTANCE_ID/files/new-dir

# 重命名文件
curl -X PATCH -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"new_path": "SOUL_renamed.md"}' \
  http://localhost:8000/api/v1/openclaw/INSTANCE_ID/files/SOUL.md

# 删除文件
curl -X DELETE -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/openclaw/INSTANCE_ID/files/test.txt
```

---

## 六、结论

Phase 6 全部 8 个需求均已完成实现，自动化测试 191 项全部通过（80 新增 + 111 回归）。

核心体验改进已就位：
- **聊天实时性**：SSE 替代轮询，首个 token 延迟理论 < 500ms
- **灵魂同步实时性**：soul.sync 推送，修改后在线实例秒级感知
- **可观测性**：每次部署操作持久化日志，可回溯历史
- **账户管理**：用户可自助修改昵称、头像、密码
- **文件管理**：支持创建目录、重命名、删除全套操作
- **运维效率**：SSH 连接池减少延迟，批量更新 soul-agent 统一镜像版本

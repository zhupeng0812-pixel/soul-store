# OpenClaw 本地手动注册改造总结

**日期**：2026-03-24  
**范围**：`soulstore-core`、`soul-agent`、文档

## 一、交付结果

本次已把“本地电脑运行 OpenClaw，并手动注册到 SoulStore Core”落成可用闭环，核心变化如下：

1. Core 支持创建 `source=local_manual` 的 OpenClaw 实例
2. `local_manual` 模式下不再要求 `ecs_id`
3. Core 新增 `POST /api/v1/shells/openclaw/{id}/register-local`
4. `soul-agent` 新增 `attach --instance-id <id>`，用于附着既有本地实例
5. `soul-agent sync --daemon` 支持 `--instance-id`，并会持续上报 `online` heartbeat
6. OpenClaw 实例响应新增：
   - `platform_os`
   - `chat_ready`
   - `chat_ready_blockers`
7. `POST /api/v1/chat/send` 对 `local_manual` 实例增加 ready 判定：
   - `bridge_connected`
   - `soul_id`
   - `instance.owner_id`
   - `Soul.owner_id`
   - `soul_agent_last_sync`
   - `soul_agent_status=online`

## 二、代码落点

本次主要修改：

1. `soulstore-core/app/schemas/shell.py`
2. `soulstore-core/app/services/openclaw_service.py`
3. `soulstore-core/app/api/shells.py`
4. `soulstore-core/app/api/chat.py`
5. `soul-agent/soul_agent/client/api_client.py`
6. `soul-agent/soul_agent/cli.py`
7. `soul-agent/README.md`

新增测试与文档：

1. `soulstore-core/tests/test_openclaw_local_manual.py`
2. `soul-agent/tests/test_cli_local_manual.py`
3. `docs/plans/openclaw/openclaw-005-local-openclaw-manual-registration-plan-v1.md`
4. `docs/helps/openclaw-local-manual-registration-guide-20260324.md`

## 三、测试结果

自动化测试：

```bash
cd soulstore-core
pytest tests/test_phase2.py tests/test_openclaw_local_manual.py tests/test_chat_runtime_observability.py tests/test_sync_service.py tests/test_openclaw_instance_requests.py -q

cd soul-agent
pytest tests/test_sync_engine.py tests/test_cli_local_manual.py -q
```

结果：

1. Core 相关测试 `21 passed`
2. soul-agent 相关测试 `6 passed`

本地 smoke test：

1. 使用本地 Core `http://127.0.0.1:8000`
2. 创建 `local_manual` 实例
3. 执行 `soul-agent login`
4. 执行 `soul-agent attach`
5. 执行 `soul-agent sync --daemon`
6. 让现有本地 OpenClaw bridge 临时认领该实例
7. 验证 `chat_ready=true`
8. 调用 `/api/v1/chat/send`
9. assistant 实际返回 `OK`

## 四、额外处理

在真实 smoke 中发现本地数据库版本落后于代码，缺少 `chat_sessions.model` 列。已执行：

```bash
cd soulstore-core
uv run alembic upgrade head
```

升级后，真实聊天调用恢复正常。

## 五、当前结论

这条链路现在已经可以按正式方式使用：

1. 服务端先创建 `local_manual` 实例
2. 本地用 `soul-agent attach + sync --daemon`
3. 本地 OpenClaw 通过 `soul-bridge-plugin` 连接 Core
4. 实例进入 `chat_ready=true`
5. Web / Desktop 可直接发起聊天

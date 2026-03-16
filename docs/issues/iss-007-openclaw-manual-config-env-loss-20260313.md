# ISS-007：OpenClaw 手工配置占位符导致 `runtime.env` 丢失，运行中实例仅 `restart` 无法重新注入环境变量

> 状态：**已修复（本地，未发布）**
> 发现日期：2026-03-13
> 修复日期：2026-03-13
> 影响范围：OpenClaw 实例手工 `openclaw.json` 配置、渠道配置更新、运行时 skill 配置更新、运行中实例自动生效链路
> 关联模块：`deploy_service.py`、`openclaw_config_service.py`、`shells.py`、`openclaw_files.py`

---

## 一、问题描述

线上实例在以下场景中可能启动失败：

1. 实例使用多 provider / 多 model 配置
2. 管理台进入 `openclaw.json` 编辑器
3. 从“平台生成预览”复制到“手工 openclaw.json 编辑区”
4. 保存为 `manual` 模式后重新部署，或修改配置后等待系统自动“重启生效”

容器内会出现类似日志：

```text
Config (.../openclaw.json): missing env var "STEP_3_5_FLASH_API_KEY"
Config (.../openclaw.json): missing env var "VERTEX_API_KEY"
[secrets] [SECRETS_RELOADER_DEGRADED] SecretRefResolutionError ...
Gateway failed to start: required secrets are unavailable
```

表面上看像是 OpenClaw 自身对 `${VAR}` 解析不稳定，实际根因在 SoulStore 的配置同步链路。

---

## 二、复现条件

较容易稳定复现的路径：

1. 实例已配置多个模型，例如 `step-3.5-flash`、`vertex`
2. 进入实例详情页的 `openclaw.json` 编辑器
3. 点击“复制到手工编辑区”
4. 保存为 `manual`
5. 手动重新部署，或在实例运行时触发配置更新接口

这时 `openclaw.json` 中通常会出现：

```json
{
  "models": {
    "providers": {
      "step-3.5-flash": { "apiKey": "${STEP_3_5_FLASH_API_KEY}" },
      "vertex": { "apiKey": "${VERTEX_API_KEY}" }
    }
  }
}
```

但对应远端 `runtime.env` 未必还包含这些变量。

---

## 三、根因分析

本次问题实际有两个串联 bug。

### 3.1 `manual` 模式没有把占位符重新补回 `runtime.env`

平台生成配置预览本身是脱敏后的，占位符来自后端 `build_redacted_config_view()`。

前端“复制到手工编辑区”时，使用的正是这个脱敏预览，因此用户保存到 `manual` 模式的 JSON 中天然会保留 `${STEP_3_5_FLASH_API_KEY}` 一类占位符。

问题在于旧的运行时文件生成逻辑里：

1. `generated` 模式会把 provider/channel secret 提取到 `runtime.env`
2. `manual` 模式只保留 `OPENCLAW_GATEWAY_TOKEN`、`SOULSTORE_BRIDGE_TOKEN`
3. 其它 `${VAR}` 不再回填

于是远端实际状态变成：

1. `openclaw.json` 里引用了 `${STEP_3_5_FLASH_API_KEY}`
2. `runtime.env` 里没有 `STEP_3_5_FLASH_API_KEY`
3. OpenClaw 启动时配置校验降级，但 secrets loader 视为启动前置条件失败
4. Gateway 直接退出

### 3.2 运行中实例的“自动生效”只做了 `docker compose restart`

配置保存接口会在实例运行中时自动调用一条“运行时生效”逻辑。

旧实现只是：

```bash
docker compose restart openclaw-<id>
```

这会重启现有容器进程，但不会重建容器，因此 `env_file` 里的新增变量并不保证重新注入。即使远端 `runtime.env` 已经改对了，运行中实例也可能继续沿用旧环境。

所以实际链路是：

1. 磁盘上的 `runtime.env` 被更新
2. 运行中的容器没有被 recreate
3. 进程重启后仍读不到新增 env
4. 继续报 `missing env var`

### 3.3 运行时 skill 配置更新也会踩到同一问题

`/openclaw/{id}/runtime-skills/{slug}` 会先读取远端 `openclaw.json`，再写回新的 skill 配置。

如果该实例本身处于 `manual` 模式，且 `openclaw.json` 中已包含 `${VAR}`，旧逻辑同样会在重写时丢失这些 env，因此这个入口也需要一起修。

---

## 四、修复方案

本次修复同时处理“占位符 env 回填”和“运行中实例重新建容器”两个问题。

### 4.1 为 `manual` 模式补充 secret env 继承与回填

后端新增了三层兜底：

1. 从 `manual` 配置中递归提取所有 `${VAR}` 占位符名
2. 优先使用实例保存的 `manual_secret_env`
3. 若当前请求同时拿得到 `generated_config`，则从生成配置中推导对应的 `runtime.env` 值并回填

这样即使手工配置来自脱敏预览，只要占位符来源于当前实例的生成配置，远端 `runtime.env` 就能重新拿到对应 secret。

### 4.2 `manual` 模式下也继续抽取明文 secret 到 `runtime.env`

修复后，`manual` 模式不再“原样写入全部 secret”：

1. 如果手工 JSON 中有明文 provider `apiKey`
2. 或渠道 secret（如 Discord token、Feishu appSecret）
3. 仍会在写远端前抽取到 `runtime.env`
4. 同时把远端实际落盘的 `openclaw.json` 改写为 `${VAR}`

这样 `manual` 模式与 `generated` 模式在远端 secret 落盘策略上重新保持一致。

### 4.3 自动生效改为 `up -d --force-recreate --no-deps`

运行中实例应用配置时，不再使用单纯的 `docker compose restart`，改为：

```bash
docker compose -f <compose> up -d --force-recreate --no-deps openclaw-<id>
```

这会：

1. 重新创建 OpenClaw 容器
2. 强制重新读取最新 `env_file`
3. 保持 sidecar 和其它 service 不被误重建

### 4.4 运行时 skill 配置更新路径读取现有 `runtime.env`

`openclaw_files.py` 新增对远端 `runtime.env` 的读取和解析：

1. 先读取当前远端 `runtime.env`
2. 把已有 env 作为 seed 再写回新的 `openclaw.json`
3. 避免 runtime skill 配置更新把 manual 模式下已有的 secret env 覆盖丢失

---

## 五、修改文件

本次本地改动涉及：

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/services/openclaw_config_service.py`
3. `soulstore-core/app/api/shells.py`
4. `soulstore-core/app/api/openclaw_files.py`
5. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
6. `soulstore-core/tests/test_deploy_service_recreate.py`
7. `soulstore-core/tests/test_openclaw_runtime_skills.py`

---

## 六、验证结果

本次在本地完成了针对性回归验证。

### 6.1 手动验证

执行：

```bash
cd soulstore-core
uv run python - <<'PY'
import asyncio
from types import SimpleNamespace
from uuid import uuid4

from app.services import deploy_service
from app.utils.crypto import encrypt_credential

instance = SimpleNamespace(
    id=uuid4(),
    ecs_id=uuid4(),
    gateway_token=encrypt_credential('gateway-token'),
    bridge_token='bridge-token',
    provision={},
    health={},
    deploy_status='online',
    bridge_connected=True,
)

generated_config = {
    'models': {
        'providers': {
            'step-3.5-flash': {'apiKey': 'step-secret'},
            'vertex': {'apiKey': 'vertex-secret'},
        }
    },
    'gateway': {'auth': {'token': 'gateway-token'}},
    'plugins': {'entries': {'soul-bridge': {'config': {'bridge': {'token': 'bridge-token'}, 'gateway': {'token': 'gateway-token'}}}}},
}
manual_config = {
    'models': {
        'providers': {
            'step-3.5-flash': {'apiKey': '${STEP_3_5_FLASH_API_KEY}'},
            'vertex': {'apiKey': '${VERTEX_API_KEY}'},
        }
    },
    'gateway': {'auth': {'token': '${OPENCLAW_GATEWAY_TOKEN}'}},
    'plugins': {'entries': {'soul-bridge': {'config': {'bridge': {'token': '${SOULSTORE_BRIDGE_TOKEN}'}, 'gateway': {'token': '${OPENCLAW_GATEWAY_TOKEN}'}}}}},
}

manual_env = deploy_service.update_manual_secret_env(instance, manual_config, generated_config)
_, runtime_env = deploy_service._build_runtime_config_artifacts(instance, manual_config, 'manual')
print('manual_env_ok', sorted(runtime_env))

commands = []
async def fake_create_deploy_log(*args, **kwargs):
    return SimpleNamespace(id=uuid4())
async def fake_finish_deploy_log(*args, **kwargs):
    return None
async def fake_find_compose_file(*args, **kwargs):
    return '/opt/soulstore/instances/docker-compose-manual.yml'
async def fake_execute_command(db, ecs_id, command, timeout=30):
    commands.append(command)
    return SimpleNamespace(exit_code=0, stdout='', stderr='')

orig_create = deploy_service._create_deploy_log
orig_finish = deploy_service._finish_deploy_log
orig_find = deploy_service._find_compose_file
orig_exec = deploy_service.ssh_service.execute_command
try:
    deploy_service._create_deploy_log = fake_create_deploy_log
    deploy_service._finish_deploy_log = fake_finish_deploy_log
    deploy_service._find_compose_file = fake_find_compose_file
    deploy_service.ssh_service.execute_command = fake_execute_command
    class FakeDB:
        async def flush(self):
            return None
    asyncio.run(deploy_service.restart_instance(FakeDB(), instance))
    print('restart_cmd_ok', commands[-1])
finally:
    deploy_service._create_deploy_log = orig_create
    deploy_service._finish_deploy_log = orig_finish
    deploy_service._find_compose_file = orig_find
    deploy_service.ssh_service.execute_command = orig_exec
PY
```

结果：

```text
manual_env_ok ['OPENCLAW_GATEWAY_TOKEN', 'SOULSTORE_BRIDGE_TOKEN', 'STEP_3_5_FLASH_API_KEY', 'VERTEX_API_KEY']
restart_cmd_ok export PATH=... && docker compose -f /opt/soulstore/instances/docker-compose-manual.yml up -d --force-recreate --no-deps openclaw-<short-id>
```

说明：

1. `manual` 模式下占位符 env 已能回填到 `runtime.env`
2. 运行中实例应用配置时，命令已从 `restart` 切为 `up -d --force-recreate --no-deps`

### 6.2 后端测试

执行：

```bash
cd soulstore-core
uv run pytest tests/test_openclaw_deploy_baseline.py \
  tests/test_deploy_service_recreate.py \
  tests/test_openclaw_runtime_skills.py \
  tests/test_openclaw_config_service.py
```

结果：

```text
20 passed
```

新增覆盖点包括：

1. `manual` 模式占位符可从已保存 env 中回填
2. `manual_secret_env` 可从生成配置自动回填
3. `restart` 路径已改为 `up -d --force-recreate --no-deps`
4. runtime skill 更新路径适配 `runtime.env` 读取

### 6.3 语法检查

执行：

```bash
cd soulstore-core
uv run python -m py_compile \
  app/services/deploy_service.py \
  app/services/openclaw_config_service.py \
  app/api/shells.py \
  app/api/openclaw_files.py
```

结果：通过。

---

## 七、待办

本次修复已覆盖后端真实生效链路，但还有两项建议继续处理：

1. 前端 `openclaw.json` 编辑器当前“复制到手工编辑区”仍复制脱敏预览，虽然现在后端已能兜底，但 UI 文案和交互仍建议补充“占位符由平台自动回填到 runtime.env”的说明，或提供“复制可编辑原始基线”的专用接口。
2. 生产环境发布后，建议补一条 acceptance log，记录真实远端实例的 `openclaw.json`、`runtime.env` 和容器 recreate 时间，作为这次修复的上线验收记录。

---

## 八、上线注意事项

发布后建议重点验证三条链路：

1. 已存在的 `manual` 模式实例重新部署后，`runtime.env` 是否补出缺失变量
2. 运行中的实例修改 `openclaw.json` 后，容器是否确实重新创建而不是仅重启进程
3. runtime skill 开关/配置更新后，实例是否仍能正常启动

推荐上线后抽查：

1. 远端 `openclaw.json`
2. 同目录 `runtime.env`
3. `docker inspect <container>` 里的容器重建时间
4. 实例详情页 deploy log 中的 compose 命令

---

## 九、结论

这次问题不是 OpenClaw 对缺失 env 的处理变了，而是平台自己把“脱敏预览 JSON”和“运行时 env 注入”拆成了两套不一致的链路。

修复后：

1. `manual` 模式重新具备 secret env 回填能力
2. 运行中实例应用配置时会真正 recreate 容器
3. runtime skill 的旁路配置更新不会再顺手把 `runtime.env` 清空

这三处一起修完后，`STEP_3_5_FLASH_API_KEY` / `VERTEX_API_KEY` 这类 provider env 丢失问题应当收敛。

---

*Issue 记录时间：2026-03-13*

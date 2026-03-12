# SEC-013 实施计划：openclaw.json 配置加固

## 1. 变更文件清单

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `soulstore-core/app/services/deploy_service.py` | 修改 | 主改动：`generate_openclaw_config()` 新增配置段 |
| `soulstore-core/app/services/openclaw_config_service.py` | 修改 | 新增 `get_agent_defaults()` 读取 provision 中的可配置项 |
| `soulstore-core/tests/test_model_names.py` | 修改 | 新增测试覆盖 9 项配置变更 |

## 2. 实施步骤

### Step 1: deploy_service.py — generate_openclaw_config()

#### 1a. plugins.allow（P0-1）

在 config 字典的 `plugins` 段始终输出 `allow` 列表：

```python
# 当前
"plugins": {
    "load": {"paths": [...]},
    "entries": {...}
}

# 改为
"plugins": {
    "allow": ["soul-bridge"],  # 始终输出
    "load": {"paths": [...]},
    "entries": {...}
}
```

如果启用了 diagnostics-otel，也加入 allow 列表（当前逻辑已有，需合并）。

#### 1b. 移除 env 段（P0-2）

当前 `_collect_openclaw_builtin_env()` 收集明文 API key 写入 `env` 段。
Docker `runtime.env` 已通过 env_file 注入相同变量，OpenClaw 会从进程环境读取 `${VAR}`。

改动：`generate_openclaw_config()` 中删除 `env` 段的输出：

```python
# 删除这段
builtin_env = _collect_openclaw_builtin_env(instance, instance_models)
if builtin_env:
    config["env"] = builtin_env
```

注意：`_collect_openclaw_builtin_env()` 函数保留不删除，因为 `generate_compose()` 中
也用它来构造 `runtime.env` 文件内容。只是不再把结果写进 `openclaw.json`。

#### 1c. model.fallbacks（P0-3）

在多模型路径中，将非默认模型按 sort_order 生成 fallbacks 列表：

```python
# 在 instance_models 遍历后
fallback_names = []
for runtime_ref in derive_instance_runtime_model_refs(instance_models):
    im = runtime_ref.binding
    if not im.is_default:
        fallback_names.append(runtime_ref.full_name)

if fallback_names:
    config["agents"]["defaults"]["model"]["fallbacks"] = fallback_names
```

#### 1d. agents.defaults 新增字段（P1-4/5）

```python
"agents": {
    "defaults": {
        ...
        "timeoutSeconds": 300,
        "sandbox": {"mode": "off"},
    }
}
```

#### 1e. tools 段（P1-6）

在 config 字典中新增：

```python
config["tools"] = {
    "loopDetection": {
        "enabled": True,
        "warningThreshold": 10,
        "criticalThreshold": 20,
        "globalCircuitBreakerThreshold": 30,
    }
}
```

#### 1f. session 段（P1-7）

```python
config["session"] = {
    "reset": {"mode": "idle", "idleMinutes": 120},
    "maintenance": {"mode": "enforce", "pruneAfter": "7d", "maxEntries": 200},
}
```

#### 1g. browser 段（P1-8）

```python
config["browser"] = {"enabled": False}
```

后续 UI 排期后，从 `instance.provision.openclaw_settings.agent_defaults.browser_enabled` 读取。

#### 1h. gateway.controlUi（P1-9）

```python
config["gateway"]["controlUi"] = {"enabled": False}
```

### Step 2: openclaw_config_service.py

新增辅助函数 `get_agent_defaults(instance)` 从 provision 读取可配置的 agent 默认项，
为后续 UI 预留接口：

```python
def get_agent_defaults(instance) -> dict:
    """从 provision.openclaw_settings.agent_defaults 读取管理员配置的 agent 默认项。"""
    settings = (instance.provision or {}).get("openclaw_settings", {})
    return settings.get("agent_defaults", {})
```

### Step 3: 测试

在 `tests/test_model_names.py` 新增测试函数，验证：
1. plugins.allow 始终包含 soul-bridge
2. env 段不存在
3. 多模型场景 fallbacks 正确生成
4. sandbox.mode == "off"
5. timeoutSeconds == 300
6. tools.loopDetection.enabled == true
7. session 段存在且字段正确
8. browser.enabled == false
9. controlUi.enabled == false

## 3. 风险评估

| 风险 | 影响 | 缓解 |
|------|------|------|
| 移除 `env` 段后 `${VAR}` 无法解析 | API key 不可用 | Docker env_file 已注入相同变量；验证现有实例 runtime.env 完整 |
| `sandbox.mode: off` 导致工具在容器内无隔离运行 | 工具可访问容器文件系统 | 容器本身即隔离边界，且 workspace 已挂载为独立 volume |
| `browser.enabled: false` 影响需要浏览器的实例 | 浏览器工具不可用 | 后续 UI 提供开关；需要时管理员可通过手动配置覆盖 |

## 4. 兼容性

- 已部署实例：配置变更在下次重新部署/配置同步时生效，不影响正在运行的实例
- 手动配置模式（`config_mode: "manual"`）：不受影响，管理员手动配置优先
- 本地开发（`openclaw-local/`）：使用独立模板，不受此变更影响

# SEC-013 实施计划：openclaw.json 配置加固

**状态：已完成** · 2026-03-13

## 1. 变更文件清单

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `soulstore-core/app/services/deploy_service.py` | 修改 | `generate_openclaw_config()` 新增 9 项配置段；`browser.enabled` 从 provision 动态读取 |
| `soulstore-core/app/services/openclaw_service.py` | 修改 | `patch_openclaw_instance()` 新增 `browser_enabled` 处理，写入 provision |
| `soulstore-core/app/schemas/shell.py` | 修改 | `OpenClawInstanceUpdate` 新增 `browser_enabled` 字段 |
| `soulstore-core/tests/test_model_names.py` | 修改 | 新增 `TestSec013ConfigHardening`（11 项测试）；修复已有测试适配 |
| `soulstore-core/tests/test_openclaw_deploy_baseline.py` | 修改 | 适配 `controlUi` 断言 |
| `soul-ui/src/types/index.ts` | 修改 | `OpenClawInstanceUpdate` 新增 `browser_enabled` |
| `soul-ui/src/api/openclaw.ts` | 修改 | `patchOpenClawInstance` 支持 `browser_enabled` |
| `soul-ui/src/views/openclaw/OpenClawCreateView.vue` | 修改 | 新增运行时设置区域（浏览器开关 + 备选模型排序） |
| `soul-ui/src/views/openclaw/OpenClawDetailView.vue` | 修改 | 模型列表增加排序按钮 + 运行时设置卡片（浏览器开关） |
| `docs/requirements/sec/sec-013-*.md` | 修改 | 更新验收标准 |
| `docs/plans/sec/sec-013-*.md` | 修改 | 标记已完成，补充实际实施内容 |

## 2. 实施步骤（已完成）

### Step 1: deploy_service.py — generate_openclaw_config()

| 项 | 变更 | 状态 |
|----|------|------|
| P0-1 `plugins.allow` | 始终输出 `["soul-bridge"]` | done |
| P0-2 移除 `env` 段 | 删除 `config["env"]` 赋值，保留 `_collect_openclaw_builtin_env()` 供 compose 使用 | done |
| P0-3 `model.fallbacks` | 非默认模型按 sort_order 生成 fallbacks 列表 | done |
| P1-4 `sandbox.mode` | `{"mode": "off"}` | done |
| P1-5 `timeoutSeconds` | `300` | done |
| P1-6 `tools.loopDetection` | 开启，阈值 10/20/30 | done |
| P1-7 `session` | idle reset 120min + maintenance enforce 7d | done |
| P1-8 `browser.enabled` | 从 `instance.provision.openclaw_settings.agent_defaults.browser_enabled` 动态读取，默认 false | done |
| P1-9 `gateway.controlUi` | `{"enabled": false}` | done |

### Step 2: browser_enabled 后端支持

- `OpenClawInstanceUpdate` schema 新增 `browser_enabled: bool | None = None`
- `patch_openclaw_instance()` 将值存入 `instance.provision.openclaw_settings.agent_defaults.browser_enabled`
- `generate_openclaw_config()` 动态读取 provision 中的值

### Step 3: 前端 UI

**创建页（OpenClawCreateView）：**
- 新增 "3. 运行时设置" 折叠区域，含浏览器工具开关（默认开启）
- 多模型场景下显示"备选模型优先级"排序面板，支持 ▲/▼ 上下调整
- 确认区域展示浏览器状态
- 创建后通过 PATCH 保存 browser_enabled

**详情页（OpenClawDetailView）：**
- 模型列表每行增加 ▲/▼ 排序按钮，显示"备选 N"标签
- 模型列表上方增加排序说明文案
- 新增"运行时设置"卡片，含浏览器工具开关
- 修改后提示重新部署

### Step 4: 测试

27 项测试全部通过：
- `test_model_names.py`：19 passed（含 `TestSec013ConfigHardening` 11 项）
- `test_openclaw_deploy_baseline.py`：8 passed

## 3. 风险评估

| 风险 | 影响 | 缓解 |
|------|------|------|
| 移除 `env` 段后 `${VAR}` 无法解析 | API key 不可用 | Docker env_file 已注入相同变量；验证现有实例 runtime.env 完整 |
| `sandbox.mode: off` 导致工具在容器内无隔离运行 | 工具可访问容器文件系统 | 容器本身即隔离边界，且 workspace 已挂载为独立 volume |
| `browser.enabled` 默认 true（创建时） | 资源占用 | 管理员可在创建/详情页关闭；deploy_service 默认 false 兜底 |

## 4. 兼容性

- 已部署实例：配置变更在下次重新部署/配置同步时生效，不影响正在运行的实例
- 手动配置模式（`config_mode: "manual"`）：不受影响，管理员手动配置优先
- 本地开发（`openclaw-local/`）：使用独立模板，不受此变更影响
- 无 provision 的旧实例：`browser.enabled` fallback 为 `false`，行为与升级前一致

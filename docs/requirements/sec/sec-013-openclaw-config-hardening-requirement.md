# SEC-013: openclaw.json 配置加固

## 1. 背景

根据 OpenClaw 官方配置参考文档（https://docs.openclaw.ai/gateway/configuration-reference）与当前
生成配置的差距分析（`docs/helps/openclaw-json-config-gap-analysis-20260312.md`），当前
`deploy_service.py:generate_openclaw_config()` 生成的配置存在多项安全与稳定性缺陷。

## 2. 范围

本需求仅涉及 **配置生成逻辑**（`soulstore-core`），不涉及前端 UI 变更。

### 2.1 P0 — 立即修复

| # | 项目 | 问题 | 目标 |
|---|------|------|------|
| 1 | `plugins.allow` | 未声明，每次启动警告 | 始终输出 `["soul-bridge"]` |
| 2 | `env` 段明文 key | 重复落盘，扩大泄露面 | 移除 `env` 段，统一由 Docker env_file 注入 |
| 3 | `model.fallbacks` | 未生成 fallback 链 | 从实例绑定的非默认模型自动生成 |

### 2.2 P1 — 短期补齐

| # | 项目 | 问题 | 目标 |
|---|------|------|------|
| 4 | `agents.defaults.sandbox` | 未设置，默认 `non-main` | 容器化场景设为 `off` |
| 5 | `agents.defaults.timeoutSeconds` | 未设置，默认 600s | 显式设为 300s |
| 6 | `tools.loopDetection` | 未启用 | 开启，防止 agent 循环 |
| 7 | `session` | 整段缺失 | 添加 idle reset + maintenance |
| 8 | `browser.enabled` | 默认 true，容器内无浏览器 | 默认设为 false |
| 9 | `gateway.controlUi` | 未设置 | 设为 `enabled: false` |

### 2.3 需界面操作的项（已完成）

- `browser.enabled`：默认 `true`（创建时默认开启），管理员可在创建/编辑实例时通过 UI 开关控制
- `model.fallbacks`：从 instance_models 非默认模型按 sort_order 生成；管理员可在创建页和详情页通过上下箭头排序

存储位置：`instance.provision.openclaw_settings.agent_defaults`

## 3. 验收标准

1. 生成的 `openclaw.json` 包含 `plugins.allow: ["soul-bridge"]`
2. 生成的 `openclaw.json` 不包含 `env` 段（或 `env` 段为空）
3. 当实例绑定多个模型时，非默认模型出现在 `agents.defaults.model.fallbacks` 中
4. `agents.defaults.sandbox.mode` 为 `"off"`
5. `agents.defaults.timeoutSeconds` 为 `300`
6. `tools.loopDetection.enabled` 为 `true`
7. `session.reset.mode` 为 `"idle"`，`session.maintenance.mode` 为 `"enforce"`
8. `browser.enabled` 从 `provision.openclaw_settings.agent_defaults.browser_enabled` 读取
9. `gateway.controlUi.enabled` 为 `false`
10. 所有现有测试通过
11. 新增测试覆盖上述 9 项 + browser_enabled 从 provision 读取
12. 创建页：运行时设置区域含浏览器开关（默认开启）+ 备选模型排序
13. 详情页：模型配置 Tab 含上下箭头排序 + 浏览器开关

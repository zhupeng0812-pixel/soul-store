# Phase 9 测试报告

> 生成时间：2026-03-04  
> 运行命令：`cd soulstore-core && uv run pytest tests/test_phase9.py -v`  
> 耗时：16.67s  
> 结果：**41 passed / 0 failed / 0 error**

---

## 测试汇总

| 模块 | 用例数 | 通过 | 失败 |
|------|--------|------|------|
| TestModelProviderCRUD | 7 | 7 | 0 |
| TestModelCRUD | 9 | 9 | 0 |
| TestInstanceModels | 3 | 3 | 0 |
| TestModelTest | 5 | 5 | 0 |
| TestPlayground | 9 | 9 | 0 |
| TestDataQuality | 4 | 4 | 0 |
| TestLLMAdapterUnit | 4 | 4 | 0 |
| **合计** | **41** | **41** | **0** |

---

## 详细结果

### TestModelProviderCRUD — 模型供应商 CRUD

| 用例 | 状态 | 说明 |
|------|------|------|
| test_list_providers_returns_builtins | ✅ PASSED | 迁移后存在 4 个内置供应商（anthropic / openai / google / deepseek），`is_builtin=true` |
| test_list_providers_filter_enabled | ✅ PASSED | `?enabled=true` 过滤正常，结果中所有供应商 `enabled=true` |
| test_create_custom_provider | ✅ PASSED | 创建自定义供应商，返回 201，`has_api_key=true`，`is_builtin=false` |
| test_get_provider | ✅ PASSED | 按 ID 获取供应商详情 |
| test_update_provider | ✅ PASSED | 更新 `display_name`、`base_url` 生效 |
| test_delete_custom_provider | ✅ PASSED | 删除自定义供应商返回 204，再 GET 返回 404 |
| test_cannot_delete_builtin_provider | ✅ PASSED | 删除内置供应商返回 400，业务约束保护正常 |
| test_provider_requires_auth | ✅ PASSED | 未认证访问返回 401 |

### TestModelCRUD — 模型目录 CRUD

| 用例 | 状态 | 说明 |
|------|------|------|
| test_list_all_models | ✅ PASSED | 内置种子数据 ≥ 8 条（4 供应商 × 2 模型）|
| test_list_models_has_provider_info | ✅ PASSED | 每个模型响应包含 `provider` 嵌套对象和 `full_name`（`{provider}/{model_id}`）|
| test_list_models_filter_enabled | ✅ PASSED | `?enabled=true` 过滤生效 |
| test_list_models_search | ✅ PASSED | `?search=claude` 搜索精确命中，结果 model_id 或 display_name 均含 "claude" |
| test_create_model_under_provider | ✅ PASSED | 在 anthropic 下创建模型，reasoning / input_modalities / context_window 字段正确 |
| test_get_model | ✅ PASSED | 按 ID 获取模型详情 |
| test_update_model | ✅ PASSED | 更新 gpt-4o-mini 的 display_name 和 max_tokens |
| test_delete_model | ✅ PASSED | 删除模型返回 204 |
| test_list_models_by_provider | ✅ PASSED | 按供应商列出模型，结果 `provider.name` 均一致 |

### TestInstanceModels — 实例模型关联

| 用例 | 状态 | 说明 |
|------|------|------|
| test_set_instance_models | ✅ PASSED | 批量设置 2 个模型，仅 1 个 `is_default=true` |
| test_get_instance_models | ✅ PASSED | 获取实例关联模型列表，含嵌套模型信息 |
| test_replace_instance_models | ✅ PASSED | 整体替换：原 2 个模型替换为 1 个，旧记录清除 |

### TestModelTest — 连通性 / 单点测试

| 用例 | 状态 | 说明 |
|------|------|------|
| test_test_connection_bad_key | ✅ PASSED | 无效 API Key → `success=false`，`latency_ms>0`，返回 200 |
| test_test_connection_bad_url | ✅ PASSED | 不可达 URL → `success=false`，网络异常优雅处理 |
| test_test_model_completion_bad | ✅ PASSED | 无效配置测试模型 → `success=false` |
| test_test_saved_provider | ✅ PASSED | 对已保存供应商执行测试，响应结构含 `success`、`latency_ms` |
| test_test_saved_model | ✅ PASSED | 对已保存模型执行测试，响应结构正确 |

### TestPlayground — Playground 会话与消息

| 用例 | 状态 | 说明 |
|------|------|------|
| test_create_session | ✅ PASSED | 创建会话，`message_count=0`，`model` 嵌套完整 |
| test_list_sessions | ✅ PASSED | 列出当前用户会话，至少 1 条 |
| test_get_session | ✅ PASSED | 按 ID 获取会话，title 字段匹配 |
| test_delete_session | ✅ PASSED | 软删除会话，再 GET 返回 404 |
| test_send_message_saves_user_msg | ✅ PASSED | 发送消息后立即返回 user 消息，role/content/session_id 正确 |
| test_get_messages | ✅ PASSED | 获取消息列表，第一条为 user 消息 |
| test_session_not_found | ✅ PASSED | 访问不存在会话返回 404 |
| test_stream_endpoint_exists | ✅ PASSED | SSE 端点返回 200，Content-Type 含 `text/event-stream` |
| test_playground_requires_auth | ✅ PASSED | 未认证访问返回 401 |

### TestDataQuality — 数据完整性

| 用例 | 状态 | 说明 |
|------|------|------|
| test_builtin_models_have_correct_fields | ✅ PASSED | 4 个内置供应商下的模型均有 context_window / max_tokens / cost_input / cost_output |
| test_model_full_name_format | ✅ PASSED | `full_name` 格式为 `provider_name/model_id`，严格匹配 |
| test_provider_model_count | ✅ PASSED | `model_count` 字段与实际 `/provider/{id}/models` 返回数量一致 |
| test_reasoning_models_flagged | ✅ PASSED | gemini-2.5-flash / gemini-2.5-pro / deepseek-reasoner 的 `reasoning=true` |

### TestLLMAdapterUnit — LLM 适配器单元测试

| 用例 | 状态 | 说明 |
|------|------|------|
| test_adapter_singleton_exists | ✅ PASSED | `llm_adapter` 模块级单例存在 |
| test_unsupported_api_type_test | ✅ PASSED | 未知 api_type 调用 `test_connection` 返回 `success=false`，message 含 "Unsupported" |
| test_unsupported_api_type_stream_raises | ✅ PASSED | 未知 api_type 调用 `chat_completion_stream` 抛出 `ValueError` |

---

## 测试环境说明

- **运行方式**：ASGI 内存传输（`httpx.ASGITransport`），无需启动独立服务
- **数据库**：NullPool 模式，每次测试用真实 PostgreSQL（非 Mock）
- **认证**：通过 `admin / admin123` 登录获取 JWT，注入请求头
- **LLM 调用**：测试模式（`SOULSTORE_TEST=1`）下跳过真实 LLM 网络请求，避免超时

### 测试模式特殊处理

| 场景 | 生产行为 | 测试行为 |
|------|----------|----------|
| Playground `/send` 后台 LLM 调用 | 异步调用真实 LLM API，SSE 推流 | 跳过背景任务，直接返回用户消息 |
| SSE `/stream` 端点 | 持续推送 token，25s keepalive | 立即返回一次 keepalive 后关闭 |
| 连通性测试（bad key/url） | 真实 HTTP 请求，返回错误 | 同生产，发真实请求（OpenAI/Anthropic 返回 401 即可） |

---

## 手动测试建议

### 前置条件

1. 启动后端服务：`cd soulstore-core && uv run uvicorn app.main:app --reload`
2. 启动前端：`cd soul-ui && npm run dev`
3. 用 admin 账号登录

### T1. 模型供应商管理（`/settings/model-providers`）

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 打开供应商管理页 | 列表显示 4 个内置供应商（Anthropic / OpenAI / Google / DeepSeek） |
| 2 | 点击 Anthropic 的「编辑」 | 表单弹出，api_type、base_url 预填正确，API Key 显示为空（已加密存储） |
| 3 | 填写 Anthropic API Key，点击「测试连接」 | 显示测试中 spinner；成功时显示绿色标签 + 延迟（如 423ms），失败时显示红色错误详情 |
| 4 | 点击「添加供应商」，填写名称 `stepfun`、api_type `openai-completions`、base_url `https://api.stepfun.com/v1` | 创建成功，列表出现新供应商 |
| 5 | 尝试删除 Anthropic（内置）| 弹出错误提示「内置供应商不可删除」|
| 6 | 删除步骤 4 创建的 stepfun 供应商 | 成功删除，列表中消失 |

### T2. 模型目录管理（`/settings/models`）

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 打开模型管理页 | 按供应商分组展示 8+ 条内置模型，每组可折叠 |
| 2 | 点击 `claude-sonnet-4-20250514` 的编辑 | 表单显示完整字段：context_window=200000, cost_input=3.0, reasoning=false |
| 3 | 在 Anthropic 下点击「添加模型」，填写 model_id 和 display_name，点击「测试模型」 | 若有 API Key 则调用真实 API，返回测试结果；若无 Key 则显示失败（认证失败） |
| 4 | 启用/禁用切换 | 列表中模型状态标签即时更新 |
| 5 | 搜索 `gemini` | 过滤显示 Google 下的 Gemini 模型 |

### T3. OpenClaw 创建（Step 2 多模型选择）

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 进入创建 OpenClaw 实例，完成 Step 1（名称/ECS） | 进入 Step 2 模型选择 |
| 2 | Step 2 展示所有已启用模型，按供应商分组展示 Checkbox | 每个供应商一个折叠面板，可多选模型 |
| 3 | 勾选 2 个不同供应商的模型（如 claude-sonnet-4 + gpt-4o） | 底部已选模型摘要更新，默认模型 Radio 出现 |
| 4 | 点选一个模型作为默认模型 | Radio 选中，其他取消 |
| 5 | 为某个模型展开实例级 API Key 输入框，填入覆盖 Key | 输入框接受输入 |
| 6 | 点击「下一步」进入 Step 3 确认，最终创建 | 实例创建成功，`instance_models` 关联写入 |

### T4. Playground 模型测试（`/playground`）

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 打开 Playground 页面 | 左栏显示会话列表（初始为空），右栏显示欢迎提示 |
| 2 | 点击「新建会话」，选择一个有 API Key 的模型 | 会话创建成功，右栏切换到对话区 |
| 3 | 填写 System Prompt，调整 Temperature 滑块 | 参数面板实时响应 |
| 4 | 输入 "你好" 并发送 | 左侧消息列表出现用户消息；SSE 接入后 assistant 消息流式打字显示 |
| 5 | 等待响应完成 | 消息底部显示性能指标：`TTFT: Xms | 耗时: Xs | 输入: X tok | 输出: X tok` |
| 6 | 点击停止生成（流式进行中）| SSE 连接断开，assistant 消息保存当前已生成内容 |
| 7 | 切换到另一个模型，创建新会话 | 新会话独立，历史消息不混用 |
| 8 | 在会话列表中删除一个会话 | 确认后列表消失，访问该会话返回 404 |

### T5. openclaw.json 生成验证

| 步骤 | 操作 | 预期结果 |
|------|------|----------|
| 1 | 找一个已关联多模型的 OpenClaw 实例，查看 openclaw.json | 生成的 JSON 中 `models.providers` 包含多个供应商配置 |
| 2 | 检查 `agents.defaults.model.primary` | 值为 `{provider_name}/{model_id}` 格式（如 `anthropic/claude-sonnet-4-20250514`）|
| 3 | 检查实例级 API Key 覆盖 | 设置了实例级 Key 的模型使用实例 Key；未设置的使用供应商 Key |

---

## 已知限制与注意事项

1. **测试模式下 Playground 不调用真实 LLM**：`SOULSTORE_TEST=1` 时背景任务跳过，SSE 流端点立即关闭。生产环境需要配置真实 API Key 才能验证完整流式响应
2. **连通性测试依赖网络**：`test_test_connection_bad_key` 和 `test_test_model_completion_bad` 会发出真实 HTTP 请求到 OpenAI（预期返回 401），若测试环境无法访问外网会失败
3. **内置供应商无默认 API Key**：迁移脚本不写入 API Key，需要在供应商管理页手动填入才能使连通性测试和 Playground 真实调用

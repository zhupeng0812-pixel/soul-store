# Phase 9 测试报告

> 生成时间：2026-03-04  
> 运行命令：`cd soulstore-core && uv run pytest tests/test_phase9.py -v`  
> 耗时：~19s  
> 结果：**47 passed / 0 failed / 0 error**

---

## 自动化测试汇总

| 模块 | 用例数 | 通过 | 失败 |
|------|--------|------|------|
| TestModelProviderCRUD | 8 | 8 | 0 |
| TestModelCRUD | 9 | 9 | 0 |
| TestInstanceModels | 3 | 3 | 0 |
| TestModelTest | 5 | 5 | 0 |
| TestPlayground | 9 | 9 | 0 |
| TestDataQuality | 4 | 4 | 0 |
| TestLLMAdapterUnit | 3 | 3 | 0 |
| TestHealthMonitor | 3 | 3 | 0 |
| TestSystemPromptTemplates | 3 | 3 | 0 |
| **合计** | **47** | **47** | **0** |

---

## 详细结果

### TestModelProviderCRUD — 模型供应商 CRUD

| 用例 | 状态 | 说明 |
|------|------|------|
| test_list_providers_returns_builtins | ✅ | 迁移后存在 4 个内置供应商（anthropic / openai / google / deepseek） |
| test_list_providers_filter_enabled | ✅ | `?enabled=true` 过滤正常 |
| test_create_custom_provider | ✅ | 创建自定义供应商，`has_api_key=true`，`is_builtin=false` |
| test_get_provider | ✅ | 按 ID 获取供应商详情 |
| test_update_provider | ✅ | 更新 `display_name`、`base_url` 生效 |
| test_delete_custom_provider | ✅ | 删除自定义供应商返回 204，再 GET 返回 404 |
| test_cannot_delete_builtin_provider | ✅ | 删除内置供应商返回 400，业务约束保护正常 |
| test_provider_requires_auth | ✅ | 未认证访问返回 401 |

### TestModelCRUD — 模型目录 CRUD

| 用例 | 状态 | 说明 |
|------|------|------|
| test_list_all_models | ✅ | 内置种子数据 ≥ 8 条 |
| test_list_models_has_provider_info | ✅ | 每个模型响应包含 `provider` 嵌套对象和 `full_name` |
| test_list_models_filter_enabled | ✅ | `?enabled=true` 过滤生效 |
| test_list_models_search | ✅ | `?search=claude` 精确命中 |
| test_create_model_under_provider | ✅ | reasoning / input_modalities / context_window 字段正确 |
| test_get_model | ✅ | 按 ID 获取模型详情 |
| test_update_model | ✅ | 更新 display_name 和 max_tokens |
| test_delete_model | ✅ | 删除模型返回 204 |
| test_list_models_by_provider | ✅ | 按供应商列出模型，`provider.name` 均一致 |

### TestInstanceModels — 实例模型关联

| 用例 | 状态 | 说明 |
|------|------|------|
| test_set_instance_models | ✅ | 批量设置 2 个模型，仅 1 个 `is_default=true` |
| test_get_instance_models | ✅ | 获取实例关联模型列表，含嵌套模型信息 |
| test_replace_instance_models | ✅ | 整体替换：原 2 个模型替换为 1 个，旧记录清除 |

### TestModelTest — 连通性 / 单点测试

| 用例 | 状态 | 说明 |
|------|------|------|
| test_test_connection_bad_key | ✅ | 无效 API Key → `success=false`，`latency_ms>0` |
| test_test_connection_bad_url | ✅ | 不可达 URL → `success=false`，网络异常优雅处理 |
| test_test_model_completion_bad | ✅ | 无效配置测试模型 → `success=false` |
| test_test_saved_provider | ✅ | 已保存供应商执行测试，响应结构含 `success`、`latency_ms` |
| test_test_saved_model | ✅ | 已保存模型执行测试，响应结构正确 |

### TestPlayground — Playground 会话与消息

| 用例 | 状态 | 说明 |
|------|------|------|
| test_create_session | ✅ | 创建会话，`message_count=0`，`model` 嵌套完整 |
| test_list_sessions | ✅ | 列出当前用户会话，至少 1 条 |
| test_get_session | ✅ | 按 ID 获取会话，title 字段匹配 |
| test_delete_session | ✅ | 软删除会话，再 GET 返回 404 |
| test_send_message_saves_user_msg | ✅ | 发送消息后立即返回 user 消息，role/content/session_id 正确 |
| test_get_messages | ✅ | 获取消息列表，第一条为 user 消息 |
| test_session_not_found | ✅ | 访问不存在会话返回 404 |
| test_stream_endpoint_exists | ✅ | SSE 端点返回 200，Content-Type 含 `text/event-stream` |
| test_playground_requires_auth | ✅ | 未认证访问返回 401 |

### TestDataQuality — 数据完整性

| 用例 | 状态 | 说明 |
|------|------|------|
| test_builtin_models_have_correct_fields | ✅ | 内置模型均有 context_window / max_tokens / cost_input / cost_output |
| test_model_full_name_format | ✅ | `full_name` 格式为 `provider_name/model_id`，严格匹配 |
| test_provider_model_count | ✅ | `model_count` 字段与实际 `/provider/{id}/models` 返回数量一致 |
| test_reasoning_models_flagged | ✅ | gemini-2.5-flash / gemini-2.5-pro / deepseek-reasoner 的 `reasoning=true` |

### TestLLMAdapterUnit — LLM 适配器单元测试

| 用例 | 状态 | 说明 |
|------|------|------|
| test_adapter_singleton_exists | ✅ | `llm_adapter` 模块级单例存在 |
| test_unsupported_api_type_test | ✅ | 未知 api_type → `success=false`，message 含 "Unsupported" |
| test_unsupported_api_type_stream_raises | ✅ | 未知 api_type 调用 stream → 抛出 `ValueError` |

### TestHealthMonitor — 供应商健康监控

| 用例 | 状态 | 说明 |
|------|------|------|
| test_probe_provider | ✅ | 对供应商执行探测，返回 `success`/`latency_ms`/`error`，并更新 `last_check_at`/`last_check_ok` |
| test_get_health_logs | ✅ | 获取供应商健康日志列表，包含 `checked_at`/`success` |
| test_probe_all_admin_only | ✅ | 非管理员调用 `probe-all` 返回 403 |

### TestSystemPromptTemplates — 系统提示词模板

| 用例 | 状态 | 说明 |
|------|------|------|
| test_create_template | ✅ | 创建模板，返回 201，`name`/`content` 正确 |
| test_list_templates | ✅ | 列出模板，包含刚创建的条目 |
| test_update_template | ✅ | 更新内容，`updated_at` 变化，无 MissingGreenlet 错误 |

---

## 测试环境说明

- **运行方式**：ASGI 内存传输（`httpx.ASGITransport`），无需启动独立服务
- **数据库**：NullPool 模式，每次测试用真实 PostgreSQL（非 Mock）
- **认证**：通过 `admin / admin123` 登录获取 JWT，注入请求头
- **LLM 调用**：测试模式（`SOULSTORE_TEST=1`）下跳过真实 LLM 网络请求，避免超时

---

## 手动测试全量清单

> 前置条件：
> 1. `cd soulstore-core && uv run uvicorn app.main:app --reload`
> 2. `cd soul-ui && npm run dev`
> 3. 浏览器打开 `http://localhost:5173`，用 `admin / admin123` 登录
> 4. 至少准备 1 个可用的真实 API Key（如 OpenAI 或 Anthropic）

---

### T1. 模型供应商管理

**入口**：设置 → 模型供应商（`/settings/model-providers`）

| # | 操作 | 预期结果 |
|---|------|----------|
| 1.1 | 打开供应商管理页 | 列表显示 4 个内置供应商（Anthropic / OpenAI / Google / DeepSeek），各行显示 `is_builtin` 标签 |
| 1.2 | 点击任意供应商「编辑」 | 弹出编辑表单，`api_type` / `base_url` 预填正确，`api_key` 输入框为空（已加密存储，不回显） |
| 1.3 | 填入有效 API Key → 点击「保存」 | 保存成功，`has_api_key` 列变为 ✅ |
| 1.4 | 点击「测试连接」（供应商级） | 弹出测试对话框；有效 Key 下约 1-3s 显示绿色「成功」+延迟（如 423ms）；无效 Key 显示红色错误详情 |
| 1.5 | 点击「添加供应商」，填写：名称 `stepfun`、api_type `openai-completions`、base_url `https://api.stepfun.com/v1`，填入 Key | 创建成功 201，列表出现新供应商行 |
| 1.6 | 尝试删除 Anthropic（内置供应商） | 弹出错误提示「内置供应商不可删除」，列表不变 |
| 1.7 | 删除步骤 1.5 创建的 stepfun | 确认后成功删除，列表中消失 |

---

### T2. 供应商健康监控（新功能）

**入口**：设置 → 模型供应商（`/settings/model-providers`）

| # | 操作 | 预期结果 |
|---|------|----------|
| 2.1 | 查看供应商列表「健康」列 | 初始全部显示「未检测」（灰色） |
| 2.2 | 点击某供应商行的「探测」按钮（需该供应商已配置 API Key） | 按钮转 loading；成功后健康列变为「● 正常」（绿色）；失败显示「✕ 异常」（红色） |
| 2.3 | 鼠标悬停在健康状态图标上 | Tooltip 显示最后检测时间（如 `2026-03-04 12:00:00`） |
| 2.4 | 点击「批量健康检测」按钮 | 对所有已启用且有 API Key 的供应商批量探测，全部完成后各行健康状态更新 |
| 2.5 | 对无 API Key 的供应商点击「探测」 | 显示探测失败，`error` 提示「No API key configured」 |
| 2.6 | 刷新页面 | 健康状态持久化，显示上次检测结果（含 `last_check_at`） |

---

### T3. 模型目录管理

**入口**：设置 → 模型目录（`/settings/models`）

| # | 操作 | 预期结果 |
|---|------|----------|
| 3.1 | 打开模型管理页 | 列表显示 8+ 条内置模型，每条含供应商名称、model_id、context_window、cost |
| 3.2 | 点击某模型「编辑」 | 表单完整显示所有字段：`reasoning`、`input_modalities`（多选）、`context_window`、`cost_input`、`cost_output`、`max_tokens` |
| 3.3 | 在搜索框输入 `claude` | 列表实时过滤，只显示 model_id 或 display_name 含 "claude" 的模型 |
| 3.4 | 在「供应商」下拉选择 Google | 列表只显示 Google 下的模型（Gemini 系列） |
| 3.5 | 在「推理模型」下拉选择「仅推理模型」 | 只显示 `reasoning=true` 的模型（gemini-2.5-flash / deepseek-reasoner 等） |
| 3.6 | 在「输入模态」下拉选择 `image` | 只显示 `input_modalities` 含 `image` 的模型 |
| 3.7 | 组合过滤：供应商 = Google + 推理模型 = 推理 | 两个条件叠加，结果进一步收窄 |
| 3.8 | 清除所有过滤条件 | 恢复显示全部模型 |
| 3.9 | 在 Anthropic 下「添加模型」，填写 model_id 和 display_name | 创建成功，出现在列表中 |
| 3.10 | 点击某模型「测试」（需供应商有 API Key） | 调用真实 API，成功时返回示例回复；无 Key 时显示 401 错误 |
| 3.11 | 禁用/启用切换 | 状态标签即时更新 |

---

### T4. OpenClaw 实例创建（多模型选择）

**入口**：OpenClaw → 创建实例

| # | 操作 | 预期结果 |
|---|------|----------|
| 4.1 | 完成 Step 1（名称/ECS 配置） | 进入 Step 2 模型选择 |
| 4.2 | Step 2 展开各供应商折叠面板 | 每个启用的供应商下列出其所有启用模型的 Checkbox |
| 4.3 | 勾选 2 个不同供应商的模型（如 claude-sonnet-4 + gpt-4o） | 底部已选摘要更新，「默认模型」Radio 组出现 |
| 4.4 | 点选其中一个模型作为默认模型 | Radio 选中，其他取消；默认模型标签显示 |
| 4.5 | 展开某模型的「实例级 API Key」输入框，填入覆盖 Key | 输入框接受输入，保存到该模型的 `api_key_override` |
| 4.6 | 点击「下一步」 → 完成创建 | 实例创建成功，`instance_models` 关联写入数据库 |
| 4.7 | 不选任何模型直接点「下一步」 | 表单验证阻止，提示至少选择一个模型 |

---

### T5. 实例详情 — 模型配置 Tab（新功能）

**入口**：OpenClaw → 点击某实例 → 「模型配置」Tab

| # | 操作 | 预期结果 |
|---|------|----------|
| 5.1 | 切换到「模型配置」Tab | 显示当前实例关联的模型列表，每行含模型名、供应商、是否默认、实例级 Key 状态 |
| 5.2 | 点击「添加模型」 | 弹出模型选择对话框，展示全局模型目录（可多选） |
| 5.3 | 在对话框中勾选 1-2 个模型，点击确认 | 模型添加成功，列表中出现新行 |
| 5.4 | 点击某模型行的「设为默认」 | 该模型 `is_default` 变为 ✅，其他模型 `is_default` 变为 ✗ |
| 5.5 | 点击某模型行的「移除」 | 确认后，该模型从列表中移除 |
| 5.6 | 修改模型配置后查看顶部提示 | 显示黄色警告「模型配置已更改，建议重新部署实例」 |

---

### T6. openclaw.json 多模型配置验证

**前提**：T5 完成后，实例已关联多个模型

| # | 操作 | 预期结果 |
|---|------|----------|
| 6.1 | 在实例详情页点击「查看配置」或下载 openclaw.json | 打开生成的 JSON 内容 |
| 6.2 | 检查 `models.providers` 结构 | 包含多个供应商块，每个供应商有自己的 `api_key`、`api_type`、`base_url` |
| 6.3 | 检查 `agents.defaults.model.primary` | 值为 `{provider_name}/{model_id}` 格式（如 `anthropic/claude-sonnet-4-20250514`） |
| 6.4 | 检查设置了实例级 API Key 的模型 | 该供应商使用实例 Key，而非全局供应商 Key |
| 6.5 | 检查模型的 capability 字段 | 有 `reasoning=true` 的模型其配置块含 `reasoning: true`；多模态模型含 `modalities` |

---

### T7. Playground 基础功能

**入口**：Playground（`/playground`）

| # | 操作 | 预期结果 |
|---|------|----------|
| 7.1 | 打开 Playground | 左栏显示「新建会话」按钮和空会话列表，右栏显示欢迎提示 |
| 7.2 | 点击「新建会话」，选择一个有 API Key 的模型 | 会话创建成功，右栏切换到对话区，顶部显示模型名 |
| 7.3 | 在参数面板填写 System Prompt，调整 Temperature（0.7）和 Max Tokens | 参数面板实时响应，值保存到会话 |
| 7.4 | 输入 "用中文介绍一下你自己" 并发送 | 用户消息出现在对话框；SSE 建立后 assistant 消息流式打字显示 |
| 7.5 | 观察流式响应进行中 | 消息底部显示「生成中...」；可见文字逐步追加 |
| 7.6 | 等待响应完成 | 底部显示性能统计：`TTFT: Xms | 耗时: Xs | 输入: X tok | 输出: X tok` |
| 7.7 | 点击停止生成（流式进行中时点击停止按钮） | SSE 连接断开，消息保存当前已生成内容，不再继续输出 |
| 7.8 | 继续追问「你支持哪些能力？」 | 多轮对话正常，历史消息传入上下文，模型回复连贯 |
| 7.9 | 在会话列表中删除一个会话 | 确认后列表消失，该会话数据软删除 |

---

### T8. Playground — 费用显示（新功能）

**前提**：T7 已完成一次真实 LLM 调用

| # | 操作 | 预期结果 |
|---|------|----------|
| 8.1 | 查看 assistant 消息底部统计 | 显示 `费用: $0.0000X USD`（基于 input/output token 数和模型单价计算） |
| 8.2 | 查看会话顶部或底部的总费用汇总 | 显示「本次会话总费用：$X.XXXX USD」，随对话轮数累加 |
| 8.3 | 对比不同模型的费用 | 高单价模型（如 claude-sonnet-4）费用高于低单价模型（如 gpt-4o-mini） |

---

### T9. Playground — System Prompt 模板（新功能）

**前提**：先创建至少 1 个模板（或通过 API 创建）

| # | 操作 | 预期结果 |
|---|------|----------|
| 9.1 | 在参数面板找到「System Prompt 模板」下拉 | 下拉列表显示可用模板（全局模板 + 当前组织模板） |
| 9.2 | 选择一个模板 | System Prompt 输入框自动填充模板内容 |
| 9.3 | 手动修改已填充的 System Prompt 内容 | 可正常编辑，模板只是初始填充，不锁定 |
| 9.4 | 切换选择另一个模板 | System Prompt 更新为新模板内容 |
| 9.5 | 通过 API `POST /api/v1/system-prompt-templates` 创建新模板，刷新 Playground 页面 | 新模板出现在下拉列表中 |

---

### T10. Playground — 导出对话（新功能）

**前提**：当前会话已有若干对话消息

| # | 操作 | 预期结果 |
|---|------|----------|
| 10.1 | 点击「导出 MD」按钮 | 浏览器下载一个 `.md` 文件，文件名含会话标题和日期 |
| 10.2 | 打开下载的 Markdown 文件 | 内容包含：会话标题、使用模型、参数（temperature、max_tokens）、System Prompt、所有消息（含角色标签） |
| 10.3 | 检查消息性能信息是否包含在导出中 | 每条 assistant 消息后附带 TTFT / 耗时 / Token 数 / 费用等统计 |
| 10.4 | 无消息时点击「导出 MD」 | 提示「会话暂无消息，无法导出」或导出包含空消息部分的文件 |

---

### T11. Playground — 对比模式（新功能）

| # | 操作 | 预期结果 |
|---|------|----------|
| 11.1 | 点击「对比模式」切换按钮 | 对话区分为左右两栏，各有独立的会话面板 |
| 11.2 | 左栏自动加载当前已选会话，右栏显示「选择或新建会话」 | 左栏保留当前模型，右栏为空或提示选择 |
| 11.3 | 右栏点击「新建会话」，选择不同模型（如左栏 GPT-4o，右栏 Claude-Sonnet） | 右栏创建新会话，顶部显示该模型名 |
| 11.4 | 在底部输入框输入 "比较：Python 和 JavaScript 的异同" 并发送 | 左右两栏同时收到相同 prompt，各自开始流式响应 |
| 11.5 | 观察两栏并排响应 | 两个模型各自独立流式输出，互不干扰 |
| 11.6 | 响应完成后比较两栏 | 可看到不同模型对同一问题的不同回答风格和内容 |
| 11.7 | 继续在输入框发送第二条消息 | 左右两栏同时收到，历史上下文各自维护 |
| 11.8 | 右栏点击「选择会话」 | 弹出会话列表选择器，可切换到已有会话 |
| 11.9 | 点击「退出对比模式」 | 恢复单栏布局，左栏会话保留 |

---

### T12. 系统提示词模板管理（API 验证）

**说明**：当前阶段通过 Swagger UI（`/docs`）或直接 API 调用测试

| # | 操作 | 预期结果 |
|---|------|----------|
| 12.1 | `POST /api/v1/system-prompt-templates`，body: `{"name":"角色扮演","content":"你是一个专业的..."}` | 返回 201，包含 `id`、`name`、`content`、`created_at` |
| 12.2 | `GET /api/v1/system-prompt-templates` | 返回列表，包含全局模板和当前用户组织的模板 |
| 12.3 | `PUT /api/v1/system-prompt-templates/{id}`，修改 `content` | 返回 200，`updated_at` 比 `created_at` 更新 |
| 12.4 | `DELETE /api/v1/system-prompt-templates/{id}` | 返回 204，再次 GET 该 id 返回 404 |
| 12.5 | 非管理员用户尝试删除他人模板 | 返回 403 |

---

## 已知限制与注意事项

1. **测试模式跳过 LLM**：`SOULSTORE_TEST=1` 时 Playground 背景任务和 SSE 流不执行真实调用，手动测试需在生产模式（不设该环境变量）下进行

2. **费用计算依赖 model 字段**：`cost_input` / `cost_output` 需在模型目录中填写，内置模型已预填；自定义模型若未填则 `cost_usd` 记为 `null`

3. **健康监控依赖 API Key**：未配置 API Key 的供应商探测必定失败，属预期行为

4. **对比模式需要两个独立会话**：每个面板各自维护 session_id，消息历史独立不共享

5. **Bedrock 协议未实现**：`api_type=bedrock-converse-stream` 尚不支持，相关供应商暂不可用

6. **连通性测试依赖外网**：`test_test_connection_bad_key` 等会发出真实 HTTP 请求到 OpenAI（预期返回 401），测试环境无外网访问会失败

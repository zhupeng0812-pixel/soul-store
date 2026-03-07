# Phase 3 手动测试清单

> 自动化测试已通过 136/136 项。以下为浏览器手动测试项目。
>
> UI 地址：`http://localhost:5174`
> 管理员账号：`admin` / `admin123`

---

## 测试中发现的问题及修复记录

### Issue 1：部署链路多处失败（M1 触发）

M1（Stepper 向导 → 创建并部署）测试中，部署返回 `{"detail":"Deploy failed"}`。

**根因分析**

| # | 问题 | 现象 |
|---|------|------|
| 1 | SSH 非交互模式 PATH 不含 `/usr/local/bin` | `docker: command not found` |
| 2 | 非 root 用户无权写 `/opt/soulstore/` | `mkdir: Permission denied` |
| 3 | `generate_compose()` 中 `dedent()` 去掉了 YAML 缩进 | `services must be a mapping` |
| 4 | 容器内 `localhost` 指向自身而非宿主机 | bridge 无法连回 Core |
| 5 | Plugin 挂载了项目根目录而非 `dist/` 目录 | `plugin manifest not found` |

**修复**（commit `3f9519f`）

- `deploy_service.py`：新增 `SSH_PATH_PREFIX`、`_resolve_base_dir()`、`_find_compose_file()`；去掉 `dedent()` 保留 YAML 缩进；失败写入 `health.error`
- `ssh_service.py`：包装 `bash -l -c` 登录 shell 加载环境变量（ECS 默认无 zsh，改用 bash）
- `config.py`：`bridge_ws_url` 改为 `host.docker.internal`；新增 `plugin_dir` 指向 `dist/`
- `shells.py`：初始状态改为 `configuring`；失败返回具体错误

### Issue 2：自定义供应商 baseUrl 缺失（M7 触发）

自定义 Provider 部署后，OpenClaw 报 `baseUrl: Invalid input: expected string, received undefined` 和 `No API provider registered for api: undefined`。

**根因**：前端未传 `model_base_url` 到后端；后端未对非内置 provider 设置 `api` 协议类型。

**修复**（commit `8bc5f4d`）

- `schemas/shell.py`：新增 `model_base_url` 字段
- `openclaw_service.py`：存入 `endpoints.model_base_url`
- `deploy_service.py`：非内置 provider 添加 `api: openai-completions`；读取 `endpoints.model_base_url`
- `OpenClawCreateView.vue`：传入 `model_base_url`；Base URL 改为 required

### Issue 3：API 错误跳转登录页 + 错误提示不足（M9 触发）

部署失败后页面跳转到登录页；错误信息只用 toast 展示，不够完整。

**根因**：`client.ts` 的 axios 拦截器对**所有非 401 错误**都调用了 `onUnauthorized` 回调（`router.replace('/login')`），导致 500 等错误也触发跳转。

**修复**（commit `b5ffc6d`）

- `client.ts`：拦截器仅在 401 认证失败时触发跳转
- `OpenClawCreateView.vue`：部署失败用 `dialog.warning` 弹框展示详情，提供"前往详情页/留在此页"选择
- `OpenClawDetailView.vue`：部署/停止/重启失败改用 `dialog.error` 弹框；部署失败后自动刷新状态

---

## 必须手动测试（高优先级）

建议按顺序执行，前一步的输出是后一步的前置条件。

### M1：Stepper 向导完整交互

**路径**：侧边栏 → OpenClaw → 创建实例（`/openclaw/create`）

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 页面加载 | 3 步 Stepper 显示，当前 Step 1 | ✅ |
| 2 | 不填名称，点"下一步" | 按钮置灰，无法进入 Step 2 | ✅ |
| 3 | 填写名称，选择 ECS，可选择灵魂 | 下拉列表加载正常 | ✅ |
| 4 | 无 ECS 时出现"去创建"链接 | 点击跳转 `/ecs/create` | ✅ |
| 5 | 点"下一步"进入 Step 2 | 模型配置页，Provider RadioGroup 显示 5 个选项 | ✅ |
| 6 | 默认选中 Google Gemini，模型下拉有 3 个选项 | 下拉和 API Key 链接正确 | ✅ |
| 7 | 切换到 Anthropic Claude | 模型下拉变为 Claude 系列 | ✅ |
| 8 | 切换到"自定义" | 出现 Provider ID / Base URL / Model ID 输入框 | ✅ |
| 9 | 自定义模式不填 Provider ID → "下一步"置灰 | 校验生效 | ✅ |
| 10 | 填写 API Key，点"下一步"进入 Step 3 | 确认页汇总信息正确 | ✅ |
| 11 | 点"上一步" | 回到 Step 2，填写内容保留 | ✅ |
| 12 | 重新到 Step 3，点"仅创建" | 创建成功，跳转详情页，`deploy_status = pending` | ✅ |
| 13 | 重新创建，Step 3 点"创建并部署" | 创建 + 部署成功，跳转详情页 | ✅ |

---

### M2：部署进度条实时推进

**路径**：OpenClaw 实例详情页（`/openclaw/:id`）

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 未部署实例，查看"部署进度"卡片 | NSteps 第 1 步"待部署"高亮 | ✅ |
| 2 | 点击"部署"按钮 | Steps 开始推进，3s 自动刷新 | ✅ |
| 3 | 观察进度：配置中 → 部署中 → 已部署 → Bridge 连接 → 在线 | 步骤依次完成 | ✅ |
| 4 | 最终到达"在线"状态 | Steps 全部变绿（finish），轮询停止 | ✅ |
| 5 | 点击"停止" | 黄色 Alert 提示"已停止" | ✅ |
| 6 | 点击"重启" | Steps 重新推进 | ✅ |

---

### M3：聊天代码高亮效果

**路径**：在线实例 → 聊天（`/chat/:instanceId`）

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 发送"用 Python 写一个快速排序" | AI 回复中代码块有深色背景 + 语法着色 | ✅ |
| 2 | 观察关键字 / 字符串 / 注释颜色 | 蓝色关键字、橙色字符串、绿色注释 | ✅ |
| 3 | 发送"用 JavaScript 写一个 HTTP 服务器" | JS 代码也有正确高亮 | ✅ |
| 4 | 验证行内 \`code\` 样式 | 浅灰背景 + 圆角 | ✅ |
| 5 | 验证 Markdown 列表、加粗 | 排版正确，无原始标记 | ✅ |

---

### M4：ECS 前置检查

**路径**：侧边栏 → ECS → 创建（`/ecs/create`）

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 填写名称 + 正确的 SSH 信息 | 表单填写正常 | ✅ |
| 2 | 认证方式下拉切换 password ↔ key | 密码/密钥输入框切换 | ✅ |
| 3 | 点"前置检查" | 依次显示 4 项检查结果 | ✅ |
| 4 | SSH 通过 | 绿色"通过" + 连接信息 | ✅ |
| 5 | Docker 已安装 | 绿色"通过" + Docker 版本号 | ✅ |
| 6 | Docker 运行中 | 绿色"通过" + Server 版本 | ✅ |
| 7 | 磁盘空间 >= 1GB | 绿色"通过" + 可用空间 | ✅ |
| 8 | 全部通过后 | 绿色 Alert "所有检查通过"，出现"查看详情"按钮 | ✅ |
| 9 | 填写错误密码 → 前置检查 | SSH 失败红色，后续 3 项显示"SSH 连接失败" | ✅ |
| 10 | 不做检查，直接点"直接创建" | ECS 创建成功，跳转详情 | ✅ |

---

### M5：灵魂模板快速选择

**路径**：侧边栏 → 灵魂 → 创建（`/souls/create`）

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 页面加载 | 模板卡片按分类分组显示（3 列网格） | ✅ |
| 2 | 点击某模板卡片 | 蓝色边框高亮，名称自动填入 | ✅ |
| 3 | 切换选择另一模板 | 旧卡片取消高亮，新卡片高亮 | ✅ |
| 4 | 点击"空白创建"虚线卡片 | 所有模板取消高亮，"空白创建"高亮 | ✅ |
| 5 | 卡片上显示图标、名称、描述、标签 | 信息与模板数据一致 | ✅ |
| 6 | 填写名称，点"创建" | 创建成功，跳转灵魂详情 | ✅ |

---

### M6：E2E 聊天全流程

**路径**：Dashboard → 聊天

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | Dashboard 显示在线实例 | 列表中有刚部署的实例，点击"聊天" | ✅ |
| 2 | 或：侧边栏 → 聊天 → 选择实例 | 在线实例卡片可点击进入 | ✅ |
| 3 | 聊天页加载 | 实例名称 + "在线"绿色标签 | ✅ |
| 4 | 发送"你好" | 右侧蓝色气泡，出现"等待回复…"脉冲动画 | ✅ |
| 5 | 等待 AI 回复 | 左侧灰色气泡显示回复，动画消失 | ✅ |
| 6 | 点左侧"新建"会话 | 消息列表清空 | ✅ |
| 7 | 在新会话中发消息 | 新的对话独立于旧会话 | ✅ |
| 8 | 切换回旧会话 | 旧消息完整加载 | ✅ |

---

## 建议手动测试（中优先级）

### M7：自定义供应商配置

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | `/openclaw/create` Step 2 选"自定义" | 出现 Provider ID / Base URL / Model ID | ✅ |
| 2 | 填入 stepfun / `https://api.stepfun.com/v1` / step-3.5-flash | 表单接受输入 | ✅ |
| 3 | Step 3 确认页 | 显示 provider=custom-api-stepfun-com, model | ✅ |

> **测试中发现 Issue 2**：部署后 OpenClaw 报 `baseUrl undefined` 和 `No API provider for api: undefined`，已修复（见上方 Issue 2）。修复后自定义供应商可正常部署和聊天。

### M8：离线实例聊天横幅

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 停止一个在线实例 | 详情页状态变为"已停止" | ✅ |
| 2 | 进入该实例聊天页 | 黄色横幅"实例离线"，输入框 + 发送按钮禁用 | ✅ |

### M9：部署失败诊断

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 创建一个 ECS，SSH 密码故意填错 | ECS 创建成功 | ✅ |
| 2 | 创建 OpenClaw 实例绑定该 ECS，部署 | 部署失败 | ✅ |
| 3 | 弹框展示完整错误信息 | `dialog.error` 显示 SSH 连接失败详情 | ✅ |
| 4 | 关闭弹框，留在详情页 | NSteps 显示 error 红色，NAlert 展示具体错误 | ✅ |

> **测试中发现 Issue 3**：部署失败后跳转登录页（axios 拦截器 bug），且 toast 信息不够完整。已修复（见上方 Issue 3）。修复后留在当前页，弹框展示完整错误。

### M10：Dashboard 快速开始引导

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 删除所有 OpenClaw 实例 | 数据库无实例 | ✅ |
| 2 | 访问 Dashboard `/` | 显示"快速开始"三步引导卡片 | ✅ |
| 3 | 三步链接可点击 | 分别跳转 `/ecs/create`、`/souls/create`、`/openclaw/create` | ✅ |

### M11：供应商切换模型联动

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | Step 2 选 Google → 看模型下拉 | Gemini 系列 3 款 | ✅ |
| 2 | 切换到 Anthropic | 模型下拉变为 Claude 系列 2 款 | ✅ |
| 3 | 切换到 OpenAI | 模型下拉变为 GPT 系列 2 款 | ✅ |
| 4 | 切换到 DeepSeek | 模型下拉变为 DeepSeek 2 款 | ✅ |
| 5 | 每次切换后 API Key 获取链接变化 | 链接指向对应供应商控制台 | ✅ |

### M12：多会话切换

| 步骤 | 操作 | 预期结果 | 通过 |
|------|------|----------|------|
| 1 | 在聊天页发送 2-3 条消息 | 会话侧边栏出现会话记录 | ✅ |
| 2 | 点"新建"创建新会话 | 消息列表清空，侧边栏新会话未显示（首条消息后出现） | ✅ |
| 3 | 发一条消息 | 侧边栏新增会话 | ✅ |
| 4 | 点旧会话切换回去 | 旧消息完整加载，新会话消息不混入 | ✅ |

---

## 验证结果汇总

```
测试日期: 2026-03-01
测试人:   Damon + AI

高优先级:
  M1  (Stepper 向导):      13/13 通过
  M2  (部署进度):            6/6  通过
  M3  (代码高亮):            5/5  通过
  M4  (ECS 检查):           10/10 通过
  M5  (灵魂模板):            6/6  通过
  M6  (E2E 聊天):            8/8  通过

中优先级:
  M7  (自定义供应商):        3/3  通过
  M8  (离线横幅):            2/2  通过
  M9  (部署失败诊断):        4/4  通过  (原 3 项 → 补充 1 项弹框验证)
  M10 (快速开始):            3/3  通过
  M11 (供应商联动):          5/5  通过
  M12 (多会话):              4/4  通过

总计:                       69/69 通过

测试期间发现并修复 3 个 Bug:
  Issue 1 (M1):  部署链路 SSH/YAML/网络/插件路径 5 处问题  → commit 3f9519f
  Issue 2 (M7):  自定义供应商 baseUrl 未传递 + api 协议缺失 → commit 8bc5f4d
  Issue 3 (M9):  axios 拦截器误跳登录页 + 错误提示不足     → commit b5ffc6d
```

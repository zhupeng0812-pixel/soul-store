# ISS-006：OpenClaw 部署请求超时导致前端误报失败

> 状态：**已修复（本地，未发布）**
> 发现日期：2026-03-12
> 修复日期：2026-03-12
> 影响范围：OpenClaw 实例创建后部署、实例详情页手动部署
> 关联模块：`shells.py`、`deploy_service.py`、`OpenClawDetailView.vue`、`OpenClawCreateView.vue`

---

## 一、问题描述

生产环境出现过一次典型现象：

1. 用户在管理台触发 OpenClaw 实例部署
2. 页面提示“部署失败”
3. 但 Core 日志显示部署任务继续执行
4. 最终容器成功启动，实例进入 `online`

这说明失败提示并不一定代表真实部署失败，而是“前端请求失败”和“后台部署失败”被混为一谈。

---

## 二、复现条件

满足以下条件时容易出现误报：

1. OpenClaw 部署链路包含 SSH 传文件、生成 compose、`docker compose up`
2. 单次部署耗时超过前端默认 HTTP 超时阈值 `30000ms`
3. 前端仍把 `/deploy` 当作同步接口等待最终完成

已确认的一次线上样本中：

1. Core 侧真实部署耗时约 `37s`
2. 前端默认超时是 `30s`
3. 因此前端先报错，后端仍继续执行并最终成功

---

## 三、根因分析

根因不是 Docker、SSH 或 OpenClaw 自身失败，而是接口语义设计不合理。

### 3.1 原始接口是“同步部署”

原来的 `POST /api/v1/shells/openclaw/{id}/deploy` 会在一个 HTTP 请求里直接执行：

1. 更新实例部署状态
2. 调用 `deploy_service.deploy_instance()`
3. 等待 SSH、文件同步、compose 启动全部完成
4. 最后才返回给前端

这意味着接口耗时直接等于真实部署耗时。

### 3.2 前端超时和后端真实执行脱钩

前端 `axios` 默认超时是 `30000ms`。当部署时间超过 30 秒：

1. 浏览器端先把请求视为失败
2. 页面弹出“部署失败”
3. Core 端的协程实际上并没有被中断
4. 部署可能继续成功完成

于是就形成了“用户看到失败，实例其实成功上线”的误导性结果。

### 3.3 单纯加长超时不是根治

只把前端超时从 `30s` 改成 `60s` 或 `120s`，只能推迟下一次误报：

1. 镜像准备、归档上传、远端 `docker load` 仍可能超过新的阈值
2. 用户刷新页面或切后台后，仍缺少明确的任务状态承载
3. 详情页已有 `deploy_status` 和 `deploy_logs`，但没有被用作正式的异步反馈通道

因此更合理的方案是：

1. `/deploy` 只负责“触发部署”
2. 真实部署改为后台任务
3. 页面通过“实例状态 + 部署日志”轮询展示进度和结果

---

## 四、修复方案

本次采用“异步部署 + 前端轮询”的方案，不再把真实部署过程绑定在单个 HTTP 请求内。

### 4.1 后端改动

`soulstore-core/app/api/shells.py`

1. 为 OpenClaw 部署增加后台任务调度
2. `/deploy` 接口在校验通过后只做：
   - 将实例状态置为 `configuring`
   - 写入 `health={"status":"queued"}`
   - 立即返回实例信息
3. 真正的 `deploy_service.deploy_instance()` 在后台任务里执行
4. 若实例已经处于 `configuring/deploying`，接口直接返回当前实例，避免重复排队

### 4.2 部署异常兜底

`soulstore-core/app/services/deploy_service.py`

1. 为 `deploy_instance()` 增加顶层异常收口
2. 遇到未预期异常时：
   - 实例状态改为 `failed`
   - `health.error` 写入错误摘要
   - `deploy_log` 收口为 `failed`

这样可以避免后台任务崩掉后，实例长期停留在 `configuring` 或 deploy log 卡在 `running`。

### 4.3 前端改动

`soul-ui/src/views/openclaw/OpenClawDetailView.vue`

1. 点击“部署”后不再等待后端同步完成，只提示“部署已开始”
2. 自动切到“部署历史”页签
3. 同时轮询：
   - `GET /api/v1/shells/openclaw/{id}`
   - `GET /api/v1/shells/openclaw/{id}/deploy-logs`
4. 页面初次加载时，如果实例已经处于部署中，也会自动恢复轮询

`soul-ui/src/views/openclaw/OpenClawCreateView.vue`

1. “创建并部署”成功后改为提示“实例已创建，部署已开始”
2. 直接跳到详情页的“部署历史”页签
3. 若只是“触发部署”失败，会明确提示“部署触发失败”，不再暗示后台真实部署一定失败

---

## 五、修改文件

本次本地改动涉及：

1. `soulstore-core/app/api/shells.py`
2. `soulstore-core/app/services/deploy_service.py`
3. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
4. `soul-ui/src/views/openclaw/OpenClawDetailView.vue`
5. `soul-ui/src/views/openclaw/OpenClawCreateView.vue`

---

## 六、验证结果

本次仅在本地完成修改和验证，**未在服务器执行发布**。

### 6.1 后端测试

补充并验证了以下场景：

1. `/deploy` 接口会把任务入队，并立即返回 `configuring`
2. 已在部署中的实例不会重复排队
3. 后台部署任务异常时，实例会收口为 `failed`

### 6.2 前端验证

需要通过构建确认：

1. 详情页轮询逻辑无类型错误
2. 创建页跳转和提示文案正常

---

## 七、上线注意事项

这次修复只改“部署触发方式”，不改部署架构，但上线前仍要注意：

1. 发布后 `/deploy` 的返回语义改变了：
   - 现在表示“已入队”
   - 不再表示“部署已完成”
2. 任何依赖“接口返回即成功部署”的外部调用方，都要同步检查
3. 页面状态主要依赖 `deploy_status` 和 `deploy_logs`，发布后要重点观察：
   - 是否出现长期停留在 `configuring`
   - 是否出现 `deploy_log.status=running` 不收口
   - 是否出现重复触发部署

---

## 八、结论

这次问题本质上是“长任务被错误地设计成同步 HTTP 请求”，不是单纯的超时参数过小。

本次修复把 OpenClaw 部署正式切成：

1. 后端异步执行
2. 前端基于状态和日志轮询感知进度

这样可以消除“请求超时即部署失败”的误报，并为后续更完整的任务化部署打下基础。

---

*Issue 记录时间：2026-03-12*

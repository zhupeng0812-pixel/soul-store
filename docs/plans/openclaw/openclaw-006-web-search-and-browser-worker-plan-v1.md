# OpenClaw Web Search 与 Browser Worker 实施计划

**文档编号**：openclaw-006
**版本**：v1
**日期**：2026-03-24
**状态**：待评审

## 一、结论摘要

本轮正式范围只做两个基础能力：

1. `web_search`
2. 浏览器搜索中的 `browser worker`

推荐方案是：

1. 把当前旧的 `web-search` 从单 `SEARCH_API_KEY` 抽象升级为正式的 provider 化 `web_search`
2. 保留 OpenClaw 容器内标准浏览器路径，继续处理普通网页
3. 新增一条 ECS 级共享的 `browser worker` 路径，专门处理微信文章等高反爬页面
4. 把 `summarize` 作为容器内默认 bundled skill 正式补齐
5. 其他垂直信息源先不做内建能力，后续通过 `skills` 补齐

## 二、范围边界

### 2.1 本轮必须完成

1. 实例级 `web_search` 配置模型
2. `openclaw.json` 中的 `web_search` 运行时配置生成
3. `runtime.env` 中的搜索 provider secret 物化
4. `browser worker` 的部署基线、健康检查和本地网络访问模型
5. 实例级 `browser_worker_enabled` 配置与平台治理入口
6. 高反爬页面的 `standard / elevated` 双通道路由设计

### 2.2 本轮不做

1. 微信文章专用检索接口
2. 社交平台专用检索接口
3. 论文平台专用检索接口
4. 跨 ECS 远程浏览器集群
5. 面向公网暴露的 CDP 服务
6. 复杂站点规则 DSL

## 三、当前实现缺口

当前代码里的关键缺口有四个：

1. `generate_openclaw_config()` 只生成 `browser`，没有正式的 `web_search` provider 配置
2. 浏览器默认固定 `headless: true`，高反爬页面路径没有第二执行通道
3. 平台内置 `web-search` 仍以 `SEARCH_API_KEY` 为唯一依赖，无法表达 provider/fallback
4. 当前 ECS compose 编排里没有共享 `browser worker` 服务
5. 容器内没有默认可依赖的 `summarize` bundled skill

## 四、目标架构

### 4.1 两条浏览器执行通道

正式架构采用两条浏览器路径：

1. `standard lane`
   - 由 OpenClaw 容器内浏览器处理
   - 面向普通网页
2. `elevated lane`
   - 由 ECS 级共享 `browser worker` 处理
   - 面向高反爬页面

这两条路径必须被显式区分，而不是让 Agent 在单一路径里“碰运气”。

### 4.2 `browser worker` 的 P0 形态

P0 采用：

1. 每台 ECS 一个共享 `browser worker`
2. 默认以容器化服务交付，运行在同一份 compose 中
3. worker 内使用 `Xvfb + headful Chromium + Playwright service`
4. 监听仅绑定在 ECS 本地网络，不对公网开放

不选宿主机手工安装进程的原因：

1. 当前系统已有成熟的 Docker Compose 编排主链路
2. 容器化 worker 更容易版本化、回滚和跨 ECS 一致交付
3. 对外效果上，“独立 headful worker”才是关键，不必强依赖“必须裸跑宿主机 Chrome”

### 4.3 `browser worker` 的暴露方式

P0 不强行改写 OpenClaw 内置浏览器实现，而是采用：

1. 容器内标准浏览器继续沿用 OpenClaw 既有能力
2. `browser worker` 通过平台管理的运行时 tool/skill 暴露给 Agent
3. 站点路由命中高反爬规则时，优先引导 Agent 走 `browser worker`
4. `browser worker` 只负责抓取、提取和截图，不依赖容器内存在现成 `summarize` skill 或 CLI

这样做的好处是：

1. 不必在 P0 阶段直接改 OpenClaw upstream 浏览器底层
2. 可以把 worker 作为平台受控运行时能力接入
3. 对现有实例更兼容

### 4.4 `web_search` 的职责

`web_search` 负责：

1. 搜索 provider 路由
2. 结果结构化
3. provider fallback
4. 与浏览器搜索形成“先搜后开页”的基础闭环

`web_search` 不负责直接替代全部浏览器抓取。

## 五、配置模型设计

### 5.1 继续复用 `provision.openclaw_settings`

本轮优先复用现有 `provision.openclaw_settings` 模型，不新增数据库表。

建议新增两个配置分组：

1. `search_defaults`
2. `browser_worker`

建议字段如下：

```json
{
  "openclaw_settings": {
    "search_defaults": {
      "web_search_enabled": true,
      "provider": "kimi",
      "fallback_providers": ["brave"]
    },
    "browser_worker": {
      "enabled": true,
      "mode": "auto"
    },
    "agent_defaults": {
      "browser_enabled": true
    }
  }
}
```

P0 不要求开放复杂站点规则；高反爬站点表可先由平台内置。

### 5.2 schema 扩展

建议在 `soulstore-core/app/schemas/shell.py` 和前端类型中增加：

1. `web_search_enabled: bool | None`
2. `web_search_provider: str | None`
3. `browser_worker_enabled: bool | None`
4. `browser_worker_mode: Literal["off", "auto", "required"] | None`

其中：

1. `off`：不使用 worker
2. `auto`：命中策略时使用 worker
3. `required`：该实例的高等级浏览器能力必须依赖 worker，worker 不可用时显式报错

## 六、运行时配置与部署设计

### 6.1 `generate_openclaw_config()` 增强

建议改造 `soulstore-core/app/services/deploy_service.py`：

1. 继续生成当前 `browser` 段
2. 新增 `tools.web.search` 或等价 `web_search` 配置段
3. 把 provider 与 fallback 配置写入生成后的运行时配置
4. 为 `browser worker` 注入本地 endpoint、模式和 feature flag

如果 OpenClaw 官方配置字段与当前本地设计存在出入，优先保持：

1. 平台侧配置真源稳定
2. runtime 渲染层可做适配

不要把上层数据模型直接绑死在某个临时字段名上。

### 6.2 `runtime.env` 扩展

`_build_runtime_config_artifacts()` 和 `_extract_runtime_secret_values()` 需要支持：

1. 多搜索 provider 的 API key 占位符抽取
2. `browser worker` 鉴权 secret 或本地访问 token

所有 secret 仍然沿用当前：

1. 生成配置里使用 `${ENV_NAME}`
2. 明文只进入 `runtime.env`
3. 远端文件权限保持 `600`

### 6.3 ECS compose 增加共享 `browser worker`

建议改造 `generate_compose()`：

1. 保留当前每实例 `openclaw-*` 与 `soul-agent-*`
2. 当该 ECS 上存在任一启用 `browser_worker` 的实例时，附加一个共享服务：
   - `browser-worker`
3. worker 使用独立 volume 保存实例级 profile 根目录
4. worker 只加入当前 ECS 的共享 Docker network

建议新增运行时组件目录：

1. `openclaw-browser-worker/package.json`
2. `openclaw-browser-worker/server.mjs`
3. `openclaw-browser-worker/Dockerfile`
4. `openclaw-browser-worker/entrypoint.sh`

### 6.4 健康检查与诊断

建议新增：

1. worker `/health` 接口
2. ECS 环境概览中的 `browser-worker` capability
3. worker 日志入口

`openclaw_environment_service.py` 需要扩展：

1. capability 定义
2. 诊断结果
3. 若 worker 已启用但未运行，返回明确缺口

## 七、运行时 skill / tool 设计

### 7.1 处理 `web-search` 旧内置 skill

不建议继续沿用旧的：

1. `requires.env = [SEARCH_API_KEY]`
2. 单 provider 语义

建议处理方式：

1. 新增迁移，升级内置 `web-search` skill 元数据
2. skill 描述改成 provider 化 `web_search`
3. 依赖声明改成“至少一种可用 provider secret”，而不是固定环境变量名

如果现有 skill 元数据系统暂时不支持“任一满足”语义，则 P0 可先采用：

1. skill 侧放宽固定依赖
2. 真实诊断逻辑下沉到环境诊断服务

### 7.2 暴露 `browser worker` 运行时能力

P0 建议新增一个平台管理的内置运行时 skill/tool，例如：

1. `browser-worker-fetch`

职责：

1. 接收 URL 和基础提取参数
2. 调用 ECS 本地 `browser worker`
3. 返回标题、正文、截图和访问状态
4. 不承担总结或压缩职责，后续摘要由模型侧或独立能力处理

这类 skill/tool：

1. 默认由平台托管
2. 不作为普通第三方 skill 交给用户任意安装
3. 与未来微信/社交/论文 skill 处于不同层级

### 7.3 默认 bundled `summarize` skill

`summarize` 需要作为正式的运行时默认能力补进来，但实现边界要收清楚：

1. 默认交付形态是 bundled skill，不要求另带一个单独 CLI
2. skill 必须真实存在于容器内 `/app/skills/summarize`
3. skill 默认启用状态必须通过 `openclaw.json -> skills.entries.summarize.enabled = true` 落地
4. 平台数据库中的 built-in skill 元数据、容器内 bundled skill 目录、运行时启用状态三者必须保持一致

建议实现方式：

1. 在 OpenClaw 运行时镜像或其扩展镜像中加入 `/app/skills/summarize`
2. 新增内置 skill 元数据迁移，补齐 `summarize` 记录
3. 在默认能力集里为新实例打开 `summarize`
4. 运行时技能中心和测试补齐对 `summarize` 的校验

## 八、实现拆分

### 阶段 1：配置模型与 schema

目标：

1. 先把平台配置真源补齐

建议修改文件：

1. `soulstore-core/app/schemas/shell.py`
2. `soulstore-core/app/services/openclaw_service.py`
3. `soulstore-core/app/services/openclaw_config_service.py`
4. `soul-ui/src/types/index.ts`
5. `soul-ui/src/api/openclaw.ts`

交付结果：

1. 实例可以保存 `web_search` 和 `browser_worker` 基础配置

### 阶段 2：运行时配置与密钥下发

目标：

1. 把配置真源转成可部署的 `openclaw.json + runtime.env`

建议修改文件：

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
3. 新增 `soulstore-core/tests/test_openclaw_search_runtime.py`

交付结果：

1. `web_search` provider 与 fallback 可以进入生成配置
2. 搜索 provider secret 与 worker secret 可以稳定进入 `runtime.env`

### 阶段 3：browser worker 运行时

目标：

1. 交付 ECS 级共享 browser worker 的最小可运行版本

建议新增文件：

1. `openclaw-browser-worker/package.json`
2. `openclaw-browser-worker/server.mjs`
3. `openclaw-browser-worker/Dockerfile`
4. `openclaw-browser-worker/entrypoint.sh`

建议修改文件：

1. `soulstore-core/app/services/deploy_service.py`
2. `docs/helps/openclaw-custom-runtime-image-guide-20260312.md`

交付结果：

1. 目标 ECS 可随 compose 一起启动 `browser-worker`
2. `browser-worker` 有本地健康检查和最小任务 API

### 阶段 4：环境诊断与治理

目标：

1. 让平台能看见 worker 是否真的可用

建议修改文件：

1. `soulstore-core/app/services/openclaw_environment_service.py`
2. `soulstore-core/tests/test_openclaw_environment_api.py`

交付结果：

1. 环境概览里能看见 `browser-worker`
2. 缺失 worker 时有明确诊断

### 阶段 5：实例配置入口

目标：

1. 先补齐最小可操作的实例配置入口

建议修改文件：

1. `soul-ui/src/views/openclaw/OpenClawCreateView.vue`
2. `soul-ui/src/views/openclaw/OpenClawDetailView.vue`

交付结果：

1. 管理员可开启/关闭 `web_search`
2. 管理员可选择 primary provider
3. 管理员可开启/关闭 `browser worker`

### 阶段 6：运行时 skill 与默认能力集

目标：

1. 让 Agent 能消费新能力

建议修改文件：

1. 新增 `soulstore-core/alembic/versions/030_openclaw_search_and_browser_worker.py`
2. 需要时修改 `soulstore-core/tests/test_openclaw_runtime_skills.py`
3. 新增或修改运行时镜像构建资产，把 `/app/skills/summarize` 带入容器

交付结果：

1. `web-search` 内置能力完成升级
2. `browser-worker-fetch` 作为平台管理运行时能力进入实例默认能力集
3. `summarize` 作为 bundled skill 默认出现在容器内并默认启用

### 阶段 7：默认 bundled summarize 落地与校验

目标：

1. 确保“数据库有 skill”与“容器内真有 skill”不再脱节

建议修改文件：

1. 运行时镜像相关 Dockerfile / 资源目录
2. `soulstore-core/alembic/versions/030_openclaw_search_and_browser_worker.py`
3. `soulstore-core/tests/test_openclaw_runtime_skills.py`
4. `soulstore-core/tests/test_openclaw_deploy_baseline.py`

交付结果：

1. 新实例运行后，`/app/skills` 可见 `summarize`
2. 运行时技能接口可见 `summarize`，且默认启用
3. 若镜像缺失该目录，测试会明确失败

## 九、测试计划

### 9.1 后端单测

至少覆盖：

1. `web_search` 配置能正确写入 `provision.openclaw_settings`
2. `generate_openclaw_config()` 能生成 `web_search` 配置
3. 搜索 provider secret 能进入 `runtime.env`
4. `browser_worker_enabled` 的实例能触发 compose 中的共享 worker 服务
5. worker 未启用时 compose 不应平白增加额外服务
6. 新实例运行时 `/app/skills` 下能发现 `summarize`
7. `openclaw.json -> skills.entries` 默认启用 `summarize`

### 9.2 环境与部署测试

至少覆盖：

1. `environment overview` 能正确反映 `browser-worker`
2. `browser-worker` 健康检查失败时诊断正确
3. 高反爬页面策略命中时，运行时结果能区分 `standard / elevated`

### 9.3 前端验证

至少验证：

1. 创建页和详情页能保存新配置
2. 旧实例在没有新字段时不报错
3. 关闭 worker 后 UI 状态与后端保持一致

### 9.4 建议验证命令

1. `cd soulstore-core && pytest tests/test_openclaw_deploy_baseline.py -q`
2. `cd soulstore-core && pytest tests/test_openclaw_environment_api.py -q`
3. `cd soulstore-core && pytest tests/test_openclaw_runtime_skills.py -q`
4. `cd soul-ui && npm run build`

## 十、风险与取舍

### 10.1 P0 先不做复杂路由规则

本轮只做：

1. `standard / elevated` 双通道
2. 最小域名策略
3. 显式降级

不做复杂策略中心。

### 10.2 P0 不直接改 OpenClaw upstream 浏览器后端

本轮优先通过平台管理 skill/tool 暴露 `browser worker`，而不是直接改写 OpenClaw 内置浏览器底层实现。

这样做更稳，但代价是：

1. Agent 需要学习一条新工具路径
2. 真正的“透明替换浏览器后端”放到后续再评估

### 10.3 先做 ECS 级共享 worker，而不是全局集群

这是刻意的范围收敛：

1. 与当前部署架构兼容
2. 先解决真实高反爬页面访问问题
3. 避免把平台复杂度一次性推高到浏览器集群治理

## 十一、交付物

本轮完成后应至少产出：

1. 实例级 `web_search` 与 `browser worker` 配置模型
2. 生成配置与 `runtime.env` 下发能力
3. ECS 级共享 `browser worker` 最小服务
4. 诊断与治理入口
5. 运行时内置搜索能力升级
6. 一份实现总结文档与验收记录

# OpenClaw Metaso Web Search Provider 实施计划

> 面向当前仓库执行：先完成独立 `metaso-provider/` 插件，再逐步把 SoulStore 从 `kimi-only` 扩展为 provider-aware。

**目标**

引入秘塔搜索作为国内可稳定使用的 OpenClaw `web_search` provider，缓解当前 Kimi 搜索在中国区可用性和效果不稳定的问题；同时保留独立的 `metaso-provider/` 开发空间，避免与业务代码强耦合。

**总体方案**

1. 在根目录单独维护 `metaso-provider/`，按 OpenClaw 官方 `web_search` provider 约定开发插件。
2. 插件只接入秘塔官方 Search API，P0 不做 `reader`、`QA`、网页爬取和多 provider 自动回退。
3. SoulStore 后端把现有 `kimi-only` 配置模型扩成 provider-aware，允许平台、组织、实例三层配置 `metaso`。
4. Soul UI 从“只显示 Kimi Web Search”改成“通用 Web Search + 当前 provider”的表达。

**技术栈**

TypeScript、OpenClaw Plugin SDK、FastAPI、SQLAlchemy、Vue 3、pytest、vite

---

### 任务 1：搭建独立的 `metaso-provider/` 插件工程

**涉及文件**

- 新建：`metaso-provider/README.md`
- 新建：`metaso-provider/package.json`
- 新建：`metaso-provider/openclaw.plugin.json`
- 新建：`metaso-provider/tsconfig.json`
- 新建：`metaso-provider/index.ts`
- 新建：`metaso-provider/src/metaso-search-provider.ts`
- 新建：`metaso-provider/src/metaso-client.ts`

**实施内容**

1. 建立独立插件包，声明 OpenClaw extension 入口。
2. 编写插件清单，声明：
   - `id = "metaso"`
   - `contracts.webSearchProviders = ["metaso"]`
   - `providerAuthEnvVars.metaso = ["METASO_API_KEY"]`
   - `configSchema.properties.webSearch` 下的 `apiKey`、`baseUrl`、`scope`、`defaultSize`
3. 建立最小源文件结构：
   - `index.ts` 负责注册 provider
   - `metaso-search-provider.ts` 负责 provider 元数据和 tool 定义
   - `metaso-client.ts` 负责 HTTP 调用与结果映射

---

### 任务 2：为 provider 契约补齐测试

**涉及文件**

- 新建：`metaso-provider/test/metaso-search-provider.test.ts`
- 新建：`metaso-provider/test/metaso-client.test.ts`
- 修改：`metaso-provider/package.json`

**实施内容**

1. 编写失败测试，覆盖：
   - provider 能通过插件入口注册
   - `id = "metaso"`
   - `envVars` 包含 `METASO_API_KEY`
   - `credentialPath = "plugins.entries.metaso.config.webSearch.apiKey"`
   - tool 能把通用参数映射到秘塔请求参数
2. 运行 `cd metaso-provider && npm test`，确认先失败，再进入实现。

---

### 任务 3：实现秘塔 Search API client 与结果归一化

**涉及文件**

- 修改：`metaso-provider/src/metaso-client.ts`
- 修改：`metaso-provider/src/metaso-search-provider.ts`

**实施内容**

1. 基于秘塔官方 Search API 实现请求：
   - Bearer 鉴权
   - 默认地址 `https://metaso.cn/api/v1/search`
   - 请求体映射 `q`、`scope`、`size`、`page`
2. 补齐配置解析：
   - 从 `plugins.entries.metaso.config.webSearch.apiKey` 读取
   - 或回退 `METASO_API_KEY`
   - 支持 `baseUrl`、`scope`、`defaultSize`
3. 归一化返回结果到 OpenClaw `web_search` 结果结构：
   - `query`
   - `provider`
   - `count`
   - `results[].title`
   - `results[].url`
   - `results[].snippet`
   - `results[].source/siteName`
   - `results[].rank`
   - `results[].published`
4. 单测阶段只使用 mocked `fetch`，不直接请求真实 API。

---

### 任务 4：把 SoulStore 后端从 `kimi-only` 改成 provider-aware

**涉及文件**

- 修改：`soulstore-core/app/services/org_openclaw_web_search_service.py`
- 修改：`soulstore-core/app/schemas/openclaw_web_search.py`
- 修改：`soulstore-core/app/services/deploy_service.py`
- 修改：`soulstore-core/tests/test_org_openclaw_web_search_integration.py`
- 修改：`soulstore-core/tests/test_openclaw_deploy_baseline.py`

**实施内容**

1. 增加 `metaso` provider 支持。
2. 增加 provider 到插件 ID、环境变量名、配置路径的映射。
3. 支持组织级秘塔密钥解析与部署注入。
4. 让生成的 OpenClaw 配置能够输出：

```json
{
  "tools": {
    "web": {
      "search": {
        "provider": "metaso"
      }
    }
  }
}
```

5. 用定向 pytest 验证后端逻辑。

---

### 任务 5：把前端从“Kimi Web Search”改成 provider-aware 表达

**涉及文件**

- 修改：`soul-ui/src/views/openclaw/OpenClawCreateView.vue`
- 修改：`soul-ui/src/views/openclaw/OpenClawDetailView.vue`
- 修改：`soul-ui/src/views/settings/OrgSettingsView.vue`
- 修改：`soul-ui/src/api/openclaw.ts`
- 修改：`soul-ui/src/types/index.ts`

**实施内容**

1. 去掉硬编码 `Kimi Web Search` 文案。
2. 改成：
   - 是否启用 `Web Search`
   - 当前 provider 是谁
   - provider 相关的说明文案
3. P0 只做单 provider 选择，不做复杂 provider 矩阵或多路回退 UI。

---

### 任务 6：本地 OpenClaw 实例联调

**目标**

把构建好的 `metaso-provider` 插件挂到本地 OpenClaw 实例中，使用真实秘塔 API Key 做一次端到端联调。

**建议路径**

1. 优先使用本机全局 `~/.openclaw` 实例，避免依赖本地 Docker daemon。
2. 构建插件：

```bash
cd metaso-provider
npm run build
```

3. 通过 `openclaw plugins` 安装或链接插件。
4. 在本地 OpenClaw 配置里启用：
   - `plugins.entries.metaso.enabled = true`
   - `tools.web.search.provider = "metaso"`
5. 使用真实查询词执行 `web_search`，确认：
   - 秘塔 API 请求成功
   - 返回结果被 OpenClaw 正常消费
   - provider 切换后不再走 Kimi

---
id: openclaw-008-supplement-provider-aware
title: OpenClaw Metaso Provider-Aware Platform Supplement Plan V1
type: plan
status: draft
track: openclaw
owner: codex
created: 2026-04-01
updated: 2026-04-01
related_docs:
  - docs/requirements/openclaw/openclaw-008-metaso-web-search-provider-requirement.md
  - docs/plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md
  - docs/modules/metaso-provider/README.md
  - metaso-provider/README.md
  - soulstore-core/app/config.py
  - soulstore-core/app/api/orgs.py
  - soulstore-core/app/schemas/openclaw_web_search.py
  - soulstore-core/app/schemas/shell.py
  - soulstore-core/app/services/org_openclaw_web_search_service.py
  - soulstore-core/app/services/openclaw_service.py
  - soulstore-core/app/services/deploy_service.py
  - soul-ui/src/api/orgs.ts
  - soul-ui/src/api/openclaw.ts
  - soul-ui/src/types/index.ts
  - soul-ui/src/views/settings/OrgSettingsView.vue
  - soul-ui/src/views/openclaw/OpenClawCreateView.vue
  - soul-ui/src/views/openclaw/OpenClawDetailView.vue
  - soul-ui/src/views/openclaw/openclawLocalManual.ts
module: web-search
mainline_stage: runtime
---

# OpenClaw `metaso` Provider-Aware 平台同步改造补充方案 V1

## 一、目标

这份补充方案解决的是 `openclaw-008` 里尚未完全展开的另一半工作：

1. `metaso-provider/` 插件已经独立实现
2. SoulStore 平台还没有真正从 `kimi-only` 升级为 `provider-aware`

因此本方案的目标不是“再补一个 Metaso 插件说明”，而是明确下面两件事要在同一轮里一起完成：

1. 后端把当前 `kimi-only` 的配置、部署和运行时注入改成通用 `web_search` 模型
2. 前端把当前“Kimi Web Search”专用表达改成“通用 Web Search + 当前 provider”表达

本补充方案默认与 `openclaw-008-metaso-web-search-provider-plan-v1.md` 同步执行，而不是拆成两个独立项目。

## 二、当前缺口

当前仓库已经有“组织级 Web Search 配置”雏形，但它仍然停留在半完成状态：

1. `soulstore-core/app/services/org_openclaw_web_search_service.py`
   - 结构上已经有 `provider`
   - 实际只允许 `kimi`
   - 平台默认值、环境变量名、插件 ID、base url、model 都写死在 `kimi / moonshot` 分支里
2. `soulstore-core/app/services/openclaw_service.py`
   - 实例侧仍然使用 `kimi_web_search_enabled`
   - 这个命名会把实例运行时能力继续绑定到 Kimi
3. `soulstore-core/app/services/deploy_service.py`
   - 生成 `openclaw.json` 时通过 `_is_kimi_web_search_enabled()` 控制行为
   - provider 选择虽然来自组织/平台解析，但实例启用开关仍然是 Kimi 专用字段
4. `soul-ui`
   - 组织设置页、创建页、详情页都直接展示 `Kimi Web Search`
   - 文案、状态说明、开关含义、确认页摘要全部是 Kimi 专用表述
5. API / 类型 / 测试
   - `OpenClawInstanceCreate`、`OpenClawInstanceUpdate`、`patchOpenClawInstance`
   - `openclawLocalManual.ts`
   - baseline 测试
   - 仍然围绕 `kimi_web_search_enabled`

结论很明确：

**如果只补 Metaso provider 而不同时改平台表达，系统最终会变成“底层支持 Metaso，平台层仍然假装只有 Kimi”。这不是可交付状态。**

## 三、固定方案

### 3.1 平台分层保持三层，但职责重新定义

本轮继续保留平台、组织、实例三层配置，只调整职责：

1. 平台层
   - 提供默认 `web_search provider`
   - 提供平台默认凭证和 provider 默认配置
2. 组织层
   - 可选覆盖平台 provider
   - 可选覆盖组织级 API Key
3. 实例层
   - 只决定“该实例是否启用 `web_search`”
   - P0 不做“实例级 provider 选择”

这样做的原因是：

1. 目前真正需要 provider 选择的是平台管理员和组织管理员
2. 实例侧的主要动作只是开启或关闭 `web_search`
3. 如果实例层也开放 provider 选择，会立刻引入“实例覆盖组织 provider”的第二套优先级矩阵，复杂度明显超出 P0

因此，**P0 的实例侧 UI 只改成通用 `Web Search` 开关，不新增实例级 provider 下拉框。**

### 3.2 实例运行时字段改成通用命名

当前实例侧字段 `kimi_web_search_enabled` 必须退役，替换为通用命名：

1. API 入参：
   - `web_search_enabled`
2. `provision.openclaw_settings.runtime`：
   - `web_search_enabled`
3. 前端表单状态：
   - `web_search_enabled`

兼容策略：

1. 后端读路径先读 `web_search_enabled`
2. 若不存在，再回退读取旧字段 `kimi_web_search_enabled`
3. 后端写路径只写新字段 `web_search_enabled`
4. 旧字段保留一个过渡版本作为 deprecated alias，用于兼容仍在调用旧接口的客户端

这样可以避免现有实例因为历史数据而立刻失效，同时把新的系统事实统一到通用字段上。

### 3.3 组织级配置继续承载 provider 选择，但要补“有效配置”视图

当前组织级接口只有“覆盖配置”，没有“有效配置”视图，这会导致实例创建页和详情页无法知道：

1. 当前生效 provider 是谁
2. 当前 provider 来源于平台还是组织
3. 当前 provider 是否具备可用密钥

因此本轮要补一层后端已解析的有效信息，避免前端自行推导平台默认值。

建议最小字段如下：

1. `effective_provider`
2. `effective_source`
   - `platform`
   - `org`
3. `effective_has_api_key`
4. `supported_providers`

P0 可以有两种落法，二选一即可：

1. 扩展现有 `GET /orgs/{org_id}/openclaw/web-search/config` 返回体
2. 新增一个只读“effective config”接口

本方案推荐第 1 种，因为当前组织设置页本身就围绕这个接口展开，直接扩展返回体可以减少一跳请求。

### 3.4 provider 注册表集中到后端服务，不再散落在 `if provider == "kimi"`

当前 `org_openclaw_web_search_service.py` 里平台默认配置解析基本都是：

1. `if provider == "kimi"`
2. 读取 `moonshot/kimi` 专用 settings

这在加上 `metaso` 后会继续恶化，因此本轮必须把 provider 元信息抽成统一注册表。P0 至少包含：

1. provider id
2. plugin id
3. api env var name
4. 平台默认 API key 读取方式
5. 平台默认 base url 读取方式
6. 平台默认附加配置读取方式
   - `model`
   - `scope`
   - `default_size`

P0 provider 清单：

1. `metaso`
2. `kimi`

结论不是“以后只允许这两个 provider”，而是：

**这轮先把平台结构改对，再把当前需要的两个 provider 放进去。**

### 3.5 OpenClaw 生成配置继续走统一 `tools.web.search.provider`

实例部署生成的 `openclaw.json` 仍然保持统一形态：

```json
{
  "tools": {
    "web": {
      "search": {
        "enabled": true,
        "provider": "metaso"
      }
    }
  }
}
```

插件配置则由 provider 解析结果填入对应 `plugins.entries.<plugin_id>.config.webSearch`。

P0 的关键点不是重做 OpenClaw 配置格式，而是：

1. 让实例启用开关变通用
2. 让 provider 解析结果可输出 `metaso`
3. 让 plugin 配置能按 provider 写入正确字段

## 四、实施计划

### 4.1 阶段 A：后端契约先通用化，但保持兼容

这一步是整个同步改造的基础，必须先做。

**涉及文件**

1. `soulstore-core/app/config.py`
2. `soulstore-core/app/schemas/openclaw_web_search.py`
3. `soulstore-core/app/schemas/shell.py`
4. `soulstore-core/app/api/orgs.py`
5. `soulstore-core/app/services/org_openclaw_web_search_service.py`
6. `soulstore-core/app/services/openclaw_service.py`

**实施内容**

1. 在 `config.py` 增加 `metaso` 平台配置项
   - `openclaw_web_search_metaso_api_key`
   - `openclaw_web_search_metaso_base_url`
   - `openclaw_web_search_metaso_scope`
   - `openclaw_web_search_metaso_default_size`
2. 在 `org_openclaw_web_search_service.py` 建立 provider 注册表，替代当前的分散常量和 `if provider == "kimi"` 分支
3. 扩展 `SUPPORTED_PROVIDERS = {"metaso", "kimi"}`
4. `ResolvedOpenClawWebSearchConfig` 增加 provider 需要的附加配置字段
   - 至少包含 `base_url`
   - 按 provider 需要补 `model` 或 `scope/default_size`
5. `OrgOpenClawWebSearchConfigResponse` 增加有效配置视图字段
6. 实例 create/update/patch schema 新增 `web_search_enabled`
7. `kimi_web_search_enabled` 作为 deprecated 兼容入参暂时保留一版
8. `openclaw_service.py` 写入 `provision` 时只落 `runtime.web_search_enabled`

**阶段 A 验收标准**

1. 后端已经能解析 `metaso` 组织配置和平台默认配置
2. 新接口字段已经可以表达“有效 provider”
3. 新实例保存后不再生成新的 `runtime.kimi_web_search_enabled`

### 4.2 阶段 B：部署生成链路切到通用开关

这一步把后端契约真正落到生成配置和运行时注入。

**涉及文件**

1. `soulstore-core/app/services/deploy_service.py`
2. `soulstore-core/app/services/org_openclaw_web_search_service.py`

**实施内容**

1. 用 `_is_web_search_enabled()` 取代 `_is_kimi_web_search_enabled()`
   - 先读 `runtime.web_search_enabled`
   - 再回退 `runtime.kimi_web_search_enabled`
2. `generate_openclaw_config()` 只在通用开关为真时写入 `tools.web.search`
3. `provider` 来源固定使用 `resolve_effective_config()` 的结果
4. 插件配置按 provider 动态写入
   - `metaso` 写 `apiKey`、`baseUrl`、`scope`、`defaultSize`
   - `kimi` 写 `apiKey`、`baseUrl`、`model`
5. `build_runtime_env()` 根据 provider 输出正确环境变量
   - `metaso -> METASO_API_KEY`
   - `kimi -> MOONSHOT_API_KEY`

**阶段 B 验收标准**

1. 当实例开启 `web_search_enabled` 且组织 provider 为 `metaso` 时，生成配置明确写入 `provider: "metaso"`
2. 插件 `allow`、`entries`、环境变量注入都与 `metaso-provider` 对齐
3. 历史实例只存旧字段时仍能被正确读取

### 4.3 阶段 C：前端同步改成 provider-aware 表达

前端这一步不是简单换文案，而是把 UI 心智从“Kimi 专用能力”改成“实例开关 + 当前 provider”。

**涉及文件**

1. `soul-ui/src/types/index.ts`
2. `soul-ui/src/api/openclaw.ts`
3. `soul-ui/src/api/orgs.ts`
4. `soul-ui/src/views/settings/OrgSettingsView.vue`
5. `soul-ui/src/views/openclaw/OpenClawCreateView.vue`
6. `soul-ui/src/views/openclaw/OpenClawDetailView.vue`
7. `soul-ui/src/views/openclaw/openclawLocalManual.ts`

**实施内容**

1. TypeScript 类型新增或替换：
   - `web_search_enabled`
   - 组织配置返回体中的 `effective_provider`
   - `effective_source`
   - `effective_has_api_key`
2. 组织设置页改成：
   - “OpenClaw Web Search”
   - provider 选项至少包含 `Metaso` 和 `Kimi`
   - 密钥输入框文案跟随 provider 变化
   - 状态卡展示“当前生效 provider”而不是“当前 Kimi 配置”
3. 创建页改成：
   - 运行时开关标题为 `Web Search`
   - 摘要区展示“Web Search：开启/关闭”
   - 若能拿到有效配置，则附带展示当前 provider
4. 详情页改成：
   - 开关标题为 `Web Search`
   - 保存提示改成通用文案
   - provider 来源于后端有效配置，而不是前端硬编码 Kimi
5. 本地手动创建相关逻辑统一改为新字段名 `web_search_enabled`

**前端固定规则**

1. P0 不在实例创建页和详情页开放 provider 下拉框
2. provider 选择只在组织设置页完成
3. 实例页只负责启用或关闭能力，并清楚展示当前生效 provider

### 4.4 阶段 D：同步补测试与本地联调

这一步验证“文档方案不是纸上设计”。

**后端测试**

1. `soulstore-core/tests/test_org_openclaw_web_search_integration.py`
   - 补 `metaso` provider 解析
   - 补组织覆盖与平台回退
   - 补有效配置字段
2. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
   - 补 `web_search_enabled` 新字段
   - 补旧字段兼容
   - 补 `provider: "metaso"` 的生成配置断言

**前端测试**

1. `soul-ui/src/views/openclaw/__tests__/openclawLocalManual.spec.ts`
   - 把 payload 断言改成 `web_search_enabled`
2. 如果已有相关视图测试：
   - 补组织设置页 provider-aware 文案和字段断言
   - 补创建页/详情页的通用 `Web Search` 表达

**本地联调路径**

本轮联调优先继续使用本机 `~/.openclaw` 实例，而不是 Docker 里的临时容器，原因是：

1. 插件链接和配置迭代更快
2. 不依赖额外容器卷挂载
3. 更适合频繁修改 `openclaw.json` 验证 provider 切换

联调动作固定为：

1. 构建 `metaso-provider`
2. 由平台生成或手工校验 `openclaw.json`
3. 确认 `tools.web.search.provider = "metaso"`
4. 确认 `plugins.entries.metaso.config.webSearch` 结构正确
5. 用真实 query 跑一次 `web_search`

## 五、实现顺序

虽然这份工作要求“1 + 2 同步实现”，但代码执行仍然要有顺序。建议顺序如下：

1. 先做阶段 A
   - 因为前端必须依赖新的后端契约和字段
2. 再做阶段 B
   - 因为仅有新 UI 但部署还读旧字段，系统会出现“界面已通用，生成配置仍是 Kimi-only”的错位
3. 然后做阶段 C
   - 前端一次性切到 provider-aware
4. 最后做阶段 D
   - 同时跑后端测试、前端测试和本地 OpenClaw smoke test

这里的“同步”指的是：

1. 同一条开发主线内一起交付
2. 同一个补丁集里把后端、前端、部署、测试收口
3. 不是指无依赖地并行乱改

## 六、验收口径

完成标准必须同时满足下面几条，缺一项都不算完成：

1. 平台和组织层都能把 `provider` 明确配置为 `metaso`
2. 实例层不再暴露 `Kimi Web Search` 专用开关，而是通用 `Web Search`
3. `openclaw.json` 生成结果能根据组织/平台有效配置输出 `provider: "metaso"`
4. `metaso-provider` 所需插件配置和环境变量能由平台自动生成
5. 历史仅包含 `kimi_web_search_enabled` 的实例仍然能被正确识别
6. 后端测试、前端测试和本地 OpenClaw 联调都通过

## 七、本轮明确不做的事情

为避免范围继续膨胀，本补充方案明确不做：

1. 不做实例级 provider 覆盖
2. 不做多 provider 自动回退
3. 不做 provider 健康探测和自动切换
4. 不做 Metaso `reader` / `chat_completions` 产品化
5. 不做前端动态 provider registry 下发平台，而是先固定支持 `metaso` + `kimi`

## 八、结论

`openclaw-008` 到这一步的主线已经很清楚：

1. `metaso-provider/` 解决了“OpenClaw 有没有 Metaso provider”的问题
2. 本补充方案解决了“平台能不能把 Metaso 当成正式 `web_search` provider 用起来”的问题

只有这两部分一起完成，`openclaw-008` 才算真正回答了最初的业务诉求：

**中国大陆场景下，需要一条稳定、正式、可运维的 `web_search` 主链路，而不是继续把 Kimi 当成唯一默认答案。**

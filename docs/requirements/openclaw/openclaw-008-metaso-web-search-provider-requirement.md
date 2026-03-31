---
id: openclaw-008
title: Metaso Web Search Provider Requirement
type: requirement
status: draft
track: openclaw
owner: damon
created: 2026-04-01
updated: 2026-04-01
related_docs:
  - docs/requirements/openclaw/openclaw-006-web-search-and-browser-worker-requirement.md
  - docs/plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md
  - docs/plans/openclaw/openclaw-008-metaso-provider-aware-platform-supplement-plan-v1.md
  - docs/modules/metaso-provider/README.md
  - docs/helps/kimi-web-search-config.md
  - soulstore-core/app/services/org_openclaw_web_search_service.py
  - soul-ui/src/views/openclaw/OpenClawCreateView.vue
  - metaso-provider/README.md
---

# Metaso 作为 OpenClaw Web Search Provider 的需求说明书

> 版本定位：`Release 1.2.x`
> 文档角色：定义“中国大陆场景下稳定 `web_search` provider”的近期产品目标与系统边界
> 适用范围：`soulstore-core`、`soul-ui`、OpenClaw 运行时 provider 配置、独立 `metaso-provider` 插件开发目录

## 1. 背景

当前 OpenClaw 在 SoulStore 侧的 `web_search` 实际落地方案已经明显收敛成了：

1. 组织级配置只支持 `kimi`
2. 实例侧 UI 只暴露 `Kimi Web Search` 开关
3. 平台默认把中国区联网搜索能力理解成 “Moonshot / Kimi + OpenClaw 内置 `web_search`”

这个收敛方案在早期验证阶段是合理的，但现在已经暴露出两个现实问题：

1. 中国大陆用户要的是“稳定可用的 `web_search`”，不是“必须使用 Kimi”
2. 当前 Kimi 路径的真实体验并不稳定，尤其在搜索结果质量、搜索流程一致性和模型协议兼容性上存在波动

仓库里已有文档也说明了类似现象：

1. 当前建议的稳定模型被收窄到 `moonshot-v1-128k`
2. `kimi-k2.5` 等模型在现有 `web_search` 工作流里存在协议不兼容问题

另一方面，上游 OpenClaw 已经把 `web_search provider` 做成了插件化能力，而不是只允许核心仓库硬编码少数 provider。这意味着：

**“Kimi 不好用”不应该继续被解释为“那就只能继续忍受 Kimi”，而应该被解释为“平台需要把中国区稳定搜索能力重新抽象成可替换 provider”。**

基于当前目标运行环境和用户诉求，本需求提出：引入 **Metaso / 秘塔搜索** 作为面向中国大陆场景的正式 `web_search` provider。

## 2. 现状结论

结合当前仓库实现，现状可以归纳为：

1. `soulstore-core/app/services/org_openclaw_web_search_service.py` 当前只允许 `kimi`，尚未形成真正的多 provider 配置模型
2. `soul-ui` 的 OpenClaw 创建页和组织设置页都围绕 `Kimi Web Search` 展开，不存在通用 provider 选择能力
3. `docs/requirements/openclaw/openclaw-006-web-search-and-browser-worker-requirement.md` 已明确近期重点是“可治理的 `web_search` 基础能力”，并不要求继续绑定某一个特定 provider
4. 上游 OpenClaw 已支持插件式 `web_search provider`，因此从技术架构上，Metaso 可以通过 provider 插件进入统一 `web_search` 链路
5. 秘塔已有官方 Search API 和 API Key 机制，且公开页面已表明支持 MCP 协议，因此接入路线应优先采用官方 API / MCP，而不是网页抓取

因此，本需求不应继续沿用“在 Kimi 上做更多兼容补丁”的思路，而应直接承认：

**当前需要补的是一个正式的中国区稳定搜索 provider，而 Metaso 是优先候选。**

## 3. 目标

本需求必须满足以下目标：

1. 平台能为中国大陆用户提供比当前 Kimi 更稳定的 `web_search` 基础能力
2. Metaso 以 OpenClaw `web_search provider` 形态接入，而不是只做一个旁路 skill
3. 平台配置模型必须从 `kimi-only` 升级为可表达 `metaso` 的 provider 化模型
4. `metaso-provider` 必须在仓库根目录下拥有独立开发目录，避免与现有 bridge/plugin 工程混写
5. 文档必须为该插件单开模块，形成独立的需求、方案和开发入口
6. 保留 Kimi 作为可选兼容 provider，但不再把它当成中国区唯一正式方案

## 4. 非目标

本需求不覆盖以下内容：

1. 不在本轮同时接入多个新的中国区搜索 provider
2. 不在本轮把 Metaso 的所有能力都做进统一 `web_search`
3. 不在本轮建设“自动比选 Metaso / Kimi / Tavily”的复杂策略引擎
4. 不在本轮实现 Metaso 网页抓取、账户自动登录或未授权爬取
5. 不在本轮改变 `browser worker` 的整体路线
6. 不要求本轮就把 `reader`、`QA`、`文库`、`学术`、`图片` 等 Metaso 子能力全部产品化

## 5. 方案比较与结论

### 方案 A：继续以 Kimi 作为中国区唯一正式 provider

做法：

1. 继续维持当前 `kimi-only` 配置模型
2. 针对 Kimi 的不稳定表现做局部兜底和提示
3. 不引入新的 provider

问题：

1. 无法解决用户核心诉求：国内需要稳定 `web_search`
2. 平台配置模型继续绑死在单 provider 上
3. 后续再接入其他 provider 时仍需重构

结论：

**不采用。**

### 方案 B：把 Metaso 先做成独立 skill / MCP，不进入统一 `web_search`

做法：

1. 以单独 tool 或 skill 形式接入 Metaso
2. Agent 需要显式选择 `metaso_search`
3. 平台现有 `web_search` 仍保持 Kimi-only

问题：

1. 不能替代当前 `web_search` 主链路
2. 前端和配置模型依然需要继续围绕 Kimi 设计
3. Agent 层会出现 “通用 `web_search`” 与 “Metaso 专用搜索” 两套并列心智

结论：

**可作为过渡验证手段，但不是正式主方案。**

### 方案 C：将 Metaso 实现为 OpenClaw `web_search provider`，并同步改造平台配置模型

做法：

1. 在仓库根目录建立独立 `metaso-provider/` 工程
2. 按 OpenClaw provider 插件规范实现 `metaso` provider
3. SoulStore 平台把当前 `kimi-only` provider 配置升级为支持 `metaso`
4. 实例侧默认以 `metaso` 作为中国区正式 provider，Kimi 退为可选兼容

优势：

1. 直接满足“稳定 `web_search`”的核心诉求
2. 与 OpenClaw 上游能力模型一致
3. 平台后续可以继续扩展其他 provider，而不是再次推翻设计
4. `metaso-provider` 目录可以独立演进、测试和交付

结论：

**本需求采用方案 C。**

## 6. 核心产品判断

### 6.1 当前真正的问题是“稳定性”，不是“是否中国厂商”

本需求的驱动因素不是“必须使用中国 provider”，而是：

1. 用户位于中国大陆
2. 需要稳定的联网搜索
3. 当前 Kimi 在这条链路里的使用体验不佳

因此 Metaso 的定位应是：

**中国大陆稳定 `web_search` 主 provider。**

### 6.2 Metaso 必须进入统一 `web_search`，而不是长期停留在旁路工具

如果 Metaso 只以旁路 skill 存在，那么平台依然无法回答下面三个基本问题：

1. 默认的国内 `web_search` 到底是什么
2. 组织级凭证该配置给谁
3. 实例级搜索能力到底按什么 provider 生效

因此 Metaso 的正式落点必须是：

1. OpenClaw provider
2. SoulStore 平台 provider 配置模型
3. OpenClaw 实例运行时配置生成链路

### 6.3 本轮只做 Search API 主链路，不扩大到全部 Metaso 能力

Metaso 当前公开界面里包含：

1. `/api/v1/search`
2. `/api/v1/reader`
3. `/api/v1/chat/completions`
4. MCP 接入入口

但本轮应严格收敛：

1. P0 只做 `search`
2. `reader` 作为后续增强选项
3. `QA/chat_completions` 不进入本轮统一 `web_search`

这样可以避免把“需要一个稳定搜索 provider”的需求扩张成“重做整套 Metaso 对接”。

### 6.4 插件开发目录和文档模块都必须独立

由于这是一个新的 provider 工程，不应混入：

1. `soul-bridge-plugin/`
2. `openclaw-local/`
3. 现有 OpenClaw Runtime Skill 目录

因此本需求要求：

1. 仓库根目录新增 `metaso-provider/`
2. 文档新增独立模块 `docs/modules/metaso-provider/`

## 7. 典型场景

### 场景 1：组织管理员为国内实例启用 Metaso

1. 管理员在组织级 Web Search 配置中选择 `metaso`
2. 配置组织级 Metaso API Key
3. 创建或更新 OpenClaw 实例时，实例显式启用 Web Search
4. 部署生成的 `openclaw.json` 中使用 `provider: "metaso"`

### 场景 2：实例运行时执行统一 `web_search`

1. Agent 触发 `web_search`
2. OpenClaw 根据运行时配置路由到 `metaso-provider`
3. provider 调用官方 Search API
4. 返回统一结构的搜索结果

### 场景 3：Metaso 不可用时显式降级

1. provider 鉴权失败、超时或响应异常
2. 系统返回明确 provider 失败信息
3. 平台可选择后续版本再支持 fallback provider
4. 本轮不伪装成功，不隐式切回 Kimi

## 8. 功能需求

### F1. 平台必须支持 `metaso` 作为正式 provider 标识

最低要求：

1. 组织级 Web Search 配置允许 `metaso`
2. 实例级运行时配置允许 `metaso`
3. 配置校验、响应 schema 和 UI 文案不再写死 Kimi

### F2. `metaso-provider` 必须符合 OpenClaw `web_search provider` 插件契约

最低要求：

1. 具备独立 `pluginId`
2. 注册 `webSearchProviders`
3. 提供 `createTool(...)`
4. 使用 provider 专属 `plugins.entries.metaso.config.webSearch.*` 配置空间

### F3. Search API 结果必须映射到 OpenClaw 可消费的统一结构

最低要求：

1. 支持 `query`
2. 支持结果数量控制
3. 输出至少包含：
   - `title`
   - `url`
   - `snippet`
   - `source`
   - `rank`

### F4. 鉴权和 Secret 管理必须沿用现有平台规范

最低要求：

1. Metaso API Key 不写入明文配置文件
2. 生成配置中使用环境变量占位符
3. 明文只进入 `runtime.env`
4. UI 中只显示脱敏状态

### F5. 独立开发目录必须具备最小工程骨架

最低要求：

1. `README.md`
2. `package.json`
3. `openclaw.plugin.json`
4. `index.ts`
5. `src/` 目录

### F6. 文档模块必须成为该插件的正式入口

最低要求：

1. 模块首页说明目标、现状和目录
2. 链接到需求与方案文档
3. 链接到开发目录

## 9. 验收标准

本需求满足的验收标准为：

1. 仓库中存在独立 `metaso-provider/` 根目录
2. 仓库中存在独立 `docs/modules/metaso-provider/` 文档模块
3. 存在正式需求文档，明确说明“国内需要稳定 `web_search`，Kimi 不好用”
4. 存在正式方案/实施文档，明确说明 “Metaso 作为 OpenClaw provider” 的实现路径
5. 文档中清晰界定了 P0 只做 Search API 主链路

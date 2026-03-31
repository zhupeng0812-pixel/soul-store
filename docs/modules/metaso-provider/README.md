# Metaso Provider Module

这个模块用于集中管理 “Metaso 作为 OpenClaw `web_search` provider” 的需求、方案和开发入口。

## 模块目标

当前中国大陆场景下真正需要的是稳定的 `web_search`。现有平台集成已经明显收敛到 Kimi，但 Kimi 在这条链路里的使用体验并不理想，因此本模块的目标是：

1. 明确为什么要引入 Metaso
2. 明确 Metaso 的正式落点是 OpenClaw provider
3. 为独立 `metaso-provider/` 开发目录提供文档入口

## 当前范围

P0 只覆盖：

1. Metaso Search API
2. OpenClaw `web_search provider` 实现
3. SoulStore 平台从 `kimi-only` 升级为支持 `metaso`

P0 不覆盖：

1. Metaso `reader`
2. Metaso `QA/chat_completions`
3. 多 provider 自动回退策略

## 文档入口

1. 需求文档：[`docs/requirements/openclaw/openclaw-008-metaso-web-search-provider-requirement.md`](../../requirements/openclaw/openclaw-008-metaso-web-search-provider-requirement.md)
2. 实施计划：[`docs/plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md`](../../plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md)
3. 平台补充方案：[`docs/plans/openclaw/openclaw-008-metaso-provider-aware-platform-supplement-plan-v1.md`](../../plans/openclaw/openclaw-008-metaso-provider-aware-platform-supplement-plan-v1.md)
4. 开发目录：[`metaso-provider/`](../../../metaso-provider/)

## 当前关键判断

1. 问题本质是“国内需要稳定 `web_search`”，不是“必须继续补 Kimi”
2. Metaso 必须进入统一 `web_search`，而不是长期停留在旁路 skill
3. 插件开发目录必须独立，避免与现有 bridge/plugin 工程混写

## 下一步

1. 完成 `metaso-provider/` 中的 provider 元数据和 API client
2. 按补充方案把 SoulStore 后端从 `kimi-only` 改成 provider-aware
3. 将实例侧和组织侧 UI 从 Kimi-only 调整为 provider-aware

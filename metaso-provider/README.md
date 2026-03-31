# 秘塔搜索 Provider 开发空间

这个目录用于独立开发 Metaso / 秘塔搜索的 OpenClaw `web_search` provider 插件。

## 定位

该工程的职责是：

1. 提供 `metaso` provider 插件实现
2. 对接 Metaso 官方 Search API
3. 把返回结果映射到 OpenClaw `web_search` 统一结果结构

当前不在本目录 P0 范围内的内容：

1. `reader`
2. `QA/chat_completions`
3. 多 provider 自动回退
4. 网页抓取或未授权爬虫路径

## 目录结构

```text
metaso-provider/
  README.md
  package.json
  openclaw.plugin.json
  tsconfig.json
  index.ts
  src/
    metaso-client.ts
    metaso-search-provider.ts
```

## 预期实现

1. `index.ts` 负责向 OpenClaw 注册 provider
2. `src/metaso-search-provider.ts` 定义 provider 元数据、参数和 tool 创建逻辑
3. `src/metaso-client.ts` 封装对 Metaso Search API 的调用和结果映射

## 当前状态

当前目录承载插件源码、单元测试和本地构建产物，不与业务主工程强耦合。

## 相关文档

1. 需求：[`docs/requirements/openclaw/openclaw-008-metaso-web-search-provider-requirement.md`](../docs/requirements/openclaw/openclaw-008-metaso-web-search-provider-requirement.md)
2. 计划：[`docs/plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md`](../docs/plans/openclaw/openclaw-008-metaso-web-search-provider-plan-v1.md)
3. 模块入口：[`docs/modules/metaso-provider/README.md`](../docs/modules/metaso-provider/README.md)

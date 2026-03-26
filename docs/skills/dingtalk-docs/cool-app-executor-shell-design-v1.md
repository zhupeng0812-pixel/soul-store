# DingTalk Docs Cool App Executor Shell Design V1

## Goal

为 `dingtalk-docs` 的真实写入执行器建立一个可运行的 cool-app 壳，但不提前声称已经具备正文改写能力。

当前这一刀交付：

- `manifest` 模板
- `script service` 页面入口
- `view` 页面入口
- 基于 gateway handoff 的执行器 HTTP client
- script service 中的最小 OpenClaw 脚本函数注册
- view 页面中的最小调试/执行面板

## Why This Slice

现在 gateway 已经能签发：

- 短时 `handoff token`
- `fetch_url`
- `append_event_url`
- `finish_url`

所以下一层最合理的推进不是继续堆后端接口，而是先把“钉钉文档内执行器壳”落下来，让后续正文改写真正有承载体。

## Current Shape

目录：

- `services/dingtalk-docs-cool-app`

主要文件：

- `manifest.template.json`
- `script-service.html`
- `view.html`
- `src/lib/handoff-client.mjs`
- `src/lib/script-service-registry.mjs`
- `src/lib/view-runtime.mjs`

## Runtime Model

### 1. Script Service

`script service` 页面通过官方 `initScript` 启动，并加载 `script-functions-entry.mjs`。

当前注册四个脚本函数：

- `openclaw.fetchExecutionContext`
- `openclaw.appendExecutionEvent`
- `openclaw.finishExecution`
- `openclaw.prepareExecution`

它们的职责不是直接改文档，而是：

- 拉取 gateway execution context
- 记录 timeline 事件
- 把执行结果回传给 gateway
- 探测当前脚本运行时里是否存在 `workbook`

### 2. View Page

`view` 页面通过官方 `initView` 启动。

当前页面只提供最小调试能力：

- Load Context
- Prepare Execution
- Mark Not Implemented

这让我们可以先验证：

- cool-app 页面能拿到 handoff
- 能连回 gateway
- 能把事件和 finish 打回服务器

## Handoff Input

当前壳的 handoff 输入仍然是临时方案：

- query params: `token`, `fetch_url`, `append_event_url`, `finish_url`
- 或一个 base64url JSON 的 `handoff` 参数

这只适合当前开发/调试壳。

真正产品化时，需要把 DingTalk docs 的启动入口和 gateway handoff 绑定起来，而不是靠手工 URL 参数。

## Non-Goals

这一刀明确不做：

- 不直接改 DingTalk 文档正文
- 不做多人协作冲突自动合并
- 不做最终 manifest 上架/安装流程
- 不做生产部署

## Next Slice

下一刀才进入真正的文档写入执行：

1. 在 script service 中接 `DingdocsScript.workbook`
2. 将 edit session 的结构化操作映射成文档模型操作
3. 写入前后补冲突检测与结果摘要
4. 将成功/失败/冲突完整回传 gateway

## References

- DingTalk 官方文档说明文档酷应用由 `script service` 和 `UI 页面` 组成，并通过 `initScript` / `initView` 启动。
- DingTalk 官方文档说明脚本服务可以读写文档模型，UI 页面可通过 `Dingdocs.script.run(...)` 调脚本函数。

参考：

- https://dingtalk.apifox.cn/doc-3528025
- https://dingtalk.apifox.cn/doc-3528014
- https://dingtalk.apifox.cn/doc-3528017

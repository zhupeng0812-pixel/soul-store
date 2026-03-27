# DingTalk Docs Workbook Executor Design V1

## Goal

为 `dingtalk-docs` 增加第一条真实可写入的 workbook 执行链路，目标对象是钉钉工作表 / workbook。

这一刀不追求“所有文档都能改”，只交付一条可审计、可冲突检测、可回放的工作表写入路径。

## Current Pivot

`2026-03-27` 起，workbook 主线从“优先依赖 DingTalk 文档 cool-app 入口”切换为“gateway 直连 DingTalk workbook OpenAPI”。

原因：

- 官方 workbook OpenAPI 已有稳定的 `sheets / ranges / insertRowsBefore` 服务端接口
- cool-app 入口虽然开发文档明确，但企业内发布后入口显隐排障成本过高
- 用户真正要的是“可读取、可修改、可审计、可处理冲突”，不是必须从 cool-app 入口触发

因此本设计保留 cool-app，但不再把它当 workbook 写入的阻塞条件。

## Why Workbook First

当前本地安装的 `dingtalk-docs-cool-app` 包明确暴露的是 `WorkbookApi`，接口形态集中在：

- `sheet`
- `range`
- `getRange`
- `setValues`

这与“工作表写入”高度一致，但还不足以证明富文本知识文档的段落级 API 同样可用。

因此首刀优先落 `workbook executor`，同时保留未来的“富文本执行器”扩展位。

## Shared Architecture

工作表执行器不会新开第二套流程，而是复用已有的：

- `docs edit session`
- `docs edit execution`
- `docs edit execution timeline`
- `handoff token`

也就是：

1. gateway 继续保存 session / execution / timeline
2. core 继续做代理与当前用户绑定
3. desktop / skill 继续只面向用户态 API
4. gateway 负责真正连 DingTalk workbook OpenAPI 执行写入
5. cool-app executor 保留为可选执行器和未来增强路径

## Scope

首刀只支持两类 operation：

### 1. `append_rows`

语义：

- 向指定 `sheet` 末尾追加一批行

适用：

- 追加任务项
- 追加结论
- 追加记录

冲突策略：

- 允许并发追加
- 但要求结构未漂移
- 如果 `sheet` 不存在、表头不匹配、列数不匹配，则报冲突

### 2. `replace_range_values`

语义：

- 仅在目标范围当前值仍然等于 `expected_values` 时，才写入 `values`

适用：

- 更新状态列
- 更新一段明确的单元格块

冲突策略：

- 先读当前范围值
- 与 `expected_values` 完全一致才允许覆盖
- 否则报冲突

## Operation Shape

`append_rows`：

```json
{
  "op": "append_rows",
  "sheet": "需求清单",
  "header": ["任务", "负责人", "状态"],
  "rows": [
    ["整理接口文档", "张三", "待开始"],
    ["补充测试用例", "李四", "进行中"]
  ],
  "description": "在需求清单末尾追加两行任务"
}
```

`replace_range_values`：

```json
{
  "op": "replace_range_values",
  "sheet": "需求清单",
  "range": "B2:C3",
  "expected_values": [
    ["张三", "待开始"],
    ["李四", "待确认"]
  ],
  "values": [
    ["张三", "已完成"],
    ["李四", "进行中"]
  ],
  "description": "更新两条任务状态"
}
```

## Runtime Flow

### Preferred: Gateway OpenAPI Execution

1. `start execution`
   - `execution_mode = dingtalk_workbook_openapi`
2. gateway 拉 execution context
3. gateway 用 docs 委托凭证读取 workbook 当前状态
4. gateway 逐条执行 workbook operation
5. gateway 写入 timeline 并完成 execution

### Optional: Cool-App Execution

保留已有 `handoff / launch_token / cool-app` 机制，但它不再是 workbook 主线。

## Conflict Model

工作表首刀保留这些冲突原因：

- `sheet_not_found`
- `header_mismatch`
- `column_count_mismatch`
- `range_invalid`
- `shape_mismatch`
- `stale_values`

这里的关键区分是：

- `conflicted`
  代表 OpenClaw 的写入意图与当前表状态不再一致
- `failed`
  代表执行器本身出错，比如运行时异常或 API 缺失

## Executor Modules

当前主执行模块：

- `services/dingtalk-gateway/app/dingtalk_client.py`
  - workbook OpenAPI client
- `services/dingtalk-gateway/app/workbook_executor.py`
  - server-side workbook execution runner
- `services/dingtalk-gateway/app/api.py`
  - execution mode 分流

当前保留的可选执行模块：

- `services/dingtalk-docs-cool-app/src/lib/workbook-operation-schema.mjs`
- `services/dingtalk-docs-cool-app/src/lib/workbook-operation-executor.mjs`
- `services/dingtalk-docs-cool-app/src/lib/workbook-execution-runner.mjs`

## Contract Updates

现有 `DocsEditOperation` 需要扩展字段，至少补：

- `sheet`
- `range`
- `header`
- `rows`
- `expected_values`
- `values`

这些字段需要在：

- gateway schema
- core schema
- desktop type
- skill helper 文档

之间保持一致。

## Non-Goals

这一刀明确不做：

- 富文本知识文档正文改写
- 模糊定位单元格
- 自动找列
- 样式、颜色、公式级 patch
- 批量多 sheet 事务

## Verification

本切片需要至少验证：

- gateway workbook OpenAPI client tests
- gateway edit session / execution route tests
- gateway compileall
- cool-app 现有壳仍能构建，不阻塞 workbook 主线

## References

- https://dingtalk.apifox.cn/doc-3528025
- https://dingtalk.apifox.cn/doc-3528014
- https://dingtalk.apifox.cn/doc-3528017

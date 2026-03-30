---
name: dingtalk-docs
version: 0.1.0
description: DingTalk document and file workflow skill.
metadata:
  openclaw:
    requires:
      env:
        - DINGTALK_GATEWAY_INTERNAL_BASE_URL
        - DINGTALK_GATEWAY_INTERNAL_TOKEN
      bins:
        - python3
---

# DingTalk Docs

This skill now exposes the phase 2A gateway-facing helpers.

Current responsibilities:

- load knowledge-base node metadata from the gateway
- inspect docs authorization status
- start docs authorization upgrade
- load authorization request status
- create folders in a DingTalk knowledge-base workspace
- create doc edit sessions for auditable write workflows
- inspect edit session state
- start auditable execution runs for one edit session
- run workbook edits directly inside the gateway through DingTalk OpenAPI
- issue a short-lived handoff package for a cool-app executor
- append structured execution events while the writer is working
- inspect the full execution timeline from the gateway
- submit final edit execution results back to the gateway

Current real write support:

- workbook / 工作表执行器已支持：
  - `append_rows`
  - `replace_range_values`
  - 推荐执行模式：`dingtalk_workbook_openapi`
- 富文本知识文档正文改写还未接实

Current execution guidance:

- workbook / 工作表：
  - 优先使用 gateway 直连 DingTalk OpenAPI
  - `start-edit-execution --executor dingtalk_gateway --execution-mode dingtalk_workbook_openapi`
- cool-app：
  - 保留为可选执行器和未来增强路径
  - 不再是 workbook 写入的前置依赖
- 富文本知识文档：
  - 仍处于读取/规划/替代稿阶段，原地正文改写未接实

Example commands:

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-auth-status --soul-user-id <user-id> --capability docs.read_meta
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py start-auth --soul-user-id <user-id> --capability docs.read_meta --capability docs.overwrite
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-auth-request --auth-request-id <auth-request-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-resource --resource-id <resource-id> --soul-user-id <user-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py create-folder --workspace-id <workspace-id> --parent-resource-id <parent-node-id> --name "周会纪要" --soul-user-id <user-id> --union-id <union-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py create-edit-session --soul-user-id <user-id> --resource-id <resource-id> --workspace-id <workspace-id> --resource-name "需求清单" --content-format dingtalk_workbook --source-content '{"sheets":["需求清单"]}' --source-version v1 --change-request "追加两行并更新状态" --proposed-operation-json '{"op":"append_rows","sheet":"需求清单","header":["任务","负责人","状态"],"rows":[["整理接口文档","张三","待开始"]]}' --proposed-operation-json '{"op":"replace_range_values","sheet":"需求清单","range":"B2:C3","expected_values":[["张三","待开始"],["李四","待确认"]],"values":[["张三","已完成"],["李四","进行中"]]}'
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-edit-session --edit-session-id <edit-session-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py start-edit-execution --edit-session-id <edit-session-id> --executor dingtalk_gateway --execution-mode dingtalk_workbook_openapi --requested-operation-json '{"op":"append_rows","sheet":"需求清单","header":["任务","负责人","状态"],"rows":[["整理接口文档","张三","待开始"],["补充测试用例","李四","进行中"]]}' --requested-operation-json '{"op":"replace_range_values","sheet":"需求清单","range":"B2:C3","expected_values":[["张三","待开始"],["李四","待确认"]],"values":[["张三","已完成"],["李四","进行中"]]}'
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py start-edit-execution --edit-session-id <edit-session-id> --executor dingtalk_cool_app --execution-mode dingtalk_cool_app --executor-ref cool-app-run-001 --requested-operation-json '{"op":"replace_range_values","sheet":"需求清单","range":"B2:C3","expected_values":[["张三","待开始"],["李四","待确认"]],"values":[["张三","已完成"],["李四","进行中"]]}'
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py issue-edit-execution-handoff --edit-session-id <edit-session-id> --execution-id <execution-id> --handoff-mode dingtalk_cool_app --ttl-seconds 900
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py append-edit-execution-event --edit-session-id <edit-session-id> --execution-id <execution-id> --event-type operation_applied --message "已更新状态范围" --details-json '{"range":"B2:C3"}' --operation-json '{"op":"replace_range_values","sheet":"需求清单","range":"B2:C3","expected_values":[["张三","待开始"],["李四","待确认"]],"values":[["张三","已完成"],["李四","进行中"]]}'
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py finish-edit-execution --edit-session-id <edit-session-id> --execution-id <execution-id> --status applied --result-version v2 --result-summary "已完成文档替换" --result-resource-json '{"resource_id":"doc-002","resource_type":"document","workspace_id":"workspace-001","title":"需求评审（更新版）","url":"https://example.com/doc-002"}'
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py get-edit-timeline --edit-session-id <edit-session-id>
```

```bash
python3 /app/skills/dingtalk-docs/tools/gateway_client.py submit-edit-result --edit-session-id <edit-session-id> --status conflicted --executor dingtalk_cool_app --result-version v2 --conflict-reason stale_values --error-message "目标范围在执行前已被他人修改" --applied-operation-json '{"op":"append_rows","sheet":"需求清单","header":["任务","负责人","状态"],"rows":[["整理接口文档","张三","待开始"]]}'
```

Do not use this skill as a direct webhook receiver or token holder.

The helper resolves gateway config in this order: explicit args, `DINGTALK_GATEWAY_INTERNAL_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL`, then `DINGTALK_GATEWAY_BASE_URL` / `SOULSTORE_DINGTALK_GATEWAY_BASE_URL`, then local `.env` files at repo root and `services/dingtalk-gateway/.env`. Use the internal base URL for `/api/v1/internal/*` access.

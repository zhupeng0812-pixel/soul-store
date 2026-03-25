# DingTalk Ops Skill Design V1

## Goal

`dingtalk-ops` 为管理员与受控自动化场景提供可观察性与补偿能力。

## Phase 1 In Scope

- 查看事件 inbox
- 查看事件状态与失败原因
- 确认 ack 状态
- 重放失败事件
- 查询审计日志摘要

## Constraints

- 不暴露给普通用户作为默认入口
- 所有高风险动作都必须显式带上原因或上下文
- 只调用 gateway 的内部治理接口，不直接调用钉钉开放 API

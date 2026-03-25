# DingTalk Calendar Skill Design V1

## Goal

`dingtalk-calendar` 负责日程创建、查询、修改以及日程变更事件驱动的工作流处理。

## Phase Scope

### Phase 3 In Scope

- 创建日程
- 查询日程
- 更新日程
- 消费日程变更事件
- 对跨人操作走授权升级

### Out Of Scope

- 首版不做复杂排班或会议室资源编排
- 首版不在 skill 内保存用户 refresh token

## Skill Boundary

- skill 只理解统一 calendar command
- 事件订阅、鉴权升级状态、幂等由 gateway service 负责

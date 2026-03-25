# DingTalk Docs Skill Design V1

## Goal

`dingtalk-docs` 负责承接 DingTalk 文档与文件相关工作流，但不承接 webhook、token 刷新、验签或幂等。

## Phase Scope

### Phase 2 In Scope

- 获取文件或文件夹信息
- 添加文件或文件夹
- 覆写文档
- 消费文档变更事件

### Out Of Scope

- 首版不做全量文档 API 镜像
- 首版不在 skill 内保存长期访问凭据

## Skill Boundary

- 从 `services/dingtalk-gateway` 获取统一文档能力
- 对高敏感写操作，先检查是否需要授权升级
- 对文档变更事件，仅处理工作流，不理解钉钉原始回调格式

# Docs Index

当前 `docs/` 已按“草稿 -> 需求 -> 计划 -> 测试 -> 总结 -> 归档”的流程重整。

## 目录

- `drafts/`: 预研、探索、草稿
- `requirements/`: 当前有效需求文档
- `plans/`: 当前有效实施计划
- `tests/`: 当前有效测试计划和测试报告
- `summary/`: 当前阶段或版本总结
- `reports/`: 汇报材料、演示文稿、对外分享输出件
- `archives/`: 历史归档，已按 `requirements / plans / tests / summary` 细分
- `issues/`: 问题和缺陷分析
- `helps/`: 操作手册、技术说明、文档规范
- `pmm/`: 产品/商业规划资料
- `aliyun-ecs/`: 阿里云 ECS 参考资料与 SDK 示例

## 当前建议入口

- 文档规范：`docs/helps/documentation-process-spec.md`
- MCP 协议与工程实践参考：`docs/helps/mcp-protocol-best-practices-and-tooling-reference.md`
- 服务端统一部署指南：`docs/helps/server-deployment-guide.md`
- ECS 基础服务器初始化指南：`docs/helps/ecs-base-server-initialization-guide.md`
- OpenClaw 插件交付策略：`docs/helps/openclaw-plugin-delivery-strategy.md`
- Skills 审核规则当前基线：`docs/helps/skills-review-rules-current-baseline.md`
- 大规模后端架构升级方案：`docs/plans/ops/ops-001-large-scale-backend-architecture-upgrade-plan-v1.md`
- sec-008 Token 治理技术说明：`docs/plans/sec/sec-008-token-governance-technical-note.md`
- `soulstore-core` 100 并发性能评估：`docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md`
- OpenClaw 部署 SSH 连接池竞态问题：`docs/issues/iss-003-openclaw-deploy-ssh-pool-race-20260310.md`
- OpenClaw 飞书渠道启动期 OOM 问题：`docs/issues/iss-011-openclaw-feishu-gateway-oom-on-startup-20260315.md`
- OpenClaw 钉钉渠道插件安装与本地 Gateway 桥接问题：`docs/issues/iss-012-openclaw-dingtalk-channel-gateway-bridge-20260315.md`
- 桌面端 0.1.6 版本更新记录：`docs/summary/desktop-0.1.6-release-notes-20260327.md`
- 桌面端 0.1.5 版本更新记录：`docs/summary/desktop-0.1.5-release-notes-20260322.md`
- OpenClaw 本地手动注册总结：`docs/summary/openclaw-005-local-manual-registration-summary-20260324.md`
- OpenClaw 本地手动注册指南：`docs/helps/openclaw-local-manual-registration-guide-20260324.md`
- AI Coding 分享材料：`docs/reports/soulstore-ai-coding-playbook-20260311.pptx`
- 早期项目现状总结（2026-03-07）：`docs/summary/release-1.0-status-summary-20260307.md`
- 早期 MVP 差距规划（2026-03-04）：`docs/summary/release-1.0-mvp-gap-summary-20260304.md`
- 产品路线图：`docs/pmm/product-roadmap-20260307.md`
- PMM 阶段总结（2026-03-27）：`docs/pmm/soulstore-pmm-stage-summary-20260327.md`
- Q2 管理摘要（2026-03-27）：`docs/pmm/soulstore-q2-exec-brief-20260327.md`
- Q2 路线图与优先级表（2026-03-27）：`docs/pmm/soulstore-q2-roadmap-and-priority-table-20260327.md`
- 龙虾办公室方案评估（2026-03-27）：`docs/pmm/soulstore-lobster-office-research-and-implementation-proposal-20260327.md`
- Release 1.0 需求：`docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md`
- 权限设计：`docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md`
- 权限矩阵：`docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md`
- OpenClaw 镜像治理：`docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md`
- 用户资源概览需求：`docs/requirements/sec/sec-006-user-resource-overview-requirement.md`
- LLM Token 用量治理与用户配额需求：`docs/requirements/sec/sec-008-llm-token-governance-requirement.md`
- 统一 LLM 中转服务与 API Key 治理需求：`docs/requirements/sec/sec-014-centralized-llm-gateway-and-apikey-governance-requirement.md`
- 统一 LLM 中转服务 LiteLLM SDK 集成技术说明：`docs/plans/sec/sec-014-litellm-sdk-integration-technical-note-v1.md`
- 统一 LLM 中转服务与 API Key 治理验收记录：`docs/tests/sec/sec-014-centralized-llm-gateway-and-apikey-governance-acceptance-log-20260315.md`
- 统一 LLM 中转服务与 API Key 治理总结：`docs/summary/sec-014-centralized-llm-gateway-and-apikey-governance-summary-20260315.md`
- 个人中心与管理员协助实例开通需求：`docs/requirements/sec/sec-009-personal-center-and-admin-assisted-openclaw-provisioning-requirement.md`
- 用户行为统计需求（post-1.0.x）：`docs/requirements/sec/sec-007-user-behavior-analytics-requirement.md`
- Release 1.1 需求：`docs/requirements/rls11/rls11-001-release-1-1-requirement.md`
- 钉钉企业身份登录与组织同步需求：`docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md`
- 钉钉企业身份登录与组织同步验收记录：`docs/tests/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-acceptance-log-20260310.md`
- 钉钉企业身份登录与组织同步总结：`docs/summary/rls11-004-dingtalk-enterprise-identity-and-directory-sync-summary-20260310.md`
- 跨运行时 Skills 管理需求：`docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md`
- Skill 自动化审核流水线需求：`docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md`
- 钉钉企业身份登录与组织同步计划：`docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md`
- 跨运行时 Skills 管理计划：`docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md`
- Skill 阿里云 OSS 集成技术说明：`docs/plans/rls11/rls11-002-skill-aliyun-oss-integration-technical-note.md`
- Skill 自动化审核流水线计划：`docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md`
- 跨运行时 Skills 管理验收记录：`docs/tests/rls11/rls11-002-cross-runtime-skills-management-acceptance-log-20260310.md`
- 跨运行时 Skills 管理总结：`docs/summary/rls11-002-cross-runtime-skills-management-summary-20260310.md`
- OpenClaw 镜像管理计划：`docs/plans/openclaw/openclaw-001-image-management-plan-v1.md`
- 用户资源概览计划：`docs/plans/sec/sec-006-user-resource-overview-plan-v1.md`
- LLM Token 用量治理与用户配额计划：`docs/plans/sec/sec-008-llm-token-governance-plan-v1.md`
- 统一 LLM 中转服务与 API Key 治理计划：`docs/plans/sec/sec-014-centralized-llm-gateway-and-apikey-governance-plan-v1.md`
- 统一 LLM 中转服务 LiteLLM SDK 集成技术说明：`docs/plans/sec/sec-014-litellm-sdk-integration-technical-note-v1.md`
- 个人中心与管理员协助实例开通计划：`docs/plans/sec/sec-009-personal-center-and-admin-assisted-openclaw-provisioning-plan-v1.md`
- LLM Token 用量治理验收记录：`docs/tests/sec/sec-008-token-governance-acceptance-log-20260309.md`
- LLM Token 用量治理真实联调指南：`docs/tests/sec/sec-008-real-openclaw-validation-guide-20260309.md`
- LLM Token 用量治理总结：`docs/summary/sec-008-token-governance-summary-20260309.md`
- 用户行为统计计划（post-1.0.x）：`docs/plans/sec/sec-007-user-behavior-analytics-plan-v1.md`
- 桌面端总入口：`docs/desktop/README.md`
- Soul UI Introduce 落地页需求：`docs/requirements/soul-ui/soul-ui-002-introduce-landing-page-requirement.md`
- Soul UI Introduce 落地页计划：`docs/plans/soul-ui/soul-ui-002-introduce-landing-page-plan-v1.md`
- Soul UI 聊天与文件管理体验增强需求：`docs/requirements/soul-ui/soul-ui-003-chat-and-file-experience-enhancement-requirement.md`
- Soul UI 聊天与文件管理体验增强计划：`docs/plans/soul-ui/soul-ui-003-chat-and-file-experience-enhancement-plan-v1.md`
- Soul UI 客户端发布文件管理需求：`docs/requirements/soul-ui/soul-ui-004-client-release-management-requirement.md`
- Soul UI 客户端发布文件管理计划：`docs/plans/soul-ui/soul-ui-004-client-release-management-plan-v1.md`
- Soul UI 聊天与文件管理体验增强验收记录：`docs/tests/soul-ui/soul-ui-003-chat-and-file-experience-enhancement-acceptance-log-20260312.md`
- Soul UI 聊天与文件管理体验增强总结：`docs/summary/soul-ui-003-chat-and-file-experience-enhancement-summary-20260312.md`
- 桌面端主线阅读：`docs/desktop/mainline.md`
- 桌面端 Work ID 注册表：`docs/desktop/work-items.md`
- 桌面端 Backlog：`docs/desktop/backlog.md`
- 桌面端 1.0 基线需求：`docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md`
- 桌面端 Workbench 体验升级计划：`docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md`
- 桌面端 Cron 面板需求：`docs/requirements/desktop/desktop-011-openclaw-cron-panel-requirement.md`
- Phase 1–6 总结：`docs/summary/release-1.0-foundation-summary-20260303.md`

## 归档说明

- 历史 `phase-*` 文档已迁入 `docs/archives/` 并改为 `legacy-phase-*` 命名
- 后续新增文档不再使用 `phase-*` 命名
- 新开发主题请先创建 `work_id`，再按规范建文档链路

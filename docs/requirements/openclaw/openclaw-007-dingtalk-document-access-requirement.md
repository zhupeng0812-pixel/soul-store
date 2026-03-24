---
id: openclaw-007
title: DingTalk Document Access Requirement for OpenClaw
type: requirement
status: draft
track: openclaw
owner: damon
created: 2026-03-24
updated: 2026-03-24
related_docs:
  - docs/requirements/openclaw/openclaw-006-web-search-and-browser-worker-requirement.md
  - docs/requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md
  - docs/requirements/desktop/desktop-010-runtime-skills-center-requirement.md
  - docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md
  - docs/pmm/openclaw-desktop-core-capability-layers-20260324.md
---

# 钉钉文档接入（OpenClaw 优先，soul-desktop 浏览器承接）需求说明书

## 1. 背景

当前阶段希望让 OpenClaw 实例可以读取/写入钉钉文档与知识库，支持日常内外部知识检索与更新。团队共识为：

1. openclaw 实例负责钉钉文档的实际读写动作。
2. soul-desktop 不直接接入钉钉文档 API/SDK，不保存钉钉应用凭据。
3. desktop 仅按返回链接在浏览器中打开钉钉文档网页，负责“查看/编辑入口承接”。

该方案相比“desktop 侧完整接入文档 API”更简单，且与当前 `openclaw` 的能力模型、desktop 路径分工更匹配。

## 2. 目标

本需求以最小变更实现以下目标：

1. 建立 OpenClaw 可用的钉钉文档/知识库读写能力（至少读优先，逐步支持写）。
2. 将能力暴露为可治理的技能/工具接口，不要求先引入完整 MCP 会话层。
3. soul-desktop 仅在用户需要时打开对应文档网页链接，不实现独立文档读写能力。
4. 提供必要的权限、审计与失败可解释性。

## 3. 范围与边界

### 3.1 范围

1. `openclaw` 侧：接入钉钉文档/知识库的 API/skills，支持查询、读取、创建/更新核心动作。
2. `soul-desktop` 侧：接收 OpenClaw 返回的 `open_url` 并打开钉钉 Web 文档。
3. 凭证管理：由平台后端按组织集中管理钉钉应用凭据。

### 3.2 非目标（本轮）

1. 不在 soul-desktop 中实现钉钉文档 API 直连。
2. 不做桌面端“无感编辑”能力（仅打开网页入口）。
3. 不在本轮改造 `MCP Host` 与复杂会话层。

## 4. 关键原则

1. 能力最小化：先解决 openclaw 真实可执行任务（读、检索、更新）
2. 服务器侧凭证：`AppSecret` 不下放桌面端，统一放在服务端加密存储
3. 清晰分工：openclaw 是“执行者”，soul-desktop 是“入口承接方”
4. 可回退：失败时返回明确错误与 `open_url`，让用户可继续手工在网页端处理

## 5. 功能需求

### F1：openclaw 文档能力接入

1. openclaw 必须支持基础文档/知识库工具（至少只读）。
2. 至少提供以下能力：
   - `dingtalk_docs.list_workspaces`
   - `dingtalk_docs.list_nodes`
   - `dingtalk_docs.get_node`
   - `dingtalk_docs.search_docs`
3. 写权限作为二期能力提供：
   - `dingtalk_docs.create_doc`
   - `dingtalk_docs.update_doc`

### F2：openclaw 输入输出统一约定

1. 所有文档返回必须包括：
   - 文档标题
   - 文档 ID/节点 ID
   - 空间/目录标识
   - 内容摘要或正文
   - 可打开的 `open_url`
2. 写操作返回版本/结果标识与操作摘要。

### F3：调用权限与安全

1. 接口仅允许已接入且通过组织钉钉配置校验的实例调用。
2. 根据用户会话执行读/写权限校验，写操作需要更高审批策略（可配置）。
3. 所有调用记录审计日志：调用者、实例、组织、动作、参数、结果码。

### F4：soul-desktop 链接承接

1. OpenClaw 返回 `open_url` 时，soul-desktop 用“打开浏览器”方式跳转到钉钉文档。
2. 跳转失败时给出错误提示，但不得在客户端保存、请求、缓存钉钉 token。
3. desktop 不展示任何钉钉文档工具调用参数和凭证细节。

### F5：错误与可观测性

1. 对以下失败场景给出明确返回：
   - 组织未配置钉钉文档能力
   - 文档不存在或无权限
   - 访问限流/超时
   - 写入失败（含幂等提示）
2. 错误返回中同时包含下一步建议（可重试、改为只读、改网页手工处理）。

## 6. 方案选择与结论

### 方案 A（采用）：openclaw Skills/API + desktop 链接打开

优点：

1. 实现快，改动集中。
2. 与现有能力模型和组织凭证体系兼容。
3. 迭代风险低，审计与权限易治理。

结论：采用。

### 方案 B（备选）：desktop 侧直接集成 MCP/Skill API

风险：

1. 需要额外实现凭证、权限、审批和会话治理。
2. 与当前 desktop runtime 能力层形成重复建设。
3. 较高联调与运维复杂度。

结论：不作为本轮方案。

## 7. 分期实施

### P0（首版，1-2 周）

1. 接入只读能力（list/search/get）。
2. 实例能力白名单开放上述工具。
3. desktop 返回 `open_url` 跳转。

### P1（第二版，2-3 周）

1. 增加更新/创建能力（有审批策略）。
2. 补齐完整审计与失败归因。
3. 完成配置页面的最小展示与开关。

## 8. 验收标准

1. openclaw 实例在已配置组织下可检索并读取钉钉知识库文档。
2. 模型返回中包含可在 desktop 打开的 `open_url`。
3. soul-desktop 点击后可打开对应文档网页（新窗口/浏览器）。
4. 无凭证泄露：desktop 不持有任何钉钉应用密钥。
5. 写操作（如启用）具备权限控制和审计记录。
6. 关键失败场景返回清晰错误，不出现“空失败”或静默失败。

## 9. 相关接口与目录（草案）

1. openclaw 能力入口：在 openclaw 的 skills/工具注册体系配置。
2. 文档系统入口：钉钉文档与知识库调用服务（服务端实现）。
3. 客户端承接：soul-desktop 的结果动作面板新增 `open_url` 处理。

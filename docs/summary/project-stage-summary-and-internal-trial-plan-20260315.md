---

## id: project-stage-summary-20260315
title: Project Stage Summary And Internal Trial Plan
type: summary
status: completed
owner: codex
created: 2026-03-15
updated: 2026-03-15
related_docs:
  - docs/summary/project-stage-review-20260312.md
  - docs/pmm/product-roadmap-20260307.md
  - docs/summary/sec-014-centralized-llm-gateway-and-apikey-governance-summary-20260315.md
  - docs/summary/mobile-002-phase2-refactor-summary-20260312.md
  - docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md

# SoulStore 项目阶段性总结、内部试用阶段规划与遗留项汇总

> 更新时间：2026-03-15
> 适用范围：当前 `docs/` 中仍有效的 `pmm / summary / requirements / plans / issues / tests / helps` 文档
> 说明：`docs/archives/` 不纳入当前执行清单；历史 `drafts/legacy` 仅作为远期方向参考，不作为近期主线承诺

## 1. 阶段性结论

### 1.1 当前项目已经进入什么阶段

SoulStore 当前已经明显不在“补功能按钮”的阶段，而是在“平台治理加固 + 内部试用验证 + 反馈驱动优化”的阶段。

原因有四个：

1. Web 主平台的核心能力已经比较完整，阻塞项主要变成生产部署、组织隔离、限流配额、健康检查、通知、审计和运营看板，而不是 Soul / Shell / Chat / Skill / Model 这些基础业务能力。[R01][R02][R03]
2. `Release 1.1` 的若干主题已经在仓库内启动并部分落地，例如钉钉企业身份与组织同步、跨运行时 Skills 管理，以及统一 LLM Gateway 主线；但这些主题还存在大量“真实环境联调 / Agent 侧补齐 / 运营化收口”的后续工作。[R04][R05][R06]
3. `sec-014` 已把 LLM 使用治理正式切到 `Core + LiteLLM + client key + gateway ledger` 主线，这意味着平台治理能力正在从“统计”转向“正式控制面”。[R06][R07]
4. 多端状态分化明显：`soul-ui` 与 `soul-mobile` 已进入可试用和可优化状态，`Soul Desktop` 仍是 `Alpha Baseline`，不应被视为已交付产品线。[R08][R09][R10]

一句话判断：

> 当前阶段最合理的产品目标，不是继续扩张产品边界，而是把 SoulStore 从“功能丰富的内测平台”收口为“可持续内部试用、可反馈闭环、可逐步扩容的企业 AI 平台”。

### 1.2 当前已经成立的阶段成果

当前文档可以支撑以下判断：

1. 平台主线已经完成 Core / UI / Agent / Mobile 的基础能力闭环，并形成了部署、聊天、文件、技能、模型、Token 治理和组织管理的完整骨架。[R01][R11]
2. `rls11-004` 已将钉钉主题收口为“组织级配置 + 手动通讯录同步 + 组织维度登录”的完整主线，方向成立；但真实通讯录联调、增量同步、回调订阅、审计等仍未闭环。[R05]
3. `rls11-002` 已把 Skills 从单表记录升级为 `package + release + artifact + install` 模型，Web 和 Core 侧的 release 化主线已经落地；但 `soul-agent` 拉取、Desktop 本地加载器和真实 OSS 联调仍未完成。[R04]
4. `openclaw-004` 已在真实本地 OpenClaw 环境验证 `chat.status` 与 `chat.tool` 可用，说明“运行过程可观测性”已经从方案讨论进入实际能力；但 reasoning 文本流仍不能当作稳定已验收能力。[R12]
5. `soul-mobile` 已从 Phase 1 Alpha 进入 Phase 2 Beta 候选，主链路可用；但稳定性、代码结构、发布准备和 App-first 登录体验仍需继续打磨。[R08][R13][R14]
6. `Soul Desktop` 已形成独立工程与最小产品骨架，但文档明确把它定义为结构验证版本而非 1.0 可发布版本，测试和体验收口仍是主要短板。[R09][R10]

## 2. 根据 PMM 的产品规划，当前应如何做产品规划

### 2.1 产品定位不需要改，但版本节奏要收紧

PMM 路线图已经把产品节奏说得很清楚：

1. `Release 1.0` 先解决“可发布、可治理、可运维”。[R02]
2. `Release 1.1` 再解决“企业身份接入、协作、多端可用、数据迁移”。[R15]
3. `Release 1.2` 适合承接“企业化深化、备份恢复、移动端稳定化、治理能力模板化”。[R02]
4. `Release 1.3` 才适合进入“多壳平台、数字员工、多层记忆、桌面工作台平台化”。[R02][R16]

因此，当前内部试用阶段的产品规划不应偏离这个顺序。更具体地说：

1. 当前阶段不应把 `Nanobot`、三层记忆 / 宪法体系、桌面端正式产品化重新拉回主线。[R02][R16]
2. 当前阶段也不应把“更多功能”误当成“试用期重点”；试用期重点应该是“稳定、可见、可反馈、可灰度演进”。[R01][R03]
3. 当前阶段最合理的版本口径是：`Release 1.0.x 收口 + Release 1.1 预埋 + OpenClaw / Client 两条反馈优化 track`。[R01][R02][R15]

### 2.2 建议的阶段划分


| 阶段                 | 时间定位         | 主目标                                                    | 不应扩张的范围                                     |
| ------------------ | ------------ | ------------------------------------------------------ | ------------------------------------------- |
| `当前阶段：内部试用期`       | 现在到下一轮稳定试用结束 | 收口 `Release 1.0.x` 治理底座，建立试用反馈闭环，补 OpenClaw 和客户端关键体验缺口 | 不启动 `Nanobot` 主线，不承诺桌面端 1.0，不把多模态一次性扩成全媒体平台 |
| `下一阶段：Release 1.1` | 内部试用稳定后      | 企业身份真实接入、实例协作、个人数据导出、移动端 Web 收尾、WebSocket 是否值得升级       | 不把 1.2/1.3 主题提前挪入                           |
| `中期：Release 1.2`   | 1.1 后        | 企业接入深化、备份恢复、移动端稳定化、告警和审计深化                             | 不提前做多壳平台化                                   |
| `远期：Release 1.3`   | 2 个版本之后      | 多壳、数字员工、多层记忆、桌面工作台平台化                                  | 不作为内部试用期承诺                                  |


### 2.3 内部试用阶段建议的三条主线

#### 主线 A：平台治理与试用运营

这是当前最高优先级。

建议把内部试用期的 P0 明确为：

1. 生产部署与标准环境模板
2. 组织级隔离审计与 owner scope 补齐
3. 限流、配额、健康检查、告警
4. 通知中心、审计日志、运营看板
5. 内部试用 onboarding 与故障定位手段

原因：

1. 这批能力直接决定内部试用是否可控、可追踪、可支持。[R03][R11][R17]
2. 当前 `100 人并发` 口径仍只适合“中低频内测使用”，不适合承诺“100 人同时高频重操作已验证”。[R18]

#### 主线 B：OpenClaw 能力扩展与运行时加固

这是内部试用阶段最值得持续投入的能力线。

建议按“先稳，再扩，再治理”推进：

1. 先把部署、配置、插件和镜像链路收口，优先解决已在 issue 文档中暴露出来、且仍有上线 / 发布 / 回归动作未闭环的问题。[R19][R20][R21][R22]
2. 再把运行过程可观测性纳入试用主链路，把 `chat.status / chat.tool` 当作正式可用能力推广，reasoning 文本继续维持“有上游能力再开”的口径。[R12]
3. 最后做第一批能力扩展，优先考虑“平台网关图片理解 + 受控运行时镜像 + OCR / browser / devtools 分层镜像”，而不是直接把语音、图片生成、Live API 一次性并入主线。[R23][R24][R25]

具体建议：

1. OpenClaw 运行时镜像主线应切换到“受控镜像目录 + ACR 企业版构建分发 + 禁止只靠外部 `latest` 标签”。[R24]
2. 当前配置与部署基线应继续收口 `runtime.env`、`bind=loopback`、`controlUi`、service-level 资源限制、配置保存后的真实生效语义。[R20][R21]
3. 平台网关多模态应先做图片理解，不应把语音、图片生成和实时会话与 text gateway MVP 混做。[R23][R25]

#### 主线 C：客户端反馈优化

内部试用阶段的客户端优化应该分成三个端口：

1. `soul-ui`
  - 继续优化聊天与文件体验
  - 逐步接入运行状态流
  - 收口客户端发布管理后台，替换当前静态下载配置
  - 为桌面端 / 移动端安装包、版本检查和下载目录提供统一平台能力。[R26][R27]
2. `soul-mobile`
  - 继续做 Phase 3：死代码清理、测试修复、聊天页拆分、ErrorBoundary、文件操作补齐、发布准备
  - 钉钉登录升级为“SDK / App-first 优先、H5 fallback 保留”的路线
  - 补结构化日志与回调桥失败兜底提示。[R08][R13][R14]
3. `Soul Desktop`
  - 只做 `Alpha Baseline -> 内部可试用工作台` 的补强，不应提前包装成已发布产品
  - 先解决 Phase C 冒烟 blocker、反馈语言统一、帮助入口、README 与 checklist 收口
  - 把体验反馈集中在工作台信息密度、快捷键、设置工作台和测试基线。[R09][R10]

### 2.4 建议的执行节奏

建议按下面顺序做：

1. `Sprint 1`：试用底座
  - 收口部署、隔离、配额、健康检查、告警、审计、通知
  - 发布并验证 `iss-006 / iss-007 / iss-008` 这类“本地已修复但未正式上线验证”的 OpenClaw 相关修复
2. `Sprint 2`：OpenClaw 能力扩展
  - 运行过程可观测性正式进入试用
  - 受控镜像目录、配置基线、插件刷新、图片理解一期排期
3. `Sprint 3`：客户端反馈优化
  - `soul-ui` 体验增强 + 客户端发布管理
  - `soul-mobile` App-first 登录和 Phase 3 打磨
  - `Soul Desktop` 仅做 alpha 收口，不做过早商业承诺

## 3. 当前 docs 中明确记录的待办、问题、风险汇总

### 3.1 平台治理与发版底座

当前文档对 `Release 1.0.x` 的未闭环项高度一致，主要集中在以下六类：

1. 生产部署方案仍未完全标准化，包括 `docker-compose.prod.yml`、Nginx、Redis、环境模板、升级 / 回滚操作路径。[R03][R11]
2. 组织级数据隔离和资源 owner scope 仍需系统审计，`sec-001` 仍明确记录了 `users`、`roles`、`shells`、聊天会话等模块的权限边界问题；文档也明确写明“未完成本文件关键改造，不应视为 1.0 组织隔离闭环”。[R17]
3. API 限流与 Token 配额虽然已有治理基础，但仍需 Redis、配额阻断、阈值告警和用户侧可见能力闭环。[R03][R11]
4. 健康检查与告警体系仍弱，当前 `/health`、Bridge、SSH 连接池、迁移状态、关键配置检查与告警落库都还需要继续补齐。[R03][R11]
5. 通知中心、审计日志、管理员运营看板、onboarding 仍被多个文档同时列为发版后必须收口的运营基础设施。[R01][R03][R11]
6. `100 人并发` 仍存在较高风险，特别是 SSE / WS、Bridge、SSH、全表扫描和单进程内存态；当前不宜对外承诺“高频重操作 100 并发已验证”。[R18]

### 3.2 OpenClaw 能力扩展与运行时风险

当前文档中与 OpenClaw 直接相关的待办和风险主要有八类：

1. 运行过程可观测性中，`chat.status / chat.tool` 已验证，但 reasoning 文本仍不能当作稳定能力承诺。[R12]
2. 平台网关多模态扩展建议先做图片理解；图片生成、语音、实时语音都被明确放在后续阶段，不应混进当前 text gateway MVP。[R23][R25]
3. 运行时镜像治理仍未完全收口，正式镜像目录、ACR 企业版构建分发、固定版本标签、浏览器 / OCR / devtools 分层镜像都还在需求和计划阶段。[R24]
4. 部署基线虽然已有阶段性修复，但文档仍要求继续收口 `runtime.env`、文件权限、`loopback`、危险 `controlUi`、service-level 资源限制和配置生效语义。[R20][R21]
5. `iss-007` 明确要求继续补 UI 文案 / 可编辑原始基线说明，以及发布后 acceptance log；这说明“配置编辑体验”和“远端实际生效证据”还没完全收口。[R21]
6. `iss-008` 虽已本地修复插件 challenge auth，但服务器尚未完成插件产物替换与统一发布验证；`iss-010` 也进一步说明 redeploy 时远端 ECS 可能仍使用旧 plugin 目录，导致线上表面在线但聊天异常。[R22]
7. `iss-006` 把部署触发方式改成异步状态机后，仍要求上线重点关注 `deploy_status`、`deploy_logs` 和前端轮询体验，说明部署失败语义虽然修正，但试用期仍要观察稳定性。[R19]
8. 生产仓库脏工作区与现场修补漂移问题还未通过标准化发版流程彻底解决，仍需在维护窗口把生产仓库恢复到干净状态。[R28]

### 3.3 Web / Mobile / Desktop 客户端

#### `soul-ui`

1. 聊天页虽然完成了第一阶段增强，但仍有明确后续项：思考流 / 状态流展示、更细粒度生命周期标签、更彻底的 `ChatView.vue` 拆分、分享模式交互增强。[R26]
2. 聊天与文件体验增强需求文档也明确指出，运行状态流依赖后端协议扩展，前端不能伪造推理内容；因此这部分必须与 OpenClaw / Bridge 能力同步推进。[R29]
3. 客户端发布管理仍未落地，`Introduce` 页面当前静态下载地址的模式需要被“发布版本 + 发布资产 + 公开下载目录 + 版本检查接口”替代。[R27]

#### `soul-mobile`

1. Phase 2 之后仍有大量显式待办：废弃代码清理、测试修复、`ChatScreen` 拆分、错误边界、聊天体验增强、文件操作补齐、EAS Build、版本号管理与性能基准测试。[R08]
2. `mobile-003` 已可交付，但文档明确记录了三类遗留问题：体验仍偏 H5 跳转、回调桥失败兜底不足、Android 原生工程与 Expo 配置可能漂移。[R13][R14]
3. `mobile-004` 已正式把方向调整为“Android SDK 优先、iOS 第二阶段、H5 fallback 保留”；这意味着接下来的优化重点已经非常明确，不需要再在 H5-only 路线继续投入过多设计成本。[R14]

#### `Soul Desktop`

1. 当前桌面端仍是 `Alpha Baseline`，文档明确指出测试不足、工作台深度不足、运行时执行层仍是原型级、文件共创和远程协作都未完成产品级闭环。[R09]
2. 体验升级计划和 Phase C 工作清单仍保留大量待办，包括帮助入口、反馈语言统一、README 与 checklist 收口、人工冒烟与 blocker 修复。[R10]
3. 当前已知 blocker 是 `Ctrl+Shift+A` 导致异常遮罩态，后续工作区级快捷键和焦点冲突验证因此被阻断；这属于近期必须先清掉的问题。[R30]

### 3.4 身份、协作与技能体系

1. 钉钉企业身份主线已成立，但真实组织通讯录同步、增量同步、事件回调、周期任务和审计仍是后续重点。[R05]
2. 跨运行时 Skills 管理已完成 release / artifact 主线，但 `soul-agent` artifact pull、Desktop 本地 loader、真实 OSS 验证、source import 仍未闭环。[R04]
3. `Release 1.1` 主范围中的实例共享与协作、个人数据导出、移动端 Web 收尾、聊天 WebSocket 升级、国际化基础，当前仍停留在需求范围，不应误判为已交付能力。[R15]

### 3.5 已修复但仍需继续跟进的 issue

下列 issue 不是“未修”，但仍有后续动作：

1. `iss-001` 已完成图片 401 与空 body 修复，但文档仍建议后续做 Blob URL 缓存、懒加载、预览压缩和长期的 Service Worker token 注入方案。[R31]
2. `iss-003` 已修复 SSH 连接池竞态，但文档仍建议继续关注连接复用与部署链路健壮性；同类问题在新部署基线演进中仍要防回归。[R32]
3. `iss-006`、`iss-007`、`iss-008` 虽然都已本地修复，但文档仍明确要求“上线后重点验证”或“服务器尚未替换插件产物”，因此它们目前更准确的状态是“代码修复完成，线上发布与验收未完全闭环”。[R19][R21][R22]

## 4. 建议保留的执行口径

为了避免后续规划再次失焦，建议统一保留下面四条口径：

1. `Release 1.0.x` 的核心不是再补功能，而是把平台治理、试用运营和可追踪性收口。[R01][R03]
2. 内部试用阶段的能力扩展，应优先投在 `OpenClaw` 与 `客户端体验`，并以用户反馈驱动，而不是新开无关产品线。[R02][R08][R09]
3. `OpenClaw` 扩展应优先做“运行过程可见、镜像可控、配置可管、图片理解可接入”，不要把多模态一次性扩成全媒体平台。[R12][R23][R24][R25]
4. `Desktop / Nanobot / 数字员工多层记忆` 仍是后续产品线，不应用来打乱当前内部试用节奏。[R02][R16]

## 5. 高信号文档清单

下表列出当前最值得持续维护、且明确记录了待办 / 风险 / 问题的高信号文档：


| 文档                                                                                       | 当前价值                       | 仍需关注的事项                          |
| ---------------------------------------------------------------------------------------- | -------------------------- | -------------------------------- |
| `docs/summary/project-stage-review-20260312.md`                                          | 当前全局状态基线                   | Release 底座、技术债务、三阶段节奏            |
| `docs/pmm/product-roadmap-20260307.md`                                                   | 版本路线图基线                    | 1.0 / 1.1 / 1.2 / 1.3 边界         |
| `docs/requirements/rls1/rls1-001-release-1-0-mvp-requirement.md`                         | 当前发版需求口径                   | 部署 / 隔离 / 配额 / 健康 / 通知 / 审计 / 看板 |
| `docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md`  | 容量与风险判断                    | 100 并发口径与基础设施风险                  |
| `docs/summary/sec-014-centralized-llm-gateway-and-apikey-governance-summary-20260315.md` | 最新 LLM 治理主线                | 多模态扩展与非阻断事项                      |
| `docs/tests/openclaw/openclaw-004-chat-runtime-observability-acceptance-log-20260314.md` | OpenClaw 运行过程能力现状          | reasoning 仍不能强承诺                 |
| `docs/requirements/sec/sec-012-openclaw-runtime-image-acr-cicd-requirement.md`           | OpenClaw 受控镜像路线            | ACR、固定版本、OCR / browser 分层        |
| `docs/plans/sec/sec-010-openclaw-deploy-baseline-hardening-plan-v1.md`                   | 当前 OpenClaw 配置 / 部署收口动作    | env、bind、controlUi、生效语义          |
| `docs/summary/mobile-002-phase2-refactor-summary-20260312.md`                            | Mobile 现状与 Phase 3 backlog | 结构拆分、发布准备、文件和聊天补齐                |
| `docs/requirements/mobile/mobile-004-dingtalk-app-first-login-experience-requirement.md` | Mobile 登录下一阶段方向            | Android SDK 优先，H5 fallback 保留    |
| `docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md`               | Desktop 真实状态判断             | Alpha 基线、测试不足、工作台深度不足            |
| `docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md`                       | Desktop 当前阻断项              | `Ctrl+Shift+A` 异常遮罩 blocker      |


## 6. 引用索引

- `[R01]` `docs/summary/project-stage-review-20260312.md`：《三、Release 1.1 已启动的特性轨道》《四、当前核心差距分析》《五、下阶段规划建议》《七、技术债务清单》《九、结论》
- `[R02]` `docs/pmm/product-roadmap-20260307.md`：《1. 路线图判断原则》《3. Release 1.0》《4. Release 1.1》《5. Release 1.2》《6. Release 1.3》《7. 推荐节奏》
- `[R03]` `docs/summary/release-1.0-status-summary-20260307.md`：《一、先说结论》《四、MVP 1.0 还差哪些需求》《五、建议的下一步》
- `[R04]` `docs/summary/rls11-002-cross-runtime-skills-management-summary-20260310.md`：《结果定位》《当前边界与剩余工作》《下一步建议》
- `[R05]` `docs/summary/rls11-004-dingtalk-enterprise-identity-and-directory-sync-summary-20260310.md`：《结果定位》《当前边界》《下一步建议》
- `[R06]` `docs/summary/sec-014-centralized-llm-gateway-and-apikey-governance-summary-20260315.md`：《结果定位》《Phase 0 到 5 完成情况》《当前结论》《当前非阻断事项》
- `[R07]` `docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md`：《2. 执行摘要》《3. 当前仓库现实边界》《7. 推荐落地顺序》《8. 对 sec-014 的直接结论》
- `[R08]` `docs/summary/mobile-002-phase2-refactor-summary-20260312.md`：《4. 残留待清理项》《6. 下阶段计划：Phase 3》《7. 技术债务与风险》《8. 结论》
- `[R09]` `docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md`：《总体判断》《当前主要缺口》《重置后的版本定义》《逐 Sprint 的真实补强方向》
- `[R10]` `docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md`：《2. 本计划解决的问题》《4. 总体执行策略》；`docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md`：《1. 本阶段目标》《4. C0》《11. 验证与风险》
- `[R11]` `docs/summary/release-1.0-mvp-gap-summary-20260304.md`：《三、Phase 10 规划》《3.3 需求清单》《3.7 MVP 1.0 验收标准》
- `[R12]` `docs/tests/openclaw/openclaw-004-chat-runtime-observability-acceptance-log-20260314.md`：《验收范围》《真实联调验证》《当前结论》
- `[R13]` `docs/summary/mobile-003-dingtalk-redirect-login-summary-20260312.md`：《已知约束》《下一步建议》；`docs/tests/mobile/mobile-003-dingtalk-redirect-login-test-summary-20260312.md`：《遗留问题》《建议》
- `[R14]` `docs/requirements/mobile/mobile-004-dingtalk-app-first-login-experience-requirement.md`：《决策》《范围》《关键约束》《验收标准》
- `[R15]` `docs/requirements/rls11/rls11-001-release-1-1-requirement.md`：《目标》《前置条件》《版本范围》
- `[R16]` `docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md`：《与主平台版本线的关系》《非目标》；`docs/pmm/product-strategy-report-20260225.md`：《1.3 产品定位》《2.3 产品形态》
- `[R17]` `docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md`：《当前主要问题如下》《建议按以下顺序推进》《未完成本文件的关键改造，不应视为 1.0 的组织隔离已闭环》
- `[R18]` `docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md`：《一、结论摘要》《四、核心风险清单》《九、建议的下一步落地顺序》《十、1.0.x 待办钩子》
- `[R19]` `docs/issues/iss-006-openclaw-deploy-request-timeout-false-failure-20260312.md`：《四、修复方案》《七、上线注意事项》《八、结论》
- `[R20]` `docs/plans/sec/sec-010-openclaw-deploy-baseline-hardening-plan-v1.md`：《1. 需求结论》《2. 当前现状与目标差异》《4. 设计方案》《7. 风险与回滚》
- `[R21]` `docs/issues/iss-007-openclaw-manual-config-env-loss-20260313.md`：《四、修复方案》《七、待办》《八、上线注意事项》《九、结论》；`docs/helps/openclaw-json-config-gap-analysis-20260312.md`：《4. 代码生成器改进建议》
- `[R22]` `docs/issues/iss-008-soul-bridge-gateway-challenge-auth-mismatch-20260313.md`：《四、修复方案》《七、上线注意事项》《八、结论》；`docs/issues/iss-010-remote-ecs-bridge-plugin-stale-on-redeploy-20260313.md`：《根因》《影响》《本次修复》《现场处置》
- `[R23]` `docs/plans/sec/sec-014-image-understanding-gateway-design-v1.md`：《1. 目标》《3. 一期范围》《6. OpenClaw 平台网关模式接入》《10. 校验与限制》《13. 当前建议决策》
- `[R24]` `docs/requirements/sec/sec-012-openclaw-runtime-image-acr-cicd-requirement.md`：《背景》《F1 必备镜像清单》《F4 ACR 企业版作为权威镜像平面》《F8 标签与 digest 策略》
- `[R25]` `docs/plans/sec/sec-014-multimodal-gateway-capability-assessment-v1.md`：《5.2 图片理解》《5.3 图片生成》《5.4 语音转写与语音理解》《5.5 TTS 与实时语音》
- `[R26]` `docs/summary/soul-ui-003-chat-and-file-experience-enhancement-summary-20260312.md`：《本轮完成内容》《仍未完成的项》《手动验证建议》
- `[R27]` `docs/requirements/soul-ui/soul-ui-004-client-release-management-requirement.md`：《背景》《目标》《功能需求》；`docs/plans/soul-ui/soul-ui-004-client-release-management-plan-v1.md`：《需求结论》《目标状态》《API 规划》
- `[R28]` `docs/issues/iss-009-production-dirty-worktree-dingtalk-login-drift-20260313.md`：《影响》《当前结论》《后续建议》
- `[R29]` `docs/requirements/soul-ui/soul-ui-003-chat-and-file-experience-enhancement-requirement.md`：《背景》《F3 回复生命周期与流式感知增强》《F4 思考流 / 状态流扩展能力》《依赖与主要风险》
- `[R30]` `docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md`：《结果汇总》《Blocker 记录》《下一步建议》
- `[R31]` `docs/issues/iss-001-chat-image-display-401.md`：《六、未来优化建议》
- `[R32]` `docs/issues/iss-003-openclaw-deploy-ssh-pool-race-20260310.md`：《七、结论与后续建议》


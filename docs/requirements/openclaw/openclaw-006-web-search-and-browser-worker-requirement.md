---
id: openclaw-006
title: OpenClaw Web Search And Browser Worker Requirement
type: requirement
status: draft
track: openclaw
owner: damon
created: 2026-03-24
updated: 2026-03-24
related_docs:
  - docs/pmm/openclaw-desktop-core-capability-layers-20260324.md
  - docs/plans/openclaw/openclaw-006-web-search-and-browser-worker-plan-v1.md
  - soulstore-core/app/services/deploy_service.py
  - soulstore-core/app/services/openclaw_environment_service.py
  - soulstore-core/app/services/openclaw_config_service.py
  - soulstore-core/app/services/openclaw_service.py
  - soulstore-core/app/schemas/shell.py
  - soul-ui/src/views/openclaw/OpenClawCreateView.vue
  - soul-ui/src/views/openclaw/OpenClawDetailView.vue
---

# OpenClaw Web Search 与 Browser Worker 需求说明书

> 版本定位：`Release 1.2.x`
> 文档角色：定义 OpenClaw 信息接入层在近期版本中的最小正式搜索闭环
> 适用范围：`soulstore-core`、OpenClaw 运行时配置、ECS 部署编排、运行时技能治理、实例配置入口

## 1. 背景

当前 `docs/pmm/openclaw-desktop-core-capability-layers-20260324.md` 中的 `2.1 搜索能力` 仍然把范围放在：

1. 基本联网搜索
2. 搜索引擎接入
3. 微信文章检索
4. 主要社交平台内容检索
5. 论文平台检索

这个方向作为中长期能力地图没有问题，但对当前系统而言，真正的阻塞点并不是“来源不够多”，而是两个更基础的问题还没有稳定落地：

1. 当前平台的 `web-search` 仍然是旧的单环境变量抽象，只要求 `SEARCH_API_KEY`，无法表达 provider、地区路由、回退策略和结构化结果能力
2. 当前 OpenClaw 容器内浏览器固定使用无头模式，对于微信文章这类高反爬页面稳定性明显不足

另外，当前部署还有三个现实约束：

1. OpenClaw 运行在 Docker 容器中，浏览器能力默认跟随实例容器
2. 目标运行环境以阿里云 ECS 为主，适合做 ECS 级共享服务，但不适合把复杂浏览器基础设施直接暴露到公网
3. 中国大陆场景下，搜索 provider、网络可达性和高反爬页面访问策略都不能依赖单一路径

基于这些约束，本需求将 `2.1 搜索能力` 的近期正式范围收敛为两个基础件：

1. `web_search`
2. 浏览器搜索 / `browser worker`

其他信息来源，如微信文章专用检索、社交平台检索、论文平台检索，先作为后续 `skills` 扩展方向，不纳入本轮核心能力建设。

## 2. 现状结论

基于当前仓库代码，现状可以归纳为：

1. `deploy_service.generate_openclaw_config()` 已生成 `browser` 段，但默认固定 `headless: true`
2. 当前实例配置中心只显式暴露了 `browser_enabled`，还没有正式的 `web_search` provider 配置和 `browser worker` 配置
3. 平台内置 `web-search` skill 仍然以 `SEARCH_API_KEY` 为唯一依赖，不足以支撑多 provider 搜索能力
4. `openclaw_environment_service` 已具备能力诊断和受控安装 recipe，但当前 recipe 只覆盖 Chromium 与常见 CLI，不包含 `browser worker` 运行时
5. `deploy_service.generate_compose()` 当前以“每台 ECS 一个 compose 文件”的方式统一编排该 ECS 上的所有 OpenClaw 实例，这为“每台 ECS 一个共享 browser worker”提供了天然编排入口

因此，本需求不应继续把“搜索能力增强”理解成“先接更多垂直站点”，而应直接承认：

**当前最需要补的是一个可治理的 `web_search` 基础能力，以及一个可从 OpenClaw 容器外部分流的 `browser worker` 高反爬访问通道。**

## 3. 目标

本需求必须满足以下目标：

1. 平台能够为 OpenClaw 实例提供正式、结构化、可治理的 `web_search` 能力
2. 平台能够保留容器内标准浏览器能力，同时新增一条面向高反爬页面的 `browser worker` 执行通道
3. `browser worker` 必须以 ECS 级共享能力建设，而不是为每个实例单独堆一套重浏览器运行时
4. 近期版本只聚焦通用网页搜索和浏览器结果页处理，不把微信专用检索、社交平台检索、论文检索纳入核心层的近期正式范围
5. 容器运行时必须默认具备可用的 `summarize` 技能，供搜索结果和页面提取后的后处理使用
6. 新能力必须能被 OpenClaw 实例、后续 Desktop 管理入口和运行时技能治理体系共同消费

## 4. 非目标

本需求不覆盖以下内容：

1. 不在本轮内建微信文章专用检索接口
2. 不在本轮内建社交平台专用检索接口
3. 不在本轮内建论文平台专用检索接口
4. 不承诺绕过所有高反爬、登录墙或风控系统
5. 不把 SoulStore 变成一套通用公开爬虫平台
6. 不在本轮建设跨 ECS 的远程浏览器集群或公网 CDP 服务
7. 不要求本轮同时完成 Desktop 独立配置界面；当前实例管理入口可先落在现有平台侧实例配置界面

## 5. 方案比较与结论

### 方案 A：只补 `web_search`，继续依赖当前容器内无头浏览器

做法：

1. 升级 `web_search` provider
2. 浏览器能力保持现状，全部仍由 OpenClaw 容器内 `headless` 浏览器承担

问题：

1. 对微信文章等高反爬页面改善有限
2. 容器内浏览器仍承担全部网页访问职责，无法把“普通页面”和“高反爬页面”分层治理
3. 即使 `web_search` 结果更多，落地页仍可能无法稳定获取

结论：

**不采用。**

### 方案 B：每个 OpenClaw 实例都配一个独立 browser sidecar

做法：

1. 每个实例旁边增加一个浏览器 worker
2. 每个实例独占浏览器进程和 profile

问题：

1. 资源成本明显过高
2. ECS 上实例数增长时，浏览器并发与运维复杂度迅速放大
3. 与当前“每 ECS 一个 compose 统一编排”的资源治理思路不匹配

结论：

**不作为 P0 正式方案。**

### 方案 C：保留容器内标准浏览器，同时在每台 ECS 增加一个共享 browser worker

做法：

1. `web_search` 作为基础联网搜索入口，负责返回候选结果
2. OpenClaw 容器内浏览器继续承担普通页面访问
3. 针对高反爬页面，增加一条 ECS 本地共享的 `browser worker` 通道
4. `browser worker` 默认不对公网暴露，只在 ECS 本地网络内被 OpenClaw 实例消费

优势：

1. 兼顾资源效率与效果，不需要每实例单独维护重浏览器
2. 与当前每 ECS 一份 compose 的部署架构天然兼容
3. 可以把浏览器访问拆成 `standard` 与 `elevated` 两条治理路径

结论：

**本需求采用方案 C。**

## 6. 核心产品判断

### 6.1 近期核心范围必须收敛到 `web_search` 与浏览器搜索

近期版本的 `2.1 搜索能力` 应只承认两个正式基础件：

1. `web_search`
2. 浏览器搜索

微信文章、社交平台、论文平台等信息源保留为后续 `skills` 扩展方向，而不是先纳入核心层的正式内建范围。

### 6.2 `web_search` 的职责是“找候选结果”，不是替代浏览器

`web_search` 必须主要负责：

1. 根据查询返回候选结果列表
2. 提供站点限制、时间过滤、地区/语言等检索控制
3. 提供引用和去重语义
4. 提供 provider 路由与回退

`web_search` 不应假设自己能够直接解决所有正文抓取和高反爬访问问题。

### 6.3 浏览器搜索的职责是“打开结果页并取证”

浏览器搜索必须主要负责：

1. 打开候选结果页
2. 等待页面加载
3. 提取正文、标题、发布时间等页面信息
4. 提供截图和必要交互

浏览器搜索必须区分两条执行路径：

1. `standard lane`：OpenClaw 容器内标准浏览器，处理普通网页
2. `elevated lane`：`browser worker`，处理高反爬页面

### 6.4 `browser worker` 是平台级运行时能力，不是普通业务 skill

`browser worker` 虽然可以通过运行时 tool/skill 形态暴露给 Agent，但它的本质仍然是平台级运行时基础设施。

因此：

1. 它必须由平台统一部署和治理
2. 它不能默认作为普通第三方 skill 交给用户自行安装
3. 它应被视为“浏览器能力的高等级执行通道”，而不是又一个垂直信息源
4. 它的职责是抓取、提取和取证，不应假设容器内已经存在现成的 `summarize` skill 或 CLI

### 6.5 `summarize` 必须作为容器内默认 bundled skill 提供

搜索链路里，“提取”和“总结”仍然是两层能力：

1. `web_search` 负责找候选结果
2. 浏览器能力负责打开页面和提取内容
3. `summarize` 负责把结果列表或页面正文压缩成可消费摘要

当前容器内并没有一个可依赖的 `summarize` 默认技能，因此本轮必须把它作为正式运行时能力补齐，而不是继续假设后处理能力天然存在。

## 7. 典型场景

### 场景 1：普通网页搜索

1. Agent 发起 `web_search`
2. 运行时返回结构化结果列表
3. 对普通网页结果页，Agent 继续使用容器内标准浏览器打开和提取正文

### 场景 2：高反爬结果页访问

1. Agent 发起 `web_search`
2. 结果页命中高反爬域名策略
3. 系统把页面访问路由到 `browser worker`
4. `browser worker` 返回标题、正文、截图和访问状态

### 场景 3：worker 不可用时降级

1. Agent 访问的页面命中高反爬域名
2. `browser worker` 当前不可用或队列已满
3. 系统返回明确降级信息，而不是伪装成普通浏览器成功
4. Agent 可选择退回搜索结果列表、继续等待、或提示用户当前页面不可稳定访问

## 8. 功能需求

### F1. 系统必须提供正式的 `web_search` 基础能力

最低要求：

1. `web_search` 具备结构化请求和响应语义
2. 请求至少支持：
   - `query`
   - `site`
   - `time_range`
   - `locale`
   - `limit`
3. 响应至少支持：
   - `title`
   - `url`
   - `snippet`
   - `source`
   - `published_at`
   - `rank`
4. `web_search` 必须支持 provider 化配置，而不是只认单个 `SEARCH_API_KEY`

### F2. `web_search` 必须支持 provider 路由与回退

最低要求：

1. 实例配置中必须能够表达：
   - 是否启用 `web_search`
   - 当前 primary provider
   - 可选 fallback provider 列表
2. 运行时必须能够在 provider 不可用、超时或配额失败时做受控回退
3. provider 配置和 secret 必须沿用现有 `runtime.env` 管理方式，而不是写死在明文配置里

### F3. 系统必须保留容器内标准浏览器通道

最低要求：

1. 普通网页继续允许由 OpenClaw 容器内浏览器处理
2. 当前 `browser_enabled` 语义保持兼容
3. 普通浏览器路径至少支持：
   - 打开 URL
   - 等待页面加载
   - 提取正文
   - 截图

### F4. 系统必须增加一条 ECS 级共享的 `browser worker` 通道

最低要求：

1. `browser worker` 以每台 ECS 一个共享服务的方式建设
2. `browser worker` 默认不对公网暴露，只在 ECS 本地网络内被实例消费
3. `browser worker` 需要支持：
   - 访问 URL
   - 等待页面稳定
   - 提取正文/标题
   - 截图
   - 返回最终访问状态
4. `browser worker` 必须支持任务级超时和并发上限
5. `browser worker` 必须支持实例级 profile / session 隔离，避免多个实例直接共享登录态和缓存
6. `browser worker` 默认只返回原始提取结果与元数据，不承担总结职责

### F5. 系统必须具备浏览器路由与降级策略

最低要求：

1. 平台能够把浏览器访问分成 `standard` 和 `elevated` 两条路径
2. 对已知高反爬域名，系统必须优先走 `browser worker`
3. 当 `browser worker` 不可用时，系统必须给出显式降级结果，而不是返回不可解释的浏览器错误
4. 后续允许在实例级或平台级扩展更细的站点路由策略，但本轮不要求做成复杂规则引擎

### F6. 系统必须支持实例级配置和平台级治理

最低要求：

1. 实例配置中至少可表达：
   - `web_search_enabled`
   - `web_search_provider`
   - `browser_enabled`
   - `browser_worker_enabled`
2. 对 `browser worker` 的部署、健康和日志，平台必须有统一观测入口
3. 实例详情必须能够看见当前浏览器能力是否处于：
   - 未启用
   - 标准浏览器可用
   - `browser worker` 可用
   - `browser worker` 降级

### F7. 新能力必须符合当前安全边界

最低要求：

1. `browser worker` 不得直接暴露公网监听端口
2. 所有访问结果和日志必须做长度限制
3. profile / session 数据必须具备实例级隔离语义
4. 敏感 cookie、token 和认证信息不能直接下沉到普通日志和 SSE

### F8. 系统必须提供容器内默认可用的 `summarize` 技能

最低要求：

1. OpenClaw 运行时镜像中必须存在 bundled `summarize` skill 目录，而不是只在平台数据库里有一条记录
2. 新实例默认应能在 `/app/skills` 下看到 `summarize`
3. 新实例默认应在运行时启用 `summarize`，除非管理员显式关闭
4. `summarize` 的默认交付形态是 skill，不要求依赖额外 CLI 可执行文件
5. 运行时技能中心与环境诊断必须能显式区分：
   - skill 元数据存在但容器内目录缺失
   - skill 目录存在但未启用
   - skill 已存在且默认启用

## 9. 技术约束

### 9.1 当前 OpenClaw 容器浏览器默认无头

当前生成的 `openclaw.json` 默认写入：

1. `browser.enabled`
2. `browser.noSandbox = true`
3. `browser.headless = true`

这意味着“只开容器内浏览器”并不能满足高反爬页面场景。

### 9.2 当前平台的 `web-search` skill 抽象过旧

当前内置 skill 仍然以：

1. `slug = web-search`
2. `requires.env = [SEARCH_API_KEY]`

作为唯一语义，这不足以承载正式的 provider、fallback 和治理能力。

### 9.3 当前部署模型更适合 ECS 级共享 worker

当前 `generate_compose()` 已按 ECS 生成统一 compose 文件，并包含该 ECS 上所有实例服务。

因此：

1. `browser worker` 适合按 ECS 级共享服务建设
2. 不适合在 P0 阶段直接建设跨 ECS 的浏览器集群

### 9.4 中国大陆环境约束必须被显式承认

本需求不要求在需求文档层面固定某个 provider，但必须承认：

1. 搜索 provider 不能假设只有海外可达方案
2. 浏览器访问也不能假设所有页面都能靠单一路径稳定获取

因此，provider 可插拔和浏览器分层路由不是增强项，而是正式设计前提。

## 10. 验收标准

### A1. `web_search` 正式可用

在一个启用了 `web_search` 的实例上：

1. Agent 可以发起正式 `web_search`
2. 返回结果包含结构化字段而不只是自由文本
3. 当 primary provider 失败时，能够给出可诊断的回退或失败语义

### A2. 普通网页仍走标准浏览器

在一个普通网页结果页上：

1. 容器内浏览器仍可打开页面
2. 可返回正文或截图
3. 旧的浏览器能力不会因为引入 `browser worker` 而整体失效

### A3. 高反爬页面有独立通道

对于一个预先验收通过的高反爬目标页面：

1. 系统能够把访问路由到 `browser worker`
2. `browser worker` 能返回标题、访问状态和截图
3. 系统能明确区分“标准浏览器路径”和“worker 路径”的结果来源

### A4. `browser worker` 不对公网暴露

验收时必须确认：

1. `browser worker` 只在 ECS 本地网络或本地绑定端口可达
2. 不存在对公网开放的 CDP 或管理端口

### A5. 降级行为可解释

当 `browser worker` 不可用时：

1. 实例状态可见
2. 调用错误可诊断
3. Agent 和前端不会把失败伪装成成功

## 11. 风险说明

### R1. `browser worker` 不是万能反爬方案

即使使用 `browser worker`，也不能承诺：

1. 所有微信文章都可稳定访问
2. 所有登录墙页面都能自动获取
3. 所有风控系统都能被自动绕过

本轮目标是提供“比当前容器内无头浏览器更可治理的高等级访问通道”，不是承诺无限制抓取能力。

### R2. 浏览器 profile 隔离如果做不好，会直接引入安全问题

如果多个实例共享同一个 profile、cookie 或缓存目录，会导致：

1. 登录态串用
2. 数据泄漏
3. 结果不可审计

因此实例级隔离必须作为正式要求，而不是后补优化。

### R3. 如果先做复杂规则引擎，P0 很容易失控

浏览器路由策略本轮只要求：

1. 有 `standard / elevated` 两条路径
2. 有最小域名策略
3. 有显式降级语义

不要求一步做到复杂 DSL、用户自定义站点策略和大规模动态调度。

## 12. 参考资料

### 仓库内基线

1. `docs/pmm/openclaw-desktop-core-capability-layers-20260324.md`
2. `soulstore-core/app/services/deploy_service.py`
3. `soulstore-core/app/services/openclaw_environment_service.py`
4. `soulstore-core/app/services/openclaw_config_service.py`
5. `soulstore-core/alembic/versions/010_skills.py`
6. `docs/helps/openclaw-custom-runtime-image-guide-20260312.md`

### OpenClaw 官方资料

1. Web Search：<https://docs.openclaw.ai/tools/web>
2. Kimi Search：<https://docs.openclaw.ai/tools/kimi-search>
3. Browser：<https://docs.openclaw.ai/tools/browser>

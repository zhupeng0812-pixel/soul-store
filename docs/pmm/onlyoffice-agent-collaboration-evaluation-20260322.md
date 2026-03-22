# ONLYOFFICE 在 SoulStore 中的人类 + 智能体文档协作能力评估

**调研日期**: 2026-03-22  
**范围**: ONLYOFFICE 在 SoulStore 项目中的接入现状、对人类 + 智能体协作的支持、对“框选内容获取 / 定点回写”的支持情况，以及许可证与定价评估。

---

## 1. 结论摘要

结论先行：

1. **ONLYOFFICE 适合作为 SoulStore 的 Office 文档编辑底座**。它对 `docx / xlsx / pptx` 这类文件的高保真打开、在线编辑、多人协作、保存回写能力都比较成熟。
2. **对“人类 + 智能体协作”并非零开发即得**。ONLYOFFICE 原生强项是“人类多人协作”；如果要把 SoulStore 的 agent 真正接进编辑器，需要再加一层 **自定义插件** 或 **Automation API**。
3. **对“框选内容获取”是支持的**。插件可以直接拿选中文本、选区内容、选区类型，也可以设置为“选区变化即刷新”。
4. **对“定点回写”也是支持的**。简单场景可以按当前选区/光标直接插入或替换；稳定场景更适合用 **content controls / comments / bookmarks** 做锚点。
5. **对我们当前项目而言，ONLYOFFICE 已经接到“在线打开 + 保存回写”这一层，但还没有接到“agent 感知 / agent 回写”这一层**。
6. **商业化前应默认按 `Docs Developer` 路线评估**。如果 SoulStore 继续作为闭源商业产品对外提供编辑能力，`Community/AGPL` 的合规空间很小，`Developer Edition` 更稳妥。
7. **当前最大工程风险不是功能，而是安全**。仓库里已经有一条 2026-03-21 的未修复问题，指出 ONLYOFFICE callback 文档下载链路存在 SSRF 风险。

一句话判断：

> **ONLYOFFICE 值得继续用，但它在 SoulStore 里的正确定位应是“Office 协作底座”，不是“智能体协作能力本身”；agent 能力需要我们自己补一层插件/连接器。**

---

## 2. SoulStore 当前接入到了哪一层

### 2.1 已有接入

项目里已经不是“纯预研”状态，而是已经有了一版实际接入：

1. Core 已经实现了 ONLYOFFICE 在线编辑所需的三类接口：
   - `GET /api/v1/openclaw/{instance_id}/office/config/{path}`
   - `GET /api/v1/openclaw/{instance_id}/office/file/{path}`
   - `POST /api/v1/openclaw/{instance_id}/office/callback/{path}`
2. Desktop 已经有内嵌编辑器组件，能动态加载 `DocsAPI.DocEditor`，在线失败时回退到桌面版打开。
3. 当前后端 payload 已开启：
   - `editorConfig.customization.autosave = true`
   - `editorConfig.customization.forcesave = true`
4. 当前代码支持的在线文档类型已经不止 Word：
   - Word: `.doc .docx .wps .wpt`
   - Spreadsheet: `.xls .xlsx .xlsm .xlsb .ods .csv .et .ett`
   - Slide: `.ppt .pptx .dps .dpt`

项目内证据：

- Core 接口与 payload: [soulstore-core/app/api/openclaw_files.py](../../soulstore-core/app/api/openclaw_files.py)
- Desktop 内嵌编辑器: [soul-desktop/src/desktop/components/DesktopRemoteOfficeEditor.vue](../../soul-desktop/src/desktop/components/DesktopRemoteOfficeEditor.vue)
- 测试覆盖: [soulstore-core/tests/test_openclaw_office_editor.py](../../soulstore-core/tests/test_openclaw_office_editor.py)
- 当前桌面设计文档: [docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md](../plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md)

### 2.2 还没接到的层

当前仓库里**没有发现**以下内容：

1. `createConnector`
2. `editorConfig.plugins`
3. `GetSelectedText`
4. `PasteText`
5. 自定义 ONLYOFFICE plugin 的 `config.json` / `pluginsData`

这意味着：

- 现在的接入层级是 **“把 ONLYOFFICE 编辑器嵌进来，并打通保存回写”**
- 还不是 **“让 SoulStore agent 成为编辑器内的协作参与者”**

也就是说，当前现状更像：

> 用户在 SoulStore 里打开 Office 文档进行在线编辑。

而不是：

> 用户在 SoulStore 里和 agent 一起围绕文档选区、评论、修订、定点块位做协作。

### 2.3 当前已暴露的风险

2026-03-21，仓库里已经记录了一条 ONLYOFFICE callback 安全问题：

- [docs/issues/iss-016-soulstore-core-onlyoffice-callback-ssrf-20260321.md](../issues/iss-016-soulstore-core-onlyoffice-callback-ssrf-20260321.md)

问题摘要：

1. callback 直接信任 payload 里的 `url`
2. 服务端对该 `url` 直接发起下载请求
3. 没做域名白名单、协议限制、私网限制、重定向限制

这会直接影响后续 agent 回写链路的安全边界，因为只要我们继续扩大 ONLYOFFICE 的写回使用面，这条风险就必须先处理。

---

## 3. ONLYOFFICE 对“人类 + 智能体协作”的支持判断

### 3.1 对“人类多人协作”的支持

这部分是 ONLYOFFICE 的强项。

官方白皮书与 Docs API 文档表明，它原生支持：

1. 实时协作与段落锁协作两种模式
2. Track Changes
3. Commenting
4. Mentions
5. Built-in chat
6. Version History

因此，如果问题是“ONLYOFFICE 能不能承接多人一起改文档”，答案是 **能，而且成熟**。

但要注意：

> ONLYOFFICE 的强项是“多人协作文档编辑器”，不是“带 agent 工作流编排的协作系统”。

### 3.2 对“人类 + 智能体协作”的支持

这里要拆成三层看。

#### A. 原生现成能力

ONLYOFFICE 已经有：

1. 官方 AI 插件
2. 自定义 AI provider 能力
3. AI agent（beta）路线

这说明 ONLYOFFICE 并不排斥“AI 进入编辑器”。

但这条路线更像：

- 把一个模型能力接到编辑器里
- 提供改写、总结、问答、自动宏等助手功能

它**不等于**把 SoulStore 现有的 agent runtime、权限、工具调用、审批、审计、workspace 文件语义一并接进去。

#### B. 插件扩展能力

ONLYOFFICE 对插件支持很强，适合我们做自己的 Soul Agent 面板：

1. 可以创建左/右 panel 或 modal window
2. 可以在编辑器内注入自定义按钮、上下文菜单、面板
3. 可以通过 `editorConfig.plugins` 配置：
   - `pluginsData`
   - `autostart`
   - `options`
4. `options` 官方明确支持“从外部向插件传 token 等参数”

这意味着我们完全可以做：

1. 一个 `Soul Agent` 右侧面板
2. 自动随文档打开
3. 由宿主注入当前用户 token、实例 id、文件路径、会话 id
4. 面板里直接调用 SoulStore 后端 agent 服务

这条路线非常适合 SoulStore。

#### C. 宿主应用从外部直接控制编辑器

ONLYOFFICE 也支持，但条件更苛刻：

1. 要用 `Automation API`
2. `createConnector()` 只在 `ONLYOFFICE Docs Developer` 可用
3. 而且官方文档明确说明 **Automation API 不是默认包含能力，需要额外收费**

所以：

- 如果我们只想做编辑器内 agent 面板，**插件路线更划算**
- 如果我们要让 SoulStore 宿主从编辑器外部直接驱动文档，**才考虑 Automation API**

### 3.3 结论

对“人类 + 智能体协作”的判断是：

| 维度 | 结论 | 备注 |
| --- | --- | --- |
| 人类多人协作 | `强支持` | 原生能力成熟 |
| 文档内 AI 助手 | `支持` | 有官方 AI 插件与自定义 provider 路线 |
| 接入 SoulStore agent | `支持，但需二开` | 推荐自定义 plugin/panel |
| 宿主外部直控文档 | `支持，但贵且更重` | 需 Developer + Automation API |

---

## 4. Agent 对文档“框选内容获取”的支持情况

### 4.1 结论

**支持。**

而且支持不止一种方式。

### 4.2 官方可用手段

#### 方式 1：插件启动时直接拿选中文本

插件配置里：

1. `initDataType: "text"`
2. `initOnSelectionChanged: true`

官方说明很直接：

- 当插件处理选中文本时，可以设置 `initOnSelectionChanged = true`
- 当选区变化时，插件就会刷新输入数据

这很适合：

1. “解释这段内容”
2. “润色选中段落”
3. “对这段内容提建议”
4. “将当前选区发给 agent”

#### 方式 2：插件主动调用选择相关 API

在 Text document API 里，官方列出了：

1. `GetSelectedText`
2. `GetSelectedContent`
3. `GetSelectionType`
4. `GetImageDataFromSelection`

因此，如果我们不是被动接选区，而是需要“按钮点击时再读一遍当前选区”，也完全没问题。

#### 方式 3：监听编辑器事件

插件配置文档里提到可监听：

1. `onTargetPositionChanged`
2. `onDocumentContentReady`
3. 其他插件事件

这意味着插件可以感知光标/目标位置变化，配合选区 API 做更细的交互。

### 4.3 对我们需求的适配判断

如果你的“框选内容获取”是指：

1. 用户在文档里选中一段文字
2. agent 读取这段文字
3. agent 基于这段文字解释、润色、扩写、评论

那么 ONLYOFFICE **完全够用**。

如果你的“框选内容获取”还要求：

1. 精确像素级 bounding box
2. 宿主页拿到浏览器 DOM range
3. 不经过插件、直接从外层 React/Vue 页面读取 iframe 内部选区几何信息

那 ONLYOFFICE **不是按这种模式设计的**。它给的是“编辑器语义层 API”，不是给宿主页直接操作 iframe 内部 DOM。

### 4.4 我对这点的评估

对 SoulStore 来说，这不算硬伤，原因是：

1. 我们真正需要的是“语义选区”而不是“DOM 选框像素”
2. agent 真正有价值的是理解被选内容，而不是知道框的 `x/y/width/height`
3. 如果后面要做稳定异步写回，纯靠“当前选区”其实不够稳，还是应该升级到 `content controls / comments / bookmarks`

所以这一项我的结论是：

> **ONLYOFFICE 对“选中内容读取”支持充分；如果需求升级为“稳定锚点协作”，建议不要停留在临时选区，而要引入结构化锚点。**

---

## 5. Agent 对文档“定点回写”的支持情况

### 5.1 结论

**支持。**

但要区分“简单写回”和“稳定定点写回”。

### 5.2 简单写回

如果需求是：

1. 往当前光标插入文本
2. 替换当前选中内容
3. 做一次搜索替换

那么官方 API 已经足够：

1. `PasteText`
2. `InputText`
3. `SearchAndReplace`
4. `ReplaceCurrentWord`
5. `ReplaceCurrentSentence`
6. `ReplaceTextSmart`

这种模式适合：

1. “把润色结果替换掉当前选区”
2. “在光标处插入生成段落”
3. “一键替换术语”

### 5.3 稳定定点写回

如果需求是：

1. agent 异步执行几秒到几十秒后再回来写
2. 文档期间可能被用户继续编辑
3. 需要精准回写到某个业务块位，而不是“当时的临时光标”

那就不该只靠当前选区，而应该用结构化锚点。

ONLYOFFICE 这方面最关键的是 **content controls**：

1. `InsertAndReplaceContentControls`
2. `GetAllContentControls`
3. `GetCurrentContentControl`
4. `SelectContentControl`
5. `MoveCursorToContentControl`

配合 `Id / Tag`，可以把文档中的某些块位做成“可寻址位置”。

这对 SoulStore 非常重要，因为它可以把：

- `agent 任务`
- `文档块位`
- `回写结果`

映射成一套稳定的数据结构，而不是依赖“用户刚刚圈中的那段内容”。

### 5.4 一个更适合 SoulStore 的回写模式

我更推荐下面这条链路：

1. 用户选择一段内容
2. 我们创建或绑定一个 `content control / comment / bookmark`
3. agent 任务拿到：
   - 文档 id
   - 文件路径
   - anchor id
   - 原始文本
4. agent 生成建议后：
   - 可作为 comment 回写
   - 可作为 track changes 风格的替代内容回写
   - 可直接写入指定 content control

这样做的优点是：

1. 异步稳定
2. 便于审计
3. 便于“接受/拒绝 agent 建议”
4. 便于后续做多 agent 协同

### 5.5 需要注意的一个官方限制

Automation API 文档里明确写了一个限制：

> `callCommand` 里的 Office JS API 命令只能用于**创建内容并通过 `InsertContent(...)` 插回文档**，这是为了兼容在线协作模型。

这意味着：

1. 外部 connector 并不是“想怎么改文档都行”
2. 最稳的做法还是围绕官方已有方法和 content controls 来设计

### 5.6 结论

对“定点回写”的判断是：

| 场景 | 支持情况 | 推荐方式 |
| --- | --- | --- |
| 当前光标插入 | `支持` | `PasteText / InputText` |
| 当前选区替换 | `支持` | `PasteText / Replace*` |
| 查找替换 | `支持` | `SearchAndReplace` |
| 异步稳定块位回写 | `支持` | `content controls / comments / bookmarks` |
| 宿主应用从外部直接控文档 | `支持，但更重` | `Automation API` |

---

## 6. 我对 SoulStore 最合适接法的判断

### 6.1 推荐路线：Plugin First

最适合我们的不是一上来买 Automation API，而是：

> **继续用当前已经接上的 ONLYOFFICE 在线编辑底座，再补一层 Soul Agent 插件。**

推荐形态：

1. 右侧 panel 插件
2. 文档打开时自动启动
3. 宿主通过 `editorConfig.plugins.options` 注入鉴权信息
4. 插件负责：
   - 读取当前选区
   - 展示 agent 建议
   - 触发回写
   - 跳转到对应 comment / content control

这条路线的优点：

1. **和现有项目兼容最好**。当前 Core/Desktop 已经打通编辑器接入。
2. **成本最低**。不必立刻上 Automation API。
3. **用户体验更自然**。agent 就在编辑器侧边栏里。
4. **便于做审计与审批**。建议先以 comment 或可接受/拒绝块位回写。

### 6.2 不推荐直接走的路线

#### 路线 A：只靠官方 AI 插件

优点：

1. 快
2. 开箱即用

缺点：

1. 更像“通用 LLM 助手”
2. 很难无缝接入 SoulStore 的 run / tool / approval / artifact / workspace 语义
3. 产品辨识度不够

它适合作为短平快 PoC，不适合作为最终产品方案。

#### 路线 B：一开始就走 Automation API

优点：

1. 宿主外部控制能力更强
2. 可以做更复杂的编排

缺点：

1. Developer 版前提
2. Automation API 额外收费
3. 架构复杂度明显更高

除非我们已经确认插件模型无法满足需求，否则不建议第一阶段就走这条线。

---

## 7. 成本、定价与许可证评估

这一部分要先区分 **产品线**，因为 ONLYOFFICE 不是一个 SKU：

1. `ONLYOFFICE Docs`
   - 我们当前嵌入编辑器真正需要的产品
2. `ONLYOFFICE DocSpace`
   - 带 room / portal / sharing 的产品
   - 更像完整协作空间，不是单纯编辑器内核

### 7.1 Community / AGPL

官方 License FAQ 明确说明：

1. `Community` 按 `AGPL v3`
2. 商业组织内部自用可以使用 open source community 版本
3. 但如果把 ONLYOFFICE source/integration 用进自己的应用或网站，按 AGPL 约束，相关应用/网站代码也需要开源

对 SoulStore 的意义：

1. 如果只是内部自用工具，可以讨论 `Community`
2. 如果 SoulStore 继续作为闭源/商业产品对外提供该能力，**不建议把 Community 当成正式商用方案**

### 7.2 ONLYOFFICE Docs Enterprise

适用场景：

1. 私有部署
2. 更偏内部使用
3. 希望有官方支持，但不一定是把编辑器做成自己的商业 SaaS 能力

官网当前公开价格可读到：

1. **50 simultaneous connections, 1 year**
   - Basic: **$1,500**
   - Plus: **$2,100**
   - Premium: **$2,400**
2. 更高档位大致是：
   - 100 connections: Basic **$3,000**
   - 200 connections: Basic **$6,000**

我的判断：

1. 如果 SoulStore 只做内部团队使用，`Docs Enterprise` 可以讨论
2. 如果是产品化对外，还是应该看 `Docs Developer`

### 7.3 ONLYOFFICE Docs Developer

这是**更贴近 SoulStore 商业化接入**的 SKU。

官网当前公开价格可读到：

1. **Cloud**
   - From **$12 / user / month**
   - 最低 10 用户
2. **On-premises**
   - Basic: **$1,950**
   - Plus: **$3,500**
   - Premium: **$4,500**

另外有两点非常关键：

1. 官网 FAQ 明确写了：
   - `Docs Developer` 适合把 ONLYOFFICE 集成进自己的 SaaS 产品，同时保护私有代码
2. Automation API 页面明确写了：
   - **connector 只在 Docs Developer 可用**
   - **Automation API 不是默认包含能力，需要额外报价**

所以如果我们的目标是：

1. 闭源商用
2. 自己的品牌
3. 将来可能要做宿主级 agent 直控

那预算上就应该按：

> **Docs Developer +（可能额外的 Automation API）**

来估，而不是按 Community/Enterprise 的最低价来估。

### 7.4 ONLYOFFICE DocSpace

DocSpace 的公开价格是：

1. Startup: **Free**
2. Business: **$20 / admin / month**（页面同时展示原价 `$30` 与当前价 `$20`）
3. Enterprise: 页面正面展示为 **Custom / Get a quote**

但对我们当前项目，我的判断是：

> **DocSpace 不是首选。**

原因：

1. 我们已经有自己的用户、实例、workspace、文件真相来源
2. 当前需要的是编辑器内核，不是再引入一个新的 room/document portal
3. 直接引入 DocSpace 会增加产品边界和系统复杂度

除非我们未来决定把“文件协作空间”整体外包给 ONLYOFFICE，否则当前不建议为 SoulStore 主路径采购 DocSpace。

### 7.5 基础设施成本

ONLYOFFICE 开发者白皮书给出的内部测试参考是：

1. 一台 **8-core / 32GB RAM**
2. 可支撑 **1000 simultaneously edited documents**

这不是采购报价，但对部署估算有意义：

1. MVP 阶段通常不需要很大的专属机器
2. 但正式上线仍需考虑：
   - 回调可达性
   - HTTPS
   - JWT secret 管理
   - 监控
   - 备份
   - 升级

### 7.6 内部工程成本评估

这部分是**我的推断**，不是官方报价。

基于当前仓库已有接入程度，我认为：

1. **补一个可用的 Soul Agent 选区侧边栏 MVP**
   - 预计 `1-2` 工程周
2. **补稳定锚点回写（content controls / comments）**
   - 再加 `1-2` 工程周
3. **补安全硬化、审计、权限、冲突策略**
   - 再加 `1-2` 工程周
4. **如果改走 Automation API**
   - 成本和不确定性会再上一个台阶

所以总体上：

> **现有仓库基础不错，真正的新增成本主要不在“把 ONLYOFFICE 打开”，而在“把 SoulStore agent 协作语义接进来，并把安全边界补完整”。**

---

## 8. 最终评估

### 8.1 适配度评分

我给一个面向 SoulStore 的主观评分：

| 维度 | 评分 | 说明 |
| --- | --- | --- |
| Office 文档在线编辑底座 | `9/10` | 很适合 |
| 人类多人协作 | `9/10` | 原生能力成熟 |
| 接入 SoulStore agent | `7/10` | 能做，但要二开插件 |
| 选区感知 | `8/10` | 语义层 API 足够 |
| 定点回写 | `8/10` | 用 content controls 会更稳 |
| 成本透明度 | `6/10` | 基础价格可查，但商业/Automation 要报价 |
| 商业化许可证清晰度 | `7/10` | 结论明确，但不能偷走 Community 路线 |
| 当前项目落地 readiness | `7/10` | 主链路已在，agent 层未做，安全还欠账 |

### 8.2 建议决策

我的建议是：

1. **继续沿用 ONLYOFFICE 作为 Office 编辑底座**
2. **不建议切到 DocSpace 主导方案**
3. **下一阶段走“Plugin First”**
4. **把 agent 协作先设计成“选区读取 + comment/content-control 回写”**
5. **在扩大 rollout 前先修 callback SSRF 风险**
6. **预算默认按 `Docs Developer` 路线评估**

### 8.3 最推荐的推进顺序

#### Phase 1

1. 修 callback SSRF
2. 稳住当前在线打开/保存回写主链路

#### Phase 2

1. 给 ONLYOFFICE editor 注入 `editorConfig.plugins`
2. 做一个 Soul Agent 右侧 panel
3. 先支持：
   - 读取当前选区
   - 解释/润色/总结
   - 以 comment 或替换建议方式回写

#### Phase 3

1. 引入 content controls 作为稳定锚点
2. 做“接受 / 拒绝 agent 建议”
3. 做 run / artifact /审计映射

#### Phase 4

1. 只有在插件模型不够时，再评估 Automation API

---

## 9. 参考来源

### 9.1 项目内

1. [soul-desktop/src/desktop/components/DesktopRemoteOfficeEditor.vue](../../soul-desktop/src/desktop/components/DesktopRemoteOfficeEditor.vue)
2. [soulstore-core/app/api/openclaw_files.py](../../soulstore-core/app/api/openclaw_files.py)
3. [soulstore-core/tests/test_openclaw_office_editor.py](../../soulstore-core/tests/test_openclaw_office_editor.py)
4. [docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md](../plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md)
5. [docs/issues/iss-016-soulstore-core-onlyoffice-callback-ssrf-20260321.md](../issues/iss-016-soulstore-core-onlyoffice-callback-ssrf-20260321.md)
6. [docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md](../summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md)

### 9.2 ONLYOFFICE 官方

1. Docs for developers 白皮书: <https://www.onlyoffice.com/images/templates/whitepapers/pdf/onlyoffice_docs_for_developers.pdf>
2. Docs API `editor.plugins`: <https://api.onlyoffice.com/docs/docs-api/usage-api/config/editor/plugins/>
3. Automation API: <https://api.onlyoffice.com/docs/docs-api/usage-api/automation-api/>
4. Plugin configuration: <https://api.onlyoffice.com/docs/plugin-and-macros/structure/configuration/>
5. Windows and panels: <https://api.onlyoffice.com/docs/plugin-and-macros/customization/windows-and-panels/>
6. Plugin samples: <https://api.onlyoffice.com/samples/docs/plugin-and-macros/plugin-samples/>
7. `GetSelectedText`: <https://api.onlyoffice.com/docs/plugin-and-macros/interacting-with-editors/form-api/Methods/GetSelectedText/>
8. `PasteText`: <https://api.onlyoffice.com/docs/plugin-and-macros/interacting-with-editors/form-api/Methods/PasteText/>
9. `InsertAndReplaceContentControls`: <https://api.onlyoffice.com/docs/plugin-and-macros/interacting-with-editors/text-document-api/Methods/InsertAndReplaceContentControls/>
10. License FAQ: <https://www.onlyoffice.com/license-faq>
11. Docs Enterprise pricing: <https://www.onlyoffice.com/docs-enterprise-prices>
12. Docs Developer pricing: <https://www.onlyoffice.com/developer-edition-prices>
13. DocSpace pricing: <https://www.onlyoffice.com/docspace-prices>


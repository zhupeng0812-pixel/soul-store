# Desktop 技能中心重构设计

## 1. 背景

当前 Desktop 技能中心仍然围绕 OpenClaw runtime 的旧模型组织：

- 页面概念是 `Catalog` 与 `已启用`
- 数据依赖 `runtimeSnapshot + instance skill catalog + enabled + mismatch`
- 页面中仍然存在“检查并启用”、启用开关、启用弹窗、mismatch 提示等交互

这套模型和新的产品目标不一致。新的目标不是继续管理“启用态”，而是把技能中心收敛成：

- `已安装`
- `Skill 商店`

其中：

- `已安装` 的真相来源是 OpenClaw 实例当前能读取到的 runtime skills
- `Skill 商店` 的真相来源是 `skill-home server`

同时，当前技能中心 UI 也偏向低信息密度的“大卡片 + 多层容器 + 多层边框”风格，不适合技能浏览、对比与快速决策。新的页面需要把高信息密度、低装饰、少层级作为一等设计目标。

## 2. 目标

- 技能中心只保留 `已安装` 和 `Skill 商店` 两个列表视图。
- OpenClaw runtime 当前能读取到的 skill 全部视为“已安装”，不再区分是否启用。
- `Skill 商店` 从 `skill-home server` 获取技能列表，不再沿用当前实例 catalog 作为商店来源。
- 商店列表采用“缓存优先直出，后台静默校验并刷新”的模式。
- 商店列表中的 skill 如果已被当前实例 runtime 读取到，需要明确标记为 `已安装`。
- 页面 UI 采用高信息密度、扁平化、少边框的工作台风格。
- 当 skill 需要环境变量时，给用户提供安全的配置方案，不在前端回显 secret 明文。

## 3. 非目标

- 本阶段不继续保留 `已启用 / 未启用` 的前台概念。
- 不保留 `mismatch` 独立视图或异常统计块。
- 不保留“检查并启用”按钮、启用开关、启用弹窗。
- 不把 `skill-home` 列表先代理到 `soulstore-core` 再给 Desktop；本阶段优先让 Desktop 直连 `skill-home` 公开读接口。
- 不重做技能安装协议、上传协议或 Skill Home 发布流程。
- 不在本阶段引入组织级 secret 继承与分发。

## 4. 现状

### 4.1 Desktop 当前技能中心

当前 [DesktopSkillsView.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopSkillsView.vue) 依赖：

- `listRuntimeSkills(instanceId)`
- `listInstanceSkillCatalog(instanceId)`
- runtime `enabled`
- platform install `enabled`
- `mismatches`

页面中的核心概念仍然是：

- Catalog
- 已启用
- 未启用
- Mismatch
- 检查并启用

这会导致两个问题：

- 数据心智复杂，用户需要理解 runtime、catalog、platform install、enabled、mismatch 之间的关系
- 页面密度低，但可执行信息仍然分散在多个盒子、说明块、标签和操作区里

### 4.2 Skill Home 当前能力

`skill-home server` 已经提供了本方案需要的关键公开读接口：

- `GET /api/v1/catalog/version`
- `GET /api/v1/skills`
- `GET /api/v1/skills/:namespace/:name`

其中 `catalog_version` 已经被文档定义为目录缓存失效的唯一权威字段。

### 4.3 OpenClaw runtime 当前能力

OpenClaw runtime 当前能稳定提供：

- 本地已发现的 skill 列表
- 每个 skill 的 `slug`、`path`、`description`、`scope`、`source_root`
- 当前实例的 runtime `config`
- 关联的 platform install 记录

平台 catalog 当前还能提供结构化依赖信息：

- `requires_bins`
- `requires_env`
- `requires_os`
- `missing_bins`
- `missing_env`
- `os_mismatch`

但目前并没有独立的“API key 字段 schema”或“secret 表单 schema”；API key 仍然只是 `requires_env` 中的环境变量名。

## 5. 方案选型

### 5.1 方案 A：在现有技能中心上删改

做法：

- 沿用当前 `DesktopSkillsView.vue` 的大部分数据模型
- 只删除启用相关标签和按钮
- 把文案替换成 `已安装` 和 `Skill 商店`

优点：

- 改动表面较小

问题：

- 底层模型仍然是 `enabled + mismatch + catalog`
- UI 和数据概念很容易继续耦合，后续会越改越乱

### 5.2 方案 B：双来源聚合页

做法：

- `已安装` 直接来自 OpenClaw runtime
- `Skill 商店` 直接来自 `skill-home`
- Desktop 本地负责缓存、版本校验和静默刷新
- 页面只做“安装态聚合”，不再把启用态暴露给用户

优点：

- 与产品概念完全对齐
- 不需要等待 `soulstore-core` 新增商店代理接口
- 可以复用现有 runtime 已安装数据和 `skill-home` 的目录版本机制

问题：

- Desktop Electron 层需要新增一小段 `skill-home` 客户端与缓存逻辑

### 5.3 方案 C：先统一后端，再改前端

做法：

- 先让 `soulstore-core` 代理 `skill-home`
- Desktop 只吃一个新的统一接口

优点：

- 长期接口形态最整齐

问题：

- 这次范围会被明显放大
- 会把“页面重构”拖进“后端统一网关改造”

### 5.4 结论

采用 **方案 B：双来源聚合页**。

原因：

- 它最符合本次产品语义
- 改造边界清晰
- 可以优先完成用户可见价值
- 后续如果要补 Core 代理层，也不会推翻页面模型

## 6. 核心设计决策

### 6.1 页面只保留两个视图

技能中心只保留：

- `已安装`
- `Skill 商店`

前台彻底移除：

- `已启用`
- `未启用`
- `Mismatch`
- `检查并启用`
- 启用开关
- 启用弹窗

### 6.2 已安装的定义

只要 OpenClaw runtime 当前能读取到某个 skill，它就算已安装。

这意味着：

- 不再把 `enabled` 作为“是否安装”的判断依据
- 不再以 platform install 记录是否存在作为唯一安装标准
- “当前实例能用到它”比“平台是否纳管它”优先级更高

### 6.3 商店与已安装的匹配键

本阶段统一使用 `slug` 作为匹配键。

即：

- 商店列表中的某一项如果其 `slug` 已存在于 runtime skill 列表中，则标记 `已安装`
- 即使 runtime 中同 slug 对应多个本地路径，前台仍只展示一个 `已安装` 状态
- 多路径信息放到详情抽屉中显示

### 6.4 商店缓存策略

商店列表采用“缓存优先直出”：

- 只要本地有缓存，页面进入时立刻显示缓存
- 不等待目录版本校验，不阻塞 UI
- 后台静默请求 `catalog/version`
- 如果版本未变化，保留缓存
- 如果版本已变化，后台拉取新列表并静默替换
- 如果后台失败且本地已有缓存，则继续显示旧缓存，不提示
- 只有在本地完全没有缓存时，商店区域才显示 `loading`

### 6.5 详情是页面内抽屉，不是独立详情页

商店的 `查看详情` 使用右侧抽屉，而不是跳转新页面。

这样可以：

- 保持用户仍处在当前列表上下文中
- 更适合高密度列表的连续浏览
- 让“看详情”和“安装”之间切换成本更低

### 6.6 环境变量采用实例级加密存储

当 skill 依赖环境变量时，本阶段采用“实例级 Secret Env 保险箱”方案：

- 用户在 Desktop 中填写需要的环境变量值
- Core 接收后加密存储
- 前端只拿到变量名、是否已配置、是否缺失，不回显明文
- 实际部署或配置应用时，由 Core 解密并写入实例的 `runtime.env`
- 仍通过 Docker `env_file` 注入，不写入 `openclaw.json`

本阶段不做组织级共享 secret。

## 7. UI 设计

### 7.1 总体视觉方向

技能中心采用高信息密度、扁平化、低装饰的工作台风格。

界面原则：

- 优先使用紧凑列表，而不是大卡片堆叠
- 只保留一层主容器，不再面板套面板、卡片套卡片
- 少用阴影、大圆角、浅底色大块背景
- 通过排版、对齐和轻分隔线组织信息，而不是靠一层层边框线
- 把“必须做判断的信息”前置，把次级说明压缩到详情抽屉

### 7.2 页面结构

页面从上到下分为三层：

1. 紧凑工具栏
2. 技能列表主体
3. 右侧详情抽屉

页面不再保留当前那种左侧统计说明区和右侧列表区的双栏外壳，也不保留多块说明盒子。

### 7.3 工具栏

工具栏是一条紧凑的单行控制带，包含：

- 左侧：`已安装 / Skill 商店` 切换
- 中间：搜索框
- 右侧：分类、排序、刷新

规则：

- 工具栏高度控制在单行范围内
- 不单独再给每个控件一层视觉容器
- 搜索和筛选只作用于当前视图

### 7.4 列表布局

列表默认采用高密度行式布局，每行由三段组成：

- 左侧信息区
  - 显示名称、`namespace/name` 或 slug、单行简述
- 中间信息区
  - 显示版本、tags、最近更新时间、依赖状态
- 右侧操作区
  - 显示 `已安装` 标签
  - `安装`
  - `查看详情`

视觉规则：

- 行与行之间用细分隔线，不给每条技能外再套完整边框
- 行内控制留白，不使用大面积 padding
- 标签和按钮尺寸统一偏小，避免操作区抢占过多宽度

### 7.5 已安装视图

`已安装` 视图更偏“运行时清单”，每行应突出：

- 名称
- 本地路径或路径数量
- 来源范围，例如 bundled / workspace / managed
- 最近更新时间
- `查看详情`

它不显示“未安装时才有意义”的引导块，也不再出现启用态说明。

### 7.6 Skill 商店视图

商店视图更偏“选择与安装”，每行突出：

- 名称
- 作者或 namespace
- 描述
- 最新版本
- tags
- 依赖状态摘要
- `已安装`
- `安装`
- `查看详情`

### 7.7 详情抽屉

抽屉采用密集的分组布局，不做大段宣传式展示。

内容分为四组：

- 基本信息
  - 名称
  - `namespace/name`
  - 描述
  - 作者
  - tags
  - license
  - homepage
- 版本信息
  - 最新版本
  - 版本数量
  - 最近更新时间
  - 最近发布时间
  - 最新扫描状态
- 当前实例状态
  - 是否已安装
  - 本地路径或路径列表
  - 来源范围
  - 若已安装，显示发现来源和路径数量
- 依赖与兼容性
  - `requires_bins`
  - `requires_env`
  - `requires_os`
  - 当前实例缺少的二进制
  - 当前实例缺少的环境变量
  - 是否 OS 不兼容

### 7.8 环境变量交互

如果某个 skill 缺少环境变量，详情抽屉中显示紧凑的依赖配置区：

- 每个缺失变量显示变量名
- 状态为 `未配置`
- 提供 `设置` 或 `重新设置`
- 已有值时只显示 `已配置`
- 不回显原值
- 不支持“打开后看到旧值”

交互目标是让用户理解“缺了什么”和“去哪里补”，而不是把抽屉变成大配置表单页。

## 8. 数据架构

页面数据拆成三条独立状态流：

### 8.1 已安装流

来源：

- `desktopApi.cloud.listRuntimeSkills(instanceId)`

输出：

- 当前实例的 runtime skill 列表
- `installedSlugs`
- `installedBySlug`

### 8.2 商店流

来源：

- `GET /skill-home/api/v1/catalog/version`
- `GET /skill-home/api/v1/skills`

输出：

- 缓存中的商店列表
- 当前缓存版本
- 最近校验时间
- 后台刷新状态

### 8.3 详情流

来源：

- `GET /skill-home/api/v1/skills/:namespace/:name`
- 结合 runtime 已安装状态进行本地补充

输出：

- 商店详情信息
- 当前实例安装状态
- 当前实例依赖缺失状态

## 9. Skill Home 接入设计

### 9.1 访问方式

Desktop 在 Electron 层新增一个轻量 `skill-home` client。

默认以当前登录云端 `serverUrl` 为同源基地址，并按 `/skill-home` base path 拼接：

- `/skill-home/api/v1/catalog/version`
- `/skill-home/api/v1/skills`
- `/skill-home/api/v1/skills/:namespace/:name`

本阶段不要求 `soulstore-core` 代理这三个接口。

### 9.2 本地缓存

缓存建议至少存储：

- `serverUrl`
- `catalogVersion`
- `checkedAt`
- `skills`

缓存按 `serverUrl` 隔离，不同环境不能共用。

### 9.3 后台刷新流程

页面进入后：

1. 立即读取本地缓存
2. 如果有缓存，立即渲染
3. 后台请求 `catalog/version`
4. 如果版本一致，结束
5. 如果版本不一致，后台请求最新 `skills`
6. 拉取成功后写回缓存并静默更新页面
7. 拉取失败则保留旧缓存

## 10. 列表与详情字段设计

### 10.1 商店列表字段

商店列表每项建议统一使用以下字段：

- `id`
- `slug`
- `namespace`
- `name`
- `display_name`
- `description`
- `author`
- `tags`
- `license`
- `homepage`
- `latest_version`
- `updated_at`
- `installed`

其中 `installed` 为 Desktop 聚合字段，不直接来自 `skill-home`。

### 10.2 已安装列表字段

已安装列表每项建议统一使用以下字段：

- `slug`
- `displayName`
- `description`
- `paths[]`
- `scope`
- `sourceRoot`
- `updatedAt`
- `platformInstall`

这里 `paths[]` 是页面层聚合字段，用于应对同 slug 多路径。

### 10.3 详情字段

详情抽屉建议统一使用：

- `storeDetail`
- `installedState`
- `runtimePaths`
- `compatibility`
- `environmentRequirements`

这样可以把商店详情、实例状态、依赖状态分开，避免把所有数据塞进一个大对象。

## 11. 环境变量与安全设计

### 11.1 安全目标

- secret 不能在前端回显明文
- secret 不能写入 `openclaw.json`
- secret 不能进入日志、SSE 事件和普通配置回显
- 部署时仍然能自动注入 OpenClaw runtime

### 11.2 方案

采用“实例级加密 Secret Env 存储”：

- 存储粒度：实例级
- 存储方式：Core 侧加密存储
- 前端返回值：仅返回 `key / has_value / masked / source`
- 应用方式：写入 `runtime.env`
- 注入方式：通过 Docker `env_file`

### 11.3 不采用的方案

- 不直接复用当前 `manual_secret_env` 明文字典存储
- 不只存在 Desktop 本地 secrets 文件里
- 不在本阶段做组织级 secret 继承

### 11.4 用户可见行为

对于需要 `requires_env` 的 skill：

- 若环境变量未配置，详情抽屉中显示缺失列表
- 用户可以逐项填写
- 保存后仅显示“已配置”
- 用户可以清空某个变量
- 用户重新打开抽屉时不会看到旧值，只会看到状态

## 12. 错误处理

### 12.1 已安装视图

- runtime 列表加载失败时，`已安装` 视图显示错误空态和重试
- 不影响 `Skill 商店` 使用

### 12.2 商店视图

- 无缓存且首拉失败时，显示错误空态和重试
- 有缓存时后台刷新失败，不弹提示，继续显示旧缓存

### 12.3 详情抽屉

- 详情接口失败时，在抽屉内部展示错误态和重试
- 不影响外层列表继续使用

### 12.4 安装与配置

- 安装失败只影响当前项
- 环境变量保存失败只影响当前变量配置块
- 不把错误扩散成全局阻断

## 13. 测试策略

### 13.1 页面状态测试

- 技能中心只出现 `已安装` 和 `Skill 商店`
- 页面中不再出现 `已启用`、`未启用`、`Mismatch`、`检查并启用`

### 13.2 商店缓存测试

- 有缓存时首屏直接显示缓存
- 后台版本一致时不刷新
- 后台版本变化时静默替换列表
- 后台刷新失败时旧缓存保留
- 无缓存时首屏进入 loading

### 13.3 已安装聚合测试

- runtime 中同 slug 被正确识别为已安装
- 商店项正确显示 `已安装`
- 同 slug 多路径时详情可显示多路径

### 13.4 详情抽屉测试

- 商店详情字段正确展示
- 依赖信息正确展示
- 当前实例状态正确展示
- 环境变量缺失项正确展示

### 13.5 安全测试

- secret 不出现在配置回显里
- secret 不出现在日志中
- secret 仅进入 `runtime.env`
- 重新打开配置抽屉时不回显旧值

### 13.6 UI 回归测试

- 工具栏保持单行高密度布局
- 技能行式列表不回退到大卡片布局
- 详情抽屉承接二级信息，不让列表高度失控

## 14. 对现有代码结构的影响

本次设计预计需要重构或新增以下边界：

- `DesktopSkillsView.vue`
  - 从旧的 runtime-enabled 页面转成双来源聚合页
- Desktop 类型层
  - 新增商店列表、商店详情、缓存状态等类型
- Electron cloud manager
  - 新增 `skill-home` 公开读 client
  - 新增本地商店缓存
- Core
  - 如果本阶段把环境变量安全配置一并做进去，需要新增实例级加密 secret env 存储与注入链路

本次不要求：

- 先把 `skill-home` 商店接口统一代理到 Core
- 先改安装协议
- 先改 Skill Home 发布端 UI

## 15. 验收标准

- 技能中心只保留 `已安装` 和 `Skill 商店`
- OpenClaw runtime 能读取到的 skill 全部算作已安装
- 商店列表来自 `skill-home server`
- 有缓存时页面首屏直接显示商店缓存
- 商店后台版本校验与刷新不阻塞 UI、不弹提示
- 商店项能正确标记 `已安装`
- 详情抽屉能展示依赖、兼容性和实例状态
- 页面整体呈现高信息密度、低装饰、少边框的工作台风格
- 如果 skill 需要环境变量，用户可以安全配置，且前端不回显 secret 明文

## 16. 当前假设

为避免这次设计被额外范围阻塞，本方案明确采用以下假设：

- `requires_env` 的配置粒度按“实例”处理，不按组织共享
- 商店直连 `skill-home`，不依赖 Core 代理
- 商店与已安装的安装态匹配键先统一为 `slug`

如果后续产品需要组织级凭据继承、跨实例共享 secret 或多环境 skill-home 切换，可以在这版页面模型之上继续扩展，而不需要推翻本次信息架构。

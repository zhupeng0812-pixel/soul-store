---
id: openclaw-006-supplement-summarize
title: OpenClaw Summarize CLI And Bundled Skill Supplement Plan V1
type: plan
status: draft
track: openclaw
owner: codex
created: 2026-03-24
updated: 2026-03-24
related_docs:
  - docs/requirements/openclaw/openclaw-006-web-search-and-browser-worker-requirement.md
  - docs/plans/openclaw/openclaw-006-web-search-and-browser-worker-plan-v1.md
  - docs/requirements/desktop/desktop-010-runtime-skills-center-requirement.md
  - soulstore-core/app/services/deploy_service.py
  - soulstore-core/app/api/openclaw_files.py
  - soulstore-core/tests/test_openclaw_runtime_skills.py
module: runtime-chat-and-skills
mainline_stage: runtime
---

# OpenClaw `summarize` CLI 与 Bundled Skill 补充实现与测试计划 V1

## 一、目标

把 `summarize` 分两阶段落地：

1. 第一阶段：OpenClaw 容器内默认具备可调用的 `summarize` CLI
2. 第二阶段：OpenClaw 容器内默认具备 bundled `summarize` skill，且默认启用

本计划最终要解决的不是“平台里有一条 summarize skill 记录”，而是下面三件事同时成立：

1. 容器镜像里真实存在 `/app/skills/summarize`
2. 新实例生成的 `openclaw.json` 默认启用 `skills.entries.summarize.enabled = true`
3. 运行时技能接口与测试能验证这个 skill 真的存在且已启用

## 二、当前问题

当前系统里，技能有三套相互独立但必须对齐的表达：

1. 平台元数据：`skills` / `instance_skills`
2. 运行时目录：`/app/skills`
3. 启用状态：`openclaw.json -> skills.entries`

围绕 `summarize`，当前缺口是：

1. 容器内没有默认可依赖的 `summarize` CLI
2. 容器内没有默认 bundled `summarize` skill 目录
3. 没有一条默认启用 `summarize` 的生成配置逻辑
4. 没有自动化测试确保“CLI / 数据库记录 / 容器目录”保持一致

因此，如果只安装 CLI、只新增数据库 seed、或只修改 `skills.entries`，都不算最终完成。

## 三、方案结论

本次采用以下固定方案：

1. 第一阶段先把 `summarize` CLI 烘焙进默认运行时镜像，确保容器内命令可直接调用
2. 第二阶段再把 `summarize` 做成 bundled skill，固定落到 `/app/skills/summarize`
3. 第二阶段新实例默认启用 `summarize`
4. 管理员仍可在后续关闭 `summarize`，但默认值必须是开启
5. 测试以运行时事实为准：
   - CLI 阶段以容器内命令可用为准
   - Skill 阶段以 `/app/skills` 发现结果优先于平台元数据

## 四、架构设计

### 4.1 两阶段交付边界

本计划明确分成两个阶段：

#### 阶段 A：默认 CLI

目标：

1. 容器镜像内可直接调用 `summarize`
2. Agent 或脚本可通过命令行使用它
3. 先不要求 Runtime Skills Center 能看到它

#### 阶段 B：默认 bundled skill

目标：

1. `summarize` 真实存在于 `/app/skills/summarize`
2. 新实例默认启用
3. Runtime Skills Center 可见且状态正确

### 4.2 技能来源分层

本计划显式承认三种来源：

1. `bundled`
   - 由镜像内 `/app/skills` 提供
2. `managed`
   - 由平台安装并同步到 workspace
3. `workspace`
   - 用户或实例本地工作区技能

`summarize` 在本计划中被定义为：

1. 来源：`bundled`
2. 默认状态：`enabled`
3. 安装方式：随镜像提供，不走 release 安装流程

### 4.3 默认启用策略

默认启用不能依赖 `instance_skills`，因为 `instance_skills` 当前主要服务于“平台安装 skill”路径。

因此 `summarize` 默认启用应走配置生成逻辑：

1. 当实例没有显式禁用 `summarize` 时
2. `generate_openclaw_config()` 自动写入：
   - `skills.entries.summarize.enabled = true`

必要时允许未来扩展一个 `provision.openclaw_settings.default_skills.summarize_enabled` 开关，但 P0 不要求先做 UI。

### 4.4 平台元数据同步

即使 `summarize` 是 bundled skill，平台仍应有对应 built-in 元数据记录，原因是：

1. 技能中心需要展示说明和分类
2. 运行时 mismatch 检测需要知道“平台期望存在什么”
3. 后续如果要做默认能力集治理，不能完全绕开 `skills` 表

因此本计划要求：

1. 新增 `summarize` built-in skill seed
2. 但不强制写入 `instance_skills`

## 五、实现拆分

### 阶段 1：默认 `summarize` CLI

目标：

1. 先把容器内命令可用性补上

建议修改文件：

1. `docker/openclaw/browser/Dockerfile`
2. 需要时：
   - `docker/openclaw/devtools/Dockerfile`
   - 镜像构建说明文档

实现要求：

1. 在默认目标运行时镜像中安装 `summarize` CLI 及其依赖
2. 容器启动后 `summarize --help` 或等价探针可正常执行
3. 不依赖容器启动时再动态安装

验证结果：

1. 运行镜像 smoke test 时可直接执行 `summarize`

### 阶段 2：定义 bundled summarize skill 目录结构

目标：

1. 在 CLI 已可用的前提下，再确定容器内 skill 的真实文件形态

建议新增目录：

1. `openclaw-runtime-skills/summarize/SKILL.md`
2. 需要时补充：
   - `openclaw-runtime-skills/summarize/assets/`
   - `openclaw-runtime-skills/summarize/templates/`

最低要求：

1. skill 目录名固定为 `summarize`
2. skill 文档要能表达其用途是“对给定文本、搜索结果或页面提取结果做总结”
3. skill 内容不能假设额外 CLI 存在

验证结果：

1. 构建产物应能把该目录复制到 `/app/skills/summarize`

### 阶段 3：运行时镜像集成

目标：

1. 把 bundled `summarize` 真正带进运行时镜像

建议修改文件：

1. OpenClaw 运行时镜像 Dockerfile 或扩展镜像 Dockerfile
2. 相关镜像构建脚本或构建上下文目录

实现要求：

1. 镜像构建时复制 `summarize` 到 `/app/skills/summarize`
2. 不依赖容器启动时再动态下载
3. 不依赖首次运行时 `npm install` 或其它临时安装动作

验证结果：

1. 启动后的容器中执行 `ls /app/skills` 可见 `summarize`

### 阶段 4：平台 built-in skill 元数据补齐

目标：

1. 让平台认得 `summarize`

建议新增文件：

1. `soulstore-core/alembic/versions/030_openclaw_summarize_bundled_skill.py`

实现要求：

1. 向 `skills` 表插入 built-in `summarize`
2. 分类、描述、tags 与 `bundled summary` 语义保持一致
3. 不强制要求写入 `instance_skills`

验证结果：

1. 新迁移后平台技能目录存在 `summarize`

### 阶段 5：默认启用配置生成

目标：

1. 新实例默认启用 `summarize`

建议修改文件：

1. `soulstore-core/app/services/deploy_service.py`
2. 需要时：
   - `soulstore-core/app/services/openclaw_config_service.py`
   - `soulstore-core/app/services/openclaw_service.py`

实现要求：

1. `generate_openclaw_config()` 在无显式禁用的情况下默认写入：
   - `config["skills"]["entries"]["summarize"] = {"enabled": true}`
2. 若实例已有 `skills.entries`，则与既有 enabled skill 合并，而不是覆盖
3. 若管理员后续显式关闭 `summarize`，配置生成必须尊重关闭状态

验证结果：

1. 新实例部署时生成的 `openclaw.json` 默认启用 `summarize`

### 阶段 6：运行时技能接口与 UI 语义校验

目标：

1. 确保技能中心看到的状态与运行时事实一致

建议修改文件：

1. `soulstore-core/tests/test_openclaw_runtime_skills.py`
2. 需要时补充：
   - `soulstore-core/app/api/openclaw_files.py` 相关测试

实现要求：

1. 当 `/app/skills/summarize` 存在且 `openclaw.json` 已启用时，运行时技能接口必须返回：
   - `slug = summarize`
   - `scope = bundled`
   - `enabled = true`
2. 当平台有 built-in 记录但容器缺失目录时，接口应能明确识别为 mismatch
3. 当容器目录存在但实例被显式关闭时，接口应显示 `enabled = false`

验证结果：

1. Runtime Skills Center 对 summarize 的展示可解释

## 六、测试计划

### 6.1 CLI 阶段测试

新增或修改以下测试：

1. 目标运行时镜像 Dockerfile 安装了 `summarize` CLI
2. 构建后的镜像里执行 `summarize --help` 成功
3. 如果默认镜像策略使用 `openclaw-runtime-browser`，则对应镜像 smoke test 必须覆盖 `summarize`

建议测试文件：

1. `soulstore-core/tests/test_openclaw_runtime_images.py`
2. 需要时补充镜像 smoke 脚本测试

### 6.2 Skill 阶段单元测试

新增或修改以下测试：

1. `generate_openclaw_config()` 默认启用 `summarize`
2. 已有 enabled skills 时，`summarize` 不应被覆盖掉其它配置
3. 显式关闭 `summarize` 时，默认启用逻辑不应强行改回 `true`

建议测试文件：

1. `soulstore-core/tests/test_openclaw_deploy_baseline.py`
2. 如有必要新增：
   - `soulstore-core/tests/test_openclaw_summarize_skill.py`

### 6.3 运行时技能接口测试

新增或修改以下测试：

1. `/app/skills` 中存在 `summarize` 且配置启用时，`runtime-skills` 返回 bundled + enabled
2. 平台 built-in skill 存在但 `/app/skills/summarize` 缺失时，返回 mismatch
3. `/app/skills/summarize` 存在但配置禁用时，返回 bundled + disabled

建议测试文件：

1. `soulstore-core/tests/test_openclaw_runtime_skills.py`

### 6.4 镜像与部署验证

新增一组 smoke 验证要求：

1. 阶段 1：构建后的运行时镜像可执行 `summarize --help`
2. 阶段 2：构建后的运行时镜像包含 `/app/skills/summarize`
3. 阶段 2：新实例部署后的容器里 `ls /app/skills` 能看到 `summarize`
4. 阶段 2：新实例的 `openclaw.json` 启用了 `skills.entries.summarize.enabled = true`

建议验证方式：

1. 本地镜像 smoke test
2. ECS 部署后容器内检查

### 6.5 回归验证

必须确保以下能力不被破坏：

1. 现有 `web-browse`、`web-search`、`browser-automation` 的运行时发现逻辑不变
2. 旧实例在未重部署前不会因为平台多了一条 `summarize` 元数据就被错误标成已安装
3. Runtime Skills Center 仍然以 `/app/skills` 为主数据源

## 七、建议测试命令

1. `cd soulstore-core && pytest tests/test_openclaw_runtime_images.py -q`
2. `cd soulstore-core && pytest tests/test_openclaw_deploy_baseline.py -q`
3. `cd soulstore-core && pytest tests/test_openclaw_runtime_skills.py -q`
4. 如新增专用测试：`cd soulstore-core && pytest tests/test_openclaw_summarize_skill.py -q`
5. 镜像 smoke test：

```bash
docker run --rm <openclaw-runtime-image> sh -lc 'summarize --help'
docker run --rm <openclaw-runtime-image> sh -lc 'test -d /app/skills/summarize && ls /app/skills'
```

## 八、风险与取舍

### 8.1 只加 CLI 不够

如果只做第一阶段 CLI，而不继续补 bundled skill，会出现：

1. 容器里命令可执行
2. 但 Runtime Skills Center 看不到
3. Agent 的 skill 语义仍然不完整

因此 CLI 阶段只能算过渡闭环，不是最终闭环。

### 8.2 只加数据库 seed 不够

如果只做平台 built-in seed，而不把目录打进镜像，会出现：

1. 技能中心里看得到
2. 容器里实际没有
3. runtime-skills 出现 mismatch

这不是完成态。

### 8.3 只在 `openclaw.json` 默认启用也不够

如果只写 `skills.entries.summarize.enabled = true`，但容器里没有 skill 目录，运行时依然不能真正使用。

### 8.4 两阶段的收益不同

1. CLI 阶段解决“先能用”
2. Skill 阶段解决“默认可治理、可发现、可启用”

## 九、交付物

本轮完成后应至少产出：

1. 阶段 1：默认可用的 `summarize` CLI
2. 阶段 2：一套 bundled `summarize` skill 目录
3. 运行时镜像集成变更
4. built-in `summarize` skill 元数据迁移
5. 默认启用 `summarize` 的配置生成逻辑
6. 运行时技能接口测试与部署 smoke test

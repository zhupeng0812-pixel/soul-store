# OpenClaw 办公网默认镜像 Runtime Skill 白名单设计

## 1. 背景

当前 OpenClaw 运行镜像默认继承上游 `ghcr.io/openclaw/openclaw:latest` 中的整套 `/app/skills`。  
本仓库本地的 [openclaw-runtime-skills](/mnt/d/code/soul-store/openclaw-runtime-skills) 只是覆盖层，目前仅包含 `summarize`。

这意味着默认镜像里会天然带上一批并不适合当前办公场景的 skill：

- macOS / Apple 生态 skill
- 海外服务依赖强、在中国大陆办公网络下不稳定或不可用的 skill
- 家庭设备、多媒体、个人生活场景 skill
- 非办公默认场景 skill

结果是：

- 默认镜像能力集合过大，心智复杂
- 技能中心会暴露大量对当前办公用户无意义的 skill
- 镜像默认行为依赖上游内容，难以控制和审计

因此需要把默认镜像收敛成“办公极简 skill 集”，其余 skill 统一改为按需安装。

## 2. 目标

- 三种 OpenClaw 运行镜像 `base / devtools / browser` 使用统一的 runtime skill 白名单
- 默认镜像仅保留适合研发办公场景的基础 skill
- `summarize` 继续保留
- `skill-creator` 进入默认白名单
- 镜像最终 skill 集合应由本仓库显式控制，而不是隐式继承上游整包

## 3. 非目标

- 本轮不改 OpenClaw runtime 的 skill 发现机制
- 不改 `bundled` skill 的配置存储方式
- 不改 `metaso` 插件安装链路
- 不改 Desktop 技能中心的交互
- 不在本轮同时设计“办公版 / 全量版”多 profile 镜像体系

## 4. 方案选型

### 4.1 方案 A：白名单重建

做法：

- 基于上游 `ghcr.io/openclaw/openclaw:latest`
- 在 Docker build 阶段从上游 `/app/skills` 中提取白名单 skill
- 清空 `/app/skills`
- 仅回填白名单 skill
- 最后再覆盖本地 `openclaw-runtime-skills`

优点：

- 最终镜像内容完全可控
- 白名单集合清晰、可审计
- 上游新增无关 skill 时不会自动混入默认镜像

问题：

- Dockerfile 需要新增一段白名单重建逻辑

### 4.2 方案 B：黑名单删除

做法：

- 保留上游整套 `/app/skills`
- 在 Dockerfile 中逐个删除不需要的 skill

优点：

- 短期改动少

问题：

- 对上游目录变更敏感
- 很难快速判断“最终到底保留了什么”
- 维护成本会随上游变化持续上升

### 4.3 方案 C：多 profile 镜像

做法：

- 引入“办公版 / 全量版”等镜像 profile

优点：

- 长期灵活

问题：

- 当前目标只是精简默认镜像，这个方案明显过重

### 4.4 结论

采用 **方案 A：白名单重建**。

原因：

- 它最符合“默认镜像能力必须可控”的目标
- 它能彻底切断上游整包 skill 对默认行为的隐式影响
- 它后续最容易继续维护

## 5. 默认白名单

本轮默认保留以下 `8` 个 runtime skill：

- `coding-agent`
- `github`
- `gh-issues`
- `healthcheck`
- `session-logs`
- `skill-creator`
- `summarize`
- `tmux`

说明：

- `summarize` 继续保留，并继续由本仓库本地 overlay 兜底
- `skill-creator` 视为办公环境中的高频生产力 skill，进入默认白名单
- 其余 skill 统一从默认镜像中移除，改为按需安装

## 6. 实现设计

### 6.1 Dockerfile 白名单重建流程

三个镜像统一采用相同的 skill 处理流程：

- [docker/openclaw/base/Dockerfile](/mnt/d/code/soul-store/docker/openclaw/base/Dockerfile)
- [docker/openclaw/devtools/Dockerfile](/mnt/d/code/soul-store/docker/openclaw/devtools/Dockerfile)
- [docker/openclaw/browser/Dockerfile](/mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile)

建议流程：

1. 从上游镜像原始 `/app/skills` 中，把白名单 skill 复制到临时目录，例如 `/tmp/office-runtime-skills`
2. 显式删除 `/app/skills` 原有内容
3. 重建 `/app/skills`
4. 将临时目录中的白名单 skill 回填到 `/app/skills`
5. 再执行：
   - `COPY --chown=node:node openclaw-runtime-skills/ /app/skills/`
   - `COPY --chown=node:node docker/openclaw/plugins/metaso/ /app/plugins/metaso/`

这样可以保证：

- 上游镜像中只对白名单 skill 进行继承
- `summarize` 仍然由本仓库自己的版本覆盖
- `metaso` 插件链路不受影响

### 6.2 本地 overlay 的角色

本仓库 [openclaw-runtime-skills](/mnt/d/code/soul-store/openclaw-runtime-skills) 不扩展为“完整 skill 仓库”，继续只承载我们自己需要覆盖或新增的 skill。

本轮中：

- `summarize` 继续留在本地 overlay
- 其他白名单 skill 仍来自上游镜像原始内容

这样可以避免本轮范围膨胀到“把所有默认白名单 skill 都复制进仓库维护”。

### 6.3 Core 兼容性

Core 当前默认会补一条 `summarize` bundled 配置：

- [deploy_service.py](/mnt/d/code/soul-store/soulstore-core/app/services/deploy_service.py)

本轮不会改这条逻辑，因为：

- `summarize` 仍在白名单中
- 默认 bundled skill 配置不会出现悬空引用

### 6.4 Browser 镜像特殊项

[docker/openclaw/browser/Dockerfile](/mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile) 当前额外安装了 `@steipete/summarize` CLI。

本轮不改这部分，因为：

- `summarize` 仍保留
- browser 镜像的 summarize 相关行为不应在本轮被破坏

## 7. Smoke 与验收设计

### 7.1 正向校验

三个 smoke 脚本继续保留这些正向断言：

- `summarize` skill 目录存在
- `summarize/_meta.json` 存在
- `summarize/SKILL.md` 为预期内容
- `metaso` 插件目录存在
- `openclaw plugins list --json` 中包含 `metaso`

### 7.2 负向校验

每个 smoke 脚本新增 1 到 2 个代表性负向断言，确保无关 skill 不再存在，例如：

- `/app/skills/apple-notes` 不存在
- `/app/skills/spotify-player` 不存在

选择这两个的原因是：

- `apple-notes` 代表明显不适合 Ubuntu 办公网的 Apple 生态 skill
- `spotify-player` 代表明显不适合当前办公默认镜像的个人娱乐 skill

### 7.3 最终验收

实现后需要完成：

1. 分别 build `base / devtools / browser`
2. 跑各自 smoke
3. 在容器内执行 `ls /app/skills`
4. 确认只剩白名单 skill
5. 至少抽一个镜像执行 `openclaw plugins list --json`，确认 `metaso` 仍正常可用

## 8. 风险与回滚

### 8.1 风险

- 上游某个白名单 skill 的目录名与当前假设不一致
- 某些运行时能力可能隐式依赖了被移除的 skill
- 若未来上游调整默认内置 skill 结构，白名单复制路径需要同步跟进

### 8.2 风险控制

- smoke 增加负向断言，避免“看似精简，实际仍残留”
- 最终用容器内 `ls /app/skills` 直接确认白名单结果
- 默认先不改 Core 逻辑，降低联动面

### 8.3 回滚

如果精简后发现关键能力缺失，可快速回滚到“直接 overlay summarize + 继承上游整包”的旧 Dockerfile 版本。

## 9. 后续演进

若这版办公极简镜像验证稳定，后续可以继续考虑：

- 增加“办公版 / 全量版”双 profile 镜像
- 将白名单 skill 的来源进一步收敛到仓库本地可审计目录
- 在 Desktop 技能中心中明确区分“默认内置”与“按需安装”

本轮的核心结论是：

**默认办公镜像应只提供受控、精简、可审计的 runtime skill 白名单，而不是继续继承上游整包 skill 集。**

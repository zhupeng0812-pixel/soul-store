# ISS-013：OpenClaw 重部署导致 Soul 核心文件被重置

> 状态：**已修复（本地，未发布）**
> 发现日期：2026-03-20
> 修复日期：2026-03-20
> 影响范围：绑定 Soul 的 OpenClaw 实例重部署、soul-agent sidecar 重启
> 关联模块：`deploy_service.py`、`sync_engine.py`、`openclaw.py`

---

## 一、问题描述

线上反馈显示：某些 OpenClaw 实例在“重新部署”后，workspace 中的 Soul 核心文件会被重置回 Core 中的旧内容。

典型表现：

1. 用户或运行时 Agent 在实例 workspace 内修改了 `IDENTITY.md`
2. 例如把“名字”从模板默认值改成了自定义名称
3. 触发实例重新部署后
4. `IDENTITY.md` 被恢复成 Core 中原始版本

该问题不只影响 `IDENTITY.md`。凡是通过 Soul 字段映射写入 workspace 的核心文件，都存在同类风险：

1. `SOUL.md`
2. `IDENTITY.md`
3. `USER.md`
4. `AGENTS.md`
5. `BOOTSTRAP.md`
6. `TOOLS.md`
7. `HEARTBEAT.md`
8. `MEMORY.md`

---

## 二、复现条件

满足以下条件时可稳定复现：

1. OpenClaw 实例已绑定某个 Soul
2. 实例 workspace 中已有本地修改过的核心文件
3. 这些修改尚未以 Core 当前版本为准写回
4. 触发以下任一动作：
   - 实例重新部署
   - soul-agent sidecar 被 `force-recreate`
   - sidecar 容器异常退出后重启
   - 宿主机或 Docker 服务重启导致 sidecar 重启

---

## 三、根因分析

这次问题不是单点 bug，而是两条“重写 workspace”链路叠加造成的。

### 3.1 部署阶段会再次注入 Soul 文件

`deploy_instance()` 在部署过程中会调用 `_inject_soul_to_workspace()`，把 Core 中的 Soul 内容写到实例 workspace。

旧逻辑的问题是：

1. 每次部署都会执行
2. 使用覆盖写入语义
3. 不判断目标文件是否已存在
4. 不区分“首次初始化”和“运行时已有本地定制”

因此只要部署发生，workspace 中已有的 `IDENTITY.md` 等文件就会被 Core 快照直接覆盖。

### 3.2 sidecar 启动时会立即触发一次 `pull_soul()`

OpenClaw compose 中的 `soul-agent` sidecar 使用 `serve --soul-id ...` 启动。

`serve()` 的旧行为是：

1. 进程启动后立刻执行一次 initial pull
2. `pull_soul()` 获取远端 Soul 快照
3. 将整份 Soul 内容重新导出到 workspace
4. 即使 remote version 没变，也会整包落盘

这意味着：即便部署阶段不覆盖，只要 redeploy 导致 sidecar 重建，initial pull 仍会把本地核心文件刷回 Core 版本。

### 3.3 两条链路叠加后，redeploy 几乎必然触发重置

完整链路如下：

1. `deploy_instance()` 重建 `soul-agent` sidecar
2. 部署流程注入 Soul 文件到 workspace
3. `docker compose up -d --force-recreate` 启动 sidecar
4. `serve()` 启动即调用 `pull_soul()`
5. 本地运行时定制内容被 Core 快照覆盖

因此“重新部署导致 Soul 核心文件被重置”是架构路径上的必然结果，而不是偶发同步时序问题。

---

## 四、修复方案

本次修复同时封住两条覆盖路径。

### 4.1 部署注入改为“只补缺失，不覆盖已有文件”

`soulstore-core/app/services/deploy_service.py`

变更点：

1. `_inject_soul_to_workspace()` 新增 `overwrite_existing` 参数
2. 默认仍保留覆盖能力，供显式全量同步场景使用
3. `deploy_instance()` 调用时改为 `overwrite_existing=False`
4. 部署阶段只负责首装/补缺文件，不再覆盖已有 workspace 文件

这样首次部署仍能初始化 Soul 文件，但 redeploy 不会把运行时已有内容强制刷回。

### 4.2 `pull_soul()` 改为按字段合并

`soul-agent/soul_agent/sync/sync_engine.py`

变更点：

1. 在 pull 前同时读取：
   - Core 当前快照
   - 本地 cache 中的上一版快照
   - workspace 当前文件内容
2. 针对每个 Soul 字段分别判断：
   - 远端是否变化
   - 本地是否相对 cache 发生变化
   - 文件是否缺失
3. 仅在以下情况下回写单个字段：
   - 远端有变化，且本地未改过
   - 或本地文件缺失，需要补齐
4. 如果本地相对 cache 已改过，则保留本地版本，不在 pull 时强制覆盖

这样即便 sidecar 重启，initial pull 也不会再无脑把 `IDENTITY.md` 之类的本地定制文件重置掉。

### 4.3 Adapter 补充字段级导出能力

`soul-agent/soul_agent/adapter/base.py`
`soul-agent/soul_agent/adapter/openclaw.py`

变更点：

1. 为 adapter 增加字段级导出接口
2. 为 OpenClaw adapter 增加 `file_path_for_field()` 与 `export_soul_fields()`
3. 支撑 `pull_soul()` 做字段粒度的选择性回写

---

## 五、修改文件

本次本地改动涉及：

1. `soulstore-core/app/services/deploy_service.py`
2. `soul-agent/soul_agent/sync/sync_engine.py`
3. `soul-agent/soul_agent/adapter/base.py`
4. `soul-agent/soul_agent/adapter/openclaw.py`
5. `soul-agent/tests/test_sync_engine.py`
6. `soulstore-core/tests/test_deploy_service_workspace_injection.py`
7. `soulstore-core/tests/test_deploy_service_recreate.py`

---

## 六、验证结果

本次已在本地完成单元与相邻回归验证，**未对线上实例执行发布或重部署**。

### 6.1 soul-agent 侧验证

新增并通过以下场景：

1. 无 cache、但本地文件已存在时，pull 不覆盖本地定制
2. 远端版本未变化时，pull 不覆盖本地定制
3. 远端仅部分字段变化时，只更新未被本地改动的字段
4. 本地未改动时，远端字段更新可正常落盘

### 6.2 deploy 侧验证

新增并通过以下场景：

1. `overwrite_existing=False` 时，注入命令带存在性判断
2. 默认模式仍保留覆盖能力
3. 相邻部署测试仍通过，未破坏现有 compose/recreate 逻辑

### 6.3 本地执行的测试

1. `pytest soul-agent/tests/test_adapter.py soul-agent/tests/test_sync_engine.py`
2. `pytest tests/test_deploy_service_recreate.py tests/test_deploy_service_workspace_injection.py`

---

## 七、上线建议

### 7.1 发布后优先验证 redeploy 场景

建议在测试或灰度环境验证以下操作链：

1. 修改实例内 `IDENTITY.md`
2. 执行 redeploy
3. 确认文件内容不被重置
4. 再重启 sidecar，确认 initial pull 也不覆盖

### 7.2 后续补齐“反向同步策略”的字段粒度语义

当前这次修复解决的是“redeploy / restart 不该把本地文件重置”。

但从策略一致性看，后续仍建议补齐：

1. `push_soul()` 为单字段变更携带 `field`
2. 让 `IDENTITY.md` / `SOUL.md` 真正走 `confirm`
3. 让 `AGENTS.md` / `TOOLS.md` 等真正走 `never`

否则 reverse-sync 策略虽然存在于 Core，但运行时写回链路仍不够精细。

### 7.3 建议增加一条“完整 redeploy 集成测试”

当前覆盖了：

1. deploy 注入行为
2. pull 合并行为

但还缺少一条端到端集成测试，完整覆盖：

1. 部署
2. 本地修改 `IDENTITY.md`
3. redeploy
4. sidecar 启动
5. 文件内容保持不变

这条测试能直接防止同类回归再次进入主干。

---

## 八、结论

这次问题的本质不是“某个文件写错了”，而是：

1. 部署链路把 Core 视为唯一真源，重复覆盖 workspace
2. sidecar 启动时又做了一次整包 pull
3. 运行时本地定制没有被当作需要保护的状态

本次修复后：

1. 部署阶段只补缺失文件
2. sidecar pull 改为字段级合并
3. redeploy / restart 不再默认重置 Soul 核心文件

这为后续真正完善 Core ↔ workspace 的双向同步策略打下了基础。

---

*Issue 记录时间：2026-03-20*

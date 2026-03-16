# 进度记录（progress）

## 1. 看板
- TODO：无
- DOING：无
- DONE：Step 1 后端 channels 契约与 manual guard；Step 2 Desktop bridge 与 DTO 映射；Step 3 渲染层渠道配置 UI 接入；Step 4 验证与文档收尾
- BLOCKED：`npm run build` 的 `vite build` 阶段受本机缺失 Rollup 可选依赖 `@rollup/rollup-linux-x64-gnu` 影响，已确认不是本次代码逻辑错误

## 2. 执行日志

### Step 1
- 开始时间：2026-03-14 19:02
- 改动前说明：
  - 本步目标：给后端 `/channels` 接口补 `config_mode`，并在 `manual` 模式下对结构化渠道写入返回 `409`。
  - 预计修改文件：`soulstore-core/app/schemas/shell.py`、`soulstore-core/app/api/shells.py`、`soulstore-core/tests/test_openclaw_deploy_baseline.py`，必要时补一个更聚焦的测试文件。
  - 明确不修改边界：不改数据库，不改 `openclaw.json` 手工编辑链路，不碰 Desktop 代码。
  - 风险与回滚点：主要风险是现有 `/channels` 成功链路回归；若有问题可回退 schema/API 改动并移除新增测试。
- 改动后结果：
  - `GET /api/v1/shells/openclaw/{id}/channels` 新增返回 `config_mode`。
  - `PUT /api/v1/shells/openclaw/{id}/channels` 在 `manual` 模式下返回 `409`，阻断结构化渠道保存造成的“保存成功但不生效”误导。
  - 新增 API 回归测试，覆盖 `config_mode` 暴露与 `manual` 模式无副作用拒绝。
- 验证：
  - `uv run pytest -s tests/test_openclaw_deploy_baseline.py::test_get_openclaw_channel_settings_returns_config_mode tests/test_openclaw_deploy_baseline.py::test_update_openclaw_channel_settings_rejects_manual_mode_without_side_effects tests/test_openclaw_deploy_baseline.py::test_update_openclaw_json_config_returns_runtime_apply_fields`
- 状态：DONE

### Step 2
- 开始时间：2026-03-14 19:08
- 改动前说明：
  - 本步目标：补齐 Desktop `cloud` 侧的 channel DTO、renderer API、preload IPC、main handler 与 cloud-manager 调用链。
  - 预计修改文件：`soul-desktop/src/desktop/types.ts`、`soul-desktop/src/desktop/api/desktop.ts`、`soul-desktop/electron/preload.mjs`、`soul-desktop/electron/main.mjs`、`soul-desktop/electron/cloud-manager.mjs`、`soul-desktop/src/desktop/utils/remote-channel.mjs`。
  - 明确不修改边界：不引入 Desktop 全局设置，不做 raw `openclaw.json` 原生编辑器，只做实例级 channel 能力接线。
- 改动后结果：
  - Desktop 新增 `getRemoteChannelSettings(instanceId)` / `updateRemoteChannelSettings(instanceId, payload)`。
  - 新增 `remote-channel` 工具模块与 `.d.ts`，统一默认值、列表文本转换、Web 深链构造与响应归一化。
  - Electron 主进程与 renderer 间新增 `desktop:cloud:get-channel-settings` / `desktop:cloud:update-channel-settings` IPC。
- 状态：DONE

### Step 3
- 开始时间：2026-03-14 19:14
- 改动前说明：
  - 本步目标：在远程实例编辑弹窗中加入“渠道配置” tab，显示 `manual` 模式 warning，并提供跳转 Web 端渠道页 / openclaw.json 的逃生口。
  - 预计修改文件：`soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue`、`soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue`、`soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceRuntimeView.vue`。
  - 明确不修改边界：不改现有基础配置提交流程，不新增独立页面路由。
- 改动后结果：
  - 远程实例编辑 modal 升级为“基础配置 / 渠道配置”双 tab。
  - 新增 `DesktopRemoteChannelConfigPanel.vue`，覆盖 Feishu / Discord / Dingtalk 常用字段配置、同步结果提示、Web 文档/控制台跳转。
  - 渠道页 UI 改为“下拉选择单渠道后显示对应配置”，默认展示钉钉，避免三个渠道配置同时堆叠。
  - 渠道页进一步改为高密度布局：顶部工具条集中放置渠道选择、启用开关、模式/同步状态、跳转入口与保存动作，表单区使用紧凑网格，减少滚动和视觉分散。
  - `manual` 模式下表单禁用并展示明确 warning，引导用户改走 Web `openclaw.json`。
  - 渠道保存后通过 `refreshed` 事件刷新列表页与运行时页的远程实例摘要，而不是直接关闭 modal。
- 状态：DONE

### Step 4
- 开始时间：2026-03-14 19:22
- 改动前说明：
  - 本步目标：跑 Desktop 与后端的针对性验证，并记录无法在当前环境完成的构建项。
  - 预计验证：后端 pytest、Desktop Node test、`vue-tsc -b`、`npm run build`。
- 改动后结果：
  - Desktop 新增测试 `soul-desktop/tests/remote-channel.test.mjs`，覆盖工具函数与 modal 源码接入断言。
  - 渠道页改为高密度布局后，源码断言测试已同步更新，覆盖默认钉钉、单渠道切换与顶部紧凑工具条的关键结构。
  - `vue-tsc -b` 通过，说明新增类型、Vue 组件与 bridge 方法可通过 TS 检查。
  - `npm run build` 在 `vite build` 阶段失败，原因是本机缺失 Rollup 可选依赖 `@rollup/rollup-linux-x64-gnu`；这属于环境依赖问题，不是本次代码逻辑错误。
- 验证：
  - `node --test tests/remote-channel.test.mjs`
  - `npx vue-tsc -b`
  - `npm run build`（失败原因已记录）
- 状态：DONE

### 后续 UI 设计补充
- 开始时间：2026-03-14 19:54
- 改动前说明：
  - 本步目标：基于当前已实现的渠道配置页，补一份专门的 UI 重构设计文档，解决布局结构和信息组织问题。
  - 预计修改文件：`docs/plans/desktop/desktop-005-openclaw-channel-config-ui-redesign-design-v1.md`、当前 `progress.md`。
  - 明确不修改边界：不改现有代码实现，不改接口，不调整已有需求与详细设计主文档。
  - 风险与回滚点：无业务风险；如设计方向后续被否决，可直接删除新增设计文档。
- 改动后结果：
  - 新增《渠道配置 UI 重构设计》文档，明确双栏布局、实例级状态条、渠道显式导航、分组表单和底部 sticky footer 的方案。
  - 文档同时定义了 `manual/generated` 状态表达、字段分组策略、响应式规则和分阶段实施建议。
  - 记录到 specflow 进度，作为后续 UI 重构的直接输入。
- 验证：
  - 文档自检，未执行代码或测试命令
- 状态：DONE

### 后续 UI 设计补充 V2
- 开始时间：2026-03-14 20:02
- 改动前说明：
  - 本步目标：在用户否定 V1 方案后，重新输出一版支持渠道扩展、且聚焦信息密度与排版优化的 UI 设计文档。
  - 预计修改文件：`docs/plans/desktop/desktop-005-openclaw-channel-config-ui-redesign-design-v2.md`、当前 `progress.md`。
  - 明确不修改边界：不改实现代码，不改后端接口，不重写既有需求文档。
  - 风险与回滚点：仅文档层调整；若方案继续变化，可保留 V1 历史并以 V2/V3 演进。
- 改动后结果：
  - 新增 V2 设计文档，放弃“固定 3 渠道左导航”，改为“实例摘要条 + 可扩展渠道矩阵 + 单渠道编辑区 + 底部 sticky 动作条”。
  - V2 重点收敛在两点：支持未来渠道扩展，以及通过摘要汇总、渠道状态常驻、分组表单和动作下沉来提升信息密度。
  - 文档明确将 V1 方案标记为被替代版本。
- 验证：
  - 文档自检，未执行代码或测试命令
- 状态：DONE

### 后续 UI 重构实现 V2
- 开始时间：2026-03-14 20:08
- 改动前说明：
  - 本步目标：按 V2 设计文档重构 Desktop 渠道配置页布局，并给弹窗增加高度上限与滚动容器。
  - 预计修改文件：`soul-desktop/src/desktop/components/DesktopRemoteChannelConfigPanel.vue`、`soul-desktop/src/desktop/components/DesktopRemoteWorkspaceEditModal.vue`、`soul-desktop/tests/remote-channel.test.mjs`。
  - 明确不修改边界：不改后端接口，不扩展渠道字段模型，不新增独立页面路由。
  - 风险与回滚点：主要风险是 Vue 模板类型和弹窗滚动行为回归；若有问题可回退到上一版渠道配置面板实现。
- 改动后结果：
  - `DesktopRemoteChannelConfigPanel.vue` 按 V2 重构为“实例摘要条 + 可扩展渠道矩阵 + 单渠道分组表单 + 底部动作条”。
  - 渠道矩阵支持显示启用状态、配置完整度和 dirty 标记，默认仍编辑钉钉，但不再依赖下拉切换。
  - `DesktopRemoteWorkspaceEditModal.vue` 增加 `maxHeight` 限制，并为基础配置区和渠道配置区加入滚动约束；渠道 tab 改为由子面板底部动作条负责关闭/保存。
  - 测试断言已更新，覆盖新布局结构与弹窗高度限制。
- 验证：
  - `node --test tests/remote-channel.test.mjs`
  - `npx vue-tsc -b`
- 状态：DONE

### 后续 tooltip 清理
- 开始时间：2026-03-14 21:05
- 改动前说明：
  - 本步目标：把 Desktop 中用于 hover 提示的原生 `title` 属性替换为 `NTooltip`，避免浏览器原生 tooltip 与组件 tooltip 混用。
  - 预计修改文件：`DesktopSidebar.vue`、`DesktopLayout.vue`、`DesktopRemotePreviewPane.vue`、`DesktopRemoteAssistantPanel.vue`、`DesktopWorkspaceWorkbenchView.vue`。
  - 明确不修改边界：不改 modal / confirm 组件的 `title` prop，不移除 `iframe` 的可访问性 `title`。
  - 风险与回滚点：主要风险是图标按钮模板嵌套后引入 Vue 模板错误；若有问题可逐文件回退 tooltip 包装。
- 改动后结果：
  - 原先依赖 `title` 的图标按钮、分隔条和窗口控制按钮统一改为 `NTooltip`。
  - 已存在 `NTooltip` 包裹但仍残留 `title` 的控件已清理，并补 `aria-label`。
  - 当前保留的 `title` 仅剩组件标题 prop 与 `iframe` 的可访问性 title。
- 验证：
  - `npx vue-tsc -b`
  - `rg -n "\\btitle=\\\"|\\b:title=\\\"|\\btitle='|\\b:title='" soul-desktop/src/desktop`
- 状态：DONE

### Windows Desktop Dev 启动兼容修复
- 开始时间：2026-03-14 23:00
- 改动前说明：
  - 本步目标：在 Windows 上拉起 Desktop dev 模式，并修复阻塞启动的 Electron 主进程导入兼容问题。
  - 预计修改文件：`soul-desktop/electron/main.mjs`、当前 `progress.md`。
  - 明确不修改边界：不调整业务功能，不改 Desktop UI 行为，只处理 dev 启动链路与主进程注册兼容性。
  - 风险与回滚点：主要风险是改坏 Electron 主进程导入与 IPC 注册；若有问题可回退本次 `main.mjs` 兼容补丁。
- 改动后结果：
  - 为 Windows Electron 启动兼容性，将环境任务相关的 `cloud-manager` 调用改为命名空间访问，避免命名导出解析失败导致主进程直接崩溃。
  - 通过 Windows PowerShell 脚本成功拉起 Desktop dev：Vite 监听 `127.0.0.1:7175`，Electron 成功加载 `/desktop/home` 并跳转登录页。
  - 最新 stderr 仅剩 Electron 开发态的 CSP 警告，不再有 `createRemoteEnvironmentTask` 导致的启动失败。
- 验证：
  - `node --check soul-desktop/electron/main.mjs`
  - `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\\code\\soul-store\\soul-desktop\\scripts\\start-windows-electron.ps1"`
  - `Get-NetTCPConnection -State Listen -LocalPort 7175`
  - `tail -n 40 soul-desktop/.logs/electron-20260314-230342.log`
  - `tail -n 80 soul-desktop/.logs/electron-20260314-230342.stderr.log`
- 状态：DONE

### Cron 立刻执行参数修复
- 开始时间：2026-03-15 14:18
- 改动前说明：
  - 本步目标：修复 Desktop 定时任务面板“立刻执行”时，后端 relay 向 OpenClaw bridge 发送了不兼容的 cron 参数，导致 `invalid cron.run params` 报错。
  - 预计修改文件：`soulstore-core/app/api/openclaw_cron.py`、`soulstore-core/tests/test_openclaw_cron_api.py`、当前 `progress.md`。
  - 明确不修改边界：不调整 Desktop 面板交互，不新增 cron 功能，只修正 bridge RPC 参数形状并补回归。
  - 风险与回滚点：主要风险是误改其他 cron 方法参数；若出现兼容性问题，可回退本次 cron relay 参数收敛改动。
- 改动后结果：
  - `cron.run` 改为按官方参数形状发送 `{ jobId, mode: "force" }`，不再混发 `job_id` 和 `id`。
  - 同组 `cron.status`、`cron.update`、`cron.remove`、`cron.runs` 也统一收敛为规范参数，避免继续命中严格校验。
  - 针对性测试已增强，明确断言 bridge 收到的参数结构，防止旧字段回流。
- 验证：
  - `cd soulstore-core && python -m py_compile app/api/openclaw_cron.py`
  - `cd soulstore-core && uv run pytest -s tests/test_openclaw_cron_api.py`
- 状态：DONE

### Cron 立刻执行后置日志降级修复
- 开始时间：2026-03-15 14:40
- 改动前说明：
  - 本步目标：修复 Desktop 定时任务“立刻执行”在远端触发成功后，又被本地主进程 action record 记录链路覆盖成“远程资源不存在或当前账号不可见”的问题。
  - 预计修改文件：`soul-desktop/electron/cloud-manager.mjs`、`soul-desktop/tests/remote-cron.test.mjs`、当前 `progress.md`。
  - 明确不修改边界：不改 Cron UI，不改后端 API 语义，只调整 Desktop 主进程成功后的本地日志记账行为。
  - 风险与回滚点：主要风险是误吞真实失败；因此仅对“远端请求已成功之后”的 action record 做 best-effort 降级。
- 改动后结果：
  - 新增 `recordRemoteAction()`，当本地找不到匹配的远程工作区或 action record 写入失败时，只记录 warning，不再覆盖远端成功结果。
  - `updateRemoteCronJob`、`runRemoteCronJob`、`deleteRemoteCronJob` 已改为走该 helper。
  - Windows Desktop dev 已重启，主进程修复已生效。
- 验证：
  - `cd soul-desktop && node --check electron/cloud-manager.mjs`
  - `cd soul-desktop && node --test tests/remote-cron.test.mjs`
  - `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\\code\\soul-store\\soul-desktop\\scripts\\start-windows-electron.ps1"`
- 状态：DONE

### Cron 详情与暂停列表语义修复
- 开始时间：2026-03-15 14:52
- 改动前说明：
  - 本步目标：修复 Cron 面板中“立刻执行”后详情加载 404，以及“暂停后任务消失”的后端 relay 语义问题。
  - 预计修改文件：`soulstore-core/app/api/openclaw_cron.py`、`soulstore-core/tests/test_openclaw_cron_api.py`、当前 `progress.md`。
  - 明确不修改边界：不改 Desktop UI 交互，不新增字段模型，只修正 Core 与 OpenClaw cron bridge 的调用语义。
  - 风险与回滚点：主要风险是对 `cron.list` / `cron.status` 语义判断错误；已通过官方文档和当前运行日志交叉确认后实施。
- 改动后结果：
  - 取消将 `cron.status` 作为“单任务详情”接口使用；任务详情统一改为从 `cron.list(all)` 结果中按 `jobId` 取单项。
  - Cron 列表接口固定发送 `all: true`，避免暂停任务被 OpenClaw 默认过滤，导致面板内任务消失。
  - 回归测试已同步调整，新增“暂停任务详情从 list(all) 读取”的用例，并验证 `cron.list` 参数形状。
- 验证：
  - `cd soulstore-core && python -m py_compile app/api/openclaw_cron.py`
  - `cd soulstore-core && uv run pytest -s tests/test_openclaw_cron_api.py`
- 状态：DONE

### 联调阻塞说明
- 开始时间：2026-03-15 14:59
- 改动前说明：
  - 本步目标：确认用户当前 Desktop dev 联调环境是否已经接入本地修复后的 Core 服务。
  - 预计检查文件与环境：`C:\\Users\\zhuyu\\AppData\\Roaming\\soul-desktop\\soul-desktop\\desktop-state.json`、本机 `127.0.0.1:8000` 健康检查、当前 Electron 日志。
  - 明确不修改边界：不擅自改用户登录态，不切换 Desktop 当前 serverUrl，不部署远端服务。
  - 风险与回滚点：无代码风险；仅做环境核对。
- 改动后结果：
  - 确认 Desktop 当前配置的 `serverUrl` 仍是 `https://soulstore.ciqtek.com`，不是本地 `http://127.0.0.1:8000`。
  - 本机 Core 健康检查正常，但当前 Desktop 实际联调流量仍打到远端环境，因此本地后端修复不会在当前桌面实例上直接生效。
  - 当前“立刻执行报错 / 暂停后任务消失”与远端尚未部署本次 Core 修复一致。
- 验证：
  - `rg -n 'serverUrl' C:/Users/zhuyu/AppData/Roaming/soul-desktop/soul-desktop/desktop-state.json`
  - `curl -sS http://127.0.0.1:8000/health`
  - 查看 `soul-desktop/.logs/electron-20260315-144706.stderr.log`
- 状态：BLOCKED

### 腾讯云测试环境 Core 部署
- 开始时间：2026-03-15 15:09
- 改动前说明：
  - 本步目标：将本地 `soulstore-core` 的 Cron 修复部署到腾讯云测试环境，不触碰阿里云正式环境。
  - 目标环境：服务器 profile `腾讯云`（`ubuntu@119.45.132.93:22`），测试环境 Core 地址 `http://119.45.132.93:8000`。
  - 预计修改内容：仅更新测试环境 release 中的 `soulstore-core` 目录，沿用当前 UI 与共享 env。
  - 风险与回滚点：通过“复制当前 release -> 覆盖 core -> 激活新 release”的方式部署；如需回滚，可将 `current` 切回 `20260315-143548-coreupdate` 并重启。
- 改动后结果：
  - 本地打包了只包含 `soulstore-core` 的发布产物：`output/deploy-artifacts/20260315-151102-core-cron-fix.tar.gz`。
  - 已上传到腾讯云，并基于当前 release 派生新 release：`20260315-151102-core-cron-fix`。
  - 腾讯云 `current` 已切换到新 release，并成功执行 `scripts/deploy/restart.sh`；`/health` 返回正常。
  - 远端 `openclaw_cron.py` 已确认包含本次修复关键实现：`cron.list(all)`、`_list_jobs()`、`mode=\"force\"`。
- 验证：
  - 腾讯云 `bash /home/ubuntu/soul-store-deploy/scripts/deploy/status.sh`
  - 腾讯云 `curl -fsS http://127.0.0.1:8000/health`
  - 腾讯云 `grep -nE '_list_jobs\\(|_list_jobs_params|mode=\"force\"|cron.list' /home/ubuntu/soul-store-deploy/output/deploy/current/soulstore-core/app/api/openclaw_cron.py`
  - 当前 release：`/home/ubuntu/soul-store-deploy/output/deploy/releases/20260315-151102-core-cron-fix`
- 状态：DONE

### 腾讯云测试环境 Core 二次修复部署
- 开始时间：2026-03-15 15:24
- 改动前说明：
  - 本步目标：修复腾讯云测试环境上 `invalid cron.list params: unexpected property 'all'`，并同步把 Desktop 面板的暂停保留逻辑补齐。
  - 目标环境：服务器 profile `腾讯云`（`ubuntu@119.45.132.93:22`），测试环境 Core 地址 `http://119.45.132.93:8000`。
  - 预计修改内容：后端取消 `cron.list(all)` 参数，Desktop 任务面板在刷新列表缺失时保留刚更新的 job；随后重新部署 `core` 到腾讯云测试环境。
  - 风险与回滚点：回滚点为上一版测试 release `20260315-151102-core-cron-fix`；本次仍只更新测试环境。
- 改动后结果：
  - 后端 `openclaw_cron.py` 已改回空参数调用 `cron.list`，不再发送 `all`。
  - Desktop `DesktopCronView.vue` 新增保留已更新 job 的兜底逻辑，避免暂停后因为刷新结果缺项而从当前列表中消失。
  - 腾讯云测试环境已切换到新 release：`20260315-152750-core-cron-list-fix`，服务重启成功，bridge 重新连回。
- 验证：
  - `cd soulstore-core && uv run pytest -s tests/test_openclaw_cron_api.py`
  - `cd soul-desktop && node --test tests/remote-cron.test.mjs`
  - `cd soul-desktop && npx vue-tsc -b`
  - 腾讯云 `curl -fsS http://127.0.0.1:8000/health`
  - 腾讯云 `grep -nE '_list_jobs\\(|cron.list|all' /home/ubuntu/soul-store-deploy/output/deploy/current/soulstore-core/app/api/openclaw_cron.py`
- 状态：DONE

### Cron 详情区滚动修复
- 开始时间：2026-03-15 15:31
- 改动前说明：
  - 本步目标：修复 Desktop 定时任务面板右侧任务详情区缺少独立滚动容器，导致内容过长时显示不全的问题。
  - 预计修改文件：`soul-desktop/src/desktop/views/DesktopCronView.vue`、`soul-desktop/tests/remote-cron.test.mjs`、当前 `progress.md`。
  - 明确不修改边界：不改 Cron 业务逻辑，不调整接口，不改其他页面布局。
  - 风险与回滚点：主要风险是详情区 `NSpin` 与 flex 高度约束冲突；若异常可回退到本次模板改动前的详情栏结构。
- 改动后结果：
  - 详情栏改为“固定头部 + 独立滚动内容区”结构，`aside` 使用 `flex min-h-0 flex-col overflow-hidden`，正文改为 `overflow-y-auto`。
  - 长表单、最近运行列表和原始 JSON 现在都能在右侧详情区内滚动，不会把页面撑坏或截断。
  - 源码断言测试已补，防止后续把滚动容器结构回退掉。
- 验证：
  - `cd soul-desktop && node --test tests/remote-cron.test.mjs`
  - `cd soul-desktop && npx vue-tsc -b`
- 状态：DONE

### 工作区冲突与本地 Schema 漂移修复
- 开始时间：2026-03-15 18:08
- 改动前说明：
  - 本步目标：解除 `zhh/dev` 合并 `main` 时遗留的整文件冲突，并处理本地 `soulstore-core` 数据库 schema 落后/版本漂移导致的回归失败。
  - 关键风险：
    - Alembic 出现重复 `025` revision，无法稳定升级。
    - 本地数据库 `alembic_version` 停在 `023`，但部分 `024+` 对象已存在，属于半迁移状态。
    - `token_governance` 回归依赖的 `token_usages` / quota 表结构与当前 ORM 不一致。
- 改动后结果：
  - 已清除 merge conflict，`git diff --name-only --diff-filter=U` 为空。
  - `soulstore-core/app/api/router.py` 已并集保留 `openclaw_cron` 与 `client_releases` 路由。
  - `soul-ui/src/api/client.ts` 已并集保留自定义 API 地址能力，并补回 `resolveApiUrl()`。
  - Alembic revision 链已修正：
    - `025_llm_gateway_core.py` revision 改为 `025a`
    - `025_client_release_management.py` revision 改为 `025b`
    - `026_client_release_management_repair.py` revision 改为 `026a`
    - 新增 merge migration `027_merge_llm_gateway_and_client_release_heads.py`（revision `027a`）
  - `024_openclaw_instance_requests.py` 已改为幂等修复型迁移，可处理“表已存在但版本未推进”的历史库。
  - 新增 `028_token_governance_schema_repair.py`，对 `token_usages`、`token_usage_raw_events`、`user_token_quotas`、`user_token_reservations`、`openclaw_session_token_snapshots` 做 drift repair。
  - 本地数据库已升级到 `028`。
- 验证：
  - `git diff --name-only --diff-filter=U`
  - `cd soul-ui && npx vue-tsc -b`
  - `cd soulstore-core && uv run python -m pytest -s tests/test_model_names.py`
  - `cd soulstore-core && uv run python -m pytest -s tests/test_bridge_event_handler.py`
  - `cd soulstore-core && uv run python -m pytest -s tests/test_token_governance.py`
  - `psql postgresql://soulstore:soulstore_dev@localhost:5432/soulstore -Atqc "select version_num from alembic_version;"`
- 状态：DONE

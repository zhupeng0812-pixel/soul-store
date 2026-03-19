# 进度记录（progress）

## 1. 看板
- TODO：无
- DOING：Step 2 ONLYOFFICE 在线 Word MVP（腾讯云测试环境已部署，待 Desktop 实机联调）
- DONE：Step 1 ONLYOFFICE Word/表格统一设计冻结与任务初始化
- BLOCKED：无

## 2. 执行日志

### Step 1
- 开始时间：2026-03-19 14:54
- 改动前说明：
  - 本步目标：梳理当前 Desktop Office 文档能力，冻结 ONLYOFFICE 在线 Word 与表格统一设计，并建立新的 SpecFlow 任务。
  - 预计修改文件：`docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md`、`.codex/specflow/tasks/T20260319-001-desktop-onlyoffice-word-and-spreadsheet/*`、`docs/desktop/work-items.md`、`docs/desktop/mainline.md`、`docs/desktop/modules/workbench-and-workspace.md`、必要时 `docs/desktop/README.md` 与 `.codex/specflow/index.md`。
  - 明确不修改边界：不改 `soulstore-core` 业务代码；不接 Word 在线编辑实现；不接表格实现。
  - 风险与回滚点：当前 Desktop 文档索引已有多条并行中的工作项，若索引更新不全会造成 `ACTIVE_TASK` 与主文档不一致；必要时可整体回退本次文档与新任务目录。
- 中间结果（2026-03-19 15:00）：
  - 已完成当前状态梳理：远程 `doc/docx` 仅支持本机 ONLYOFFICE Desktop 外部编辑；`xlsx` 尚未接入；ONLYOFFICE Docs 服务 `https://services.ciqtek.com/office/` 可用。
  - 已新增正式设计文档：`docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md`。
  - 已新建 SpecFlow 任务：`T20260319-001-desktop-onlyoffice-word-and-spreadsheet`。
  - 已将 `desktop-014` 挂到 Desktop 文档索引，并切换 `ACTIVE_TASK` 到 `T20260319-001`。
- 验证结果（2026-03-19 15:00）：
  - 新增设计文档 `git diff --check` 通过。
  - 既有 Desktop 索引文件沿用仓库中的 `CRLF` 风格，本次不顺手统一换行符。
- 当前状态：
  - 设计文档与任务骨架已完成，下一步进入 Step 2，开始实现 ONLYOFFICE 在线 Word MVP。

### Step 2
- 开始时间：2026-03-19 15:05
- 改动前说明：
  - 本步目标：以最短链路实现远程 `doc/docx` 的 ONLYOFFICE 在线编辑 MVP，先打通 `core config/file/callback` 与 Desktop 内嵌预览，不扩展到 `xlsx`。
  - 预计修改文件：`soulstore-core/app/config.py`、`soulstore-core/app/api/openclaw_files.py`、新增 `soulstore-core/tests/test_openclaw_office_editor.py`、`soul-desktop/electron/cloud-manager.mjs`、`soul-desktop/electron/main.mjs`、`soul-desktop/electron/preload.mjs`、`soul-desktop/src/desktop/types.ts`、`soul-desktop/src/desktop/api/desktop.ts`、新增 `soul-desktop/src/desktop/components/DesktopRemoteOfficeEditor.vue`、`soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`、`soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`、新增 `soul-desktop/tests/remote-office-preview.test.mjs`。
  - 明确不修改边界：不接表格在线编辑；不改本地工作区 Office 流程；不移除现有桌面版 ONLYOFFICE fallback；不顺手重构全部文件预览架构。
  - 风险与回滚点：ONLYOFFICE Docs 服务端 JWT/公开地址若未配置，在线编辑会 fallback；Desktop 预览区若集成异常，可整体回退新增 `DesktopRemoteOfficeEditor.vue` 与 `office/config` 路由。
- 中间结果（2026-03-19 15:28）：
  - `soulstore-core` 已新增 `office/config`、`office/file`、`office/callback` 三条最小路由，复用现有 OpenClaw 实例鉴权与远程文件代理。
  - 新增 `SOULSTORE_ONLYOFFICE_DOCS_BASE_URL`、`SOULSTORE_ONLYOFFICE_DOCS_JWT_SECRET`、`SOULSTORE_SERVER_PUBLIC_BASE_URL` 配置入口；未配置 Docs 地址时自动返回 fallback。
  - Desktop 已新增 `DesktopRemoteOfficeEditor.vue`，远程 `doc/docx` 选中后优先尝试内嵌 ONLYOFFICE 在线编辑器；原桌面版 ONLYOFFICE 入口保留为显式 fallback。
  - `DesktopWorkspaceWorkbenchView.vue` 与 `DesktopWorkspaceFilesView.vue` 已取消“选中 Word 就自动拉起桌面版 ONLYOFFICE”的旧行为。
  - 已补 core/desktop 最小回归测试：`soulstore-core/tests/test_openclaw_office_editor.py`、`soul-desktop/tests/remote-office-preview.test.mjs`。
- 验证结果（2026-03-19 15:28）：
  - `cd /mnt/d/code/soul-store && node --test soul-desktop/tests/remote-office-preview.test.mjs soul-desktop/tests/remote-chat-composer.test.mjs` 通过（5/5）。
  - `cd /mnt/d/code/soul-store && python -m py_compile soulstore-core/app/api/openclaw_files.py soulstore-core/tests/test_openclaw_office_editor.py` 通过。
  - `python -m pytest soulstore-core/tests/test_openclaw_office_editor.py` 未执行：当前环境缺少 `pytest` 模块。
  - `cd /mnt/d/code/soul-store/soul-desktop && timeout 30s npx vue-tsc --noEmit -p tsconfig.app.json` 未完成，30 秒后超时退出 `124`；`tsconfig.node.json` 对应的 `npx tsc --noEmit -p tsconfig.node.json` 通过。
- 中间结果（2026-03-19 15:56）：
  - 已将 Step 2 的 `soulstore-core` 变更发布到腾讯云测试环境：`/home/ubuntu/soul-store-deploy/output/deploy/releases/20260319-155543-onlyoffice-word-mvp`。
  - 已更新测试环境 deploy 共享环境文件：`output/deploy/shared/env/soulstore-core.env`，补入 `SOULSTORE_ONLYOFFICE_DOCS_BASE_URL`、`SOULSTORE_ONLYOFFICE_DOCS_JWT_SECRET`、`SOULSTORE_SERVER_PUBLIC_BASE_URL`。
  - 测试环境当前 `server_public_base_url` 使用 `http://119.45.132.93:8000`，用于让 `https://services.ciqtek.com/office` 回拉文件与回调。
  - 已完成 `activate-release + restart`，`/health` 返回 `{"status":"ok","bridge_connections":2}`。
- 验证结果（2026-03-19 15:56）：
  - 腾讯云测试环境新 release 语法检查：`python3 -m py_compile .../app/config.py .../app/api/openclaw_files.py` 通过。
  - 腾讯云测试环境发布后健康检查通过：`curl -fsS http://127.0.0.1:8000/health` 返回正常。
  - 运行中 `soulstore-core` 进程环境已确认加载 `SOULSTORE_ONLYOFFICE_DOCS_BASE_URL=https://services.ciqtek.com/office` 与 `SOULSTORE_SERVER_PUBLIC_BASE_URL=http://119.45.132.93:8000`。
- 当前状态：
  - Step 2 的代码与测试环境部署都已完成，当前唯一未收口项是使用 Windows Desktop 指向腾讯云测试环境，完成真实 `doc/docx` 在线打开、编辑、保存回写联调。

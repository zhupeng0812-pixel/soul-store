---
id: desktop-014
title: Soul Desktop ONLYOFFICE Word And Spreadsheet Editing Design V1
type: design
status: draft
track: desktop
owner: codex
created: 2026-03-19
updated: 2026-03-19
related_docs:
  - docs/desktop/work-items.md
  - docs/desktop/mainline.md
  - docs/desktop/modules/workbench-and-workspace.md
  - soul-desktop/electron/office-sync-manager.mjs
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soulstore-core/app/api/openclaw_files.py
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/T20260319-001-desktop-onlyoffice-word-and-spreadsheet
---

# Soul Desktop ONLYOFFICE Word 与表格编辑设计 V1

## 1. 背景

当前 Desktop 文件模块对 Office 文档的支持并不统一：

1. 远程 `doc/docx` 已有一条“本地 ONLYOFFICE Desktop Editors + 临时副本 + 自动回传”的外部编辑链路。
2. 这条链路不属于在线编辑，也没有覆盖 `xlsx`。
3. `csv/tsv` 当前仍然只是文本类编辑，不是表格编辑器。
4. `xlsx / xlsm / ods` 目前在 Desktop 文件模块里基本落为二进制文件，没有专门入口。

与此同时，`https://services.ciqtek.com/office/` 已经部署了可访问的 ONLYOFFICE Docs 服务，具备作为在线文档/表格编辑底座的前提。

## 2. 当前状态梳理

### 2.1 已有能力

1. `soul-desktop` 已能浏览、读取、写回远程工作区文件。
2. 远程 `doc/docx` 可通过 [office-sync-manager.mjs](../../../soul-desktop/electron/office-sync-manager.mjs) 拉起本机 ONLYOFFICE Desktop Editors。
3. 文件面板里已经有 Office 文档状态壳层和同步状态展示。

### 2.2 明确缺口

1. Office 文档入口只支持 `doc/docx`，不支持 `xlsx`。
2. 现有实现强依赖本机安装 ONLYOFFICE Desktop Editors，不是内嵌在线编辑。
3. `soulstore-core` 还没有 ONLYOFFICE Docs 所需的：
   - editor config 接口
   - 文档下载接口（供 ONLYOFFICE 服务读取）
   - callback 保存回调接口
4. 当前没有专门的 Office 在线编辑测试或验收口径。

## 3. 目标

### 3.1 阶段目标

1. 先打通远程 `doc/docx` 的 ONLYOFFICE 在线编辑 MVP。
2. 再复用同一套架构扩展到 `xls/xlsx/xlsm/ods` 表格编辑。
3. 保留现有本机 ONLYOFFICE Desktop 外部编辑链路作为 fallback，而不是立即删除。

### 3.2 设计目标

1. Word 和表格共用一套 Office 编辑基础设施。
2. 不把用户 Bearer token 直接暴露给 ONLYOFFICE 服务。
3. 复用现有 `/api/v1/openclaw/{instance_id}/files/*` 文件真相来源，避免再造一套文件存储模型。

## 4. 非目标

1. 本轮不做本地工作区 Office 在线编辑。
2. 不做 `ppt/pptx`。
3. 不做多人协作权限、评论、修订历史、版本恢复等高级协同能力。
4. 不把 `csv/tsv` 直接升级成在线 Office 表格；`csv` 仍保留现有文本编辑路径。

## 5. 方案比较

### 5.1 继续强化本机 ONLYOFFICE Desktop 外部编辑

优点：

1. 复用现有代码最多。
2. 打通 `xlsx` 成本最低。

缺点：

1. 不是在线编辑。
2. 强依赖用户本机安装桌面版编辑器。
3. 无法形成后续 Word / 表格统一内嵌体验。

### 5.2 内嵌 ONLYOFFICE Docs

优点：

1. 最接近 Word Online / Excel Online。
2. `word` 与 `cell` 两种文档类型共用一套 API 与回调架构。
3. 和当前已部署的 `services.ciqtek.com/office` 服务直接匹配。

缺点：

1. 需要 `soulstore-core` 新增 editor config / callback 能力。
2. 需要处理 ONLYOFFICE JWT、回调鉴权和保存回写。

### 5.3 Univer / Handsontable / SheetJS

结论：

1. 更适合“数据表”或自研表格产品。
2. 不适合高保真打开任意 `docx/xlsx`。
3. 不作为本轮正式选型。

## 6. 选型结论

采用 **“先 Word，后表格”的 ONLYOFFICE Docs 内嵌方案**。

具体策略：

1. Step 1：远程 `doc/docx` 在线编辑打通。
2. Step 2：在同一架构上扩展 `xls/xlsx/xlsm/ods`，切到 `documentType: cell`。
3. 现有本机 ONLYOFFICE Desktop 外部编辑暂时保留为 fallback。

## 7. 总体架构

```mermaid
flowchart LR
  A["Desktop Renderer"] --> B["soulstore-core Office Config API"]
  B --> C["ONLYOFFICE Docs\nservices.ciqtek.com/office"]
  C --> D["Core callback/saveback API"]
  D --> E["OpenClaw remote files API"]
  E --> F["Remote workspace files"]
```

核心思路：

1. Desktop 不直接把 Bearer token 交给 ONLYOFFICE。
2. Desktop 先向 Core 请求一份 ONLYOFFICE editor config。
3. Core 生成短期有效的文件访问 token、callback token 和 ONLYOFFICE config token。
4. ONLYOFFICE 从 Core 提供的下载地址读取原始文档，并通过 callback 把保存结果回写到远程工作区。

## 8. 接口设计

### 8.1 Core 对 Desktop

建议新增：

1. `GET /api/v1/openclaw/{instance_id}/office/config/{path:path}`

返回：

- `mode`: `online` / `fallback`
- `documentType`: `word` / `cell`
- `editorConfig`: ONLYOFFICE `DocEditor` 所需配置
- `fallbackReason`: 若当前不可在线编辑，给 Desktop 展示原因

### 8.2 Core 对 ONLYOFFICE

建议新增：

1. `GET /api/v1/openclaw/{instance_id}/office/file/{path:path}?access_token=...`
   - 供 ONLYOFFICE 拉取原文件
2. `POST /api/v1/openclaw/{instance_id}/office/callback/{path:path}?access_token=...`
   - 供 ONLYOFFICE 保存回调

### 8.3 认证策略

1. Desktop 调 `office/config` 继续使用当前用户 Bearer token。
2. `office/file` 与 `office/callback` 不依赖用户 Bearer token，而使用 Core 生成的短期签名 token。
3. `editorConfig.token` 使用 ONLYOFFICE JWT secret 签名。

## 9. Renderer 设计

### 9.1 组件

新增：

1. `DesktopRemoteOfficeEditor.vue`

职责：

1. 动态加载 `https://services.ciqtek.com/office/web-apps/apps/api/documents/api.js`
2. 根据 Core 返回的 config 初始化 `DocsAPI.DocEditor`
3. 负责加载态、错误态和 fallback 展示

### 9.2 文件面板行为

1. 远程 `doc/docx` 被选中时：
   - 若 Core 返回 `mode=online`，显示内嵌 ONLYOFFICE 编辑器
   - 若返回 `mode=fallback`，继续显示当前本机 ONLYOFFICE Desktop 入口
2. 编辑器区工具栏保留：
   - 下载
   - 外部打开
   - 刷新
3. 不再在“选中文件”的瞬间自动拉起本机桌面编辑器。

## 10. 表格扩展设计

表格阶段复用同一基础设施，仅增加：

1. 文件类型识别扩展到 `xls/xlsx/xlsm/ods`
2. `documentType` 改为 `cell`
3. 文件面板文案从“文档”扩展为“Office 文档”

## 11. 配置项

建议新增后端配置：

1. `ONLYOFFICE_DOCS_BASE_URL`
   - 例如 `https://services.ciqtek.com/office`
2. `ONLYOFFICE_DOCS_JWT_SECRET`
3. `SERVER_PUBLIC_BASE_URL`
   - 供 callback / file URL 生成绝对地址

Desktop 不需要单独知道 JWT secret，只需要读 Core 返回的 editor config。

## 12. 实施顺序

1. 先补 Core 的 `office/config + office/file + office/callback`。
2. 再补 Desktop Renderer 的内嵌 Word 编辑器。
3. 然后把现有 `doc/docx` 外部编辑改成 fallback。
4. 最后扩展到 `xlsx` 等表格格式。

## 13. 验收口径

### 13.1 Word MVP

1. 选中远程 `doc/docx` 后可在 Desktop 文件面板内直接打开 ONLYOFFICE 编辑器。
2. 修改并保存后，远程工作区原文件内容更新。
3. 编辑器不可用时，Desktop 自动回退到现有桌面版 ONLYOFFICE 入口。

### 13.2 表格扩展

1. 选中远程 `xlsx` 后可在同一文件面板内打开表格编辑器。
2. 保存回调可写回远程工作区。
3. `csv/tsv` 现有文本编辑体验不回归。

## 14. 风险

1. ONLYOFFICE JWT secret 若与服务端配置不一致，编辑器会直接加载失败。
2. callback 需要可被 ONLYOFFICE 服务访问，若 `SERVER_PUBLIC_BASE_URL` 错误会导致保存失败。
3. Online 编辑与当前外部桌面编辑链路并存期间，必须避免两个入口同时修改同一文件造成冲突。

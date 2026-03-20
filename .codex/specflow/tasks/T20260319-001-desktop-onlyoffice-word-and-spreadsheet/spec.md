# 任务规格（spec）

## 1. 任务信息
- 任务ID：T20260319-001
- 任务标题：Soul Desktop ONLYOFFICE 在线 Word 与表格编辑能力设计与实现
- 负责人：Codex
- 创建日期：2026-03-19

## 2. 背景与目标
### 2.1 背景
- Desktop 目前只有远程 `doc/docx` 的本机 ONLYOFFICE Desktop 外部编辑链路，不是在线编辑。
- `xlsx` 仍未接入文件模块，无法复用现有 Office 编辑入口。
- `https://services.ciqtek.com/office/` 已部署 ONLYOFFICE Docs，可作为在线编辑底座。

### 2.2 目标
- 目标1：先打通远程 `doc/docx` 的 ONLYOFFICE 在线编辑 MVP。
- 目标2：复用同一架构扩展到远程表格文档 `xls/xlsx/xlsm/ods`。
- 目标3：保留现有本机 ONLYOFFICE Desktop 外部链路作为 fallback。

## 3. 范围与非目标
### 3.1 本次范围（In Scope）
- 正式设计文档冻结
- `soulstore-core` 的 ONLYOFFICE config / file / callback 接口
- `soul-desktop` 远程文件面板的 ONLYOFFICE 内嵌 Word 编辑器
- 后续同架构的表格扩展

### 3.2 非目标（Out of Scope）
- 本地工作区 Office 在线编辑
- `ppt/pptx`
- 多人协作权限、评论、版本历史
- `csv/tsv` 替换为 Office 表格编辑器

## 4. 约束与禁改项
- 禁止无关重构：是
- 禁止依赖升级：是
- 其他约束：
  - 不改变现有远程文件真相来源，继续复用 `/api/v1/openclaw/{instance_id}/files/*`
  - Desktop 不直接保存 ONLYOFFICE JWT secret
  - 现有本机 ONLYOFFICE Desktop 外部链路在 Word MVP 完成前不得删除

## 5. 影响面分析
- `docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md`
- `.codex/specflow/tasks/T20260319-001-desktop-onlyoffice-word-and-spreadsheet/*`
- `docs/desktop/work-items.md`
- `docs/desktop/mainline.md`
- `docs/desktop/modules/workbench-and-workspace.md`
- 必要时 `docs/desktop/README.md`
- `soulstore-core/app/api/openclaw_files.py`
- `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
- `soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`

## 6. 验收标准（Definition of Done）
- [ ] 已冻结正式设计文档，明确 Word 与表格共用架构
- [ ] 远程 `doc/docx` 可在 Desktop 内嵌 ONLYOFFICE 在线编辑
- [ ] 保存回调可写回远程工作区原文件
- [ ] 编辑器不可用时可回退到现有桌面版 ONLYOFFICE 入口
- [ ] 表格扩展方案已落到同一任务计划中
- [ ] 相关测试与静态校验通过

## 7. 风险与缓解
- 风险：ONLYOFFICE JWT / callback 基础配置不匹配，导致编辑器空白或无法保存。
- 缓解：先冻结配置模型与回调协议，再做实现；Word MVP 先走单文件回路，不一次性扩到全部 Office 类型。
- 风险：外部桌面编辑与在线编辑并存时可能对同一文件产生冲突。
- 缓解：在线模式启用后，默认隐藏自动拉起桌面版行为，只保留 fallback。

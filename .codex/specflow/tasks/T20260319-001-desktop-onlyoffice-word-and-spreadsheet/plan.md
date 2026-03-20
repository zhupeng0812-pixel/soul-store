# 执行计划（plan）

## 1. 总体策略
先冻结 ONLYOFFICE 在线 Office 编辑设计，再按“Word 先打通、表格后复用”的顺序实现，避免同时改动过多文件类型和协议。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 冻结 ONLYOFFICE Word/表格统一设计并初始化任务 | `docs/plans/desktop/desktop-014-*`、`.codex/specflow/tasks/T20260319-001-*`、Desktop 文档索引 | 设计文档、SpecFlow 任务、索引更新 | `git diff --check` |
| 2 | 实现 ONLYOFFICE 在线 Word MVP | `soulstore-core/app/api/openclaw_files.py`、必要的 schema/service、`soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`、必要的新组件与类型 | Word 在线编辑、保存回调、fallback | `pytest`、`node --test`、`npx vue-tsc -b` |
| 3 | 扩展到表格文档并统一 Office 入口 | `soul-desktop` 远程文件视图与预览类型判断、`office` 相关类型/文档 | `xlsx` 等表格支持、统一入口与说明 | `pytest`、`node --test`、`npx vue-tsc -b` |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 先写设计和 SpecFlow 文档，再改代码。
3. Word MVP 先落地后，才扩展表格。

## 4. 当前优先级
1. 设计冻结
2. Core 在线编辑底座
3. Desktop 内嵌 Word 编辑器
4. 表格扩展

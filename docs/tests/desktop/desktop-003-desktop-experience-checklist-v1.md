---
id: desktop-003-desktop-experience-checklist
title: Soul Desktop Experience Checklist
type: checklist
status: draft
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md
  - docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md
  - docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md
  - soul-desktop/README.md
  - soul-desktop/package.json
---

# Soul Desktop 体验回归清单

> 用途：作为 `desktop-003 / Phase C / C4` 的固定回归口径。  
> 适用范围：桌面端 workbench 主链路、命令系统、设置页、打包产物。  
> 记录规则：每项必须标记为 `PASS / FAIL / BLOCKED / NOT RUN`，并在备注里写清现象或问题单。

## 1. 执行信息

- 执行日期：
- 执行人：
- 分支 / 提交：
- 操作系统：
- 启动方式：
- 应用版本：

## 2. 自动化检查

### 2.1 必做

- [ ] `cd soul-desktop && npm run build`
- [ ] 记录构建结果与告警

### 2.2 按需

- [ ] `cd soul-desktop && npm run test`
- [ ] `cd soul-desktop && npm run desktop:build`
- [ ] `cd soul-desktop && npm run desktop:pack:unsigned`

## 3. 启动与登录

- [ ] 桌面端可以正常启动到主界面
- [ ] 未登录状态可以进入 `Home / Workspaces / Skills / Settings`
- [ ] 登录后可以正常进入工作台主链路
- [ ] 登录态和未登录态提示文案正确

## 4. 首页与导航

- [ ] `Home` 首屏可见最近工作区和快捷入口
- [ ] 首页空态、成功提示、危险操作确认文案正确
- [ ] 侧边导航切换 `Home / Workspaces / Skills / Settings` 正常
- [ ] 页头、面板、空态样式与当前 workbench 基线一致

## 5. Workspaces

- [ ] `Workspaces` 页可正常加载远程实例申请记录和远程工作区列表
- [ ] 未登录时显示正确引导，不出现误导性空态
- [ ] 可以发起远程实例申请
- [ ] 可以重试失败申请
- [ ] 可以删除失败或取消记录
- [ ] 可以重启远程实例
- [ ] 可以删除远程实例
- [ ] 删除确认文案和成功/失败提示正确

## 6. Workspace 主界面

- [ ] 从工作区列表进入具体工作区正常
- [ ] `Collaborate / Files / Runtime` 三个主面板切换正常
- [ ] 首屏信息密度、滚动行为和状态提示符合当前设计基线
- [ ] 工作区缺失或不可访问时显示正确兜底页

## 7. Files

- [ ] 文件树可以正常加载
- [ ] 远程工作区下可以新建文件
- [ ] 远程工作区下可以新建目录
- [ ] 可以重命名选中项
- [ ] 可以删除选中项
- [ ] `F5` 或刷新动作可以刷新文件视图
- [ ] 文件页空态、错误态和提示文案正确

## 8. Collaborate

- [ ] 协作页可以正常加载最近会话
- [ ] 可以开始新会话
- [ ] 输入区可正常输入，不出现焦点错乱
- [ ] `Cmd/Ctrl+Enter` 发送行为正确
- [ ] 协作区错误提示和空态文案正确

## 9. Runtime

- [ ] Runtime 页可正常加载
- [ ] 可以刷新运行时信息
- [ ] 可以触发重命名工作区
- [ ] 可以删除工作区
- [ ] 远程运行时相关操作入口显示正确
- [ ] Runtime 页提示文案与危险操作确认一致

## 10. Skills

- [ ] 技能页可以正常打开
- [ ] 搜索入口可正确跳转到技能页并聚焦搜索
- [ ] 分类筛选和搜索可用
- [ ] 可以启用 / 停用技能
- [ ] 可以安装技能
- [ ] 可以保存技能配置
- [ ] 可以卸载平台安装记录
- [ ] 技能页登录态、空态和失败兜底文案正确

## 11. Settings 与帮助入口

- [ ] 设置页分区结构正确显示
- [ ] `账号与云端 / 本地工作区 / Runtime / 模型 / 诊断与更新 / 关于` 分区可正常访问
- [ ] 设置保存成功 / 失败提示正确
- [ ] Provider / 模型保存、测试连通、失败兜底提示正确
- [ ] `About` 区块帮助入口可打开：
- [ ] 快捷键帮助
- [ ] 命令面板
- [ ] 快速打开
- [ ] 搜索入口

## 12. 命令面板与快捷键

### 12.1 全局快捷键

- [ ] `Cmd/Ctrl+Shift+P`
- [ ] `Cmd/Ctrl+K`
- [ ] `Cmd/Ctrl+P`
- [ ] `Cmd/Ctrl+Shift+F`
- [ ] `Cmd/Ctrl+B`
- [ ] `Cmd/Ctrl+,`
- [ ] `Cmd/Ctrl+Shift+N`

### 12.2 命令面板行为

- [ ] `Esc` 可关闭命令面板
- [ ] 方向键上下切换可用
- [ ] `Enter` 可执行当前选中项
- [ ] `Help` 模式可展示快捷键概览和已注册命令
- [ ] `Quick Open` 可打开页面、最近工作区、最近会话

### 12.3 工作区级快捷键

- [ ] `Cmd/Ctrl+1 / 2 / 3 / 4`
- [ ] `Cmd/Ctrl+Shift+E`
- [ ] `Cmd/Ctrl+Shift+L`
- [ ] `F2 / Delete / F5`
- [ ] 输入焦点下不会误触全局命令

## 13. 打包产物

- [ ] `release/win-unpacked/` 可生成 unpacked 应用目录
- [ ] `release/` 可生成安装包
- [ ] Windows 应用图标不是默认 Electron 图标
- [ ] 未签名包仅用于本地验证，发布包流程单独记录

## 14. 已知问题记录

### 当前关注项

- [ ] `Cmd/Ctrl+Enter` 发送行为需在至少 1 个可用模型环境中复核
- [ ] `remote_shell` 工作区下 `F2 / Delete` 与重命名输入冲突仍需补测

### 问题模板

- 标题：
- 等级：
- 现象：
- 复现步骤：
- 影响范围：
- 临时结论：

## 15. 本轮结论

- 是否允许继续推进：
- 阻塞项：
- 可延后项：
- 后续动作：

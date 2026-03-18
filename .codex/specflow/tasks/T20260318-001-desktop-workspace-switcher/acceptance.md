# 验收记录（acceptance）

## 1. 基本信息
- 任务ID：T20260318-001
- 任务标题：Soul Desktop 多工作区快捷切换 MVP

## 2. 验收项
- [x] 设计文档已落库
- [x] `Ctrl+Tab / Ctrl+Shift+Tab` 可切换已打开工作区
- [x] `Ctrl+\`` 可切回上一个工作区
- [x] `Mod+Alt+1..9` 可按顺序跳到目标工作区
- [x] 切换时保留子视图语义
- [x] 测试与 `vue-tsc` 校验通过

## 3. 当前结论
- 设计文档、命令接线、切换环状态与自动化校验均已完成；当前保留 `in_progress` 仅用于后续 Windows dev 实机快捷键回归。

# 执行计划（plan）

## 1. 总体策略
先把 Desktop 后续事项收敛成独立 backlog，再按“UI 功能迁移 -> 流式输出链路修复 -> macOS 打包修复”顺序推进。每次只执行一个 step，不跨步混做。

## 2. Step 拆分

| Step | 目标 | 预计修改文件 | 交付物 | 验证 |
| --- | --- | --- | --- | --- |
| 1 | 对齐 `soul-ui` 新对话框功能与 Desktop 差异，完成迁移方案与实现 | `soul-ui/src/components/*` `soul-desktop/src/desktop/components/*` `soul-desktop/src/desktop/views/*` | Desktop 对话框能力补齐 | `npx vue-tsc -b`、相关页面手工验证 |
| 2 | 定位并修复“大龙虾”信息流式输出问题 | `soul-desktop/src/desktop/views/*` `soul-desktop/electron/*` 必要时 `runtime-python/*` | 流式输出恢复稳定 | 复现用例、日志核对、相关测试 |
| 3 | 定位并修复 macOS 打包问题 | `soul-desktop/scripts/*` `package.json` `electron-builder` 相关配置 | macOS 打包链路可执行 | 对应平台打包命令、产物检查、失败原因收敛 |

## 3. 执行顺序约束
1. 不跨 step 执行。
2. 每个 step 开始前，先在 `progress.md` 记录改动前说明。
3. 每个 step 结束后，必须补验证结果和剩余风险。

## 4. 当前优先级
1. `soul-ui` 对话框新功能迁移
2. 大龙虾信息流式输出
3. macOS 打包问题

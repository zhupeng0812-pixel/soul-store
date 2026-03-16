# ISS-009 生产仓库脏工作区与钉钉登录回调漂移说明

## 背景

2026-03-13 在生产服务器 `root@121.40.85.95` 发布 `sec-012` 相关改动时，发现部署仓库 `/root/soul-store` 处于脏工作区状态，无法直接在该目录执行 `git pull`。

现场 `git status -sb` 显示：

- `soul-ui/src/App.vue`
- `soul-ui/src/router/__tests__/index.spec.ts`
- `soul-ui/src/router/index.ts`
- `soul-ui/src/views/auth/LoginView.vue`

同时，远端工作区 HEAD 为 `3cbc693`，明显落后于当前主线。

## 现象

- 生产仓库存在 4 个未提交前端修改。
- 修改主题集中在钉钉登录 bridge/callback 路由处理。
- 这些改动若直接被 `git pull` 覆盖，存在丢失服务器现场修补内容的风险。

## 排查结果

将服务器上这 4 个文件拉回本地后，对当前仓库 `main` 做逐文件比对，结果是：

- `App.vue`：内容完全一致
- `router/index.ts`：内容完全一致
- `router/__tests__/index.spec.ts`：内容完全一致
- `LoginView.vue`：内容完全一致

结论是：服务器脏工作区中的这批“未提交修改”，其代码内容已经存在于当前主线仓库；问题不在于“主线缺少代码”，而在于：

1. 生产仓库 `/root/soul-store` 长期停留在旧提交 `3cbc693`
2. 服务器现场曾做过未提交的钉钉登录相关修补
3. 这些修补后来已经被正式吸收入主线，但服务器工作区本身没有清理

## 影响

- 不能在 `/root/soul-store` 上直接执行 `git pull`
- 直接在该目录发版有覆盖现场改动的风险
- 生产发布流程必须绕开该工作区，改走临时 `git worktree + release` 的方式

## 本次处置

本次发布采用了以下策略：

1. 不改动 `/root/soul-store` 的脏工作区
2. 从远端最新提交创建临时 `git worktree`
3. 在临时 worktree 中构建新 release
4. 通过 `current` symlink 切换到新 release
5. 保留原始生产仓库现场，避免误覆盖

## 当前结论

- 服务器脏工作区中的 4 个前端修改已经被主线代码覆盖吸收
- 本次不需要再重复提交这批业务代码
- 需要保留本 ISS，作为后续清理生产仓库现场的依据

## 后续建议

1. 生产部署仓库与运行 release 目录彻底职责分离
2. `/root/soul-store` 仅保留为部署脚本入口，不再承载人工热修
3. 若未来必须临时热修，须同步在主线提交，并尽快清理服务器工作区
4. 后续可安排一次维护窗口，将生产仓库重置到干净状态，再继续使用标准化发版流程

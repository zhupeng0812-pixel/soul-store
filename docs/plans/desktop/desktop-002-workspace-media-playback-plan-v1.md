---
id: desktop-002
title: Workspace Audio and Video Playback Plan
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-sprint-a.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-sprint-c.md
  - soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue
  - soul-desktop/src/desktop/components/DesktopPreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/electron/workspace-files.mjs
  - soul-desktop/electron/cloud-manager.mjs
---

# 工作区文件音频视频播放方案

> 目标不是做一个独立媒体中心，而是在现有“工作区文件 -> 预览面板”链路里补齐音频/视频文件的原生播放能力。

## 1. 当前现状

桌面端工作区文件页已经具备两套预览链路：

1. 本地工作区
   - `DesktopWorkspaceFilesView.vue`
   - `DesktopPreviewPane.vue`
   - `workspace-files.mjs`
2. 远程工作区
   - `DesktopWorkspaceFilesView.vue`
   - `DesktopRemotePreviewPane.vue`
   - `cloud-manager.mjs`

当前已经支持的预览类型：

1. 文本 / Markdown / JSON / CSV
2. 图片
3. PDF
4. `doc/docx` 远程场景下通过 ONLYOFFICE 外部编辑

当前缺口非常明确：

1. `fileKindForPath()` 和 `guessPreviewKind()` 没有 `audio` / `video`
2. 本地读取和远程读取只对 `image` / `pdf` 做了二进制预览分支
3. 预览面板没有音频 / 视频渲染分支
4. 不支持媒体文件的状态、播放、失败兜底和大文件保护

结论：

1. 这不是新模块建设问题
2. 这是现有预览系统缺两个 `kind` 分支的问题

## 2. 功能设计

## 2.1 功能目标

在“工作区文件”模块内增加音频和视频播放能力，使用户在选中文件后可以直接在右侧预览面板完成：

1. 播放
2. 暂停
3. 拖动进度
4. 调整音量
5. 下载
6. 外部打开

优先级原则：

1. 预览优先
2. 编辑不是目标
3. 本地与远程保持一致体验

## 2.2 用户场景

优先覆盖以下场景：

1. 产品、运营、销售在工作区中试听录音、回放会议片段
2. 设计、内容团队快速预览素材视频
3. 用户在远程工作区下载前先确认音视频内容是否正确
4. 用户在对话中生成或沉淀的媒体素材，能回到文件页直接播放

## 2.3 支持格式

### P0 直接支持预览

音频：

1. `mp3`
2. `wav`
3. `m4a`
4. `aac`
5. `ogg`

视频：

1. `mp4`
2. `webm`
3. `mov`

### P0 不保证内置预览，降级为外部打开

1. `mkv`
2. `avi`
3. `flv`
4. `amr`
5. `wmv`

说明：

1. 是否能真正播放仍受 Electron/Chromium 编解码支持影响
2. 即使扩展名命中支持名单，也要准备“编码不兼容”的兜底状态

## 2.4 本地与远程统一规则

### 选中文件后的行为

当文件树选中音频或视频文件时：

1. 右侧预览面板进入媒体预览态
2. 不进入文本编辑态
3. 不再显示“该文件类型暂不支持应用内编辑”

### 切换文件后的行为

当用户切换到其他文件时：

1. 当前音频/视频立即暂停
2. 释放当前媒体资源
3. 新文件重新加载

### 操作按钮

保留现有文件页动作心智，不引入新菜单层级：

1. `下载`
2. `外部打开`
3. 视频额外支持 `全屏预览`

## 2.5 预览保护策略

为了快速落地，P0 继续复用当前“读文件 -> 返回预览内容 -> 前端渲染”的方案，但加保护阈值。

建议阈值：

1. 音频预览上限：`25MB`
2. 视频预览上限：`80MB`

超过阈值时：

1. 不在应用内直接加载
2. 展示“大文件建议下载或外部打开”
3. 保留 `下载` 和 `外部打开`

这样可以避免直接把大媒体文件塞进当前预览管线导致内存暴涨。

## 2.6 状态模型

媒体预览至少要有以下状态：

1. `idle`
2. `loading`
3. `ready`
4. `too_large`
5. `unsupported_codec`
6. `error`

用户看到的是明确状态，不是“黑屏 + 无响应”。

## 2.7 技术落点

### 类型识别层

需要在两处统一扩展：

1. `soul-desktop/electron/workspace-files.mjs`
2. `soul-desktop/electron/cloud-manager.mjs`

新增两类：

1. `audio`
2. `video`

### 内容读取层

需要在两处补二进制媒体分支：

1. 本地 `readWorkspaceFileFromDisk()`
2. 远程 `readRemoteFile()`

P0 建议继续复用当前二进制预览结构：

```ts
{
  kind: 'audio' | 'video',
  size: number,
  mimeType: string,
  dataUrl: string
}
```

同时加一层大小保护，避免数据 URL 方案吞下过大的视频文件。

### 渲染层

需要在两处补媒体分支：

1. `DesktopPreviewPane.vue`
2. `DesktopRemotePreviewPane.vue`

建议抽一个共用组件：

1. `DesktopMediaPlayer.vue`

它只负责：

1. 音频渲染
2. 视频渲染
3. 播放失败状态
4. 大文件兜底

## 3. UI 设计

## 3.1 设计目标

UI 不应该把音视频文件伪装成“可编辑文件”，而应该让用户一眼感知：

1. 这是媒体内容
2. 可以直接播放
3. 当前是本地还是远程文件
4. 如果不能播，下一步该怎么做

## 3.2 视觉方向

沿用桌面端已有的深浅混合工作台风格，不另起播放器皮肤。

媒体预览区建议采用：

1. 深色舞台底板
2. 中央聚焦播放器
3. 顶部保留文件信息和操作按钮
4. 底部或播放器内使用原生控件

这样可以和图片 / PDF 预览自然衔接，也不会像网页视频网站那样喧宾夺主。

## 3.3 音频预览 UI

音频预览形态建议为“卡片式播放器”：

1. 顶部：文件名 + `AUDIO` 标签
2. 中部：大号音频图标或简洁封面占位
3. 下部：原生 `<audio controls>`
4. 底部辅助信息：格式、文件大小、最近修改时间

音频不需要复杂波形图，P0 直接用系统控件即可。

原因：

1. 快
2. 稳
3. 用户对音频播放器的预期非常标准

## 3.4 视频预览 UI

视频预览形态建议为“剧场式预览”：

1. 预览区背景使用深色
2. 中间居中显示 `<video controls>`
3. 默认按容器等比缩放
4. 顶部右侧保留 `下载`、`外部打开`、`全屏预览`

视频组件的默认状态要比音频更强调“可播放”：

1. 文件名
2. `VIDEO` 标签
3. 如有海报帧则展示第一帧，没有则用占位图标

## 3.5 空态与失败态

### 空态

1. `选择一个音频或视频文件开始预览`

### 大文件态

1. 标题：`文件过大，不建议应用内预览`
2. 动作：`下载` / `外部打开`

### 编码不兼容态

1. 标题：`当前格式可以识别，但当前环境无法解码`
2. 动作：`外部打开`

### 加载失败态

1. 标题：`媒体加载失败`
2. 说明：展示错误摘要
3. 动作：`重试` / `下载`

## 3.6 本地与远程差异化提示

界面尽量统一，但要保留轻量来源提示：

1. 本地：`本地文件`
2. 远程：`远程文件`

远程文件额外展示：

1. 下载按钮常驻
2. 网络失败文案明确说明“远程读取失败”

## 4. 开发计划

## 4.1 阶段一：文件类型与读取层扩展

目标：

1. 先让本地和远程都能识别 `audio` / `video`
2. 补齐 MIME 推断和大文件保护

改动文件：

1. `soul-desktop/electron/workspace-files.mjs`
2. `soul-desktop/electron/cloud-manager.mjs`
3. `soul-desktop/src/desktop/types.ts`
4. `soul-desktop/tests/workspace-files.test.mjs`

交付内容：

1. `fileKindForPath()` 支持音频和视频
2. `guessPreviewKind()` 支持音频和视频
3. 本地/远程读取返回 `kind: 'audio' | 'video'`
4. 超过预览阈值时返回可降级状态

## 4.2 阶段二：本地工作区媒体预览

目标：

1. 本地文件先跑通音频/视频播放

改动文件：

1. `soul-desktop/src/desktop/components/DesktopPreviewPane.vue`
2. 新增 `soul-desktop/src/desktop/components/DesktopMediaPlayer.vue`

交付内容：

1. 音频预览分支
2. 视频预览分支
3. 全屏视频模态
4. 文件切换时自动暂停
5. 大文件和失败态

## 4.3 阶段三：远程工作区媒体预览

目标：

1. 把同样能力接到远程文件页

改动文件：

1. `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
2. 复用 `DesktopMediaPlayer.vue`

交付内容：

1. 远程音频播放
2. 远程视频播放
3. 远程大文件降级
4. 网络失败提示

## 4.4 阶段四：验证与收口

自动化验证：

1. `workspace-files.test.mjs` 增加音频/视频 kind 识别测试
2. 如条件允许，增加预览组件分支测试

手工验收矩阵：

1. 本地 `mp3`
2. 本地 `mp4`
3. 远程 `mp3`
4. 远程 `mp4`
5. 超阈值视频
6. 不兼容编码视频
7. 切换文件后自动暂停

构建验证：

1. `cd soul-desktop && npm run build`

## 4.5 工期建议

按最小闭环估算：

1. 阶段一：0.5d
2. 阶段二：1d
3. 阶段三：1d
4. 阶段四：0.5d

合计建议：

1. `3d` 左右可完成一版可用能力

## 5. 验收标准

满足以下条件即可认为该功能完成：

1. 本地和远程工作区都能识别常见音频和视频文件
2. 用户选中文件后，右侧预览面板可直接播放
3. 视频支持全屏预览
4. 文件过大时不会强行加载，而是明确降级
5. 不支持的编码能给出可理解提示，而不是空白预览区
6. 现有文本 / 图片 / PDF / ONLYOFFICE 逻辑不回退

## 6. 一句话结论

这个需求最合理的落法是：

1. 不新建“媒体模块”
2. 直接扩展现有文件预览系统
3. P0 用原生播放器和大小保护快速上线
4. 后续再考虑 blob URL、流式加载和更重的媒体能力

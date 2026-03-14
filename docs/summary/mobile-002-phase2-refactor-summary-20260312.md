# Soul Mobile Phase 2 重构总结与下阶段计划

> 更新时间：2026-03-12
> 适用范围：`soul-mobile` Phase 2（基于 Phase 1 Alpha 的整体重构）

## 1. 阶段结论

本阶段对 `soul-mobile` 进行了一次全面的 **功能精简 + 视觉重构 + 架构优化**，从 Phase 1 的"可测试 Alpha"进入了"品牌统一、链路精简的 Beta 候选版"。

核心变化：

| 维度 | Phase 1 Alpha | Phase 2 重构后 |
| --- | --- | --- |
| 功能定位 | 全功能移动运维客户端 | 聊天优先的轻量客户端 |
| 视觉主题 | 独立配色（Indigo 紫蓝） | 与 soul-ui 统一（Green + White） |
| 暗色模式 | 基础支持 | 完整支持（含 web 端过渡无白闪） |
| 导航结构 | 底部 Tab（Shells / Files / Settings） | 单栈结构（Shell列表 → 聊天 / 设置 / 文件） |
| 登录页 | DingTalk + 密码 + 调试信息 + 介绍卡片 | 仅密码登录，品牌 Logo 居中 |
| 设置页 | 诊断工具 + 缓存管理 + API 文档 | 个人信息 + 主题切换 + 退出登录 |
| 默认后端 | `http://127.0.0.1:8000` | `https://soulstore.ciqtek.com` |
| Web 端导航 | Native Stack（闪白屏） | JS Stack + 动态 body 背景同步 |

## 2. 本阶段已完成内容

### 2.1 功能精简

- **移除底部 Tab 导航**：删除 `MainTabs.js`，改为纯 Stack 导航，Shell 列表即主页
- **移除 DingTalk 登录 UI**：登录页仅保留用户名/密码表单，DingTalk API 代码保留但无入口
- **移除登录页装饰元素**：去掉 hero pills、介绍卡片、页脚信息
- **精简设置页**：移除诊断信息复制/分享、API 文档打开、缓存清理、会话校验等调试功能，保留核心的个人信息 + 主题切换 + 退出登录
- **精简配置常量**：移除 `DINGTALK_CONFIG`、`DEPLOY_STATUS`、未使用的 Shell 类型枚举

### 2.2 视觉重构：绿色主题统一

- **亮色主题**：primary `#16a34a`，surface `#f3f8f3`，与 soul-ui 色板对齐
- **暗色主题**：primary `#31d26d`，background `#121212`，surface `#1e1e1e`，纯中性暗底
- **新增 `primarySoft` 色值**：用于头像背景、高亮区域等低饱和度场景
- **更新 app.json**：splash / adaptive-icon / web 背景色统一为 `#f3f8f3`
- **更新 Cards 组件**：阴影色从 `#0f172a`（蓝调）改为 `#0b2214`（绿调）

### 2.3 API 与数据修复

- **分页格式适配**：`listShells()` / `listOpenClawInstances()` 兼容后端 `{ total, items }` 分页响应格式，修复进入聊天页即报错的问题
- **默认 API 地址**：fallback 从 `http://127.0.0.1:8000` 改为 `https://soulstore.ciqtek.com`

### 2.4 Web 端白闪修复

问题：Web 端从聊天页返回列表页时，屏幕间隙会闪过白色背景。暗色模式下尤为明显。

经过多轮排查，最终方案：

1. **Web 端使用 JS Stack Navigator**（`createStackNavigator`）替代 Native Stack（`createNativeStackNavigator`）
   - Native Stack 依赖 `react-native-screens`，在屏幕销毁/创建过程中存在底层 div 背景为白色的间隙
   - JS Stack 用纯 absolute positioning 管理屏幕堆叠，无 detach 闪烁
   - Native 端继续使用 Native Stack 以获得最佳性能
2. **注入 `<style>` 元素**：在 JS 加载前通过 `@media (prefers-color-scheme: dark)` 为 `html/body/#root` 设置初始背景色
3. **动态同步 body 背景**：`AppShell` 中通过 `useEffect` 在主题切换时同步 `document.body.style.backgroundColor`，确保暗色模式下过渡间隙不会露出白底

### 2.5 导航结构重构

**之前（Phase 1）**：
```
BottomTabs
├── Shells (Tab)
├── Files (Tab)
└── Settings (Tab)
    └── Stack: Chat, FileBrowser, FileViewer
```

**现在（Phase 2）**：
```
Stack Navigator
├── Main (ShellsScreen，含右上角 ⚙️ 进入设置)
├── Settings
├── Chat (含内置文件抽屉)
├── FileBrowser
└── FileViewer
```

Shell 列表页新增顶部齿轮按钮直接进入设置，无需独立 Tab。文件管理入口收归到聊天内的文件抽屉。

## 3. 当前代码结构

```
soul-mobile/
├── App.js                          # 根组件：导航 + 主题 + 认证
├── app.json                        # Expo 配置
├── src/
│   ├── screens/
│   │   ├── LoginScreen.js          # 登录页（用户名/密码）
│   │   ├── ShellsScreen.js         # 主页：OpenClaw 实例列表
│   │   ├── ChatScreen.js           # 聊天页（SSE 流式 + 多会话 + 文件抽屉）
│   │   ├── SettingsScreen.js       # 设置页（个人信息 + 主题 + 退出）
│   │   ├── FileBrowserScreen.js    # 文件浏览器（目录导航 + 上传/删除）
│   │   ├── FileViewerScreen.js     # 文件查看/编辑（Markdown 预览）
│   │   └── FilesScreen.js          # ⚠️ 已废弃，无任何入口引用
│   ├── api/
│   │   ├── client.js               # Axios 实例 + Token 拦截器
│   │   ├── auth.js                 # 登录/登出/刷新/DingTalk（API 保留）
│   │   ├── shells.js               # Shell/OpenClaw 列表（含分页兼容）
│   │   ├── chat.js                 # 聊天消息/会话/SSE 流
│   │   └── files.js                # 文件 CRUD（通过 Core 代理到实例）
│   ├── contexts/
│   │   ├── AuthContext.js          # 认证状态（登录/登出/Token 管理）
│   │   └── ThemeContext.js         # 主题状态（亮/暗/跟随系统）
│   ├── components/ui/
│   │   ├── Cards.js                # 通用卡片组件
│   │   └── Actions.js              # 按钮/状态徽章/操作行组件
│   ├── constants/
│   │   └── config.js               # API 地址解析 + 应用常量
│   ├── utils/
│   │   ├── storage.js              # 跨平台存储封装
│   │   └── shellAvailability.js    # ⚠️ 仅被废弃的 FilesScreen 引用
│   └── __tests__/                  # Jest 测试（6 个测试文件）
```

## 4. 残留待清理项

| 文件 | 状态 | 原因 |
| --- | --- | --- |
| `src/screens/FilesScreen.js` | 废弃 | 底部 Tab 移除后无入口引用 |
| `src/utils/shellAvailability.js` | 废弃 | 仅被 FilesScreen 和其测试引用 |
| `src/__tests__/shellAvailability.test.js` | 废弃 | 测试已废弃的工具函数 |
| `src/navigation/MainTabs.js` | 已删除 | 底部 Tab 导航已在 Phase 2 中移除 |
| `src/api/auth.js` 中 `loginWithDingtalk` | 冗余 | API 函数保留但无 UI 入口 |
| `src/contexts/AuthContext.js` 中 DingTalk 相关 | 冗余 | Context 方法保留但无调用者 |

建议：在下阶段开始时统一清理，删除废弃文件，移除 DingTalk 死代码。

## 5. 与 SoulStore 整体进度的对齐

根据项目文档，SoulStore 整体进度：

| 里程碑 | 状态 | 说明 |
| --- | --- | --- |
| Phase 1-9（功能开发） | ✅ 已完成 | 90+ API、14 次迁移、460+ 测试、5 个 LLM 适配器 |
| Release 1.0 MVP（P0） | 🚧 进行中 | 生产部署、组织隔离、限流、健康检查 |
| Release 1.1（P1） | 📋 规划中 | DingTalk SSO、跨运行时技能、Soul Desktop |
| Soul Mobile Phase 1 | ✅ 已完成 | Alpha 版本，可持续测试 |
| **Soul Mobile Phase 2** | **✅ 已完成** | **重构版本，品牌统一，链路精简** |

Soul Mobile 当前定位：**Release 1.0 的移动端轻量补充**，不作为 1.0 Release 的阻塞项，但需要在 Release 1.1 前达到可对外展示的状态。

## 6. 下阶段计划：Phase 3 — 体验打磨与生产就绪

### 目标

从"可用"到"好用"，从"开发者自测"到"可以交给产品/测试同事日常使用"。

### Sprint A：清理与稳固（约 1 周）

| 编号 | 任务 | 优先级 | 说明 |
| --- | --- | --- | --- |
| A-1 | 删除废弃代码 | P0 | 清理 FilesScreen、shellAvailability、DingTalk 死代码 |
| A-2 | 测试修复与补齐 | P0 | 修复因重构导致的测试断裂，为 ShellsScreen、LoginScreen 补充基础测试 |
| A-3 | ChatScreen 状态拆分 | P1 | 将 2800+ 行的 ChatScreen 拆分为 `useChatSession` / `useChatStream` / `useChatAttachments` hooks |
| A-4 | 错误边界 | P1 | 为 ChatScreen、FileBrowser 增加 ErrorBoundary，防止单页崩溃导致整个 App 白屏 |

### Sprint B：聊天体验增强（约 1-2 周）

| 编号 | 任务 | 优先级 | 说明 |
| --- | --- | --- | --- |
| B-1 | 代码块复制按钮 | P0 | Markdown 代码块增加一键复制 |
| B-2 | 新消息悬浮提示 | P0 | 不在底部时显示"有新消息"按钮，点击滚到底 |
| B-3 | 附件上传进度 | P1 | 显示上传百分比，失败时支持重试 |
| B-4 | 图片全屏预览 | P1 | 点击聊天内图片可全屏查看，支持缩放手势 |
| B-5 | 消息长按菜单 | P2 | 复制文本、重新发送、删除等操作 |

### Sprint C：文件与设置补齐（约 1 周）

| 编号 | 任务 | 优先级 | 说明 |
| --- | --- | --- | --- |
| C-1 | 新建目录 | P0 | FileBrowser 支持创建文件夹 |
| C-2 | 文件/目录重命名 | P0 | 长按或右滑触发重命名 |
| C-3 | 文件下载 | P1 | 将远程文件保存到本地 |
| C-4 | 密码修改 | P1 | 设置页支持修改当前账号密码 |
| C-5 | 多环境切换 | P2 | 设置页支持切换后端 API 地址（dev / staging / production） |

### Sprint D：发布准备（约 1 周）

| 编号 | 任务 | 优先级 | 说明 |
| --- | --- | --- | --- |
| D-1 | App Icon 与 Splash 定稿 | P0 | 设计正式的应用图标和启动画面 |
| D-2 | EAS Build 配置 | P0 | 配置 Expo Application Services，产出 iOS/Android 安装包 |
| D-3 | Web 部署优化 | P1 | Gzip + CDN + 正式域名 |
| D-4 | 版本号管理 | P1 | 接入语义化版本，app.json version 与 git tag 对齐 |
| D-5 | 性能基准测试 | P2 | 聊天长列表滚动流畅度、SSE 重连恢复时间 |

## 7. 技术债务与风险

| 风险 | 影响 | 缓解措施 |
| --- | --- | --- |
| ChatScreen 2800+ 行单文件 | 维护困难，改一处牵全身 | Sprint A 拆分为 hooks |
| Web 端 JS Stack 性能 | 屏幕多时可能不如 Native Stack 流畅 | 当前屏幕数量少（<6），暂无问题；如后续增加屏幕需评估 |
| DingTalk 代码残留 | 增加代码理解成本 | Sprint A 清理 |
| 单一认证方式 | 生产环境可能需要更多登录方式 | Release 1.1 的 DingTalk SSO 计划已就绪 |
| 无离线能力 | 弱网/断网时完全不可用 | 当前阶段接受，后续可加消息本地缓存 |

## 8. 结论

Phase 2 完成了 soul-mobile 从"功能探索期"到"品牌统一期"的跨越：

1. **做减法**：移除底部 Tab、DingTalk 登录 UI、调试工具、装饰元素，聚焦到"打开 → 选实例 → 聊天"的核心路径
2. **统一品牌**：与 soul-ui 共享绿色主题色板，亮暗模式完整支持
3. **修复体验**：解决了 API 分页格式不兼容、Web 端导航白闪两个阻塞性问题
4. **架构优化**：Web 端切换到 JS Stack，消除 react-native-screens 的过渡闪烁

下阶段（Phase 3）的重点是**体验打磨**和**发布准备**，目标是在 Release 1.1 前达到可对外展示的移动端产品水平。

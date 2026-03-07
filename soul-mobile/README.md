# Soul Mobile App

Soul Mobile 是 SoulStore AI 灵魂管理平台的移动端应用，支持 iOS 和 Android 双平台。

## 功能特性

### 1. 用户认证
- ✅ 用户名/密码登录
- ✅ 钉钉扫码登录（开发中）
- ✅ Token 自动刷新
- ✅ 安全存储登录凭证

### 2. Shells 管理
- ✅ 查看用户下属的 Shell 列表
- ✅ 显示 Shell 类型、状态、健康信息
- ✅ 查看 OpenClaw 实例详情
- ✅ 支持 OpenClaw、Nanobot 等 Shell 类型

### 3. 实时聊天
- ✅ 与 Shell 实例进行实时对话
- ✅ 支持 Markdown 渲染
- ✅ 流式消息输出（SSE）
- ✅ 断线自动重连
- ✅ 多会话管理

### 4. 文件管理
- ✅ 浏览 OpenClaw 实例文件系统
- ✅ 查看文本文件内容（支持 Markdown 预览）
- ✅ 编辑和保存文件
- ✅ 删除文件
- ✅ 面包屑导航

### 5. 用户设置
- ✅ 深色/浅色主题切换
- ✅ 用户信息查看
- ✅ 退出登录

## 技术栈

- **框架**: React Native + Expo
- **导航**: React Navigation (Bottom Tabs + Stack)
- **状态管理**: React Context + Hooks
- **HTTP 客户端**: Axios
- **安全存储**: Expo Secure Store
- **UI 组件**: 原生组件 + 自定义样式
- **Markdown 渲染**: react-native-markdown-display

## 项目结构

```
soul-mobile/
├── App.js                    # 应用入口
├── app.json                  # Expo 配置
├── package.json              # 依赖配置
├── src/
│   ├── api/                  # API 客户端
│   │   ├── auth.js           # 认证相关 API
│   │   ├── shells.js         # Shells 相关 API
│   │   ├── chat.js           # 聊天相关 API
│   │   ├── files.js          # 文件管理 API
│   │   └── client.js         # HTTP 客户端配置
│   ├── components/           # 共享组件
│   ├── constants/            # 常量配置
│   │   └── config.js         # 应用配置
│   ├── contexts/             # React Context
│   │   ├── AuthContext.js    # 认证上下文
│   │   └── ThemeContext.js   # 主题上下文
│   ├── hooks/                # 自定义 Hooks
│   ├── navigation/           # 导航配置
│   │   └── MainTabs.js       # 底部导航
│   ├── screens/              # 页面组件
│   │   ├── LoginScreen.js    # 登录页
│   │   ├── ShellsScreen.js   # Shells 列表
│   │   ├── ChatScreen.js     # 聊天页
│   │   ├── FileBrowserScreen.js   # 文件浏览器
│   │   ├── FileViewerScreen.js    # 文件查看器
│   │   ├── FilesScreen.js    # 文件管理入口
│   │   └── SettingsScreen.js # 设置页
│   └── types/                # TypeScript 类型
└── __tests__/                # 测试文件
```

## 快速开始

### 环境要求

- Node.js >= 18
- npm >= 9 或 yarn >= 1.22
- Expo CLI: `npm install -g expo-cli`
- iOS: macOS + Xcode (用于 iOS 模拟器/真机)
- Android: Android Studio (用于 Android 模拟器/真机)

### 安装依赖

```bash
cd soul-mobile
npm install
```

### 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，配置 API 地址
```

### 启动开发服务器

```bash
# iOS
npm run ios

# Android
npm run android

# Web
npm run web
```

### 运行测试

```bash
# 运行所有测试
npm test

# 带覆盖率报告
npm test -- --coverage
```

## 构建发布

### iOS

```bash
eas build --platform ios
```

### Android

```bash
eas build --platform android
```

## API 集成说明

应用通过 REST API 与 SoulStore Core 进行通信：

- **认证**: `/api/v1/auth/*`
- **Shells**: `/api/v1/shells/*`
- **聊天**: `/api/v1/chat/*`
- **文件**: `/api/v1/shells/{id}/files/*`

详细 API 文档请参考 SoulStore Core 项目。

## 安全性

1. **Token 存储**: 使用 `expo-secure-store` 安全存储 JWT Token
2. **自动刷新**: Token 过期前自动刷新
3. **HTTPS**: 生产环境强制使用 HTTPS
4. **输入验证**: 所有用户输入都经过验证

## 已知问题

1. 钉钉登录需要在真机上测试（需要钉钉 App 支持）
2. 大文件下载可能需要额外的内存优化
3. 部分 Markdown 扩展语法支持有限

## 路线图

- [ ] 图片上传和预览
- [ ] 推送通知
- [ ] 离线模式
- [ ] 生物识别登录（Face ID / Touch ID）
- [ ] 语音输入
- [ ] 深色模式优化

## 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 许可证

MIT License - 详见 [LICENSE](../LICENSE) 文件

## 联系

- 项目主页: https://github.com/soulstore/soul-mobile
- 问题反馈: https://github.com/soulstore/soul-mobile/issues

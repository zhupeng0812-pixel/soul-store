# Soul Mobile 快速开始指南

## 1. 环境准备

### 1.1 安装 Node.js

```bash
# 使用 nvm 安装 Node.js 18+
nvm install 18
nvm use 18
```

### 1.2 安装 Expo CLI

```bash
npm install -g expo-cli
```

### 1.3 安装移动端开发工具

**iOS (macOS 必需)**:
- 安装 Xcode (App Store)
- 安装 Xcode Command Line Tools: `xcode-select --install`

**Android**:
- 安装 Android Studio
- 配置 Android SDK
- 创建虚拟设备 (AVD)

## 2. 项目启动

### 2.1 安装依赖

```bash
cd soul-mobile
npm install
```

### 2.2 配置 API 地址

```bash
cp .env.example .env
# 编辑 .env 文件，设置同机服务器地址
```

示例 `.env`:
```
EXPO_PUBLIC_SERVER_URL=http://192.168.x.x:5174
EXPO_PUBLIC_API_PORT=8000

# 或者直接写死 API 地址
# EXPO_PUBLIC_API_URL=http://192.168.x.x:8000
```

### 2.3 启动开发服务器

```bash
# iOS 模拟器
npm run ios

# Android 模拟器
npm run android

# Web 浏览器
npm run web
```

## 3. 项目结构速览

```
soul-mobile/
├── App.js                 # 应用入口
├── src/
│   ├── api/              # API 客户端
│   ├── contexts/         # React Context
│   ├── navigation/       # 导航配置
│   ├── screens/          # 页面组件
│   └── constants/        # 常量配置
└── package.json
```

## 4. 核心功能

| 功能 | 入口 | 说明 |
|-----|------|------|
| 登录 | 启动页 | 用户名/密码登录 |
| Shells 列表 | 底部导航 - Shells | 查看用户下属 Shells |
| 聊天 | 点击 Shell 卡片 | 与 Shell 实时对话 |
| 文件管理 | 底部导航 - 文件 | 浏览 OpenClaw 文件 |
| 设置 | 底部导航 - 设置 | 主题切换、退出登录 |

## 5. 测试

```bash
# 运行单元测试
npm test

# 运行特定测试文件
npm test -- api.test.js
```

## 6. 常见问题

### 6.1 Metro bundler 启动失败

```bash
# 清除缓存
npx expo start --clear
```

### 6.2 iOS 构建失败

```bash
# 安装 iOS 依赖
cd ios && pod install && cd ..
```

### 6.3 API 连接失败

- 检查 `.env` 中的 `EXPO_PUBLIC_SERVER_URL` 或 `EXPO_PUBLIC_API_URL`
- 确保 SoulStore Core 服务已启动
- 检查网络连接和防火墙设置

### 6.4 模拟器无法访问本地 API

使用特殊的 URL:
- iOS Simulator: `http://localhost:8000`
- Android Emulator: `http://10.0.2.2:8000`
- 真机: 使用电脑 IP 地址 `http://192.168.x.x:8000`

推荐做法:
- 真机和同机部署时，优先配置 `EXPO_PUBLIC_SERVER_URL=http://<前端IP>:5174`
- 移动端会自动复用同一个 IP，并通过 `EXPO_PUBLIC_API_PORT` 访问后端

## 7. 生产构建

### 7.1 使用 EAS Build

```bash
# 安装 EAS CLI
npm install -g eas-cli

# 登录 Expo 账户
eas login

# 配置项目
eas build:configure

# 构建 iOS
eas build --platform ios

# 构建 Android
eas build --platform android
```

### 7.2 本地构建

```bash
# iOS
expo run:ios --configuration Release

# Android
expo run:android --variant release
```

## 8. 调试技巧

### 8.1 使用 React Native Debugger

```bash
# 安装
brew install --cask react-native-debugger

# 启动
open "rndebugger://set-debugger-loc?host=localhost&port=8081"
```

### 8.2 日志查看

```bash
# 查看设备日志
npx react-native log-ios    # iOS
npx react-native log-android # Android
```

### 8.3 热重载

在开发服务器中按:
- `r` - 重新加载
- `m` - 打开开发者菜单
- `d` - 打开调试器

## 9. 下一步

1. 阅读 [README.md](./README.md) 了解完整功能
2. 阅读 [DEVELOPMENT_REPORT.md](./DEVELOPMENT_REPORT.md) 了解技术细节
3. 查看 `src/__tests__/` 了解测试用例

## 10. 支持与反馈

如有问题，请:
1. 查看 [README.md](./README.md) 的"已知问题"部分
2. 检查日志输出
3. 联系开发团队

---

**祝您开发顺利！** 🚀

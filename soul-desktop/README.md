# Soul Desktop

独立的桌面端客户端项目，不再依赖 `soul-ui` 的应用壳。

## 开发

```bash
cd soul-desktop
npm install
npm run desktop:dev
```

Windows 开发环境更稳定的方式是走下面这个启动脚本。它会等到 Vite 页面真正可访问后再启动 Electron，并把日志写到 `soul-desktop/.logs`。

```bash
cd soul-desktop
npm run desktop:dev:windows
```

## 构建

```bash
cd soul-desktop
npm run build
npm run desktop:build
```

Windows 打安装包默认走签名校验：

```bash
cd soul-desktop
npm run desktop:pack
```

如果产物未签名，脚本会直接失败，因为这类安装包经常会被 Windows Smart App Control / SmartScreen 拦截。只在本机临时验证时，才使用 unsigned 打包：

```bash
cd soul-desktop
npm run desktop:pack:unsigned
```

要让安装包在默认 Windows 机器上可正常安装运行，仍然需要受信任的 Windows 代码签名。

## 目录

- `src/desktop`: 桌面端 renderer
- `electron`: Electron 主进程、preload、本地 runtime、云端适配
- `runtime-python`: 仅供 `soul-desktop` 使用的本地 Python runtime daemon，承载 ask / plan / agent
- `src/router`: 独立桌面路由入口

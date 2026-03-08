# Soul Desktop

独立的桌面端客户端项目，不再依赖 `soul-ui` 的应用壳。

## 开发

```bash
cd soul-desktop
npm install
npm run desktop:dev
```

## 构建

```bash
cd soul-desktop
npm run build
npm run desktop:build
```

## 目录

- `src/desktop`: 桌面端 renderer
- `electron`: Electron 主进程、preload、本地 runtime、云端适配
- `runtime-python`: 仅供 `soul-desktop` 使用的本地 Python runtime daemon，承载 ask / plan / agent
- `src/router`: 独立桌面路由入口

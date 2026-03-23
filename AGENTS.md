# Soul Store Project Rules

## Desktop 启动默认规则

- 启动 `desktop` 时，默认使用 `dev` 模式，除非用户明确要求 `build`、`pack`、`unsigned` 或安装包验证。
- 启动 `desktop` 时，应根据当前系统平台选择启动方式：
  - Windows / WSL：优先使用 Windows 启动链路
  - macOS：使用本地 `dev` 链路
- 如果平台上下文不明确，默认按 Windows 处理。
- 项目标准入口是：

```bash
cd soul-desktop
npm run desktop:dev
```

- 如需打开 DevTools：

```bash
cd soul-desktop
npm run desktop:dev:inspect
```

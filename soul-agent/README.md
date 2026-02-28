# Soul-Agent

SoulStore 终端客户端：设备注册为壳、灵魂拉取与同步、壳文件服务。

## 安装

在项目根目录使用 uv 安装（可编辑模式）：

```bash
cd soul-store
uv pip install -e soul-agent/
```

或从 soul-agent 目录：

```bash
cd soul-agent
uv sync
uv run soul-agent --help
```

## 配置

默认配置目录：`~/.soul-agent/`，可通过环境变量 `SOUL_AGENT_HOME` 覆盖。

首次使用：

```bash
soul-agent login --server https://your-core.example.com
soul-agent init
soul-agent list
soul-agent pull <soul-id> --adapter openclaw --path ~/.openclaw
soul-agent serve --port 8081
```

## 文档

- [Soul-Agent 设计与功能文档](../docs/soul-agent设计与功能文档.md)
- [Phase 1 MVP](../docs/phase-1-mvp.md)

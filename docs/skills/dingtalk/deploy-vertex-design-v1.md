# DingTalk Gateway Vertex Deployment Design V1

## 1. Goal

为 `services/dingtalk-gateway` 提供一套可重复执行的一键部署链路，目标服务器固定为 `vertex阿里云转发`，首版采用独立端口直出，不引入反向代理。

## 2. Deployment Target

- 服务器别名：`vertex阿里云转发`
- 服务器地址：`116.62.87.16`
- 远端根目录：`/opt/dingtalk-gateway`
- 服务端口：`8096`
- 健康检查地址：`http://127.0.0.1:8096/healthz`

## 3. Directory Layout

远端固定布局：

```text
/opt/dingtalk-gateway/
  app/
    Dockerfile
    pyproject.toml
    README.md
    app/
  .env
  docker-compose.yml
  data/
  logs/
  backups/<timestamp>/
```

说明：

- `app/` 放 gateway 构建上下文
- `.env` 保存真实运行配置
- `docker-compose.yml` 只管理 `dingtalk-gateway` 单服务
- `data/` 持久化 SQLite
- `backups/` 保存部署前的 compose 与 env

## 4. Local Artifacts

本地新增：

- `services/dingtalk-gateway/deploy/docker-compose.vertex.yml.tmpl`
- `services/dingtalk-gateway/tools/vertex_deploy.py`
- `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- `docs/skills/dingtalk/deployment-records.md`

## 5. Deploy Flow

1. 本地校验 gateway 所需文件完整
2. 从本地 `.env` 候选文件收集 `DINGTALK_GATEWAY_*` 变量
3. 生成远端 compose 文本
4. 打包 `services/dingtalk-gateway/`
5. 通过 `server-manager` 的 SSH 能力创建远端目录并上传代码包
6. 若远端 `.env` 不存在，则用本地收集到的 gateway 变量初始化
7. 备份远端已有 compose/env
8. 使用远端已缓存的 `core-soulstore-core:latest` 作为运行时镜像，通过 volume 挂载 gateway 代码
9. 执行 `docker compose up -d`
10. 通过远端本机 `healthz` 验证服务
11. 追加本地部署记录文档

## 6. Env Strategy

- 优先读取 `services/dingtalk-gateway/.env`
- 次选仓库根 `.env`
- 仅提取 gateway 相关键
- 远端 `.env` 已存在时不覆盖已有值
- 容器内数据库路径统一改为 `/data/dingtalk-gateway.sqlite3`
- 宿主机持久化目录固定为 `/opt/dingtalk-gateway/data`

## 7. Validation Scope

首版必须覆盖：

- 本地 dry-run：展示将要使用的服务器、目录、端口、env 键
- 远端只读校验：目录、端口占用、Docker 可用性、Python 可用性
- 实际部署验证：`docker compose up -d --build` + `healthz`

## 8. Non-Goals

本版不处理：

- 域名、TLS、Nginx/Caddy/Traefik
- 自动回滚
- 多环境矩阵
- 多服务器编排

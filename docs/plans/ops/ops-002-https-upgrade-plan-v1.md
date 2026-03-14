# OPS-002 HTTPS Upgrade Plan v1

## Summary

目标是在不推翻现有宿主机发布链路的前提下，为 SoulStore 增加标准 HTTPS 入口。

当前仓库已经具备以下前提：

1. `scripts/deploy/start.sh` 会在宿主机启动：
   - `soulstore-core`：`127.0.0.1:8000`
   - `soul-ui`：`127.0.0.1:7174`
2. `deploy/nginx/soulstore.conf` 已提供单域名反向代理模板
3. `deploy/env/soul-ui.env.example` 已支持同域 `/api/*` 反代模式
4. `soulstore-core` 已支持 OpenClaw 公网桥接地址使用 `wss://`

因此本次升级采用最小改动方案：

1. 继续保留 `scripts/deploy/*` 作为应用发布入口
2. 在宿主机前置 `Nginx` 监听 `80/443`
3. 使用 `Let's Encrypt + certbot` 自动签发与续期证书
4. 对外统一使用 `https://soulstore.ciqtek.com`

## Implementation Changes

### 1. Nginx 入口层

将现有 `deploy/nginx/soulstore.conf` 从纯 HTTP 反代升级为生产可用的 TLS 配置：

1. `listen 80` 保留兼容层：
   - `/.well-known/acme-challenge/` 供 ACME 验证
   - `/api/*` 与 `/health` 继续反代 Core，兼容历史 HTTP / WS 客户端
   - 其他页面流量统一跳转到 HTTPS
2. 增加 `listen 443 ssl http2`
3. 配置证书路径：
   - `/etc/letsencrypt/live/soulstore.ciqtek.com/fullchain.pem`
   - `/etc/letsencrypt/live/soulstore.ciqtek.com/privkey.pem`
4. 保持反代路径不变：
   - `/api/` -> `127.0.0.1:8000`
   - `/health` -> `127.0.0.1:8000`
   - `/assets/` -> `127.0.0.1:7174`
   - `/` -> `127.0.0.1:7174`
5. 保留 WebSocket upgrade 头，确保 Bridge 正常工作
6. 对 API 关闭代理缓冲，避免 SSE/流式输出被缓存

### 2. 应用环境变量

部署环境同步切换为 HTTPS 语义：

1. `output/deploy/shared/env/soul-ui.env`
   - `VITE_API_BASE_URL=` 继续留空，前端通过同域 `/api/*` 访问
2. `output/deploy/shared/env/soulstore-core.env`
   - `SOULSTORE_BRIDGE_WS_URL=ws://127.0.0.1:8000/api/v1/bridge/ws`
   - `SOULSTORE_BRIDGE_WS_URL_PUBLIC=wss://soulstore.ciqtek.com/api/v1/bridge/ws`
   - `SOULSTORE_CORE_URL_FOR_SIDECAR=https://soulstore.ciqtek.com`
   - 若启用钉钉登录：
     `SOULSTORE_DINGTALK_REDIRECT_URI=https://soulstore.ciqtek.com/login/callback`

### 3. 证书签发与续期

证书由宿主机 `certbot` 管理，不并入 release 包：

1. 首次签发使用 `certbot --nginx -d soulstore.ciqtek.com`
2. 依赖系统 `systemd timer` 或 `cron` 自动续期
3. 续期后自动 reload `nginx`
4. 证书生命周期按 Let's Encrypt 当前默认策略处理，运维侧必须依赖自动续期而非手工续期

### 4. 发布与回滚

应用发布流程保持不变：

1. `bash scripts/deploy/build-release.sh`
2. `bash scripts/deploy/activate-release.sh`
3. `bash scripts/deploy/restart.sh`

HTTPS 层与 release 解耦：

1. release 回滚不应触碰证书目录
2. Nginx 配置需要独立可测试、可 reload
3. 若证书或 Nginx 配置异常，可先回退到 HTTP 内网服务，应用本身无需回滚

### 5. 存量实例迁移

HTTPS 入口生效后，仍需处理已部署实例中硬编码的旧地址：

1. 将本机或远端 OpenClaw 配置中的
   `ws://<旧地址>:8000/api/v1/bridge/ws`
   替换为
   `wss://soulstore.ciqtek.com/api/v1/bridge/ws`
2. 将 `soul-agent` 的
   `SOULSTORE_SERVER_URL=http://<旧地址>:8000`
   替换为
   `SOULSTORE_SERVER_URL=https://soulstore.ciqtek.com`
3. 对已运行实例执行重启或重新部署，使新配置生效
4. 在确认全部实例迁移完成前，不要立刻关闭 `8000` 的旧入口

## Acceptance Criteria

1. `http://soulstore.ciqtek.com` 自动跳转到 `https://soulstore.ciqtek.com`
2. `https://soulstore.ciqtek.com/` 可正常打开前端页面
3. `https://soulstore.ciqtek.com/health` 返回成功
4. 浏览器访问页面时无 Mixed Content 报错
5. `/api/*` 接口通过 HTTPS 正常工作
6. `wss://soulstore.ciqtek.com/api/v1/bridge/ws` 可被远端实例正常连接
7. `certbot renew --dry-run` 通过

## Assumptions

1. 域名 `soulstore.ciqtek.com` 已解析到目标服务器公网 IP
2. 目标服务器允许入站 `80/tcp` 与 `443/tcp`
3. 当前生产仍采用仓库内 `scripts/deploy/*` 方案，而非独立容器化入口
4. HTTPS 终止放在目标服务器本机 Nginx，而非云 SLB/CDN

#!/usr/bin/env bash
# ECS 手动初始化脚本 —— 在 ECS 上执行以准备 OpenClaw 运行环境
# 用法: ssh root@<ecs-ip> 'bash -s' < init-ecs.sh
set -euo pipefail

PLUGIN_DIR="/opt/soulstore/plugins/soul-bridge"
INSTANCES_DIR="/opt/soulstore/instances"
IMAGE="ghcr.io/openclaw/openclaw:latest"

echo "==> [1/5] 安装 Docker ..."
if ! command -v docker &>/dev/null; then
  curl -fsSL https://get.docker.com | sh
  systemctl enable docker
  systemctl start docker
  echo "    Docker 已安装"
else
  echo "    Docker 已存在: $(docker --version)"
fi

echo "==> [2/5] 安装 Docker Compose plugin ..."
if ! docker compose version &>/dev/null; then
  apt-get update -qq && apt-get install -y -qq docker-compose-plugin 2>/dev/null || {
    COMPOSE_VERSION=$(curl -s https://api.github.com/repos/docker/compose/releases/latest | grep -oP '"tag_name": "\K[^"]+')
    curl -fsSL "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-$(uname -m)" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  }
  echo "    Docker Compose 已安装"
else
  echo "    Docker Compose 已存在: $(docker compose version)"
fi

echo "==> [3/5] 拉取 OpenClaw 镜像 ..."
docker pull "$IMAGE"
echo "    镜像已就绪"

echo "==> [4/5] 创建目录结构 ..."
mkdir -p "$PLUGIN_DIR"
mkdir -p "$INSTANCES_DIR"
echo "    $PLUGIN_DIR"
echo "    $INSTANCES_DIR"

echo "==> [5/5] 部署 soul-bridge-plugin ..."
echo "    请手动将编译后的 soul-bridge-plugin dist 目录拷贝到:"
echo "    $PLUGIN_DIR/"
echo ""
echo "    示例: scp -r ./soul-bridge-plugin/dist/* root@<this-ecs>:$PLUGIN_DIR/"
echo "    需要的文件: index.js, bridge-service.js, ws-client.js 等"

echo ""
echo "==> 初始化完成！ECS 已准备好运行 OpenClaw 实例。"
echo "    接下来请在 SoulStore 管理界面中注册此 ECS 并创建 OpenClaw 实例。"

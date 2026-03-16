#!/usr/bin/env bash
# 一键启动 SoulStore 开发环境：PostgreSQL + 迁移 + Seed + API 服务
# 用法：在项目根目录执行 ./scripts/dev-start.sh 或 bash scripts/dev-start.sh

set -e

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CORE_DIR="$REPO_ROOT/soulstore-core"

cd "$REPO_ROOT"

echo "==> 1. 启动 PostgreSQL..."
docker compose up -d postgres 2>/dev/null || docker-compose up -d postgres 2>/dev/null || true

echo "==> 2. 等待数据库就绪..."
for i in {1..30}; do
  if docker compose exec -T postgres pg_isready -U soulstore -q 2>/dev/null \
    || docker-compose exec -T postgres pg_isready -U soulstore -q 2>/dev/null; then
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "错误: PostgreSQL 未在预期时间内就绪"
    exit 1
  fi
  sleep 1
done
echo "    数据库已就绪"

cd "$CORE_DIR"
echo "==> 3. 安装依赖..."
uv sync --quiet

echo "==> 4. 执行数据库迁移..."
uv run alembic upgrade head

echo "==> 5. 初始化种子数据（superadmin + 内置模板）..."
PYTHONIOENCODING=utf-8 uv run python -m seeds.seed 2>/dev/null || true

echo "==> 6. 清理旧 API 进程..."
existing_pids="$(lsof -tiTCP:8000 -sTCP:LISTEN 2>/dev/null || true)"
if [ -n "$existing_pids" ]; then
  echo "    关闭旧的 8000 监听进程: $existing_pids"
  kill $existing_pids 2>/dev/null || true
  sleep 1
fi

echo "==> 7. 启动 API 服务 (http://127.0.0.1:8000)..."
echo "    接口文档: http://127.0.0.1:8000/docs"
echo "    默认账号: admin / admin123"
echo ""
exec uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

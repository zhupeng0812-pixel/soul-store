#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEPLOY_ROOT="${SOUL_DEPLOY_ROOT:-$REPO_ROOT/output/deploy}"
RELEASES_DIR="$DEPLOY_ROOT/releases"
SHARED_DIR="$DEPLOY_ROOT/shared"
ENV_DIR="$SHARED_DIR/env"
LOG_DIR="$SHARED_DIR/logs"
RUN_DIR="$SHARED_DIR/run"
CURRENT_LINK="$DEPLOY_ROOT/current"

POSTGRES_COMPOSE_FILE="${SOUL_DEPLOY_POSTGRES_COMPOSE_FILE:-$REPO_ROOT/deploy/docker-compose.postgres.yml}"
POSTGRES_ENV_FILE="${SOUL_DEPLOY_POSTGRES_ENV_FILE:-$ENV_DIR/postgres.env}"
CORE_ENV_FILE="${SOUL_DEPLOY_CORE_ENV_FILE:-$ENV_DIR/soulstore-core.env}"
UI_ENV_FILE="${SOUL_DEPLOY_UI_ENV_FILE:-$ENV_DIR/soul-ui.env}"

POSTGRES_ENV_EXAMPLE="$REPO_ROOT/deploy/env/postgres.env.example"
CORE_ENV_EXAMPLE="$REPO_ROOT/deploy/env/soulstore-core.env.example"
UI_ENV_EXAMPLE="$REPO_ROOT/deploy/env/soul-ui.env.example"

# Make common user-level package manager bins visible to non-login shells.
for candidate in "$HOME/.local/bin" "$HOME/.cargo/bin" "$HOME/bin"; do
  if [[ -d "$candidate" && ":$PATH:" != *":$candidate:"* ]]; then
    PATH="$candidate:$PATH"
  fi
done
export PATH

log() {
  echo "==> $*"
}

warn() {
  echo "WARN: $*" >&2
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "缺少命令: $1"
}

ensure_deploy_dirs() {
  mkdir -p "$RELEASES_DIR" "$ENV_DIR" "$LOG_DIR" "$RUN_DIR"
}

copy_example_if_missing() {
  local src="$1"
  local dst="$2"
  if [[ ! -f "$dst" ]]; then
    cp "$src" "$dst"
  fi
}

load_env_file() {
  local file="$1"
  if [[ -f "$file" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$file"
    set +a
  fi
}

resolve_current_release() {
  [[ -L "$CURRENT_LINK" ]] || die "当前没有激活的 release，请先执行 scripts/deploy/activate-release.sh"
  readlink "$CURRENT_LINK"
}

pid_is_running() {
  local pid_file="$1"
  [[ -f "$pid_file" ]] || return 1
  local pid
  pid="$(cat "$pid_file" 2>/dev/null || true)"
  [[ -n "$pid" ]] || return 1
  kill -0 "$pid" >/dev/null 2>&1
}

stop_pid_file() {
  local name="$1"
  local pid_file="$2"
  if ! pid_is_running "$pid_file"; then
    rm -f "$pid_file"
    return 0
  fi

  local pid
  pid="$(cat "$pid_file")"
  log "停止 ${name} (pid=${pid})"
  kill "$pid" >/dev/null 2>&1 || true
  for _ in $(seq 1 20); do
    if ! kill -0 "$pid" >/dev/null 2>&1; then
      rm -f "$pid_file"
      return 0
    fi
    sleep 1
  done

  warn "${name} 未在预期时间内退出，发送 SIGKILL"
  kill -9 "$pid" >/dev/null 2>&1 || true
  rm -f "$pid_file"
}

compose_cmd() {
  if docker compose version >/dev/null 2>&1; then
    docker compose "$@"
    return
  fi
  if command -v docker-compose >/dev/null 2>&1; then
    docker-compose "$@"
    return
  fi
  die "缺少 docker compose / docker-compose"
}

postgres_compose() {
  compose_cmd --env-file "$POSTGRES_ENV_FILE" -f "$POSTGRES_COMPOSE_FILE" "$@"
}

derive_database_url_if_needed() {
  if [[ -n "${SOULSTORE_DATABASE_URL:-}" ]]; then
    export SOULSTORE_DATABASE_URL
    return
  fi

  local db_user="${SOUL_DEPLOY_DB_USER:-soulstore}"
  local db_password="${SOUL_DEPLOY_DB_PASSWORD:-soulstore_dev}"
  local db_host="${SOUL_DEPLOY_DB_HOST:-127.0.0.1}"
  local db_port="${SOUL_DEPLOY_DB_PORT:-5432}"
  local db_name="${SOUL_DEPLOY_DB_NAME:-soulstore}"
  export SOULSTORE_DATABASE_URL="postgresql+asyncpg://${db_user}:${db_password}@${db_host}:${db_port}/${db_name}"
}

wait_for_postgres() {
  local wait_seconds="${SOUL_DEPLOY_DB_WAIT_SECONDS:-30}"
  local db_user="${SOUL_DEPLOY_DB_USER:-soulstore}"
  for _ in $(seq 1 "$wait_seconds"); do
    if postgres_compose exec -T postgres pg_isready -U "$db_user" -q >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  die "PostgreSQL 未在 ${wait_seconds}s 内就绪"
}

query_postgres_setting() {
  local setting_name="$1"
  local db_user="${SOUL_DEPLOY_DB_USER:-soulstore}"
  local db_password="${SOUL_DEPLOY_DB_PASSWORD:-soulstore_dev}"
  local db_host="${SOUL_DEPLOY_DB_HOST:-127.0.0.1}"
  local db_port="${SOUL_DEPLOY_DB_PORT:-5432}"
  local db_name="${SOUL_DEPLOY_DB_NAME:-soulstore}"

  if postgres_compose ps --services --status running 2>/dev/null | grep -qx "postgres"; then
    postgres_compose exec -T postgres \
      psql -U "$db_user" -d "$db_name" -Atc "show ${setting_name};" 2>/dev/null || true
    return
  fi

  if ! command -v psql >/dev/null 2>&1; then
    return
  fi

  PGCONNECT_TIMEOUT=3 \
  PGPASSWORD="$db_password" \
  psql \
    -h "$db_host" \
    -p "$db_port" \
    -U "$db_user" \
    -d "$db_name" \
    -Atc "show ${setting_name};" 2>/dev/null || true
}

wait_for_http() {
  local url="$1"
  local wait_seconds="$2"
  if ! command -v curl >/dev/null 2>&1; then
    warn "未安装 curl，跳过 HTTP 健康检查: $url"
    return 0
  fi
  for _ in $(seq 1 "$wait_seconds"); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

local_port_in_use() {
  local port="$1"
  python3 - "$port" <<'PY'
import socket
import sys

port = int(sys.argv[1])
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.settimeout(0.5)
    code = sock.connect_ex(("127.0.0.1", port))
    raise SystemExit(0 if code == 0 else 1)
PY
}

ensure_local_port_free() {
  local port="$1"
  local service_name="$2"
  if local_port_in_use "$port"; then
    die "${service_name} 端口 ${port} 已被占用，请先释放端口或调整对应 env 配置"
  fi
}

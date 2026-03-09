#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

require_cmd uv
require_cmd python3

ensure_deploy_dirs
load_env_file "$POSTGRES_ENV_FILE"
load_env_file "$CORE_ENV_FILE"
load_env_file "$UI_ENV_FILE"
derive_database_url_if_needed

CURRENT_RELEASE="$(resolve_current_release)"
CORE_DIR="$CURRENT_RELEASE/soulstore-core"
UI_DIST_DIR="$CURRENT_RELEASE/soul-ui/dist"
SPA_SERVER="$CURRENT_RELEASE/support/serve_spa.py"

CORE_PID_FILE="$RUN_DIR/soulstore-core.pid"
UI_PID_FILE="$RUN_DIR/soul-ui.pid"
CORE_LOG_FILE="$LOG_DIR/soulstore-core.log"
UI_LOG_FILE="$LOG_DIR/soul-ui.log"

[[ -d "$CORE_DIR" ]] || die "release 缺少 soulstore-core 目录: $CORE_DIR"
[[ -d "$UI_DIST_DIR" ]] || die "release 缺少 soul-ui dist 目录: $UI_DIST_DIR"
[[ -f "$SPA_SERVER" ]] || die "release 缺少静态文件服务脚本: $SPA_SERVER"

if pid_is_running "$CORE_PID_FILE" || pid_is_running "$UI_PID_FILE"; then
  die "检测到已有服务在运行，请先执行 scripts/deploy/stop.sh"
fi

DB_PORT="${SOUL_DEPLOY_DB_PORT:-5432}"
POSTGRES_MODE="${SOUL_DEPLOY_START_POSTGRES:-auto}"
BOOTSTRAP_SUPERADMIN="${SOUL_DEPLOY_BOOTSTRAP_SUPERADMIN:-1}"
RUN_SEED="${SOUL_DEPLOY_RUN_SEED:-0}"

case "$POSTGRES_MODE" in
  auto)
    if postgres_compose ps --services --status running 2>/dev/null | grep -qx "postgres"; then
      log "PostgreSQL 已由 deploy compose 托管运行"
    elif local_port_in_use "$DB_PORT"; then
      warn "检测到 127.0.0.1:${DB_PORT} 已被占用，跳过 compose 启动，按外部 PostgreSQL 处理"
    else
      log "启动 PostgreSQL"
      postgres_compose up -d postgres
      wait_for_postgres
    fi
    ;;
  1|true|yes)
    if postgres_compose ps --services --status running 2>/dev/null | grep -qx "postgres"; then
      log "PostgreSQL 已由 deploy compose 托管运行"
    else
      if local_port_in_use "$DB_PORT"; then
        die "PostgreSQL 端口 ${DB_PORT} 已被占用，请修改 postgres.env 或设置 SOUL_DEPLOY_START_POSTGRES=0"
      fi
      log "启动 PostgreSQL"
      postgres_compose up -d postgres
      wait_for_postgres
    fi
    ;;
  0|false|no)
    log "跳过 PostgreSQL 托管启动，使用外部数据库"
    ;;
  *)
    die "SOUL_DEPLOY_START_POSTGRES 取值非法: $POSTGRES_MODE"
    ;;
esac

log "准备 soulstore-core 运行环境"
(
  cd "$CORE_DIR"
  uv sync --frozen --no-dev
  uv run alembic upgrade head
  case "$BOOTSTRAP_SUPERADMIN" in
    1|true|yes)
      PYTHONIOENCODING=utf-8 uv run python scripts/bootstrap_superadmin.py
      ;;
    0|false|no)
      log "跳过 superadmin bootstrap"
      ;;
    *)
      die "SOUL_DEPLOY_BOOTSTRAP_SUPERADMIN 取值非法: $BOOTSTRAP_SUPERADMIN"
      ;;
  esac

  case "$RUN_SEED" in
    1|true|yes)
      PYTHONIOENCODING=utf-8 uv run python -m seeds.seed
      ;;
    0|false|no)
      log "跳过 demo seed"
      ;;
    *)
      die "SOUL_DEPLOY_RUN_SEED 取值非法: $RUN_SEED"
      ;;
  esac
)

CORE_HOST="${SOUL_DEPLOY_CORE_HOST:-0.0.0.0}"
CORE_PORT="${SOUL_DEPLOY_CORE_PORT:-8000}"
CORE_WAIT_SECONDS="${SOUL_DEPLOY_CORE_WAIT_SECONDS:-30}"
CORE_WORKERS="${SOUL_DEPLOY_CORE_WORKERS:-1}"
CORE_UVICORN_BIN="$CORE_DIR/.venv/bin/uvicorn"

[[ -x "$CORE_UVICORN_BIN" ]] || die "未找到 uvicorn 可执行文件: $CORE_UVICORN_BIN"

ensure_local_port_free "$CORE_PORT" "soulstore-core"

log "启动 soulstore-core"
(
  cd "$CORE_DIR"
  nohup "$CORE_UVICORN_BIN" app.main:app --host "$CORE_HOST" --port "$CORE_PORT" --workers "$CORE_WORKERS" \
    >"$CORE_LOG_FILE" 2>&1 &
  echo $! > "$CORE_PID_FILE"
)

sleep 1
if ! pid_is_running "$CORE_PID_FILE"; then
  stop_pid_file "soulstore-core" "$CORE_PID_FILE"
  die "soulstore-core 进程未成功驻留，请查看日志: $CORE_LOG_FILE"
fi

if ! wait_for_http "http://127.0.0.1:${CORE_PORT}/health" "$CORE_WAIT_SECONDS"; then
  stop_pid_file "soulstore-core" "$CORE_PID_FILE"
  die "soulstore-core 启动失败，请查看日志: $CORE_LOG_FILE"
fi

UI_HOST="${SOUL_DEPLOY_UI_HOST:-0.0.0.0}"
UI_PORT="${SOUL_DEPLOY_UI_PORT:-7174}"
UI_WAIT_SECONDS="${SOUL_DEPLOY_UI_WAIT_SECONDS:-15}"

ensure_local_port_free "$UI_PORT" "soul-ui"

log "启动 soul-ui 静态站点"
nohup python3 "$SPA_SERVER" --root "$UI_DIST_DIR" --host "$UI_HOST" --port "$UI_PORT" \
  >"$UI_LOG_FILE" 2>&1 &
echo $! > "$UI_PID_FILE"

sleep 1
if ! pid_is_running "$UI_PID_FILE"; then
  stop_pid_file "soul-ui" "$UI_PID_FILE"
  stop_pid_file "soulstore-core" "$CORE_PID_FILE"
  die "soul-ui 进程未成功驻留，请查看日志: $UI_LOG_FILE"
fi

if ! wait_for_http "http://127.0.0.1:${UI_PORT}/" "$UI_WAIT_SECONDS"; then
  stop_pid_file "soul-ui" "$UI_PID_FILE"
  stop_pid_file "soulstore-core" "$CORE_PID_FILE"
  die "soul-ui 启动失败，请查看日志: $UI_LOG_FILE"
fi

log "服务已启动"
echo "Core: http://127.0.0.1:${CORE_PORT}"
echo "UI:   http://127.0.0.1:${UI_PORT}"
